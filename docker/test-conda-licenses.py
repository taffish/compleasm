#!/usr/bin/env python3
"""Small offline tests for the packaging notice collector, not biological analyses."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('notices', Path(__file__).with_name('conda-licenses.py'))
notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notices)


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.prefix, self.cache, self.output = root/'env', root/'pkgs', root/'notices'
        (self.prefix/'conda-meta').mkdir(parents=True)
        for name in ['python', 'miniprot', 'hmmer', 'sepp', 'pasta', 'pplacer', 'pandas', 'dendropy']:
            self.add_package(name, ['lib/'+name], True)
        self.add_package('metadata', [], False)

    def add_package(self, name, files, with_notice, license_name=None):
        identity = name+'-1.0-build0'
        info = self.cache/identity/'info'
        info.mkdir(parents=True)
        record = dict(name=name, version='1.0', build='build0', files=files)
        if license_name:
            record['license'] = license_name
        (info/'index.json').write_text(json.dumps(record))
        (self.prefix/'conda-meta'/(identity+'.json')).write_text(json.dumps(record))
        if with_notice:
            (info/'licenses').mkdir()
            (info/'licenses/COPYING').write_text('Copyright fixture; permission fixture.\n')

    def test_split_freetype_provider(self):
        self.add_package('freetype', ['lib/libfreetype.so'], True, 'GPL-2.0-only OR FTL')
        self.add_package('libfreetype6', ['lib/libfreetype.so.6'], False, 'GPL-2.0-only OR FTL')
        self.collect()
        notices.verify(self.output)
        inventory = json.loads((self.output/'inventory.json').read_text())
        consumer = next(p for p in inventory['packages'] if p['name']=='libfreetype6')
        self.assertEqual('freetype', consumer['notice_provider']['name'])

    def test_missing_freetype_provider_fails(self):
        self.add_package('libfreetype6', ['lib/libfreetype.so.6'], False, 'GPL-2.0-only OR FTL')
        with self.assertRaisesRegex(RuntimeError, 'FreeType notice provider missing'):
            self.collect()

    def test_gcc_exception_and_gpl(self):
        relative = 'share/licenses/gcc-libs/RUNTIME.LIBRARY.EXCEPTION'
        self.add_package('libgcc', [relative], False, 'GPL-3.0-only WITH GCC-exception-3.1')
        target = self.prefix/relative
        target.parent.mkdir(parents=True)
        target.write_text('Original GCC exception fixture\n')
        common = self.prefix/'common-licenses'
        common.mkdir()
        (common/'GPL-3').write_text('Full GPL fixture\n')
        with patch.object(notices, 'COMMON_LICENSES', common):
            self.collect()
        notices.verify(self.output)
        self.assertEqual('Full GPL fixture\n',
            (self.output/'libgcc-1.0-build0/supplementary/GPL-3').read_text())

    def test_sqlite_original_header_comment(self):
        self.add_package('libsqlite', ['include/sqlite3.h'], False, 'blessing')
        target = self.prefix/'include/sqlite3.h'
        target.parent.mkdir()
        original = b'/* The author disclaims copyright; here is a blessing. */'
        target.write_bytes(original + b'\nint example;\n')
        self.collect()
        self.assertEqual(original,
            (self.output/'libsqlite-1.0-build0/installed/sqlite3-header-notice.txt').read_bytes())

    def test_sqlite_unknown_header_fails(self):
        self.add_package('libsqlite', ['include/sqlite3.h'], False, 'blessing')
        target = self.prefix/'include/sqlite3.h'
        target.parent.mkdir()
        target.write_text('/* different license */')
        with self.assertRaisesRegex(RuntimeError, 'dedication missing'):
            self.collect()

    def test_python_licenses_module_is_not_a_notice_directory(self):
        relative = 'lib/python3.12/site-packages/packaging/licenses/__pycache__/__init__.pyc'
        self.add_package('packaging', [relative], True)
        target = self.prefix/relative
        target.parent.mkdir(parents=True)
        target.write_bytes(b'bytecode fixture')
        self.collect()
        self.assertFalse(list(self.output.rglob('*.pyc')))

    def collect(self):
        notices.collect(self.prefix, self.cache, self.output)

    def test_complete_and_metadata_only(self):
        self.collect()
        notices.verify(self.output)
        inventory = json.loads((self.output/'inventory.json').read_text())
        self.assertEqual(9, len(inventory['packages']))
        self.assertEqual('metadata-only', next(p for p in inventory['packages'] if p['name']=='metadata')['status'])

    def test_no_overwrite(self):
        self.collect()
        with self.assertRaises(FileExistsError):
            self.collect()

    def test_unresolved_payload_fails(self):
        self.add_package('unresolved', ['lib/example.so'], False)
        with self.assertRaisesRegex(RuntimeError, 'notice review required'):
            self.collect()

    def test_missing_archived_notice_fails(self):
        self.collect()
        (self.output/'hmmer-1.0-build0/info/licenses/COPYING').unlink()
        with self.assertRaises(FileNotFoundError):
            notices.verify(self.output)

    def test_corrupt_archived_notice_fails(self):
        self.collect()
        (self.output/'hmmer-1.0-build0/info/licenses/COPYING').write_text('corrupt')
        with self.assertRaisesRegex(RuntimeError, 'integrity failed'):
            notices.verify(self.output)

    def test_inventory_escape_fails(self):
        self.collect()
        path = self.output/'inventory.json'
        data = json.loads(path.read_text())
        data['packages'][0]['files'][0]['path'] = '../outside'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(RuntimeError, 'unsafe inventory path'):
            notices.verify(self.output)

    def test_cache_identity_mismatch_fails(self):
        path = self.cache/'miniprot-1.0-build0/info/index.json'
        data = json.loads(path.read_text())
        data['version'] = '2.0'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(RuntimeError, 'cache identity mismatch'):
            self.collect()

    def test_installed_identity_mismatch_fails(self):
        self.collect()
        path = self.prefix/'conda-meta/miniprot-1.0-build0.json'
        data = json.loads(path.read_text())
        data['version'] = '2.0'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(RuntimeError, 'installed package identity mismatch'):
            notices.verify(self.output, self.prefix)

    def test_installed_package_omission_fails(self):
        self.collect()
        (self.prefix/'conda-meta/miniprot-1.0-build0.json').unlink()
        with self.assertRaisesRegex(RuntimeError, 'installed package set differs'):
            notices.verify(self.output, self.prefix)

    def test_inventory_symlink_escape_fails(self):
        self.collect()
        path = self.output/'hmmer-1.0-build0/info/licenses/COPYING'
        outside = self.prefix/'outside'
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaisesRegex(RuntimeError, 'escaping path'):
            notices.verify(self.output)

    def test_cache_link_escape_fails(self):
        path = self.prefix/'conda-meta/miniprot-1.0-build0.json'
        data = json.loads(path.read_text())
        data['link'] = {'source': str(self.prefix)}
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(RuntimeError, 'cache escape'):
            self.collect()

    def prepare_supplement(self):
        self.add_package('supplement-fixture', ['bin/example'], False)
        root = self.prefix/'supplements'
        root.mkdir()
        data = b'Original notice fixture\n'
        (root/'COPYING').write_bytes(data)
        manifest = {'supplement-fixture': dict(version='1.0', recipe_bindings=['verified-source-sha'],
            files=[dict(path='COPYING', sha256=notices.digest(data), bytes=len(data),
                        source_url='https://example.invalid/fixture', source_sha256='fixture')])}
        (root/'sources.json').write_text(json.dumps(manifest))
        info = self.cache/'supplement-fixture-1.0-build0/info/recipe'
        info.mkdir()
        (info/'meta.yaml').write_text('source: verified-source-sha\n')
        return root, manifest, info/'meta.yaml'

    def test_supplement_exact_source(self):
        root, _, _ = self.prepare_supplement()
        with patch.object(notices, 'SUPPLEMENT_ROOT', root):
            self.collect()
            notices.verify(self.output, self.prefix)
        self.assertEqual((root/'COPYING').read_bytes(),
            (self.output/'supplement-fixture-1.0-build0/upstream/COPYING').read_bytes())

    def test_supplement_wrong_recipe(self):
        root, _, recipe = self.prepare_supplement()
        recipe.write_text('unrelated-source')
        with patch.object(notices, 'SUPPLEMENT_ROOT', root):
            with self.assertRaisesRegex(RuntimeError, 'supplement recipe mismatch'):
                self.collect()

    def test_supplement_wrong_version(self):
        root, manifest, _ = self.prepare_supplement()
        manifest['supplement-fixture']['version'] = '2.0'
        (root/'sources.json').write_text(json.dumps(manifest))
        with patch.object(notices, 'SUPPLEMENT_ROOT', root):
            with self.assertRaisesRegex(RuntimeError, 'supplement version mismatch'):
                self.collect()

    def test_supplement_corrupt_input(self):
        root, _, _ = self.prepare_supplement()
        (root/'COPYING').write_text('wrong')
        with patch.object(notices, 'SUPPLEMENT_ROOT', root):
            with self.assertRaisesRegex(RuntimeError, 'supplement integrity failed'):
                self.collect()

    def test_supplement_wrong_provenance(self):
        root, _, _ = self.prepare_supplement()
        with patch.object(notices, 'SUPPLEMENT_ROOT', root):
            self.collect()
            path = self.output/'inventory.json'
            data = json.loads(path.read_text())
            package = next(p for p in data['packages'] if p['name']=='supplement-fixture')
            package['files'][-1]['upstream_source']['source_sha256'] = 'wrong'
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(RuntimeError, 'supplement provenance mismatch'):
                notices.verify(self.output)


if __name__ == '__main__':
    unittest.main()
