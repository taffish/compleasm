#!/opt/conda/bin/python
"""Synthetic, offline packaging probes; not production BUSCO validation."""
import hashlib
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch
from urllib.error import URLError
import compleasm_db as db

def command(argv, cwd=None, bad=False):
    p = subprocess.run(argv, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if (p.returncode == 0) == bad:
        print('smoke stage='+argv[0]+' exit='+str(p.returncode)+'\n'+p.stdout[-32768:], file=sys.stderr)
        raise AssertionError(argv)
    return p.stdout

def fixture(work):
    name = 'toy_odb12.2'
    source = work/'source'
    source.mkdir()
    lineage = source/name
    (lineage/'hmms').mkdir(parents=True)
    rng = random.Random(31)
    codons = dict(zip('ACDEFGHIKLMNPQRSTVWY', ['GCT','TGT','GAT','GAA','TTT','GGT','CAT','ATT','AAA','CTG','ATG','AAT','CCT','CAA','CGT','TCT','ACT','GTT','TGG','TAT']))
    seq = 'M'+''.join(rng.choice(list(codons)) for _ in range(159))
    (work/'proteins.faa').write_text('>target\n'+seq+'\n')
    (work/'genome.fa').write_text('>chr1\n'+'A'*100+''.join(codons[a] for a in seq)+'TAA'+'A'*100+'\n')
    (work/'toy.sto').write_text('# STOCKHOLM 1.0\nseq1 '+seq+'\nseq2 '+seq+'\n//\n')
    command(['hmmbuild','-n','1at1',str(lineage/'hmms/1at1.hmm'),str(work/'toy.sto')])
    (lineage/'refseq_db.faa').write_text('>1at1_1_0:000001\n'+seq+'\n')
    (lineage/'scores_cutoff').write_text('1at1 10\n')
    (lineage/'lengths_cutoff').write_text('1at1 160 5\n')
    (lineage/'dataset.cfg').write_text('creation_date=2026-10-08\nnumber_of_species=2\nnumber_of_BUSCOs=1\n')
    filename=name+'.2026-10-08.tar.gz'
    with tarfile.open(source/filename,'w:gz') as tar:
        tar.add(lineage, arcname=name)
    cat = work/'catalog.tsv'
    cat.write_text(name+'\t2026-10-08\t'+db.digest(source/filename,'md5')+'\tEukaryota\tlineages\n')
    resources = db.selection([name], [], cat, db.digest(cat))
    return cat, resources, source

def prepare(work):
    cat, resources, source = fixture(work)
    root=work/'library'
    db.install(root, resources, cat, source, reserve=0)
    return root, cat, resources, source

def resource_test(work):
    # odb12 must not accidentally include the similarly prefixed odb12.2 family.
    import compleasm_offline
    placement_dir=work/'placement_files'; placement_dir.mkdir()
    for odb in ('odb10', 'odb12', 'odb12.2'):
        selected = db.selection(['eukaryota_'+odb], [odb])
        placements = [r for r in selected if r['kind']=='placement_files']
        assert placements and all(r['id'].rsplit('.',1)[0].endswith('.eukaryota_'+odb) for r in placements)
        for item in placements:
            (placement_dir/item['filename'].removesuffix('.tar.gz')).write_text('synthetic placement adapter test')
        with patch.object(compleasm_offline,'verify',return_value={'resources':selected,'catalog_sha256':db.CATALOG_SHA}), patch.object(compleasm_offline,'catalog',return_value=db.catalog()):
            adapter=compleasm_offline.OfflineDownloader(odb,str(work),autolineage=True)
            for item in placements:
                assert Path(adapter.placement_description[item['id']][3]).is_file()
        omitted=[r for r in selected if r!=placements[0]]
        with patch.object(compleasm_offline,'verify',return_value={'resources':omitted,'catalog_sha256':db.CATALOG_SHA}), patch.object(compleasm_offline,'catalog',return_value=db.catalog()):
            try: compleasm_offline.OfflineDownloader(odb,str(work),autolineage=True)
            except ValueError: pass
            else: raise AssertionError('missing placement accepted')
    root, cat, resources, source = prepare(work)
    before=db.digest(root/'manifest.json')
    db.install(root, resources, cat, source, reserve=0)
    assert before==db.digest(root/'manifest.json')
    db.verify(root)
    assert (root.stat().st_mode & 0o777)==0o755
    assert all((p.stat().st_mode & 0o777)==(0o755 if p.is_dir() else 0o644) for p in root.rglob('*'))
    (root/'toy_odb12.2/scores_cutoff').write_text('corrupt')
    try: db.verify(root)
    except ValueError: pass
    else: raise AssertionError('corruption accepted')
    lock=work/'.locked.lock'; lock.mkdir()
    try: db.install(work/'locked', resources, cat, source, reserve=0)
    except FileExistsError: pass
    else: raise AssertionError('lock ignored')
    assert not (work/'locked').exists()
    bad=work/'bad.tar.gz'
    with tarfile.open(bad,'w:gz') as tar:
        member=tarfile.TarInfo('../escape'); member.size=1
        tar.addfile(member,io.BytesIO(b'x'))
    try: db.unpack(bad,work,resources[0],0)
    except ValueError: pass
    else: raise AssertionError('traversal accepted')
    cache=work/'corrupt-cache'; cache.mkdir()
    (cache/resources[0]['md5']).write_text('wrong')
    try: db.obtain(resources[0],cache,source)
    except ValueError: pass
    else: raise AssertionError('corrupt cache accepted')

def upstream_delta(work):
    import compleasm
    (work/'file_versions.tsv').write_text('toy_odb12\t2026-10-08\t'+'0'*32+'\tEukaryota\tlineages\n')
    with patch('urllib.request.urlretrieve',side_effect=URLError('offline smoke')):
        downloader=compleasm.Downloader('odb12',str(work),False,False)
        assert 'toy_odb12' in downloader.lineage_description
    command(['compleasm','run','--help'])
    assert 'Deprecated and ignored' in command(['compleasm','analyze','--help'])
    (work/'dataset.cfg').write_text('creation_date=2026-10-08\nnumber_of_BUSCOs=1\n')
    assert compleasm.load_dataset_cfg(work)['number_of_BUSCOs']=='1'

def analysis(work, mode):
    root, _, _, _ = prepare(work)
    before=db.verify(root)
    out=work/'out'
    if mode=='protein':
        command(['compleasm','protein','-p',str(work/'proteins.faa'),'-o',str(out),'-l','toy','--odb','odb12.2','-L',str(root),'-t','1'])
    else:
        command(['compleasm','run','-a',str(work/'genome.fa'),'-o',str(out),'-l','toy','--odb','odb12.2','-L',str(root),'-t','1'])
        table=(out/'toy_odb12.2/full_table_busco_format.tsv').read_text()
        assert '# compleasm version is: 0.2.10' in table and 'number of BUSCOs: 1' in table
    summary=(out/'summary.txt').read_text()
    assert '# compleasm version is: 0.2.10' in summary and 'N:1' in summary and 'S:100.00%, 1' in summary, summary
    assert db.verify(root)==before

def negative(work):
    root, _, _, _ = prepare(work)
    output=command(['compleasm','protein','-p',str(work/'proteins.faa'),'-o',str(work/'bad-out'),'-l','missing','--odb','odb12.2','-L',str(root),'-t','1'],bad=True)
    assert 'database member missing' in output and not (work/'bad-out/summary.txt').exists()
    assert 'Downloading' not in output

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='fixture':
        work=Path(sys.argv[2]); work.mkdir(parents=True,exist_ok=True)
        prepare(work)
    else:
        with tempfile.TemporaryDirectory(prefix='taf-compleasm-') as tmp:
            work=Path(tmp)
            if mode=='resource': resource_test(work)
            elif mode=='upstream-delta': upstream_delta(work)
            elif mode in ('protein','assembly'): analysis(work,mode)
            elif mode=='negative': negative(work)
            else: raise ValueError('unknown smoke mode')
    print('PASS compleasm-smoke '+mode)
