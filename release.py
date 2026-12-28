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


def archive(path: Path, files: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as zip_file:
        for filename in sorted(files):
            info = ZipInfo(filename, date_time=(2026, 12, 28, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zip_file.writestr(
                info, (ROOT / filename).read_bytes(), ZIP_DEFLATED, compresslevel=9
            )
    print(f"{path.name}: {path.stat().st_size:,} bytes")


def release(output: Path):
    bundle = output / "TintlineMono.zip"
    archive(bundle, BUNDLE)
    hashes = [
        f"{sha256((ROOT / f).read_bytes()).hexdigest()}  {f}" for f in sorted(BUNDLE)
    ]
    (output / "SHA256SUMS").write_text("\n".join(hashes) + "\n")


if __name__ == "__main__":
    release(ROOT / "downloads")
