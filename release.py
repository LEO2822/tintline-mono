"""Assemble a reproducible, allowlisted font download from tested artifacts."""

import re
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from codeblock import embedded_css, license_details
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
    "tintline-live.js",
    "tintline-live.css",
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
    "tintline-live.js",
    "tintline-live.css",
    "example.html",
    "tintline.css",
    "OFL.txt",
    "INSTALL.md",
    "downloads/TintlineMono.zip",
    "downloads/TintlineMono-demo.html",
    "downloads/SHA256SUMS",
]


def checksums(files: dict[str, bytes]) -> bytes:
    return "".join(
        f"{sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files)
    ).encode()


def download_sizes(html: str, sizes: dict[str, int]) -> str:
    for filename, size in sizes.items():
        pattern = rf'(href="{re.escape(filename)}"[^<]+<span>WOFF2 · )[\d.]+ KB'
        html, count = re.subn(pattern, rf"\g<1>{size / 1000:.1f} KB", html)
        if count != 1:
            raise ValueError(f"Expected one download link for {filename}")
    return html


def archive(path: Path, files: dict[str, bytes]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as zip_file:
        for filename in sorted(files):
            info = ZipInfo(filename, date_time=(2026, 12, 28, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zip_file.writestr(info, files[filename], ZIP_DEFLATED, compresslevel=9)
    print(f"{path.name}: {path.stat().st_size:,} bytes")


def portable_demo() -> str:
    sample = (ROOT / "example.html").read_text()
    link = '<link rel="stylesheet" href="tintline.css">'
    if sample.count(link) != 1 or sample.count("</main>") != 1:
        raise ValueError("Unexpected demo template")
    # Users can type any supported character into the editable field.
    html = sample.replace(link, f"<style>{embedded_css('Regular')}</style>")
    return html.replace("</main>", f"{license_details()}</main>")


def release(output: Path):
    bundle = output / "TintlineMono.zip"
    contents = {name: (ROOT / name).read_bytes() for name in BUNDLE}
    contents["FILES.sha256"] = checksums(contents)
    archive(bundle, contents)
    (output / "SHA256SUMS").write_bytes(checksums({bundle.name: bundle.read_bytes()}))
    (output / "TintlineMono-demo.html").write_text(portable_demo(), encoding="utf-8")


def website(output: Path):
    archive(
        output / "TintlineMono-site.zip",
        {name: (ROOT / name).read_bytes() for name in SITE},
    )


if __name__ == "__main__":
    index = ROOT / "index.html"
    source = index.read_text()
    updated = download_sizes(
        source, {p: (ROOT / p).stat().st_size for p in FONTS if p.endswith(".woff2")}
    )
    if updated != source:
        index.write_text(updated)
    release(ROOT / "downloads")
    website(ROOT / "dist")
