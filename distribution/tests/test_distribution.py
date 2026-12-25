"""The builder and the manager, with small stand-ins for the components.

The real components are partly private, so what they do together is rehearsed with ``rehearse.py`` on a built package.
"""

import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the stand-in Python is a shell script")

ABIGAIL = '''
"""A mind here is a folder with a list of words."""
import json, os, shutil, sys, tarfile
from pathlib import Path
BASE = Path(os.environ["ABIGAIL_HOME"])
def main():
    words = sys.argv[1:]
    name = words.pop(words.index("--mind") + 1) if "--mind" in words else "trial"
    words = [word for word in words if word != "--mind"]
    home, act = BASE / "minds" / name, words[0]
    if act == "new": (BASE / "minds" / words[1]).mkdir(parents=True); (BASE / "minds" / words[1] / "held").write_text("[]")
    elif act == "minds": print(json.dumps([{"name": p.name} for p in sorted((BASE / "minds").glob("*"))]))
    elif act == "doctor":
        FAULT
        print(json.dumps({"store": {"memories": len(json.loads((home / "held").read_text())), "revision": 1, "index_matches_log": True}}))
    elif act == "view": print(json.dumps({"id": 1, "ok": True, "result": {"components": [{"name": "tirzah", "available": True}]}}))
    elif act == "backup":
        with tarfile.open(words[1], "w") as out: out.add(home / "held", "held")
    elif act == "restore":
        place = BASE / "minds" / words[words.index("--as") + 1]; place.mkdir(parents=True)
        with tarfile.open(words[1]) as archive: archive.extractall(place, filter="data")
'''


def git(where, *words):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *words], cwd=where, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def built(tmp_path):
    """A function that builds a package from stand-ins, and gives its unpacked folder."""
    lock = json.loads((HERE / "components.json").read_text())
    clones, numbers = tmp_path / "clones", iter(range(100))

    def commit(name, files):
        place = clones / name
        if not place.exists():
            place.mkdir(parents=True)
            git(place, "init", "-q")
        for path, text in files.items():
            (place / path).parent.mkdir(parents=True, exist_ok=True)
            (place / path).write_text(text)
        git(place, "add", "-A")
        git(place, "commit", "-q", "--allow-empty", "-m", "x")
        lock["components"][name]["revision"] = git(place, "rev-parse", "HEAD")

    def project(name):
        return {"pyproject.toml": f'[project]\nname = "{name}"\nversion = "1.0"\n', "LICENSE": "free", f"src/{name}/__init__.py": ""}

    for name in lock["components"]:
        commit(name, project(name))
    commit("noah", {"src/noah/cli.py": "def main(): pass\n"})
    archive = tmp_path / "python.tar.gz"
    with tarfile.open(archive, "w:gz") as out:
        body = f'#!/bin/sh\nexec "{sys.executable}" "$@"\n'.encode()
        item = tarfile.TarInfo("python/bin/python3.13")
        item.size, item.mode = len(body), 0o755
        out.addfile(item, io.BytesIO(body))
        link = tarfile.TarInfo("python/bin/python3")
        link.type, link.linkname = tarfile.SYMTYPE, "python3.13"
        out.addfile(link)
    lock["python"] = {"linux-x64": {"version": "0", "url": archive.as_uri(), "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}}

    def build(version="1.0.0", fault="pass", data=None, extra=None, wrong=False, ok=True):
        pins = {name: {"revision": row["revision"]} for name, row in lock["components"].items() if name not in ("abigail", "noah")}
        if wrong:
            pins["jethro"]["revision"] = "0" * 40
        commit("abigail", {"src/abigail/interactive.py": ABIGAIL.replace("FAULT", fault), "src/abigail/data/suppliers.json": json.dumps(pins), **(extra or {})})
        lock["version"], lock["data"] = version, data or {"writes": 1, "reads": [1]}
        (tmp_path / "lock.json").write_text(json.dumps(lock))
        out = tmp_path / f"out{next(numbers)}"
        done = subprocess.run([sys.executable, str(HERE / "build.py"), "--out", str(out), "--clones", str(clones), "--lock", str(tmp_path / "lock.json"),
                               "--cache", str(tmp_path / "cache")], capture_output=True, text=True)
        if not ok:
            return done
        assert done.returncode == 0, done.stderr
        return next(out.glob("*.tar.gz"))

    return build


@pytest.fixture
def manage(tmp_path):
    environment = {**os.environ, "DIGITAL_MIND_ROOT": str(tmp_path / "soft ware"), "ABIGAIL_HOME": str(tmp_path / "minds"), "HOME": str(tmp_path / "home")}

    def run(command, *words, ok=True):
        done = subprocess.run([str(command), *map(str, words)], capture_output=True, text=True, env=environment)
        assert (done.returncode == 0) == ok, done.stdout + done.stderr
        return done.stdout + done.stderr

    run.root, run.minds = tmp_path / "soft ware", tmp_path / "minds"
    run.links = tmp_path / "home" / ".local" / "bin"
    return run


def unpack(package, to):
    with tarfile.open(package) as archive:
        archive.extractall(to, filter="data")
    return next(to.iterdir())


def install(manage, package, to):
    return manage(unpack(package, to) / "install.sh")


def mind(manage, *held):
    place = manage.minds / "minds" / "garden"
    place.mkdir(parents=True)
    (place / "held").write_text(json.dumps(held))
    return place / "held"


def test_a_package_names_every_revision_and_file_and_is_the_same_each_time(built, tmp_path):
    first = built()
    place = unpack(first, tmp_path / "a")
    manifest = json.loads((place / "manifest.json").read_text())
    assert set(manifest["components"]) == {"abigail", "noah", "tirzah", "keturah", "mahalath", "milcah", "deborah", "jethro"}
    assert all(len(row["revision"]) == 40 and row["version"] == "1.0" for row in manifest["components"].values())
    assert {path.relative_to(place).as_posix() for path in place.rglob("*") if path.is_file()} == {*manifest["files"], "manifest.json"}
    assert f"{hashlib.sha256(first.read_bytes()).hexdigest()}  {first.name}" in (first.parent / "SHA256SUMS").read_text()
    again = subprocess.run([sys.executable, str(HERE / "build.py"), "--out", str(tmp_path / "again"), "--clones", str(tmp_path / "clones"), "--lock",
                            str(tmp_path / "lock.json"), "--cache", str(tmp_path / "cache")])
    assert again.returncode == 0 and (tmp_path / "again" / first.name).read_bytes() == first.read_bytes()


@pytest.mark.parametrize("text", ["key = 'ghp_" + "a1" * 18 + "'", "at /home/" + "someone/x", "write to a.person@" + "gmail.com"])
def test_a_build_stops_at_a_credential_or_a_personal_path(built, text):
    done = built(extra={"src/abigail/left.py": text}, ok=False)
    assert done.returncode and "abigail/src/abigail/left.py seems to hold" in done.stderr


def test_a_build_stops_when_the_revisions_were_not_tested_together(built):
    done = built(wrong=True, ok=False)
    assert done.returncode and "was tested with jethro" in done.stderr


def test_the_released_lock_names_exact_revisions():
    lock = json.loads((HERE / "components.json").read_text())
    assert all(len(row["revision"]) == 40 and int(row["revision"], 16) for row in lock["components"].values())
    assert all(len(row["sha256"]) == 64 for row in lock["python"].values())
    guide = (HERE / "package" / "GETTING-STARTED.md").read_text()
    assert f"digital-mind-{lock['version']}-linux-x64.tar.gz" in guide


def test_install_upgrade_back_and_remove_leave_minds_alone(built, manage, tmp_path):
    held = mind(manage, "a", "b")
    assert "2 memories" in install(manage, built("1.0.0"), tmp_path / "p1")
    command = manage.links / "digital-mind"
    assert "Everything is in order" in manage(command, "status")
    assert "replaces 1.0.0" in manage(command, "upgrade", built("1.1.0"))
    assert (manage.root / "current").resolve().name == "1.1.0" and len(list((manage.minds / "backups").iterdir())) == 2
    manage(command, "rollback")
    assert "Digital Mind 1.0.0" in manage(command, "status")
    assert "remove --yes" in manage(command, "remove", ok=False)
    manage(command, "remove", "--yes")
    assert not manage.root.exists() and not os.path.lexists(command) and json.loads(held.read_text()) == ["a", "b"]


def test_whatever_fails_before_the_switch_changes_nothing(built, manage, tmp_path):
    mind(manage, "a")
    install(manage, built("1.0.0"), tmp_path / "p1")
    command = manage.links / "digital-mind"
    assert "damaged or was changed" in manage(command, "upgrade", spoiled(built("1.1.0"), tmp_path), ok=False)
    broken = built("1.1.0", fault="if json.loads((home / 'held').read_text()): sys.exit('cannot open this mind')")
    assert "cannot open this mind" in manage(command, "upgrade", broken, ok=False)
    assert "older" in install_fails(manage, built("0.9.0"), tmp_path / "p0")
    cut = tmp_path / "cut.tar.gz"
    cut.write_bytes(broken.read_bytes()[:900])
    assert "could not be unpacked" in manage(command, "upgrade", cut, ok=False)
    assert "Digital Mind 1.0.0" in manage(command, "status") and [path.name for path in (manage.root / "versions").iterdir()] == ["1.0.0"]


def spoiled(package, tmp_path):
    place = unpack(package, tmp_path / "spoiled")
    (place / "noah.py").write_text("print('something else')\n")
    return shutil.make_archive(str(tmp_path / "bad"), "gztar", place.parent, place.name)


def install_fails(manage, package, to):
    return manage(unpack(package, to) / "install.sh", ok=False)


def test_going_back_is_refused_when_the_earlier_version_could_not_read_the_minds(built, manage, tmp_path):
    mind(manage, "a")
    install(manage, built("1.0.0"), tmp_path / "p1")
    command = manage.links / "digital-mind"
    assert "cannot read what 2.0.0 writes" in manage(command, "upgrade", built("2.0.0", data={"writes": 2, "reads": [1, 2]}))
    said = manage(command, "rollback", ok=False)
    assert "cannot read" in said and "garden-" in said and "before-2.0.0" in said and "Digital Mind 2.0.0" in manage(command, "status")


def test_another_program_with_the_same_name_is_left_alone(built, manage, tmp_path):
    manage.links.mkdir(parents=True)
    (manage.links / "abigail").write_text("mine")
    assert "another abigail" in install(manage, built(), tmp_path / "p1")
    assert (manage.links / "abigail").read_text() == "mine" and (manage.links / "noah").is_symlink()


def test_a_full_disk_is_found_before_anything_is_changed(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("digital_mind", HERE / "package" / "digital_mind.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("DIGITAL_MIND_ROOT", str(tmp_path / "root"))
    monkeypatch.setenv("ABIGAIL_HOME", str(tmp_path / "minds"))
    monkeypatch.setattr(module, "verify", lambda _: {"version": "1.0.0", "data": {"writes": 1, "reads": [1]}})
    monkeypatch.setattr(module.shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(10, 10, 0))
    with pytest.raises(module.Stop, match="Nothing was changed"):
        module.install(None)
    assert not (tmp_path / "root" / "versions").exists()
