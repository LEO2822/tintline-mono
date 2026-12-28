"""Verify every release archive before producing its public checksum."""

import json
import tarfile
from pathlib import Path
from zipfile import ZipFile

from release import BUNDLE, SITE, checksums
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
    (dist / "SHA256SUMS").write_bytes(
        checksums({path.name: path.read_bytes() for path in [website, package]})
    )
    print("Verified the font bundle, static site and package.")


if __name__ == "__main__":
    verify()
