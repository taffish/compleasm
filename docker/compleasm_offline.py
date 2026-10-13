#!/opt/conda/bin/python
"""Read-only library adapter; upstream scientific code remains unmodified."""
import os
from pathlib import Path
import sys
import compleasm as upstream
from compleasm_db import catalog, verify

class OfflineDownloader:
    def __init__(self, odb, download_dir=None, download_lineage=True, download_placement=True, autolineage=False):
        self.download_dir = download_dir or 'mb_downloads'
        self.placement_dir = os.path.join(self.download_dir, 'placement_files')
        self.odb = odb
        root = Path(self.download_dir)
        self.record = verify(root)
        rows = catalog(root/'file_versions.tsv', self.record['catalog_sha256'])
        self.lineage_description = {n:[r['date'],r['md5'],r['domain']]
                                    for n,r in rows.items() if r['kind']=='lineages'}
        self.placement_description = {n:[r['date'],r['md5'],r['domain']]
                                      for n,r in rows.items() if r['kind']=='placement_files'}
        self.members = {r['id'] for r in self.record['resources']}
        # Upstream eagerly downloads eukaryota and every placement database even
        # for a chosen lineage. Only autolineage actually needs placement inputs.
        if autolineage:
            self.download_placement()

    def download_lineage(self, lineage, odb):
        name = lineage.split('_')[0]+'_'+odb
        if name not in self.members:
            raise ValueError('database member missing: '+name+'; prepare a new library or select another -L / DB_PATH; no download attempted')
        row = self.lineage_description[name][:3]
        self.lineage_description[name] = row+[os.path.join(self.download_dir, name)]

    def download_placement(self):
        names = [n for n in self.placement_description if n.rsplit('.', 1)[0].endswith('.eukaryota_'+self.odb)]
        if not names or not all(n in self.members for n in names):
            raise ValueError('database placement members missing; install with --placement '+self.odb)
        for n in names:
            row = self.placement_description[n][:3]
            prefix, suffix = n.rsplit('.',1)
            file = prefix+'.'+row[0]+'.'+suffix
            path = os.path.join(self.placement_dir, file)
            if not os.path.isfile(path):
                raise ValueError('database placement file missing: '+file)
            self.placement_description[n] = row+[path]

def main():
    original = upstream.Downloader
    # Explicit upstream downloads/remote listings stay explicit online operations.
    for name in ('download', 'list_lineages'):
        fn = getattr(upstream, name)
        def explicit(args, fn=fn):
            upstream.Downloader = original
            return fn(args)
        setattr(upstream, name, explicit)
    analyze = upstream.analyze
    def offline_analyze(args):
        db = OfflineDownloader(args.odb, args.library_path)
        db.download_lineage(args.lineage, args.odb)
        return analyze(args)
    upstream.analyze = offline_analyze
    upstream.Downloader = OfflineDownloader
    try:
        upstream.main()
    except (ValueError, OSError, KeyError) as error:
        print('compleasm: '+str(error), file=sys.stderr)
        sys.exit(2)

if __name__ == '__main__':
    main()
