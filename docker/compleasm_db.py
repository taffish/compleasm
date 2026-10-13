#!/opt/conda/bin/python
"""Immutable, explicitly selected BUSCO library snapshots for Compleasm."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

CATALOG = Path('/opt/compleasm/share/file_versions.tsv')
CATALOG_SHA = 'c2615b6ec8b7a65d70ab5c995180e16d5d8b9898b8ff69e620cddb8e9e7f91f5'
SCHEMA = 'taffish.compleasm.library.v1'
SOURCE = 'https://busco-data.ezlab.org/v5/data/'
LICENSE = ('BUSCO datasets: CC-BY-ND-4.0; https://busco.ezlab.org/#license\n'
           'https://creativecommons.org/licenses/by-nd/4.0/\n'
           'Cite https://doi.org/10.1093/nar/gkae987 for odb12/odb12.2;\n'
           'https://doi.org/10.1093/molbev/msab199 for odb10.\n'
           'Archives and extracted dataset contents are not scientifically modified.\n')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path, algorithm='sha256'):
    result = hashlib.new(algorithm)
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(4*1024*1024), b''):
            result.update(data)
    return result.hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()

def catalog(path=CATALOG, expected=CATALOG_SHA):
    require(digest(path) == expected, 'catalog checksum mismatch')
    result = {}
    for line in path.read_text().splitlines():
        name, date, md5, domain, kind = line.split()
        require(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and '..' not in name, 'unsafe catalog ID')
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}', date) and re.fullmatch('[a-f0-9]{32}', md5), 'invalid catalog identity')
        result[name] = dict(id=name, date=date, md5=md5, domain=domain, kind=kind)
    return result

def selection(lineages, placement, path=CATALOG, expected=CATALOG_SHA):
    records = catalog(path, expected)
    require(lineages, 'select at least one exact --lineage; all is not supported')
    names = set(lineages)
    for name in names:
        require(name in records and records[name]['kind'] == 'lineages', 'unknown lineage: '+name)
    for odb in placement:
        require('eukaryota_'+odb in names, '--placement requires explicit --lineage eukaryota_'+odb)
        names.update(name for name, r in records.items()
                     if r['kind'] == 'placement_files' and name.rsplit('.', 1)[0].endswith('.eukaryota_'+odb))
    result = []
    for name in sorted(names):
        item = dict(records[name])
        if item['kind'] == 'lineages':
            filename = name+'.'+item['date']+'.tar.gz'
        else:
            prefix, suffix = name.rsplit('.', 1)
            filename = prefix+'.'+item['date']+'.'+suffix+'.tar.gz'
        item.update(url=SOURCE+item['kind']+'/'+filename, filename=filename,
                    size=None, size_note='official catalog has no byte sizes; check free space before each download/extraction',
                    license='CC-BY-ND-4.0')
        result.append(item)
    return result

def regular(path):
    require(not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode), 'expected regular file: '+str(path))

def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'symlink in library: '+str(path))
        require(not path.stat().st_mode & 0o022, 'group/world writable resource: '+str(path))
        if path.is_dir():
            continue
        regular(path)
        name = path.relative_to(root).as_posix()
        if name not in ('manifest.json', 'READY'):
            result[name] = dict(size=path.stat().st_size, sha256=digest(path))
    return result

def verify(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), 'missing physical database root: '+str(root))
    require(not root.stat().st_mode & 0o022, 'database root must not be group/world writable')
    for name in ('manifest.json', 'READY'):
        regular(root/name)
    require((root/'READY').read_text().strip() == digest(root/'manifest.json'), 'database READY/manifest mismatch')
    record = json.loads((root/'manifest.json').read_text())
    require(record.get('schema') == SCHEMA and record.get('resources'), 'invalid database manifest')
    require(record['files'] == inventory(root), 'database inventory/checksum mismatch')
    require(record['catalog_sha256'] == digest(root/'file_versions.tsv'), 'database catalog mismatch')
    require(record['selection_sha256'] == hashlib.sha256(canonical(record['resources'])).hexdigest(), 'database selection mismatch')
    return record

def run(stage, argv):
    with tempfile.TemporaryFile() as log:
        p = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT)
        if p.returncode:
            log.seek(max(0, log.tell()-32768))
            print(f'compleasm-db stage={stage} exit={p.returncode}\n'+log.read().decode(errors='replace'), file=sys.stderr)
            raise RuntimeError(stage+' failed')

def obtain(item, cache, source_dir=None):
    blob = cache / item['md5']
    part = cache / (item['md5']+'.part')
    for p in (blob, part):
        if os.path.lexists(p):
            regular(p)
    if blob.exists():
        require(digest(blob, 'md5') == item['md5'], 'corrupt cache; inspect '+str(blob))
        return blob
    if source_dir is not None:
        source = source_dir/item['filename']
        regular(source)
        require(not part.exists(), 'partial cache already exists: '+str(part))
        with source.open('rb') as inp, part.open('xb') as out:
            shutil.copyfileobj(inp, out)
    else:
        run('download', ['curl','--fail','--location','--proto','=https','--proto-redir','=https',
            '--connect-timeout','30','--speed-limit','1024','--speed-time','120','--retry','3',
            '--retry-delay','3','--continue-at','-','--output',str(part),item['url']])
    require(digest(part, 'md5') == item['md5'], 'download MD5 mismatch; partial retained: '+str(part))
    part.chmod(0o600)
    part.rename(blob)
    return blob

def unpack(blob, target, item, reserve):
    with tarfile.open(blob, 'r:gz') as archive:
        members = archive.getmembers()
        require(shutil.disk_usage(target).free > reserve+sum(m.size for m in members), 'insufficient extraction space')
        seen = set()
        for m in members:
            parts = PurePosixPath(m.name).parts
            require(parts and not PurePosixPath(m.name).is_absolute() and '..' not in parts, 'unsafe archive path')
            require(m.isdir() or m.isfile(), 'links/devices forbidden in database archives')
            require(m.name not in seen, 'duplicate archive member')
            seen.add(m.name)
            if item['kind'] == 'lineages':
                require(parts[0] == item['id'], 'unexpected lineage archive root')
            out = target.joinpath(*parts)
            require(not out.exists() or m.isdir(), 'archive collision: '+str(out))
            if m.isdir():
                out.mkdir(parents=True, exist_ok=True)
            else:
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(m) as inp, out.open('xb') as stream:
                    shutil.copyfileobj(inp, stream)

def install(root, resources, catalog_path=CATALOG, source_dir=None, reserve=1024**3):
    root = Path(root).absolute()
    require(not root.is_symlink(), 'database root must not be a symlink')
    require(root.parent.is_dir(), 'create the host parent directory first')
    require(root.parent.resolve() == root.parent and not root.parent.stat().st_mode & 0o022,
            'parent must be physical and not group/world writable')
    identity = hashlib.sha256(canonical(resources)).hexdigest()
    if root.exists():
        record = verify(root)
        require(record['selection_sha256'] == identity, 'immutable root has another selection; choose a new --db-root')
        print('database already verified: '+str(root))
        return record
    lock = root.parent/('.'+root.name+'.lock')
    lock.mkdir(mode=0o700)
    stage = None
    try:
        cache = root.parent/('.'+root.name+'.cache')
        if not cache.exists():
            cache.mkdir(mode=0o700)
        require(not cache.is_symlink() and cache.stat().st_uid == os.geteuid()
                and stat.S_IMODE(cache.stat().st_mode) == 0o700, 'cache must be private and owned by installer')
        stage = Path(tempfile.mkdtemp(prefix='.'+root.name+'.stage-', dir=root.parent))
        completed = []
        for item in resources:
            require(shutil.disk_usage(stage).free > reserve, 'less than reserve bytes available')
            blob = obtain(item, cache, source_dir)
            target = stage if item['kind']=='lineages' else stage/'placement_files'
            target.mkdir(exist_ok=True)
            unpack(blob, target, item, reserve)
            if item['kind']=='lineages':
                lineage = stage/item['id']
                require((lineage/'hmms').is_dir() and (lineage/'scores_cutoff').is_file()
                        and any((lineage/f).is_file() for f in ('refseq_db.faa','refseq_db.faa.gz')), 'incomplete lineage archive')
                (stage/(item['id']+'.done')).touch()
            completed.append(dict(item, archive_sha256=digest(blob), archive_bytes=blob.stat().st_size))
        shutil.copyfile(catalog_path, stage/'file_versions.tsv')
        (stage/'RESOURCE_LICENSE.txt').write_text(LICENSE)
        for p in stage.rglob('*'):
            p.chmod(0o755 if p.is_dir() else 0o644)
        record = dict(schema=SCHEMA, catalog_sha256=digest(catalog_path), resources=resources,
                      selection_sha256=identity, downloaded=completed, files=inventory(stage))
        (stage/'manifest.json').write_bytes(canonical(record)+b'\n')
        (stage/'READY').write_text(digest(stage/'manifest.json')+'\n')
        (stage/'manifest.json').chmod(0o644)
        (stage/'READY').chmod(0o644)
        stage.chmod(0o755)
        verify(stage)
        require(not os.path.lexists(root), 'database destination appeared during install')
        stage.rename(root)
        stage = None
        print('database installed and verified: '+str(root))
        return record
    finally:
        if stage is not None:
            shutil.rmtree(stage)
        lock.rmdir()

def main():
    parser = argparse.ArgumentParser(description='Install selected immutable BUSCO resources; never downloads all lineages.')
    parser.add_argument('--lineage', action='append', default=[], help='exact ID, e.g. eukaryota_odb12.2; repeat to combine')
    parser.add_argument('--placement', action='append', choices=['odb10','odb12','odb12.2'], default=[], help='include eukaryota placement files for autolineage')
    parser.add_argument('--db-root', type=Path, required=True, help='new immutable library directory; parent must already exist')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, help='import exact official archives already downloaded on this host')
    parser.add_argument('--reserve-gib', type=float, default=1, help='minimum free space to keep (default 1 GiB)')
    args = parser.parse_args()
    try:
        require(args.reserve_gib >= 0, 'reserve must be nonnegative')
        if args.verify:
            print(json.dumps(verify(args.db_root), indent=2))
            return
        resources = selection(args.lineage, args.placement)
        if args.dry_run:
            print(json.dumps(dict(catalog_sha256=CATALOG_SHA, db_root=str(args.db_root), resources=resources), indent=2))
        else:
            install(args.db_root, resources, source_dir=args.source_dir, reserve=int(args.reserve_gib*1024**3))
    except (OSError, ValueError, RuntimeError, KeyError, tarfile.TarError) as error:
        print('compleasm-db: '+str(error), file=sys.stderr)
        sys.exit(2)

if __name__ == '__main__':
    main()
