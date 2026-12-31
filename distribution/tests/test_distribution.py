"""The builder and the manager, with small stand-ins for the components.

What the real components do together is rehearsed with ``rehearse.py`` on a built package.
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
    live = "digital-mind-" not in str(BASE)
    home, act = BASE / "minds" / name, words[0]
    if act == "new": (BASE / "minds" / words[1]).mkdir(parents=True); (BASE / "minds" / words[1] / "held").write_text("[]")
    elif act == "minds": print(json.dumps([{"name": p.name, "folder": str(p)} for p in sorted((BASE / "minds").glob("*"))]))
    elif act == "doctor":
        FAULT
        print(json.dumps({"store": {"memories": len(json.loads((home / "held").read_text())), "revision": 1, "index_matches_log": True}}))
    elif act == "setup":
        SETUP
    elif act == "view": print(json.dumps({"id": 1, "ok": True, "result": {"components": [{"name": "tirzah", "available": True}]}}))
    elif act == "backup":
        with tarfile.open(words[1], "w") as out: out.add(home / "held", "held")
    elif act == "exchange":
        runs, line, note = home / "runs", BASE / "worked.txt", home / "upgrade.json"
        command = words[1]
        if command == "status":
            if STATUS_FAILS: sys.exit("cannot read the worker")
            if STATUS_INDETERMINATE:
                print(json.dumps({"automatic": {"running": None, "at_login": (home / "at-login").exists()}}))
            else:
                print(json.dumps({"automatic": {"running": runs.exists(), "at_login": (home / "at-login").exists()}} if WORKS else {}))
        elif command.startswith("upgrade-") and (not WORKS or HOLD_FAILS or STATUS_FAILS or LEGACY_EXCHANGE): sys.exit("no such command")
        elif command == "upgrade-status":
            print(note.read_text() if note.is_file() else json.dumps({"held": False}))
        elif command == "upgrade-hold":
            if HOLD_INDETERMINATE:
                record = {"held": True, "previous": {"on": True, "paused": False, "at_login": (home / "at-login").exists()}, "observed": "indeterminate", "after": "indeterminate"}
                note.write_text(json.dumps(record))
                with open(line, "a") as out: out.write("upgrade-hold\\n")
                print(json.dumps(record))
            elif HOLD_MALFORMED:
                record = {"held": True}
                note.write_text(json.dumps(record))
                with open(line, "a") as out: out.write("upgrade-hold\\n")
                print(json.dumps(record))
            else:
                observed = "running" if runs.exists() else "stopped"
                if runs.exists(): runs.unlink()
                uncertain = ["a cognitive session is still open, so it was not treated as stopped"] if OPEN_COGNITION else []
                record = {"held": True, "previous": {"on": True, "paused": (home / "exchange-paused").exists(), "at_login": (home / "at-login").exists()}, "observed": observed, "after": "stopped", "uncertain": uncertain}
                note.write_text(json.dumps(record))
                with open(line, "a") as out: out.write("upgrade-hold\\n")
                print(json.dumps(record))
        elif command in ("upgrade-release", "upgrade-restore"):
            if RELEASE_FAILS and command == "upgrade-release": sys.exit("the pause command failed")
            if not note.is_file(): print(json.dumps({"released": False, "restored": False, "started": False}))
            else:
                record = json.loads(note.read_text()); note.unlink()
                previous = record.get("previous") or {}
                started = command == "upgrade-release" and record.get("observed") == "running" and previous.get("on") and record.get("after") == "stopped" and not record.get("uncertain")
                if started: runs.touch()
                if previous.get("at_login"): (home / "at-login").touch()
                with open(line, "a") as out: out.write(command + "\\n")
                print(json.dumps({"released": command == "upgrade-release", "restored": command == "upgrade-restore", "started": bool(started)}))
        elif not WORKS: sys.exit("no such command")
        else:
            with open(line, "a") as out: out.write(" ".join(words[1:]) + "\\n")
            if command == "start": runs.touch()
            if command == "stop": runs.unlink()
            if command == "at-login": (home / "at-login").unlink()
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

    def build(version="1.0.0", fault="pass", setup="pass", data=None, extra=None, wrong=False, ok=True, works=True, status_fails=False, hold_fails=False, status_indeterminate=False, hold_indeterminate=False, hold_malformed=False, release_fails=False, legacy=False, open_cognition=False):
        pins = {name: {"revision": row["revision"]} for name, row in lock["components"].items() if name not in ("abigail", "noah")}
        if wrong:
            pins["jethro"]["revision"] = "0" * 40
        stand_in = (ABIGAIL.replace("OPEN_COGNITION", str(open_cognition)).replace("LEGACY_EXCHANGE", str(legacy)).replace("STATUS_INDETERMINATE", str(status_indeterminate)).replace("HOLD_INDETERMINATE", str(hold_indeterminate)).replace("HOLD_MALFORMED", str(hold_malformed)).replace("RELEASE_FAILS", str(release_fails)).replace("STATUS_FAILS", str(status_fails)).replace("HOLD_FAILS", str(hold_fails)).replace("FAULT", fault).replace("SETUP", setup).replace("WORKS", str(works)))
        commit("abigail", {"src/abigail/interactive.py": stand_in, "src/abigail/data/suppliers.json": json.dumps(pins), **(extra or {})})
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
    assert (manage.root / "current").resolve().name == "1.1.0" and len(list((manage.minds / "backups").iterdir())) >= 1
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


def in_use(manage, version, memories):
    found = json.loads(manage(manage.links / "digital-mind", "status", "--json"))
    return found["version"] == version and [row["memories"] for row in found["minds"]] == memories and not found["problems"]


def test_a_mind_that_cannot_be_made_ready_after_the_switch_brings_the_earlier_version_back(built, manage, tmp_path):
    held = mind(manage, "a", "b")
    install(manage, built("1.0.0"), tmp_path / "p1")
    command = manage.links / "digital-mind"
    said = manage(command, "upgrade", built("1.1.0", setup="if live: sys.exit('no room for the index')"), ok=False)
    assert "no room for the index" in said and "version 1.0.0 is in use again" in said and "is ready" not in said and in_use(manage, "1.0.0", [2])
    # This one spoils the mind before it fails. The copy takes its place, and what is left of it is kept.
    said = manage(command, "upgrade", built("1.2.0", setup="if live: (home / 'held').write_text('spoiled'); sys.exit('stopped')"), ok=False)
    assert "brought back from the copy" in said and json.loads(held.read_text()) == ["a", "b"] and in_use(manage, "1.0.0", [2])
    assert (next((manage.minds / "set-aside").iterdir()) / "held").read_text() == "spoiled"
    # And this one says that all is well, and has lost something.
    said = manage(command, "upgrade", built("1.3.0", setup="if live: (home / 'held').write_text('[]')"), ok=False)
    assert "held 2 memories, and now shows 0" in said and in_use(manage, "1.0.0", [2])
    assert "replaces 1.0.0" in manage(command, "upgrade", built("1.4.0")) and in_use(manage, "1.4.0", [2])


def test_what_goes_by_itself_rests_while_the_software_changes(built, manage, tmp_path):
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", works=False), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    manage(command, "upgrade", built("1.1.0"))
    assert not worked.exists()  # what did not run is not started
    (home / "runs").touch()
    assert "by itself again" in manage(command, "upgrade", built("1.2.0"))
    assert worked.read_text().split("\n")[:-1] == ["upgrade-hold", "upgrade-release"] and (home / "runs").exists()
    assert "1.2.0 is in use again" in manage(command, "upgrade", built("1.3.0", setup="if live: sys.exit('no room')"), ok=False)
    assert worked.read_text().split("\n")[2:-1] == ["upgrade-hold", "upgrade-restore"] and in_use(manage, "1.2.0", [1])
    (home / "at-login").touch()
    manage(command, "remove", "--yes")
    assert worked.read_text().split("\n")[4:-1] == ["at-login off"] and not (home / "runs").exists() and not (home / "at-login").exists()


def test_an_unreadable_worker_is_not_a_reason_to_change_the_software(built, manage, tmp_path):
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", status_fails=True, hold_fails=True), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    (home / "runs").touch()
    said = manage(command, "upgrade", built("1.1.0", hold_fails=True), ok=False)
    assert "not known whether" in said and "nothing was changed" in said and "stopped" not in said
    assert (manage.root / "current").resolve().name == "1.0.0" and (home / "runs").is_file()
    assert not worked.exists() or "stop" not in worked.read_text()


def test_going_back_to_a_version_that_cannot_go_by_itself_says_so(built, manage, tmp_path):
    """Rolling back onto a version with no pause command must not start, resume, or enable the worker."""
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", works=False), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    manage(command, "upgrade", built("1.1.0"))
    (home / "runs").touch()
    said = manage(command, "rollback")
    assert in_use(manage, "1.0.0", [1])
    assert "stays paused" in said and "was not started" in said
    text = worked.read_text() if worked.exists() else ""
    assert "\nstart\n" not in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    assert not (home / "runs").exists()


def test_an_indeterminate_pause_is_not_quiescence(built, manage, tmp_path):
    """A pause command that succeeds with an indeterminate answer is not evidence that work has stopped."""
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", status_indeterminate=True), tmp_path / "p1")
    command = manage.links / "digital-mind"
    (home / "runs").touch()
    said = manage(command, "upgrade", built("1.1.0", hold_indeterminate=True), ok=False)
    assert "not known whether" in said and "nothing was changed" in said and "stopped" not in said
    assert (manage.root / "current").resolve().name == "1.0.0" and (home / "runs").is_file()


def test_a_malformed_pause_is_not_quiescence(built, manage, tmp_path):
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", status_indeterminate=True), tmp_path / "p1")
    command = manage.links / "digital-mind"
    (home / "runs").touch()
    said = manage(command, "upgrade", built("1.1.0", hold_malformed=True), ok=False)
    assert "not known whether" in said and "nothing was changed" in said and "stopped" not in said
    assert (manage.root / "current").resolve().name == "1.0.0" and (home / "runs").is_file()


def test_a_failed_release_does_not_start_the_worker(built, manage, tmp_path):
    """A release that fails is not a reason to resume, enable sign-in, or start."""
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", release_fails=True), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    manage(command, "upgrade", built("1.1.0"))
    (home / "runs").touch()
    said = manage(command, "rollback")
    assert in_use(manage, "1.0.0", [1])
    assert "stays paused" in said and "was not started" in said
    text = worked.read_text() if worked.exists() else ""
    assert "\nstart\n" not in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    assert not (home / "runs").exists()


def test_a_legacy_version_starts_only_a_worker_the_pause_showed_running(built, manage, tmp_path):
    """A destination with no upgrade-release uses its own exchange start, and only when the pause showed the worker running.

    It does not resume intake or turn sign-in on. A version with no exchange at all still does not start.
    """
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", legacy=True), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    (home / "runs").touch()
    manage(command, "upgrade", built("1.1.0"))
    assert (home / "runs").is_file()
    said = manage(command, "rollback")
    assert in_use(manage, "1.0.0", [1]) and "by itself again" in said
    text = worked.read_text()
    assert "\nstart\n" in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    assert (home / "runs").is_file()
    manage(command, "rollback")
    assert in_use(manage, "1.1.0", [1]) and (home / "runs").is_file()


def test_a_legacy_version_does_not_start_a_worker_that_was_stopped(built, manage, tmp_path):
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", legacy=True), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    manage(command, "upgrade", built("1.1.0"))
    said = manage(command, "rollback")
    assert in_use(manage, "1.0.0", [1]) and "by itself again" not in said
    text = worked.read_text() if worked.exists() else ""
    assert "\nstart\n" not in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    assert not (home / "runs").exists()


def test_a_legacy_version_starts_a_paused_worker_while_a_cognitive_session_is_open(built, manage, tmp_path):
    """An open cognitive session does not by itself withhold a restart that puts the exchange pause back.

    The pause is what keeps that session from being taken up. The same uncertainty with the pause off keeps the worker stopped.
    """
    home = mind(manage, "a").parent
    install(manage, built("1.0.0", legacy=True), tmp_path / "p1")
    command, worked = manage.links / "digital-mind", manage.minds / "worked.txt"
    manage(command, "upgrade", built("1.1.0", open_cognition=True))
    (home / "runs").touch()
    (home / "exchange-paused").touch()
    said = manage(command, "rollback")
    text = worked.read_text()
    assert in_use(manage, "1.0.0", [1]) and "by itself again" in said and (home / "runs").is_file()
    assert "\nstart\n" in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    (home / "runs").unlink()
    (home / "exchange-paused").unlink()
    manage(command, "rollback")
    worked.write_text("")
    (home / "runs").touch()
    said = manage(command, "rollback")
    text = worked.read_text()
    assert in_use(manage, "1.0.0", [1]) and "stays paused" in said and "was not started" in said
    assert "\nstart\n" not in f"\n{text}" and "\nresume\n" not in f"\n{text}" and "at-login on\n" not in text
    assert not (home / "runs").exists()


def test_a_way_back_that_fails_leads_forward_again(built, manage, tmp_path):
    mind(manage, "a")
    install(manage, built("1.0.0", setup="if live and (BASE / 'refuse').exists(): sys.exit('too old for this')"), tmp_path / "p1")
    command = manage.links / "digital-mind"
    manage(command, "upgrade", built("1.1.0"))
    (manage.minds / "refuse").touch()
    said = manage(command, "rollback", ok=False)
    assert "too old for this" in said and "version 1.1.0 is in use again" in said and in_use(manage, "1.1.0", [1])
    (manage.minds / "refuse").unlink()
    manage(command, "rollback")
    assert in_use(manage, "1.0.0", [1])


def test_a_first_installation_that_cannot_open_a_mind_says_so_and_can_be_asked(built, manage, tmp_path):
    mind(manage, "a")
    said = install_fails(manage, built("1.0.0", setup="if live: sys.exit('cannot be made ready')"), tmp_path / "p1")
    assert "cannot be made ready" in said and "no earlier version" in said and "garden-" in said and "is ready." not in said
    assert "Digital Mind 1.0.0" in manage(manage.links / "digital-mind", "status")


@pytest.mark.parametrize(("link", "ends"), [("1.1.0", "1.1.0"), ("1.0.0", "1.0.0"), (None, "1.0.0")])
def test_an_interrupted_switch_is_ended_by_the_next_command(built, manage, tmp_path, link, ends):
    mind(manage, "a")
    install(manage, built("1.0.0"), tmp_path / "p1")
    command, record = manage.links / "digital-mind", manage.root / "installed.json"
    manage(command, "upgrade", built("1.1.0"))
    held = json.loads(record.read_text())
    minds = held["history"].pop()["minds"]
    record.write_text(json.dumps({**held, "current": "1.0.0", "previous": None, "pending": {"to": "1.1.0", "from": "1.0.0", "what": "upgraded", "minds": minds}}))
    (manage.root / "current").unlink()
    if link:
        (manage.root / "current").symlink_to(Path("versions") / link)
        assert "digital-mind recover" in manage(command, "status", ok=False)
    # Without a link the Linux commands lead nowhere, so the manager of either version is started by hand.
    manager = command if link else manage.root / "versions" / "1.1.0" / "digital-mind"
    assert f"Digital Mind {ends} is in use" in manage(manager, "recover")
    assert in_use(manage, ends, [1]) and "pending" not in json.loads(record.read_text())
    assert "Nothing was interrupted" in manage(command, "recover")


def test_an_unpacked_folder_is_used_where_it_is(built, manage, tmp_path):
    place = unpack(built("1.0.0"), tmp_path / "a stick")
    environment = {name: value for name, value in os.environ.items() if name != "ABIGAIL_HOME"} | {"HOME": str(tmp_path / "home"), "DIGITAL_MIND_ROOT": str(manage.root)}

    def run(command, *words):
        done = subprocess.run([str(command), *map(str, words)], capture_output=True, text=True, env=environment)
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout

    assert "is not set up to be used where it is" in run(place / "digital-mind", "status")
    assert "nothing was installed" in run(place / "digital-mind", "portable")
    run(place / "abigail", "new", "garden")
    assert (tmp_path / "a stick" / "digital-mind-data" / "minds" / "garden" / "held").is_file()
    (tmp_path / "a stick").rename(moved := tmp_path / "another")
    found = json.loads(run(moved / place.name / "digital-mind", "status", "--json"))
    assert found["installed"] is False and found["minds"][0]["name"] == "garden" and found["minds_folder"] == str(moved / "digital-mind-data")
    newer = unpack(built("1.1.0"), tmp_path / "newer")
    shutil.move(newer, moved / newer.name)
    said = run(moved / newer.name / "digital-mind", "portable")
    assert "as before" in said and list((moved / "digital-mind-data" / "backups").iterdir())
    assert not manage.root.exists() and not (tmp_path / "home").exists() and not manage.minds.exists()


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


def test_the_windows_command_can_be_read_by_every_powershell():
    text = (HERE / "update.ps1").read_text(encoding="ascii")  # Windows PowerShell takes anything else for another encoding
    assert not [line for line in text.splitlines() if line.strip().startswith("exit")]  # it would close the window that it was typed in
    if shutil.which("pwsh"):
        parse = f"$e = $null; [void][Management.Automation.Language.Parser]::ParseFile('{HERE / 'update.ps1'}', [ref]$null, [ref]$e); $e.Count"
        done = subprocess.run(["pwsh", "-NoProfile", "-Command", parse], capture_output=True, text=True, check=True)
        assert done.stdout.strip() == "0", done.stdout
