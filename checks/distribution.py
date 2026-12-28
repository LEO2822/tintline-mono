"""Verify every release archive before producing its public checksum."""

import json
import os
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from release import BUNDLE, SITE, checksums, portable_demo
from tintline.base import ROOT


def read_sources(paths):
    return {name: (ROOT / name).read_bytes() for name in paths}


def verify_zip(path: Path, expected: dict[str, bytes]) -> None:
    with ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError(f"Unexpected files in {path.name}")
        for name, content in expected.items():
            if archive.read(name) != content:
                raise ValueError(f"Stale {name} in {path.name}")


def verify_package(path: Path, expected: dict[str, bytes]) -> None:
    with tarfile.open(path, "r:gz") as archive:
        if sorted(archive.getnames()) != sorted("package/" + name for name in expected):
            raise ValueError(f"Unexpected files in {path.name}")
        for item in archive:
            name = item.name.removeprefix("package/")
            if not item.isfile() or archive.extractfile(item).read() != expected[name]:
                raise ValueError(f"Invalid {name} in {path.name}")


def verify_consumer(package: Path, sources: dict[str, bytes]) -> None:
    with TemporaryDirectory(dir=ROOT) as temp:
        folder = Path(temp)
        (folder / "package.json").write_text(
            '{"name":"local-font-test","private":true}'
        )
        (folder / "page.css").write_text('@import "tintline-mono/tintline.css";')
        commands = [
            ["add", "--offline", "--ignore-scripts", str(package)],
            [
                "build",
                "page.css",
                "--outdir",
                "web",
                "--minify",
                "--loader",
                ".woff2:copy",
            ],
        ]
        for args in commands:
            subprocess.run(
                ["bun", *args],
                cwd=folder,
                env={**os.environ, "BUN_INSTALL_CACHE_DIR": str(folder / "cache")},
                check=True,
            )
        web = folder / "web"
        css = (web / "page.css").read_text()
        fonts = list(web.glob("*.woff2"))
        expected = [data for name, data in sources.items() if name.endswith(".woff2")]
        if "data:" in css or any(font.name not in css for font in fonts):
            raise ValueError("Bundled CSS must reference separate web fonts")
        if sorted(font.read_bytes() for font in fonts) != sorted(expected):
            raise ValueError("Bundled web fonts differ from the release")


def verify() -> None:
    config = json.loads((ROOT / "package.json").read_text())
    dist = ROOT / "dist"
    package = dist / f"{config['name']}-{config['version']}.tgz"
    website = dist / "TintlineMono-site.zip"
    bundle = ROOT / "downloads" / "TintlineMono.zip"
    files = read_sources(BUNDLE)
    verify_package(package, files | read_sources(["package.json", "README.md"]))
    verify_zip(bundle, files | {"FILES.sha256": checksums(files)})
    if (bundle.parent / "SHA256SUMS").read_bytes() != checksums(
        {bundle.name: bundle.read_bytes()}
    ):
        raise ValueError("Stale download checksum")
    verify_zip(website, read_sources(SITE))
    if (bundle.parent / "TintlineMono-demo.html").read_text() != portable_demo():
        raise ValueError("Stale portable demo")
    verify_consumer(package, files)
    (dist / "SHA256SUMS").write_bytes(
        checksums({path.name: path.read_bytes() for path in [website, package]})
    )
    print("Verified the font bundle, static site, package and offline installation.")


if __name__ == "__main__":
    verify()
