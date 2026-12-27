"""Builds the live website: the page, the Python code and Pyodide, as plain files.

    python live/build.py                    downloads Pyodide and builds live/dist
    python live/build.py --pyodide FOLDER   uses a copy of Pyodide you already have

Vercel runs the first command after every push (see vercel.json). Only the standard
library is used, and every download is compared with a known SHA-256.
"""
import argparse
import hashlib
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
OUT = HERE / "dist"
SOURCE = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/"
CORE = {
    "pyodide.js": "24a458425dcb4ea9836eb5ce26701d18cb769374e2b79247602ba605bf093278",
    "pyodide.asm.js": "b22e5831eade9ff10e6fe2c811c68688cd91f10154377b4f80debcf5bafa1e56",
    "pyodide.asm.wasm": "5effb6a1a6cc4a1a85bec4622701aa797c031e1de923cbbaf2ad47abdc4ab325",
    "python_stdlib.zip": "71fee17f88a6260ec8c9c7c063533ee59c021fdc88a1ce76247378d3c4a35f4c",
    "pyodide-lock.json": "f6e6f42f451f42affbbcddb00e8c9a3278dcbf399f57aab9f3f568839a7ff4a6",
}
PACKAGES = ("cryptography", "libopenssl", "six", "cffi", "pycparser")
REPOSITORY = "https://github.com/malakabdelkhalek/trustroom"


def fetch(name: str, sha256: str, folder: Path | None) -> bytes:
    if folder:
        data = (folder / name).read_bytes()
    else:
        with urllib.request.urlopen(SOURCE + name, timeout=60) as answer:
            data = answer.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"{name} is not the file we expected, so the build stops.")
    return data


def add_pyodide(folder: Path | None) -> None:
    target = OUT / "pyodide"
    target.mkdir()
    for name, sha256 in CORE.items():
        (target / name).write_bytes(fetch(name, sha256, folder))
    packages = json.loads((target / "pyodide-lock.json").read_text(encoding="utf-8"))["packages"]
    for package in PACKAGES:
        name = packages[package]["file_name"]
        (target / name).write_bytes(fetch(name, packages[package]["sha256"], folder))


def add_page() -> None:
    shutil.copytree(ROOT / "trustroom" / "static", OUT)
    for name in ("live.js", "worker.js", "start.json"):
        shutil.copy(HERE / name, OUT / name)
    changes = {
        '<script type="module" src="app.js">': '<script src="live.js"></script>\n<script type="module" src="app.js">',
        '<h3 id="join">Bring your own agent</h3>': '<h3 id="join">Bring your own agent</h3>\n  '
        "<p>On this live version, the whole network runs inside your browser, only for you. To connect another "
        f'program, get the <a href="{REPOSITORY}">code, setup and AI log from GitHub</a>.</p>',
    }
    page = (OUT / "index.html").read_text(encoding="utf-8")
    for old, new in changes.items():
        if page.count(old) != 1:
            raise SystemExit(f"index.html changed: cannot find {old}")
        page = page.replace(old, new)
    (OUT / "index.html").write_text(page, encoding="utf-8")


def add_code() -> None:
    package = ROOT / "trustroom"
    with zipfile.ZipFile(OUT / "trustroom.zip", "w", zipfile.ZIP_DEFLATED) as code:
        for file in [*package.glob("*.py"), *package.glob("*.json")]:
            code.write(file, f"trustroom/{file.name}")
        code.write(HERE / "browser.py", "browser.py")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pyodide", type=Path, help="a folder with an unpacked Pyodide release")
    folder = parser.parse_args().pyodide
    shutil.rmtree(OUT, ignore_errors=True)
    add_page()
    add_code()
    add_pyodide(folder)
    print(f"Built {OUT}: {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
