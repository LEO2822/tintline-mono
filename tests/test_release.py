import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from release import BUNDLE, release
from tintline.base import ROOT


class ReleaseTest(unittest.TestCase):
    def test_clean_reproducible_download(self):
        with tempfile.TemporaryDirectory() as dest:
            output = Path(dest)
            release(output)
            bundle = output / "TintlineMono.zip"
            original = bundle.read_bytes()
            release(output)
            self.assertEqual(original, bundle.read_bytes())
            with ZipFile(bundle) as zf:
                self.assertIsNone(zf.testzip())
                self.assertEqual(sorted(BUNDLE), zf.namelist())
                for member in BUNDLE:
                    self.assertEqual(zf.read(member), (ROOT / member).read_bytes())
