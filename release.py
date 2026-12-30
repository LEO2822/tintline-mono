"""Assemble a reproducible, allowlisted font download from tested artifacts."""

import re
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from codeblock import embedded_css, license_details
from tintline.base import ROOT, STYLES, WEB_CUTS
from tintline.precision import parser_module, portable_precision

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
    "tintline-tokens.css",
    "tintline-live.js",
    "tintline-editor.js",
    "tintline-live.css",
    "INSTALL.md",
    "OFL.txt",
    "example.html",
    "live.html",
    "codeblock.py",
]
SITE = [
    *(path for path in FONTS if path.endswith(".woff2")),
    "index.html",
    "mark.svg",
    "tintline-mono.png",
    "site.css",
    "playground.js",
    "tintline-live.js",
    "tintline-editor.js",
    "tintline-live.css",
    "example.html",
    "live.html",
    "tintline.css",
    "tintline-tokens.css",
    "OFL.txt",
    "INSTALL.md",
    "downloads/TintlineMono.zip",
    "downloads/TintlineMono-demo.html",
    "downloads/TintlineMono-live.html",
    "downloads/TintlineMono-precision.html",
    "downloads/tintline-precision.mjs",
    "downloads/tintline-precision.d.mts",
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


def compact_styles(html: str) -> str:
    """Minify only the embedded CSS. Preserve every character in the samples."""
    styles = re.findall(r"<style>(.*?)</style>", html, re.DOTALL)
    with TemporaryDirectory(dir=ROOT) as directory:
        source = Path(directory) / "editor.css"
        source.write_bytes("\n".join(styles).encode())
        css = subprocess.check_output(
            ["bun", "build", "--minify", str(source)], cwd=ROOT
        ).decode("utf-8")
    if "</style" in css.lower() or css.count("data:font/woff2;base64,") != 1:
        raise ValueError("Invalid embedded CSS")
    return re.sub(r"[ \t]*<style>.*?</style>\n?", "", html, flags=re.DOTALL).replace(
        "</head>", f"<style>{css}</style></head>"
    )


def portable_demo(*, live=False) -> str:
    html = (ROOT / ("live.html" if live else "example.html")).read_text(
        encoding="utf-8"
    )
    replacements = {
        '<link rel="stylesheet" href="tintline.css">': f"<style>{embedded_css('Regular')}</style>",
        "</main>": f"{license_details()}</main>",
    }
    if live:
        css = (ROOT / "tintline-live.css").read_text(encoding="utf-8")
        js = (ROOT / "tintline-editor.js").read_text(encoding="utf-8")
        if "</script" in js.lower() or "</style" in css.lower():
            raise ValueError("Cannot safely inline editor files")
        replacements['<link rel="stylesheet" href="tintline-live.css">'] = (
            f"<style>{css}</style>"
        )
        replacements['<script src="tintline-editor.js"></script>'] = (
            f"<script>{js}</script>"
        )
    for marker, content in replacements.items():
        if html.count(marker) != 1:
            raise ValueError(f"Expected one {marker} in demo")
        html = html.replace(marker, content)
    return compact_styles(html) if live else html


def release(output: Path):
    bundle = output / "TintlineMono.zip"
    contents = {name: (ROOT / name).read_bytes() for name in BUNDLE}
    contents["FILES.sha256"] = checksums(contents)
    archive(bundle, contents)
    extras = {
        "TintlineMono-demo.html": portable_demo().encode(),
        "TintlineMono-live.html": portable_demo(live=True).encode(),
        "TintlineMono-precision.html": portable_precision().encode(),
        "tintline-precision.mjs": parser_module().encode(),
        "tintline-precision.d.mts": (ROOT / "web/precision-api.d.mts").read_bytes(),
    }
    for filename, data in extras.items():
        (output / filename).write_bytes(data)
    (output / "SHA256SUMS").write_bytes(
        checksums({bundle.name: bundle.read_bytes(), **extras})
    )


def website(output: Path):
    archive(
        output / "TintlineMono-site.zip",
        {name: (ROOT / name).read_bytes() for name in SITE},
    )


if __name__ == "__main__":
    index = ROOT / "index.html"
    source = index.read_text(encoding="utf-8")
    updated = download_sizes(
        source, {p: (ROOT / p).stat().st_size for p in FONTS if p.endswith(".woff2")}
    )
    if updated != source:
        index.write_bytes(updated.encode())
    release(ROOT / "downloads")
    website(ROOT / "dist")
