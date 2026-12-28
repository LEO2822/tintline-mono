import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from checks.package import publish_local, release

CONFIG = {"package.json": b'{"name":"tintline-mono","version":"0.3.0"}'}


class StagedReleaseTest(unittest.TestCase):
    def test_check_failure_leaves_downloads_alone(self):
        with (
            TemporaryDirectory() as folder,
            patch("checks.package.inputs", return_value=CONFIG),
        ):
            root = Path(folder)
            previous = root / "downloads/TintlineMono.zip"
            previous.parent.mkdir()
            previous.write_bytes(b"last good download")

            def run(args, *, cwd, **kwargs):
                self.assertNotEqual(cwd, root)
                if args[-1] == "test:web":
                    raise subprocess.CalledProcessError(1, args)

            with (
                patch("checks.package.subprocess.run", run),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                release(root)
            self.assertEqual(previous.read_bytes(), b"last good download")
            self.assertFalse(list((root / ".work").iterdir()))

    def test_edits_during_validation_cancel_installation(self):
        with (
            TemporaryDirectory() as folder,
            patch(
                "checks.package.inputs",
                side_effect=[CONFIG, CONFIG | {"index.html": b"edited"}],
            ),
            patch("checks.package.subprocess.run"),
            self.assertRaisesRegex(ValueError, "source changed"),
        ):
            release(Path(folder))

    def test_midway_write_error_rolls_back_only_the_new_outputs(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            stage = root / "candidate"
            stage.mkdir()
            (root / "existing").write_bytes(b"previous")
            names = ["existing", "new", "fail"]
            for name in names:
                (stage / name).write_bytes(b"replacement")
            replace = Path.replace

            def fail_last(source, dest):
                if dest.name == "fail":
                    raise OSError("disk full")
                return replace(source, dest)

            with (
                patch.object(Path, "replace", fail_last),
                self.assertRaisesRegex(OSError, "disk full"),
            ):
                publish_local(root, stage, names)
            self.assertEqual((root / "existing").read_bytes(), b"previous")
            self.assertFalse((root / "new").exists())
            self.assertFalse((root / "fail").exists())
