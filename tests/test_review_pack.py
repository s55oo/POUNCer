"""Check binding selection without depending on a compiled extension."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


class BindingSelectionTests(unittest.TestCase):
    def select(self, backend, version, missing=None):
        script = f"""
import sys, types
extension = types.ModuleType("pouncer._pouncer")
version = {version!r}
if version is not None:
    extension.API_VERSION = version
for name in ("Processor", "Evidence", "rank", "score"):
    if name != {missing!r}:
        setattr(extension, name, object)
sys.modules[extension.__name__] = extension
from pouncer.native import SpotProcessor, NativeProcessor
print("rust" if SpotProcessor is NativeProcessor else "python")
"""
        return subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=dict(os.environ, POUNCER_ENGINE=backend),
            capture_output=True, text=True,
        )

    def test_incompatible(self):
        for version in (None, -1, 1, 2):
            with self.subTest(version=version):
                auto = self.select("auto", version)
                self.assertEqual(auto.returncode, 0, auto.stderr)
                self.assertEqual(auto.stdout.strip(), "python")
                required = self.select("rust", version)
                self.assertNotEqual(required.returncode, 0)
                self.assertIn("tools/build_native.py", required.stderr)

    def test_partial_binding(self):
        for name in ("Processor", "Evidence", "rank", "score"):
            self.assertEqual(self.select("auto", 3, name).stdout.strip(), "python")
            self.assertIn("tools/build_native.py", self.select("rust", 3, name).stderr)

    def test_compatible(self):
        for backend in ("auto", "rust", "python"):
            with self.subTest(backend=backend):
                result = self.select(backend, 3)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), "python" if backend == "python" else "rust")
