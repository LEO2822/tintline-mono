"""Build a local release in isolation. Replace the downloads only after all checks pass."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from shutil import copy2, rmtree
from tempfile import TemporaryDirectory, mkdtemp

from release import FONTS, SITE
from tintline.base import ROOT

SCRIPTS = ["tintline-live.js", "tintline-editor.js"]
SOURCES = [
    "build.py",
    "codeblock.py",
    "release.py",
    "PACKAGE.md",
    "package.json",
    "pyproject.toml",
    "uv.lock",
    "bun.lock",
    "source/GeistMono.ttf",
    "source/OFL.txt",
    "web/precision.css",
    "web/precision-examples.json",
    "web/precision.html",
    "web/sample.css",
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
    data = {name: (root / name).read_bytes() for name in sorted(files)}
    # The package manager includes the staged README automatically.
    data["README.md"] = data["PACKAGE.md"]
    return data


def publish_local(root, stage, names):
    changed = []
    for name in names:
        candidate, destination = stage / name, root / name
        if candidate.is_symlink() or not candidate.is_file():
            raise FileNotFoundError(name)
        if destination.is_symlink() or not destination.resolve().is_relative_to(root):
            raise ValueError(f"Unsafe release path {name}")
        if (
            not destination.exists()
            or destination.read_bytes() != candidate.read_bytes()
        ):
            changed.append(name)

    # Prepare every backup before changing any destination. Restore by rename,
    # so a second failure can never leave a truncated download.
    backup = Path(mkdtemp(dir=stage.parent, prefix="restore-"))
    installed, failed = [], []
    try:
        for name in changed:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            if (root / name).exists():
                (backup / name).parent.mkdir(parents=True, exist_ok=True)
                copy2(root / name, backup / name)
        for name in changed:
            (stage / name).replace(root / name)
            installed.append(name)
    except BaseException as error:
        for name in reversed(installed):
            try:
                if (backup / name).exists():
                    (backup / name).replace(root / name)
                else:
                    (root / name).unlink(missing_ok=True)
            except OSError:
                failed.append(name)
        if failed:
            error.add_note(f"Restore failed for {failed}. Backups remain in {backup}.")
        raise
    finally:
        if not failed:
            rmtree(backup)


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
            "PYTHONUTF8": "1",
            "TMPDIR": directory,
            "TMP": directory,
            "TEMP": directory,
        }
        for args in [
            ["bun", "run", "build"],
            ["bun", "run", "test"],
            ["bun", "checks/edits.js"],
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
