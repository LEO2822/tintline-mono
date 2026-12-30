import gzip
import io
import json
import re
import subprocess
import tarfile
import tempfile
import tomllib
import unittest
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from fontTools.ttLib import TTFont

from checks.distribution import verify_package, verify_zip
from checks.package import inputs
from release import BUNDLE, FONTS, SITE, download_sizes, release, website
from tintline.base import ROOT, VERSION
from tintline.color import PALETTES, Role


def gzip_size(data):
    return len(gzip.compress(data, compresslevel=6, mtime=0))


class ReleaseTest(unittest.TestCase):
    def test_share_image_is_in_the_site_only(self):
        name = "tintline-mono.png"
        self.assertIn(name, SITE)
        self.assertNotIn(name, BUNDLE)
        image = (ROOT / name).read_bytes()
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        html = (ROOT / "index.html").read_text()
        self.assertIn(
            f'property="og:image" content="https://leo2822.github.io/tintline-mono/{name}"',
            html,
        )
        for key, offset in [("width", 16), ("height", 20)]:
            value = int.from_bytes(image[offset : offset + 4], "big")
            self.assertIn(f'property="og:image:{key}" content="{value}"', html)

    def test_optional_token_colors_match_the_font(self):
        css = (ROOT / "tintline-tokens.css").read_text()
        for name, _, colors in PALETTES:
            block = css.split(f'[data-palette="{name.lower()}"] {{')[1].split("}")[0]
            for role, color in zip(Role, colors.split(), strict=True):
                key = role.name.lower()
                self.assertIn(f"--tl-{key}: #{color};", block)
                self.assertIn(f' [data-token="{key}"]', css)
        self.assertLess(gzip_size(css.encode()), 768)

    def test_release_identifiers_agree(self):
        package = json.loads((ROOT / "package.json").read_text())
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        version = package["version"]
        self.assertEqual(project["version"], version)
        major, minor, patch = map(int, version.split("."))
        self.assertEqual(VERSION, f"{major}.{minor}{patch:02}")
        for filename in FONTS:
            with self.subTest(filename=filename), TTFont(ROOT / filename) as font:
                self.assertEqual(font["name"].getDebugName(5), f"Version {VERSION}")
                self.assertAlmostEqual(
                    font["head"].fontRevision, float(VERSION), places=4
                )
        for filename in ("README.md", "INSTALL.md", "PACKAGE.md"):
            self.assertIn(
                f"{package['name']}-{version}.tgz", (ROOT / filename).read_text()
            )

    def test_demos_allow_browser_restoration_without_inline_suggestions(self):
        for name in ("index.html", "live.html", "example.html", "web/precision.html"):
            source = (ROOT / name).read_text(encoding="utf-8")
            field = re.search(r"<textarea\b[^>]*>", source)[0]
            self.assertNotIn('autocomplete="off"', field, name)
            self.assertIn('writingsuggestions="false"', field, name)

    def test_package_guide_links_resolve_offline(self):
        staged = inputs(ROOT)
        guide = staged["README.md"].decode()
        self.assertEqual(guide, (ROOT / "PACKAGE.md").read_text(encoding="utf-8"))
        links = re.findall(r"\]\(([^)]+)\)", guide)
        self.assertIn("example.html", links)
        self.assertIn("live.html", links)
        for link in links:
            with self.subTest(link=link):
                path, _, anchor = link.partition("#")
                self.assertIn(path, BUNDLE)
                if anchor:
                    headings = re.findall(
                        r"^#+ (.+)$", staged[path].decode(), re.MULTILINE
                    )
                    self.assertIn(
                        anchor, [h.lower().replace(" ", "-") for h in headings]
                    )

    def test_live_script_is_current_and_optional(self):
        config = json.loads((ROOT / "package.json").read_text())
        args = config["scripts"]["build:live"].partition(" --outfile")[0].split()
        rebuilt = subprocess.run(args, cwd=ROOT, capture_output=True, check=True).stdout
        self.assertTrue(
            rebuilt == (ROOT / "tintline-live.js").read_bytes(),
            "Run bun run build:live",
        )
        # Both files are required for editing. Count two separately compressed
        # downloads and keep their total below five decimal kilobytes.
        script = gzip_size(rebuilt)
        style = gzip_size((ROOT / "tintline-live.css").read_bytes())
        self.assertLess(script, 4480)
        self.assertLess(style, 768)
        self.assertLess(script + style, 5000)
        self.assertNotIn("tintline-live", (ROOT / "tintline.css").read_text())
        self.assertNotIn("tintline-live", (ROOT / "example.html").read_text())

    def test_font_sizes_follow_download_files(self):
        html = '<a href="file.woff2" download>Test<span>WOFF2 · 1.2 KB</span></a>'
        sizes = {"file.woff2": 12345}
        labeled = download_sizes(html, sizes)
        self.assertEqual(labeled, html.replace("1.2 KB", "12.3 KB"))
        self.assertEqual(download_sizes(labeled, sizes), labeled)
        for broken in ("", html * 2):
            with self.assertRaises(ValueError):
                download_sizes(broken, sizes)

    def test_editor_build_and_size(self):
        config = json.loads((ROOT / "package.json").read_text())
        args = config["scripts"]["build:editor"].partition(" --outfile")[0].split()
        rebuilt = subprocess.run(args, cwd=ROOT, capture_output=True, check=True).stdout
        self.assertTrue(rebuilt == (ROOT / "tintline-editor.js").read_bytes())
        self.assertLess(
            gzip_size(rebuilt) + gzip_size((ROOT / "tintline-live.css").read_bytes()),
            7_000,
        )
        for name in ["example.html", "tintline.css", "tintline-live.js"]:
            self.assertNotIn("tintline-editor.js", (ROOT / name).read_text())

    def test_package_checks_reject_changed_or_unexpected_files(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "sample.tgz"
            with tarfile.open(package, "w:gz") as archive:
                entry = tarfile.TarInfo("package/a.css")
                entry.size = 4
                archive.addfile(entry, io.BytesIO(b"body"))
            verify_package(package, {"a.css": b"body"})
            for wrong in ({"a.css": b"new"}, {}, {"a.css": b"body", "more": b""}):
                with self.assertRaises(ValueError):
                    verify_package(package, wrong)

    def test_zip_checks_reject_duplicates_and_changed_content(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "sample.zip"
            with ZipFile(bundle, "w") as archive:
                archive.writestr("file", b"one")
            verify_zip(bundle, {"file": b"one"})
            with self.assertRaises(ValueError):
                verify_zip(bundle, {"file": b"two"})
            with ZipFile(bundle, "a") as archive, self.assertWarns(UserWarning):
                archive.writestr("file", b"one")
            with self.assertRaises(ValueError):
                verify_zip(bundle, {"file": b"one"})

    def test_clean_reproducible_download(self):
        with tempfile.TemporaryDirectory() as dest:
            output = Path(dest)
            release(output)
            bundle = output / "TintlineMono.zip"
            demo = (output / "TintlineMono-demo.html").read_bytes().decode("utf-8")
            self.assertNotIn("\r", demo)
            self.assertIn("<textarea", demo)
            self.assertIn("Font license", demo)
            self.assertNotIn("<script", demo)
            self.assertNotIn("<link", demo)
            self.assertEqual(demo.count("data:font/woff2;base64,"), 1)
            self.assertLess(len(demo.encode()), 85_000)
            editor = (output / "TintlineMono-live.html").read_bytes().decode("utf-8")
            self.assertNotIn("\r", editor)
            self.assertIn("Font license", editor)
            self.assertIn("<textarea", editor)
            self.assertNotIn("<link", editor)
            self.assertNotIn("<script src", editor)
            self.assertEqual(editor.count("data:font/woff2;base64,"), 1)
            self.assertEqual(editor.count("<script>"), 2)
            self.assertLess(len(editor.encode()), 100_000)
            parser = (output / "tintline-precision.mjs").read_bytes()
            self.assertEqual(
                (output / "tintline-precision.d.mts").read_bytes(),
                (ROOT / "web/precision-api.d.mts").read_bytes(),
            )
            self.assertLess(gzip_size(parser), 100_000)
            self.assertNotIn(b"sourceMappingURL", parser)
            self.assertIn(b"@lezer/rust", parser)
            self.assertIn(b"MIT License", parser)
            self.assertNotIn(b"@lezer", editor.encode())
            self.assertNotIn(b"@lezer", (ROOT / "tintline-editor.js").read_bytes())
            original = bundle.read_bytes()
            release(output)
            self.assertEqual(original, bundle.read_bytes())
            self.assertEqual(parser, (output / "tintline-precision.mjs").read_bytes())
            manifest = [
                f"{sha256(path.read_bytes()).hexdigest()}  {path.name}"
                for path in sorted(output.iterdir())
                if path.name != "SHA256SUMS"
            ]
            self.assertEqual((output / "SHA256SUMS").read_text().splitlines(), manifest)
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
                for file in ("index.html", "example.html", "live.html"):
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
