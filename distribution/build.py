"""Build the Digital Mind packages from exact revisions of its components.

    python distribution/build.py --out DIR                       # both platforms, components fetched from GitHub
    python distribution/build.py --out DIR --clones ~/domains    # the same revisions, read from local clones

The packages need no repository, no Git and no Python on the
machine they are installed on. A package holds the source of each component at the revision in ``components.json``, a
Python of its own, and ``manifest.json``, which names every revision and the SHA-256 of every file. The build stops if
a component's revisions disagree, or if anything that looks like a credential or a person's own folder is in the source.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EPOCH = 1577836800  # every file gets this time, so that the same revisions give the same package
SECRETS = re.compile(
    rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:ant|proj)-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}"
    rb"|xox[abprs]-[0-9A-Za-z-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|pypi-[A-Za-z0-9_-]{50,}")
PERSONAL = re.compile(rb"/home/(?!user\b|you\b|me\b|runner\b|name\b)[a-z][a-z0-9_-]+/|[A-Za-z]:\\\\?Users\\\\?(?!name\b|you\b)[A-Za-z]"
                      rb"|[A-Za-z0-9._%+-]+@(?:gmail|googlemail|outlook|hotmail|icloud|yahoo)\.[a-z.]+")
# Python's own parts that no component uses. Leaving them out halves the Linux package.
UNUSED = ("include/", "share/", "lib/pkgconfig/", "lib/tcl", "lib/tk", "lib/itcl", "lib/thread", "lib/python3.13/test/", "lib/python3.13/idlelib/",
          "lib/python3.13/tkinter/", "lib/python3.13/turtledemo/", "lib/python3.13/ensurepip/", "lib/python3.13/site-packages/",
          "lib/python3.13/lib2to3/", "lib/python3.13/config-")
ENTRY = '''"""Starts {what} from this folder, whichever folder that is."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not os.environ.get("ABIGAIL_HOME") and (HERE.parent / "digital-mind-data").is_dir():
    os.environ["ABIGAIL_HOME"] = str(HERE.parent / "digital-mind-data")  # used where it was unpacked, with its minds beside it
sys.path.insert(0, str(HERE / "lib"))
from {module} import main  # noqa: E402

main()
'''
# What a person starts in an unpacked folder. The installed commands are others, and follow the version in use.
START = '#!/bin/sh\nhere=$(dirname -- "$(readlink -f -- "$0")")\nexec "$here/python/bin/python3" -I -X utf8 "$here/{script}" "$@"\n'
START_WINDOWS = '@"%~dp0python\\python.exe" -I -X utf8 "%~dp0{script}" %*\r\n'


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest(source: Path) -> str:
    """The same digest as ``abigail.suppliers.digest``: names and bytes, without compiled files."""
    found = hashlib.sha256()
    for name, path in sorted((path.relative_to(source).as_posix(), path) for path in source.rglob("*") if path.is_file()):
        if "__pycache__" not in name:
            found.update(name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return found.hexdigest()


def git(*command: str, cwd: Path | None = None) -> bytes:
    done = subprocess.run(["git", *command], cwd=cwd, capture_output=True)
    if done.returncode:
        raise SystemExit(f"build: git {command[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def fetch(name: str, row: dict, clones: Path | None, work: Path) -> dict[str, bytes]:
    """The files of one component at its exact revision."""
    clone = next((path for path in clones.iterdir() if path.name.lower() == name and (path / ".git").exists()), None) if clones else None
    if clone is None:
        clone = work / name
        git("init", "-q", str(clone))
        git("fetch", "-q", "--depth", "1", f"https://github.com/{row['repository']}.git", row["revision"], cwd=clone)
    elif subprocess.run(["git", "cat-file", "-e", row["revision"] + "^{commit}"], cwd=clone, capture_output=True).returncode:
        raise SystemExit(f"build: {clone} does not have {row['revision']}. Fetch it, or leave out --clones.")
    archive = tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", row["revision"], cwd=clone)))
    return {item.name: archive.extractfile(item).read() for item in archive.getmembers() if item.isfile()}


def refuse_private(name: str, files: dict[str, bytes]) -> None:
    for path, data in files.items():
        for pattern, what in ((SECRETS, "a credential"), (PERSONAL, "a person's own folder or address")):
            if found := pattern.search(data):
                raise SystemExit(f"build: {name}/{path} seems to hold {what}, near byte {found.start()}. Nothing was built.")


def python_files(row: dict, platform: str, cache: Path) -> dict[str, tuple[bytes, bool]]:
    """The pinned Python, as {name: (bytes, whether it is a program)}."""
    cached = cache / row["sha256"]
    if not cached.is_file():
        with urllib.request.urlopen(row["url"], timeout=120) as answer:
            data = answer.read()
        cache.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
    data = cached.read_bytes()
    if sha256(data) != row["sha256"]:
        cached.unlink()
        raise SystemExit(f"build: the Python for {platform} is not the one that components.json names.")
    if platform.startswith("windows"):
        archive = zipfile.ZipFile(io.BytesIO(data))
        return {name: (archive.read(name), False) for name in archive.namelist() if not name.endswith("/")}
    found, links = {}, {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for item in archive.getmembers():
            name = item.name.removeprefix("python/")
            if name.startswith(UNUSED) or "__pycache__" in name or name.startswith("bin/") and not re.fullmatch(r"bin/python3(\.13)?", name):
                continue
            if item.issym():
                links[name] = os.path.normpath(os.path.join(os.path.dirname(name), item.linkname))
            elif item.isfile():
                found[name] = (archive.extractfile(item).read(), bool(item.mode & 0o100))
    for name, target in links.items():
        if name == "bin/python3":  # a real file, so that the package holds no links
            found[name] = found.pop(target)
        elif target in found and not name.startswith("bin/"):
            found[name] = found[target]
    return found


def lay_out(place: Path, lock: dict, sources: dict[str, dict[str, bytes]], platform: str, cache: Path) -> dict:
    """Write one package's folder, and return its manifest."""
    programs = set()

    def write(name: str, data: bytes, program: bool = False):
        path = place / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if program:
            programs.add(name)

    for name, files in sources.items():
        runtime = name in ("abigail", "noah")
        package = f"src/{name}/"
        for path, data in files.items():
            if path.startswith(package if runtime else "src/"):
                write(f"lib/{path.removeprefix('src/')}" if runtime else f"suppliers/{name}/{path}", data)
            elif path == "LICENSE":
                write(f"licenses/{name}.txt", data)
        if not runtime:
            seal = {"name": name, "revision": lock["components"][name]["revision"], "digest": digest(place / "suppliers" / name / "src")}
            write(f"suppliers/{name}/sealed.json", json.dumps(seal, indent=1).encode())
    for name, (data, program) in python_files(lock["python"][platform], platform, cache).items():
        write(f"python/{name}", data, program)
    write("abigail.py", ENTRY.format(what="Abigail", module="abigail.interactive").encode())
    write("noah.py", ENTRY.format(what="Noah", module="noah.cli").encode())
    write("digital_mind.py", (HERE / "package" / "digital_mind.py").read_bytes())
    write("GETTING-STARTED.md", (HERE / "package" / "GETTING-STARTED.md").read_bytes())
    for name, script in (("abigail", "abigail.py"), ("noah", "noah.py"), ("digital-mind", "digital_mind.py")):
        if platform.startswith("windows"):
            write(f"{name}.cmd", START_WINDOWS.format(script=script).encode())
        else:
            write(name, START.format(script=script).encode(), True)
    if platform.startswith("windows"):
        write("install.cmd", (HERE / "package" / "install.cmd").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    else:
        write("install.sh", (HERE / "package" / "install.sh").read_bytes(), True)
    components = {name: {"version": tomllib.loads(sources[name]["pyproject.toml"].decode())["project"]["version"], **row}
                  for name, row in lock["components"].items()}
    manifest = {
        "format": "noa-distribution/1", "name": lock["name"], "version": lock["version"], "platform": platform, "data": lock["data"],
        "components": components, "optional": lock["optional"], "python": lock["python"][platform],
        "files": {path.relative_to(place).as_posix(): sha256(path.read_bytes()) for path in sorted(place.rglob("*")) if path.is_file()},
        "programs": sorted(programs)}
    (place / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8", newline="\n")
    return manifest


def pack(place: Path, target: Path, programs: set[str]) -> None:
    """One archive, the same every time for the same files."""
    paths = sorted(path for path in place.rglob("*") if path.is_file())
    if target.suffix == ".zip":
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in paths:
                item = zipfile.ZipInfo(f"{place.name}/{path.relative_to(place).as_posix()}", (2020, 1, 1, 0, 0, 0))
                item.compress_type, item.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                archive.writestr(item, path.read_bytes())
        return
    import gzip

    with open(target, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=EPOCH, filename="") as packed, \
            tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path in paths:
            name = path.relative_to(place).as_posix()
            item = tarfile.TarInfo(f"{place.name}/{name}")
            item.size, item.mtime, item.mode = path.stat().st_size, EPOCH, 0o755 if name in programs else 0o644
            with open(path, "rb") as data:
                archive.addfile(item, data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--clones", type=Path, help="A folder with clones of the components.")
    parser.add_argument("--platform", action="append", choices=("linux-x64", "windows-x64"))
    parser.add_argument("--lock", type=Path, default=HERE / "components.json")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "noa-distribution")
    args = parser.parse_args()
    lock = json.loads(args.lock.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="noa-build-") as work:
        sources = {name: fetch(name, row, args.clones, Path(work)) for name, row in lock["components"].items()}
        for name, files in sources.items():
            refuse_private(name, {path: data for path, data in files.items() if path.startswith("src/")})
        wanted = json.loads(sources["abigail"]["src/abigail/data/suppliers.json"])
        for name, row in wanted.items():
            if row.get("role") != "tool" and lock["components"].get(name, {}).get("revision") != row["revision"]:
                raise SystemExit(f"build: this Abigail was tested with {name} {row['revision']}, and components.json names another. Nothing was built.")
        def build(platform):
            place = Path(work) / platform / f"{lock['name']}-{lock['version']}"
            place.mkdir(parents=True)
            manifest = lay_out(place, lock, sources, platform, args.cache)
            target = args.out / f"{place.name}-{platform}.{'zip' if platform.startswith('windows') else 'tar.gz'}"
            pack(place, target, set(manifest["programs"]))
            shutil.copyfile(place / "manifest.json", args.out / f"{place.name}-{platform}.manifest.json")
            print(f"{target}  {target.stat().st_size / 1e6:.1f} MB, {len(manifest['files'])} files", file=sys.stderr)
            return f"{sha256(target.read_bytes())}  {target.name}"

        with ThreadPoolExecutor() as pool:
            sums = list(pool.map(build, args.platform or lock["python"]))
        shutil.copyfile(Path(__file__).with_name("update.ps1"), args.out / "update.ps1")  # it reads SHA256SUMS of the release it is published with
        (args.out / "SHA256SUMS").write_text("\n".join(sums) + "\n", newline="\n")


if __name__ == "__main__":
    main()
