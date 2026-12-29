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
from tintline.precision import parser_module, portable_precision

MODULES = [
    "web/background.js",
    "web/editor.d.ts",
    "web/editor.js",
    "web/incremental.js",
    "web/live.d.ts",
    "web/live.js",
    "web/paint.js",
    "web/render.d.ts",
    "web/render.js",
    "web/scan.js",
    "web/view.js",
]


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
        (folder / "consumer.js").write_text("""
            import { attach, preview } from "tintline-mono/live";
            import { attach as editor, sourceText } from "tintline-mono/editor";
            import { renderCode, renderTokens } from "tintline-mono/render";
            if (!renderTokens("1", [[0, 1, "number"]]).includes('data-token="number"'))
                throw Error("Missing token renderer");
            const markup = renderCode("/*\\nreturn <a>\\n*/", "javascript");
            if ([attach, preview, editor, sourceText].some(fn => typeof fn !== "function")
                || !markup.includes('data-tintline="comment"')
                || !markup.includes('&lt;a&gt;')) throw Error("Invalid package imports");
        """)
        (folder / "editor.js").write_text("""
            import "tintline-mono/tintline-live.css";
            import "tintline-mono/tintline-tokens.css";
            export { attach, preview, sourceText } from "tintline-mono/editor";
        """)
        commands = [
            ["add", "--offline", "--ignore-scripts", str(package)],
            ["consumer.js"],
            [
                "build",
                "editor.js",
                "--target",
                "browser",
                "--outdir",
                "editor",
                "--minify",
            ],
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
        consumer = folder / "consumer.mts"
        consumer.write_bytes((ROOT / "tests/consumer.mts").read_bytes())
        for name in ("tintline-precision.mjs", "tintline-precision.d.mts"):
            (folder / name).write_bytes((ROOT / "downloads" / name).read_bytes())
        subprocess.run(
            [
                "bun",
                "run",
                "tsc",
                "--noEmit",
                "--strict",
                "--target",
                "es2022",
                "--module",
                "nodenext",
                str(consumer),
            ],
            cwd=ROOT,
            check=True,
        )
        web = folder / "web"
        live = folder / "editor"
        if (
            not (live / "editor.js").stat().st_size
            or ".tintline-live" not in (live / "editor.css").read_text()
            or "data-token" not in (live / "editor.css").read_text()
        ):
            raise ValueError("Editor exports missing from the offline package")
        css = (web / "page.css").read_text()
        if ".tintline-live" in css or list(web.glob("*.js")):
            raise ValueError("The base stylesheet must stay independent of the editor")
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
    packaged = files | read_sources(["package.json", *MODULES])
    packaged["README.md"] = (ROOT / "PACKAGE.md").read_bytes()
    verify_package(package, packaged)
    verify_zip(bundle, files | {"FILES.sha256": checksums(files)})
    downloads = {
        path.name: path.read_bytes()
        for path in (ROOT / name for name in SITE)
        if path.parent == bundle.parent and path.name != "SHA256SUMS"
    }
    if (bundle.parent / "SHA256SUMS").read_bytes() != checksums(downloads):
        raise ValueError("Stale download checksum")
    verify_zip(website, read_sources(SITE))
    if (
        bundle.parent / "TintlineMono-demo.html"
    ).read_bytes() != portable_demo().encode():
        raise ValueError("Stale portable demo")
    if (bundle.parent / "TintlineMono-live.html").read_bytes() != portable_demo(
        live=True
    ).encode():
        raise ValueError("Stale portable editor")
    if downloads["tintline-precision.mjs"] != parser_module().encode():
        raise ValueError("Stale parser module")
    if (
        downloads["tintline-precision.d.mts"]
        != (ROOT / "web/precision-api.d.mts").read_bytes()
    ):
        raise ValueError("Stale parser types")
    if downloads["TintlineMono-precision.html"] != portable_precision().encode():
        raise ValueError("Stale precision editor")
    verify_consumer(package, files)
    (dist / "SHA256SUMS").write_bytes(
        checksums({path.name: path.read_bytes() for path in [website, package]})
    )
    print("Verified the font bundle, static site, package and offline installation.")


if __name__ == "__main__":
    verify()
