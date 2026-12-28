import json
import re
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from release import BUNDLE, SITE, release, website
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
            self.assertEqual(
                (output / "SHA256SUMS").read_text(),
                f"{sha256(original).hexdigest()}  TintlineMono.zip\n",
            )
            with ZipFile(bundle) as zf:
                self.assertIsNone(zf.testzip())
                self.assertEqual(sorted([*BUNDLE, "FILES.sha256"]), zf.namelist())
                manifest = zf.read("FILES.sha256").decode().splitlines()
                self.assertEqual(len(manifest), len(BUNDLE))
                for member in BUNDLE:
                    self.assertEqual(zf.read(member), (ROOT / member).read_bytes())
                    self.assertIn(
                        f"{sha256(zf.read(member)).hexdigest()}  {member}", manifest
                    )

    def test_public_site_has_all_linked_files(self):
        with tempfile.TemporaryDirectory() as dest:
            website(Path(dest))
            with ZipFile(Path(dest) / "TintlineMono-site.zip") as zf:
                self.assertIsNone(zf.testzip())
                self.assertEqual(zf.namelist(), sorted(SITE))
                self.assertFalse(
                    any(
                        name.startswith((".", "source/"))
                        or name.endswith((".py", ".mp4"))
                        for name in zf.namelist()
                    )
                )
                for file in ("index.html", "example.html"):
                    text = zf.read(file).decode()
                    for link in re.findall(r'(?:href|src)="([^"]*)"', text):
                        if not link.startswith(("https://", "#")):
                            self.assertIn(link, zf.namelist())
                html = zf.read("index.html").decode()
                version = json.loads((ROOT / "package.json").read_text())["version"]
                self.assertIn(f"Tintline Mono v{version}", html)
                for path in SITE:
                    if path.endswith(".woff2"):
                        label = f"WOFF2 · {len(zf.read(path)) / 1000:.1f} KB"
                        self.assertRegex(
                            html,
                            rf'href="{re.escape(path)}"[^<]+<span>{re.escape(label)}',
                        )
