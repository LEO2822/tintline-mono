"""Assemble a reproducible, allowlisted font download from tested artifacts."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tintline.base import ROOT, STYLES, WEB_CUTS

FONTS = [
    *(f"fonts/TintlineMono-{s}.ttf" for s in [*STYLES.values(), "Variable"]),
    *(
        f"fonts/TintlineMono-{s}.woff2"
        for s in [*STYLES.values(), "Variable", *WEB_CUTS]
    ),
]
BUNDLE = [
    *FONTS,
    "tintline.css",
    "INSTALL.md",
    "OFL.txt",
    "example.html",
    "codeblock.py",
]
SITE = [
    *(path for path in FONTS if path.endswith(".woff2")),
    "index.html",
    "mark.svg",
    "site.css",
    "playground.js",
    "example.html",
    "tintline.css",
    "OFL.txt",
    "INSTALL.md",
    "downloads/TintlineMono.zip",
    "downloads/SHA256SUMS",
]


def checksums(files: dict[str, bytes]) -> bytes:
    return "".join(
        f"{sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files)
    ).encode()


def archive(path: Path, files: dict[str, bytes]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as zip_file:
        for filename in sorted(files):
            info = ZipInfo(filename, date_time=(2026, 12, 28, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zip_file.writestr(info, files[filename], ZIP_DEFLATED, compresslevel=9)
    print(f"{path.name}: {path.stat().st_size:,} bytes")


def release(output: Path):
    bundle = output / "TintlineMono.zip"
    contents = {name: (ROOT / name).read_bytes() for name in BUNDLE}
    contents["FILES.sha256"] = checksums(contents)
    archive(bundle, contents)
    (output / "SHA256SUMS").write_bytes(checksums({bundle.name: bundle.read_bytes()}))


def website(output: Path):
    archive(
        output / "TintlineMono-site.zip",
        {name: (ROOT / name).read_bytes() for name in SITE},
    )


if __name__ == "__main__":
    release(ROOT / "downloads")
    website(ROOT / "dist")
