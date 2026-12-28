"""Build a local release in isolation. Replace the downloads only after all checks pass."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from release import FONTS, SITE
from tintline.base import ROOT

SCRIPTS = ["tintline-live.js", "tintline-editor.js"]
SOURCES = [
    "build.py",
    "codeblock.py",
    "release.py",
    "README.md",
    "package.json",
    "pyproject.toml",
    "uv.lock",
    "bun.lock",
    "biome.json",
    "source/GeistMono.ttf",
    "source/OFL.txt",
]
OUTPUTS = [
    *SCRIPTS,
    *FONTS,
    "index.html",
    *(name for name in SITE if name.startswith("downloads/")),
    "dist/TintlineMono-site.zip",
    "dist/SHA256SUMS",
]


def inputs(root):
    files = set(SOURCES)
    files.update(set(SITE) - set(OUTPUTS))
    files.add("index.html")
    for folder in ("checks", "tests", "tintline", "web"):
        for path in (root / folder).iterdir():
            if path.is_file() and path.suffix in {
                ".py",
                ".js",
                ".ts",
                ".mts",
                ".txt",
                ".jsonl",
            }:
                files.add(path.relative_to(root).as_posix())
    return {name: (root / name).read_bytes() for name in sorted(files)}


def publish_local(root, stage, names):
    old = {}
    for name in names:
        destination = root / name
        if not (stage / name).is_file():
            raise FileNotFoundError(name)
        if destination.is_symlink() or not destination.resolve().is_relative_to(root):
            raise ValueError(f"Unsafe release path {name}")
        old[name] = destination.read_bytes() if destination.exists() else None

    installed = []
    try:
        for name in names:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if old[name] != (stage / name).read_bytes():
                (stage / name).replace(destination)
                installed.append(name)
    except BaseException:
        for name in reversed(installed):
            if old[name] is None:
                (root / name).unlink(missing_ok=True)
            else:
                (root / name).write_bytes(old[name])
        raise


def release(root=ROOT):
    if not __debug__:
        raise RuntimeError("Release checks require Python assertions")
    data = inputs(root)
    config = json.loads(data["package.json"])
    version = config["version"]
    if config["name"] != "tintline-mono" or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Unexpected package identity")
    work = root / ".work"
    work.mkdir(exist_ok=True)
    browsers = Path(
        os.environ.get("PLAYWRIGHT_BROWSERS_PATH", work / "browsers")
    ).resolve()
    with TemporaryDirectory(dir=work, prefix="release-") as directory:
        stage = Path(directory)
        for name, content in data.items():
            target = stage / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(content)
        env = {
            **os.environ,
            "PLAYWRIGHT_BROWSERS_PATH": str(browsers),
            "UV_PROJECT_ENVIRONMENT": sys.prefix,
            "UV_OFFLINE": "1",
            "TMPDIR": directory,
            "TMP": directory,
            "TEMP": directory,
        }
        for args in [
            ["bun", "run", "build"],
            ["bun", "run", "test"],
            ["bun", "run", "test:web"],
            ["bun", "pm", "pack", "--ignore-scripts", "--destination", "dist"],
            [sys.executable, "-m", "checks.distribution"],
        ]:
            subprocess.run(args, cwd=stage, env=env, check=True)
        if inputs(root) != data:
            raise ValueError(
                "The source changed during verification. Run the release again."
            )
        publish_local(root, stage, [*OUTPUTS, f"dist/tintline-mono-{version}.tgz"])
        print(f"Verified local release {version}.")


if __name__ == "__main__":
    release()
