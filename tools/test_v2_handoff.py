"""Small integrity/portability fixtures; never load a model or real training data."""
from pathlib import Path
import json
import tempfile
import unittest
import zipfile
from v2_handoff import ROOT, ARCHIVE, MANIFEST, EXTERNAL, export, restore, check, load_manifest


class HandoffTests(unittest.TestCase):
    def fixture(self, base):
        root = base / 'source'
        values = {
            'configs/v2.json': json.dumps({'rulepilot_roles': {'T1195': 'train'}}).encode(),
            'work/full/prepared_manifest.json': json.dumps({'parts': [{'hour': '2025-01-01T00'}]}).encode(),
            'work/full/raw/2025-01-01T00.parquet': b'fixture-parquet-not-real',
            'work/full/raw/2025-01-01T00.json': b'{}',
            'outputs/external/ground_truth_matches.csv': b'status,matched_uid\n',
            EXTERNAL + '/ttp_logs/T1195/System.xml64': b'Zml4dHVyZQ==\n',
        }
        for name, content in values.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        folder = base / 'bundle'
        export(root, folder)
        return root, folder

    def test_restore_portable_exact_bytes_times_and_resume(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
            base = Path(tmp); source, folder = self.fixture(base)
            target = base / 'other-pc'
            restore(target, folder, folder / MANIFEST)
            self.assertTrue(check(target, folder / MANIFEST))
            for item in load_manifest(folder / MANIFEST)['files']:
                self.assertEqual((source / item['path']).read_bytes(), (target / item['path']).read_bytes())
                self.assertEqual((target / item['path']).stat().st_mtime_ns, item['mtime_ns'])
            restore(target, folder, folder / MANIFEST)

    def test_existing_different_file_is_preserved(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
            base = Path(tmp); _, folder = self.fixture(base)
            target = base / 'other-pc'
            path = target / 'work/full/prepared_manifest.json'
            path.parent.mkdir(parents=True); path.write_bytes(b'user-work')
            with self.assertRaises(FileExistsError):
                restore(target, folder, folder / MANIFEST)
            self.assertEqual(path.read_bytes(), b'user-work')

    def test_corrupt_archive_and_traversal_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
            base = Path(tmp); _, folder = self.fixture(base)
            with (folder / ARCHIVE).open('ab') as out:
                out.write(b'changed')
            with self.assertRaises(ValueError):
                restore(base / 'other-pc', folder, folder / MANIFEST)
            data = json.loads((folder / MANIFEST).read_text())
            data['files'][0]['path'] = '../outside'
            (folder / MANIFEST).write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_manifest(folder / MANIFEST)


if __name__ == '__main__':
    unittest.main()
