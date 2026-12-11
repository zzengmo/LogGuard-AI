"""파일 잠금 재현 및 저장 복구 검사. 실제 학습·전수 전처리를 실행하지 않는다."""
from pathlib import Path
import contextlib
import ctypes
import errno
import io
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch

import dedale_io
import run_v2_dedale
import v2_dedale_only as experiment
from test_v2_dedale_only import ExperimentTests as FixtureCase


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=experiment.ROOT / 'work', prefix='dedale-io-test-')
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_transient_denial_retries_and_keeps_json_atomic(self):
        path = self.root / 'progress.json'
        path.write_text('{"old":true}', encoding='utf-8')
        real_replace = os.replace
        seen = []
        def replace(source, target):
            seen.append(Path(source))
            self.assertNotEqual(Path(source).name, path.name + '.partial')
            self.assertEqual(json.loads(path.read_text()) if len(seen) == 1 else {'old': True}, {'old': True})
            if len(seen) < 3:
                raise PermissionError(errno.EACCES, 'synthetic file lock')
            return real_replace(source, target)
        with patch.object(dedale_io.os, 'replace', side_effect=replace), patch.object(dedale_io.time, 'sleep'):
            self.assertTrue(dedale_io.atomic_json(path, {'new': True}))
        self.assertEqual(json.loads(path.read_text()), {'new': True})
        self.assertEqual(len(seen), 3)
        self.assertFalse(list(self.root.glob('*.partial')))

    def test_permanently_locked_progress_warns_and_preserves_previous_file(self):
        path = self.root / 'feature_progress.json'
        path.write_text('{"parts_done":493}', encoding='utf-8')
        warning = io.StringIO()
        with patch.object(dedale_io.os, 'replace', side_effect=PermissionError(errno.EACCES, 'locked')), \
             patch.object(dedale_io.time, 'sleep'), contextlib.redirect_stderr(warning):
            self.assertFalse(dedale_io.atomic_json(path, {'parts_done': 494}, optional_progress=True))
        self.assertEqual(json.loads(path.read_text()), {'parts_done': 493})
        self.assertIn('feature_progress.json', warning.getvalue())
        self.assertFalse(list(self.root.glob('*.partial')))

    def test_critical_files_fail_instead_of_claiming_success(self):
        path = self.root / 'training_complete.json'
        with patch.object(dedale_io.os, 'replace', side_effect=PermissionError(errno.EACCES, 'locked')), \
             patch.object(dedale_io.time, 'sleep'):
            with self.assertRaises(PermissionError):
                dedale_io.atomic_json(path, {'state': 'complete'})
        self.assertFalse(path.exists())

    def test_disk_full_is_not_suppressed_or_retried(self):
        with patch.object(dedale_io.os, 'replace', side_effect=OSError(errno.ENOSPC, 'disk full')) as replace, \
             patch.object(dedale_io.time, 'sleep'):
            with self.assertRaises(OSError):
                dedale_io.atomic_json(self.root / 'feature_progress.json', {}, optional_progress=True)
        self.assertEqual(replace.call_count, 1)

    def test_context_restores_original_functions_even_after_exception(self):
        original_save, original_replace = experiment.core.save, Path.replace
        with self.assertRaisesRegex(RuntimeError, 'fixture'):
            with dedale_io.resilient_storage(experiment):
                self.assertIsNot(experiment.core.save, original_save)
                raise RuntimeError('fixture')
        self.assertIs(experiment.core.save, original_save)
        self.assertIs(Path.replace, original_replace)

    def test_default_bootstrap_does_not_request_training(self):
        with patch.object(experiment, 'main', return_value=0) as main:
            self.assertEqual(run_v2_dedale.main([]), 0)
        main.assert_called_once_with([])

    def test_feature_generation_continues_when_only_progress_file_is_locked(self):
        fixture = FixtureCase('test_plan_needs_no_rulepilot_and_matches_v1_utc_boundaries')
        fixture.setUp()
        try:
            real_replace = os.replace
            def replace(source, target):
                if Path(target).name == 'feature_progress.json':
                    raise PermissionError(errno.EACCES, 'progress file locked')
                return real_replace(source, target)
            with dedale_io.resilient_storage(experiment), patch.object(dedale_io.os, 'replace', side_effect=replace), \
                 patch.object(dedale_io.time, 'sleep'), contextlib.redirect_stderr(io.StringIO()):
                fixture.build_fixture()
                with experiment.isolated_core(), experiment.core.V2Store() as store:
                    experiment.validate_store(store, fixture.prepared)
                cp = experiment.core.torch.load(experiment.WORK / 'features/checkpoint.pt', map_location='cpu', weights_only=True)
                self.assertEqual(cp['done'], 4)
                self.assertEqual(cp['offset'], 22)
                self.assertTrue((experiment.WORK / 'features/manifest.json').exists())
        finally:
            fixture.tearDown()

    @unittest.skipUnless(os.name == 'nt', 'Windows sharing lock reproduction')
    def test_actual_windows_read_handle_lock_is_retried(self):
        path = self.root / 'feature_progress.json'
        path.write_text('{"old":true}', encoding='utf-8')
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p,
                                       ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
        kernel.CreateFileW.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle.restype = ctypes.c_int
        handle = kernel.CreateFileW(str(path), 0x80000000, 3, None, 3, 128, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        timer = threading.Timer(.08, lambda: kernel.CloseHandle(handle))
        timer.start()
        try:
            self.assertTrue(dedale_io.atomic_json(path, {'new': True}))
            self.assertEqual(json.loads(path.read_text()), {'new': True})
        finally:
            timer.join()


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    # Explicit suite excludes the imported fixture class; its own suite is run separately.
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(StorageTests))
    experiment.core.save(experiment.OUT / 'storage_checks.json',
                         {'tests': result.testsRun, 'all_passed': result.wasSuccessful(),
                          'failures': len(result.failures), 'errors': len(result.errors),
                          'actual_windows_lock_test': os.name == 'nt',
                          'optimizer_steps': 0, 'backward_calls': 0, 'training_started_by_agent': False})
    raise SystemExit(0 if result.wasSuccessful() else 1)
