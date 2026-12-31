"""Install, upgrade, check, take back and remove the Digital Mind's software. Minds are kept elsewhere and stay whole.

    ROOT/versions/0.5.0/   one whole version: its Python, Abigail, Noah, suppliers and manifest
    ROOT/current           a link to the version in use. Switching it is the only step that changes what runs
    ROOT/bin/              abigail, noah and digital-mind, which follow that link
    ROOT/installed.json    what was installed when, which copies of minds were made, and a switch that is under way

A new version is checked, tried on a mind of its own, and tried on a copy of every mind here before it is switched to.
Anything that fails before the switch leaves the present version as it was. If a mind cannot be made ready after the switch, the
version before is brought back, with the minds as it can read them.

A package can also be used where it was unpacked, without installing it. Its minds are then kept beside it.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = sys.platform == "win32"
PYTHON = "python/python.exe" if WINDOWS else "python/bin/python3"
IN_PLACE = False  # whether this looks after the unpacked folder it is in, and not after installed software
COMMANDS = {"abigail": "abigail.py", "noah": "noah.py", "digital-mind": "digital_mind.py"}


class Stop(Exception):
    """Something that a person has to know before going on."""


def say(text: str) -> None:
    print(text, flush=True)


def root() -> Path:
    if given := os.environ.get("DIGITAL_MIND_ROOT"):
        return Path(given).expanduser().absolute()
    if WINDOWS:
        return Path(os.environ["LOCALAPPDATA"]) / "DigitalMind"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "digital-mind"


def minds() -> Path:
    if given := os.environ.get("ABIGAIL_HOME"):
        return Path(given).expanduser()
    return beside() if IN_PLACE and unpacked() and beside().is_dir() else Path.home() / ".abigail"


def manifest(version: Path) -> dict:
    data = json.loads((version / "manifest.json").read_text(encoding="utf-8"))
    if data.get("format") != "noa-distribution/1" or data.get("name") != "digital-mind":
        raise Stop(f"{version} is not a Digital Mind package.")
    return data


def number(version: str) -> tuple:
    return tuple(int(part) if part.isdigit() else 0 for part in version.split("."))


def state(place: Path) -> dict:
    path = place / "installed.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"format": "digital-mind-installed/1", "current": None, "previous": None, "history": []}


def keep(place: Path, data: dict) -> None:
    temporary = place / f".installed-{os.getpid()}"
    with open(temporary, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=1)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temporary, place / "installed.json")


@contextlib.contextmanager
def alone(place: Path):
    """One installation at a time. The lock goes with the process, however it ends."""
    place.mkdir(parents=True, exist_ok=True)
    with open(place / ".lock", "a+") as lock:
        try:
            if WINDOWS:
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise Stop("Another installation is running. Wait until it has finished.") from error
        yield


def patiently(act):
    """On Windows a virus scanner may hold a file that was just written or run for a moment."""
    until = time.monotonic() + (30 if WINDOWS else 0)
    while True:
        try:
            return act()
        except PermissionError:
            if time.monotonic() > until:
                raise
            time.sleep(0.2)


def current(place: Path) -> str | None:
    """The version that the link leads to. The link itself is what counts, whatever was written down."""
    link = place / "current"
    return link.resolve().name if (link / "manifest.json").is_file() else None


def switch(place: Path, version: str) -> None:
    """Make one installed version the one in use."""
    link, target = place / "current", place / "versions" / version
    if not WINDOWS:
        temporary = place / f".current-{os.getpid()}"
        temporary.unlink(missing_ok=True)
        temporary.symlink_to(Path("versions") / version)
        os.replace(temporary, link)
        return
    import _winapi  # a junction needs no administrator, and a symbolic link does

    before = link.resolve() if os.path.lexists(link) else None
    if before:
        os.rmdir(link)
    try:
        _winapi.CreateJunction(str(target), str(link))
    except OSError:
        if before and before.is_dir():
            _winapi.CreateJunction(str(before), str(link))
        raise


def run(version: Path, script: str, *arguments: str, home: Path | None = None, given: str | None = None, wait: float = 600) -> str:
    """One command of one version, with nothing of this environment that could change which mind it means."""
    environment = {name: value for name, value in os.environ.items() if not name.startswith("ABIGAIL_") or name == "ABIGAIL_HOME"}
    environment["ABIGAIL_HOME"] = str(home or minds())  # said outright, since the script would look beside its own folder
    done = subprocess.run([str(version / PYTHON), "-I", "-X", "utf8", str(version / script), *arguments], input=given or "", capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=environment, timeout=wait)
    if done.returncode:
        said = (done.stderr.strip() or done.stdout.strip() or "It said nothing.").splitlines()
        raise Stop(f"'{Path(script).stem} {' '.join(arguments[:4])}' failed: {said[-1]}")
    return done.stdout


# --- checks ---------------------------------------------------------------------------

def verify(version: Path) -> dict:
    """That every file is there and is the one that was built. Compiled files, and nothing else, may have been added."""
    data = manifest(version)
    ours = ("windows" if WINDOWS else "linux") + "-x64"
    if data["platform"] != ours:
        raise Stop(f"This package is for {data['platform']}, and this machine needs {ours}.")
    wrong = [name for name, expected in data["files"].items()
             if not (version / name).is_file() or hashlib.sha256((version / name).read_bytes()).hexdigest() != expected]
    added = [path.relative_to(version).as_posix() for path in version.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts and path.relative_to(version).as_posix() not in {*data["files"], "manifest.json"}]
    if wrong or added:
        raise Stop(f"The package is damaged or was changed: {', '.join((wrong + added)[:5])}. Get it again.")
    return data


def tried(version: Path) -> None:
    """Begin a mind for this alone, use it once, and look at it."""
    with tempfile.TemporaryDirectory(prefix="digital-mind-trial-", ignore_cleanup_errors=True) as temporary:
        home = Path(temporary)
        run(version, "abigail.py", "new", "trial", "--domain", "Trying the installation", "--participant", "Trial", "--trial", home=home)
        run(version, "abigail.py", "hook", home=home, given=json.dumps(
            {"hook_event_name": "UserPromptSubmit", "session_id": "trial", "turn_id": "1", "prompt": "Is everything here?"}))
        held(version, "trial", home)
        seen = json.loads(run(version, "abigail.py", "view", home=home, given='{"id": 1, "op": "hello"}\n'))
        if not seen["ok"]:
            raise Stop(f"The trial mind could not be shown: {seen['error']}")
        missing = [row["name"] for row in seen["result"]["components"] if not row["available"]]
        if missing:
            raise Stop(f"These parts could not be used: {', '.join(missing)}.")
        run(version, "noah.py", "--version", home=home)


def held(version: Path, name: str, home: Path | None = None) -> dict:
    """How much a mind holds, after its whole record was read again and checked."""
    found = json.loads(run(version, "abigail.py", "--mind", name, "doctor", home=home))
    if found["store"].get("index_matches_log") is not True:
        raise Stop(f"The records of the mind '{name}' do not check out.")
    tasks = found.get("tasks")
    return {"memories": found["store"]["memories"], "revision": found["store"]["revision"],
            "tasks": {key: value for key, value in tasks.items() if key != "not_yet_followed"} if isinstance(tasks, dict) else tasks}


def names(version: Path) -> list[str]:
    return [row["name"] for row in json.loads(run(version, "abigail.py", "minds", "--json"))]


def carry(new: Path, old: Path | None, to: str) -> list[dict]:
    """Save every mind here, and open a copy of each with the new version. The minds themselves are only read."""
    done = []
    for name in names(new):
        folder = minds() / "backups"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        saved = folder / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}-before-{to}.tgz"
        # The earlier version opens only a backup it stamped. The later one can open that stamp, including on the
        # way back. Ask the earlier version first, whichever side of the change it is on.
        for by in sorted(filter(None, (old, new)), key=lambda path: number(path.name)):
            with contextlib.suppress(Stop):
                run(by, "abigail.py", "--mind", name, "backup", str(saved))
                break
            saved.unlink(missing_ok=True)
        else:
            raise Stop(f"The mind '{name}' could not be saved, so nothing was changed.")
        with tempfile.TemporaryDirectory(prefix="digital-mind-copy-", ignore_cleanup_errors=True) as temporary:
            home = Path(temporary)
            run(new, "abigail.py", "restore", str(saved), "--as", name, home=home)
            before = None
            with contextlib.suppress(Stop):
                before = held(old, name, home) if old else None
            run(new, "abigail.py", "--mind", name, "setup", home=home)
            after = held(new, name, home)
            if before and after["memories"] != before["memories"] or before and after["tasks"] != before["tasks"]:
                raise Stop(f"A copy of the mind '{name}' did not come through whole. It held {before}, and then {after}.")
        say(f"  The mind '{name}' was saved in {saved}, and a copy of it opens: {after['memories']} memories.")
        done.append({"mind": name, "saved": str(saved), **after})
    return done


# --- what goes by itself ----------------------------------------------------------------------

def by_itself(version: Path, name: str) -> dict:
    """Whether a mind takes conversations in by itself. A status that cannot be read is not a stop."""
    unknown = {"running": None, "at_login": False, "capable": False, "indeterminate": True}
    try:
        found = json.loads(run(version, "abigail.py", "--mind", name, "exchange", "status", "--json"))
    except (Stop, ValueError, subprocess.TimeoutExpired):
        return unknown
    automatic = found.get("automatic") if isinstance(found, dict) else None
    if not isinstance(automatic, dict) or "running" not in automatic:
        return {"running": False, "at_login": False, "capable": False, "indeterminate": False}
    if automatic.get("running") is None:
        return {"running": None, "at_login": bool(automatic.get("at_login")), "capable": True, "indeterminate": True}
    return {"running": bool(automatic["running"]), "at_login": bool(automatic.get("at_login")), "capable": True, "indeterminate": False}


def _exchange(version: Path, name: str, *words: str) -> dict:
    """One exchange command, as JSON. A missing command or a broken answer is a failure, not a stop."""
    found = json.loads(run(version, "abigail.py", "--mind", name, "exchange", *words))
    if not isinstance(found, dict):
        raise ValueError("The answer was not a record.")
    return found


def _unsupported(error: BaseException) -> bool:
    """A version that has no such command. A timeout or a broken answer is a different fact."""
    text = str(error).lower()
    return any(phrase in text for phrase in ("no such command", "unrecognized arguments", "unrecognised arguments", "invalid choice"))


def _quiescent(note) -> bool:
    """A pause is established only by a durable record that the worker was shown to be stopped."""
    return isinstance(note, dict) and note.get("held") is True and note.get("after") == "stopped" and note.get("observed") in ("running", "stopped")


def _upgrade_point(name: str) -> None:
    """Tests stop the process at one named point. Ordinary use does nothing."""
    return None


def _upgrade_record(place: Path) -> dict | None:
    found = state(place).get("upgrade")
    return found if isinstance(found, dict) else None


def _mark_upgrade(place: Path, **fields) -> dict:
    """Record the upgrade. A later write keeps the identity and the version it started from."""
    record = state(place)
    current = record.get("upgrade") if isinstance(record.get("upgrade"), dict) else {}
    fresh = fields.pop("fresh", False)
    if current.get("id") and not fresh:
        for key in ("id", "from", "since"):
            fields.pop(key, None)
        base = current
    else:
        base = {
            "id": f"{os.getpid()}-{time.time_ns()}",
            "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "from": fields.get("from"),
            "to": None,
            "phase": "recorded",
            "minds": [],
            "completed": [],
            "uncertain": [],
        }
    if "completed" in fields:
        fields["completed"] = list(dict.fromkeys([*(base.get("completed") or []), *fields["completed"]]))
    record["upgrade"] = {**base, **fields}
    keep(place, record)
    return record["upgrade"]


def _hold_one(preferred: Path | None, fallback: Path | None, name: str, now: dict) -> dict:
    """Record a pause with the incoming version when it knows how, and otherwise with the one in use.

    A command that runs and does not show the worker stopped is a failed pause. It is not a reason to ask an older
    package for a weaker answer. A missing command is a legacy package. A timeout is a failed retrieval.
    """
    failed = False
    for version in dict.fromkeys(path for path in (preferred, fallback) if path):
        try:
            note = _exchange(version, name, "upgrade-hold", "--json")
        except (Stop, ValueError, subprocess.TimeoutExpired) as error:
            if _unsupported(error):
                continue
            failed = True
            break
        if not _quiescent(note):
            if isinstance(note, dict) and note.get("held") is True:
                with contextlib.suppress(Stop, ValueError, subprocess.TimeoutExpired):
                    _exchange(version, name, "upgrade-restore", "--json")
            raise Stop(f"It is not known whether '{name}' is still at work, so nothing was changed.")
        say(f"  '{name}' pauses background work for the upgrade.")
        return {"name": name, "note": note, "where": version}
    if failed or now["indeterminate"] or now["running"] or now["at_login"]:
        raise Stop(f"It is not known whether '{name}' is still at work, and the pause could not be recorded, so nothing was changed.")
    return {"name": name, "note": None, "where": None}


def _recorded_previous(note: dict) -> dict:
    previous = note.get("previous")
    return previous if isinstance(previous, dict) else {}


def _open_cognition_only(note: dict) -> bool:
    uncertain = note.get("uncertain") or []
    return bool(uncertain) and all("a cognitive session is still open" in str(item) for item in uncertain)


def _legacy_blocked(note: dict) -> bool:
    """Uncertainty a legacy restart must not pass over.

    An open cognitive session is withheld by the exchange pause, which is put back with the other settings.
    While that pause is on, the worker does not take the session up. A session lock, a status that could not
    be read, or an open session with the pause off means the restart is not known to be safe.
    """
    if not note.get("uncertain"):
        return False
    return not (_open_cognition_only(note) and _recorded_previous(note).get("paused"))


def _legacy_release(version: Path, row: dict) -> dict:
    """The destination has no upgrade-release. That is a legacy package, not a failed release.

    Put the recorded settings back with the package that wrote the pause. That command does not start the
    worker. Then ask the destination for its own ``exchange start``, and only when the pause showed the
    worker running and then stopped. Resume and sign-in are not asked of the destination. A start this
    version does not have is not done, and the pause is retained when a safe restart cannot be established.
    """
    name = row["name"]
    note = row["note"] if isinstance(row.get("note"), dict) else {}
    kept = {"released": False, "restored": False, "started": False, "uncertain": True}
    if not _quiescent(note) or _legacy_blocked(note) or row.get("where") is None:
        say(f"  '{name}' stays paused. This version cannot lift the pause, so the worker was not started.")
        return kept
    try:
        restored = _exchange(row["where"], name, "upgrade-restore", "--json")
    except (Stop, ValueError, subprocess.TimeoutExpired) as error:
        if _unsupported(error):
            say(f"  '{name}' stays paused. This version cannot lift the pause, so the worker was not started.")
        else:
            say(f"  '{name}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
        return kept
    if not isinstance(restored, dict) or restored.get("restored") is not True or restored.get("started"):
        say(f"  '{name}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
        return kept
    previous = _recorded_previous(note)
    if not (previous.get("on") and note.get("observed") == "running"):
        return {"released": True, "restored": True, "started": False}
    try:
        run(version, "abigail.py", "--mind", name, "exchange", "start")
    except (Stop, ValueError, subprocess.TimeoutExpired) as error:
        if _unsupported(error):
            say(f"  '{name}' stays paused. This version cannot lift the pause, so the worker was not started.")
        else:
            say(f"  '{name}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
        return {"released": False, "restored": True, "started": False, "uncertain": True}
    if by_itself(version, name).get("running") is not True:
        say(f"  '{name}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
        return {"released": False, "restored": True, "started": False, "uncertain": True}
    say(f"  '{name}' takes conversations in by itself again.")
    return {"released": True, "restored": True, "started": True}


def _settle_holds(held: list[dict], command: str, version: Path | None) -> list[dict]:
    """Lift recorded pauses with one version. A failure keeps the pause and does not start the worker.

    A destination that has no such command is a legacy package. A release that fails, times out, or returns
    an answer that cannot be read is not that, and it does not fall through to starting the worker.
    """
    notes = []
    for row in held:
        if not row.get("note") or version is None:
            continue
        try:
            note = _exchange(version, row["name"], command, "--json")
        except (Stop, ValueError, subprocess.TimeoutExpired) as error:
            if _unsupported(error) and command == "upgrade-release":
                notes.append(_legacy_release(version, row))
                continue
            if _unsupported(error):
                say(f"  '{row['name']}' stays paused. This version cannot lift the pause, so the worker was not started.")
            else:
                say(f"  '{row['name']}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
            notes.append({"released": False, "restored": False, "started": False, "uncertain": True})
            continue
        if not isinstance(note, dict):
            say(f"  '{row['name']}' stays paused. The answer could not be read, so the worker was not started.")
            notes.append({"released": False, "started": False, "uncertain": True})
            continue
        notes.append(note)
        if note.get("started"):
            say(f"  '{row['name']}' takes conversations in by itself again.")
        elif command == "upgrade-release" and note.get("released") is False and note.get("problems"):
            say(f"  '{row['name']}' stays paused. {' '.join(str(item) for item in note['problems'])}")
        elif command == "upgrade-release" and note.get("released") is not True:
            say(f"  '{row['name']}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
            note["uncertain"] = True
    return notes


def _release_unresolved(notes: list[dict]) -> bool:
    return any(row.get("uncertain") or (row.get("released") is False and row.get("problems")) for row in notes)


def _resume_recorded(place: Path, command: str) -> list[dict]:
    """After an interrupted switch, finish or lift a pause that was recorded. Quiet when there was none."""
    if not (here := current(place)):
        return []
    version = place / "versions" / here
    try:
        found = names(version)
    except (Stop, subprocess.TimeoutExpired):
        return []
    return _settle_holds([{"name": name, "note": {"held": True}, "where": version} for name in found], command, version)


def _finish_pause(place: Path, upgrade: dict) -> None:
    """Establish a pause that was recorded and not finished. It does not switch the software or start a worker."""
    origin = upgrade.get("from")
    if not origin:
        return
    version = place / "versions" / origin
    try:
        found = names(version)
    except (Stop, subprocess.TimeoutExpired):
        _mark_upgrade(place, uncertain=["the pause could not be finished"])
        return
    for name in found:
        now = by_itself(version, name)
        if not now["capable"] and not now["indeterminate"]:
            continue
        try:
            _hold_one(version, version, name, now)
        except Stop as error:
            say(f"  {error}")
            return
    _mark_upgrade(place, phase="paused", completed=["paused"], uncertain=[])


def _recover_from_minds(place: Path) -> None:
    """A mind can still be paused when the installation record of the switch is gone. Do not start it without evidence."""
    if not (here := current(place)):
        return
    version = place / "versions" / here
    try:
        found = names(version)
    except (Stop, subprocess.TimeoutExpired):
        return
    for name in found:
        try:
            note = _exchange(version, name, "upgrade-status", "--json")
        except (Stop, ValueError, subprocess.TimeoutExpired) as error:
            if _unsupported(error):
                continue
            say(f"  '{name}' stays paused. It is not known whether an upgrade was interrupted, so the worker was not started.")
            continue
        if not isinstance(note, dict) or not note.get("held"):
            continue
        phase = note.get("phase")
        if phase in ("resuming", "releasing", "switched"):
            try:
                released = _exchange(version, name, "upgrade-release", "--json")
            except (Stop, ValueError, subprocess.TimeoutExpired):
                say(f"  '{name}' stays paused. It is not known whether the pause was lifted, so the worker was not started.")
                continue
            if isinstance(released, dict) and released.get("started"):
                say(f"  '{name}' takes conversations in by itself again.")
            elif not (isinstance(released, dict) and released.get("released") is True):
                say(f"  '{name}' stays paused. The worker was not started.")
            continue
        if note.get("after") != "stopped" or phase in ("recorded", "pausing", "stopping", None):
            if note.get("after") != "stopped":
                now = by_itself(version, name)
                with contextlib.suppress(Stop):
                    _hold_one(version, version, name, now)
            say(f"  '{name}' stays paused. There is no record that the software change finished, so the worker was not started.")


def _recover_upgrade(place: Path, upgrade: dict) -> None:
    """Finish an upgrade record when the software switch itself left no pending line."""
    phase, here = upgrade.get("phase"), current(place)
    origin = upgrade.get("from")
    if phase == "unresolved":
        say(f"Version {here or origin} is in use. A pause from the interrupted change is still in place, and the worker was not started.")
        return
    if phase in ("recorded", "paused", "switching") and here == origin:
        if phase == "recorded":
            _finish_pause(place, upgrade)
        say(f"A change from {origin or 'nothing'} was interrupted before the software changed. The pause remains. The worker was not started.")
        return
    if phase == "resuming":
        say("A restart was interrupted, and it was not started again. The pause remains.")
        _mark_upgrade(place, phase="unresolved", uncertain=["a restart was begun and was not shown to have finished"])
        return
    if phase in ("switched", "releasing"):
        say(f"A change to {here} was interrupted after the software was switched. Resuming what can be shown to be safe.")
        notes = _resume_recorded(place, "upgrade-release")
        if _release_unresolved(notes):
            _mark_upgrade(place, phase="unresolved", uncertain=["the worker was not shown to have resumed"])
            say("  The pause remains. The worker was not started.")
        else:
            _mark_upgrade(place, phase="released", completed=["released"], uncertain=[])
            say(f"  Version {here} is in use.")
        return
    say(f"A change from {origin} was interrupted. It is not known how far it got, so the worker was not started.")


@contextlib.contextmanager
def at_rest(place: Path, incoming: Path | None = None):
    """Pause background work while the software changes. What was running and is still authorised runs again afterwards."""
    version = place / "versions" / was if (was := current(place)) else None
    held: list[dict] = []
    if version:
        _upgrade_point("before-record")
        _mark_upgrade(place, fresh=True, phase="recorded", **{"from": was}, completed=["recorded"], uncertain=["pause has not been established"])
        _upgrade_point("after-record")
        try:
            found = names(version)
        except (Stop, subprocess.TimeoutExpired) as error:
            raise Stop("It is not known whether a mind is still at work, and the pause could not be recorded, so nothing was changed.") from error
        for name in found:
            now = by_itself(version, name)
            if not now["capable"] and not now["indeterminate"]:
                continue
            try:
                held.append(_hold_one(incoming, version, name, now))
            except Stop:
                _settle_holds(held, "upgrade-restore", incoming or version)
                _mark_upgrade(place, phase="restored", uncertain=["the pause was not established"])
                raise
        _mark_upgrade(place, phase="paused", completed=["paused"], uncertain=[], minds=[row["name"] for row in held])
        _upgrade_point("after-pause")
    try:
        yield
    except BaseException:
        # The package that recorded the pause still understands it, including when the switch has been undone.
        _settle_holds(held, "upgrade-restore", next((row.get("where") for row in held if row.get("where")), None) or incoming or version)
        if _upgrade_record(place):
            _mark_upgrade(place, phase="restored", uncertain=["the software change was not finished"])
        raise
    else:
        _upgrade_point("before-resume")
        current_version = place / "versions" / current(place) if current(place) else incoming
        if _upgrade_record(place):
            _mark_upgrade(place, phase="releasing", completed=["releasing"])
        notes = _settle_holds(held, "upgrade-release", current_version)
        if _upgrade_record(place):
            if _release_unresolved(notes):
                _mark_upgrade(place, phase="unresolved", uncertain=["the worker was not shown to have resumed"])
            else:
                _mark_upgrade(place, phase="released", completed=["released"], uncertain=[])


# --- what a person asks for -------------------------------------------------------------

def unpack(source: Path, place: Path) -> Path:
    """The version folder inside an archive, unpacked beside the others."""
    beside = source.with_name("SHA256SUMS")
    if beside.is_file():
        listed = dict(reversed(line.split(maxsplit=1)) for line in beside.read_text().splitlines() if line.strip())
        if source.name in listed and hashlib.sha256(source.read_bytes()).hexdigest() != listed[source.name]:
            raise Stop(f"{source.name} is not the file that SHA256SUMS names. Get it again.")
    target = Path(tempfile.mkdtemp(prefix=".unpacked-", dir=place))
    try:
        if zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                archive.extractall(target)
        else:
            with tarfile.open(source) as archive:
                archive.extractall(target, filter="data")
        found = [path for path in target.iterdir() if (path / "manifest.json").is_file()]
        if len(found) != 1:
            raise Stop(f"{source} is not a Digital Mind package.")
        return found[0]
    except (OSError, tarfile.TarError, zipfile.BadZipFile, EOFError) as error:
        shutil.rmtree(target, ignore_errors=True)
        raise Stop(f"{source} could not be unpacked: {error}") from error
    except Stop:
        shutil.rmtree(target, ignore_errors=True)
        raise


def install(args) -> None:
    """Install the package that this file is part of, or go up to it."""
    place = root()
    if place.is_relative_to(minds()) or minds().is_relative_to(place):
        raise Stop(f"The software cannot share a folder with the minds in {minds()}.")
    with alone(place):
        say("Checking the package.")
        data = verify(HERE)
        recover(place)
        was = current(place)
        version, old = data["version"], place / "versions" / was if was else None
        if was and number(version) < number(was):
            raise Stop(f"Version {was} is installed, and this package is the older {version}. 'digital-mind rollback' goes back to the version before.")
        if old and data["data"]["writes"] not in manifest(old)["data"]["reads"]:
            say(f"  Version {was} cannot read what {version} writes. To go back later, restore the copies that are made now.")
        needed = 3 * sum(path.stat().st_size for path in HERE.rglob("*") if path.is_file())
        if (free := shutil.disk_usage(place).free) < needed:
            raise Stop(f"There is {free // 10**6} MB free where {place} is, and this needs {needed // 10**6} MB. Nothing was changed.")
        incoming, target = Path(tempfile.mkdtemp(prefix=".incoming-", dir=place)), place / "versions" / version
        aside = None
        with at_rest(place, HERE):
            try:
                new = incoming / version
                shutil.copytree(HERE, new, ignore=shutil.ignore_patterns("__pycache__"))
                verify(new)
                say("Trying it on a mind made for this.")
                tried(new)
                say("Trying it on copies of the minds that are here." if names(new) else "There are no minds here yet.")
                carried = carry(new, old, version)
                target.parent.mkdir(exist_ok=True)
                if target.exists():  # the same version again, to repair it
                    aside = place / f".replaced-{int(time.time())}"
                    os.replace(target, aside)
                patiently(lambda: os.replace(new, target))
            except BaseException:
                if aside and aside.exists() and not target.exists():
                    os.replace(aside, target)
                raise
            finally:
                for path in (incoming, aside):
                    if path:
                        shutil.rmtree(path, ignore_errors=True)
            try:
                go(place, version, was, "repaired" if was == version else "upgraded" if was else "installed", carried)
            except Stop:
                if current(place) == version:  # with nothing to go back to, it stays, and has to be reachable
                    launchers(place, state(place), args.no_path)
                raise
        told = launchers(place, state(place), args.no_path)
    say(f"\nDigital Mind {version} is ready." + (f" It replaces {was}, which 'digital-mind rollback' brings back." if was and was != version else ""))
    say(told)
    if not carried:
        say("Begin a mind:\n  abigail new personal --domain \"My own research and projects\" --participant YOUR-NAME")
    say(f"Then read {place / 'current' / 'GETTING-STARTED.md'}")


# --- the switch, and what undoes it --------------------------------------------------------

def go(place: Path, version: str, was: str | None, what: str, carried: list[dict]) -> None:
    """Switch to an installed version and make every mind ready for it. All of it is done, or what was there before is in use again.

    What is about to happen is written down first. After an interruption, ``recover`` reads that and ends it one way or the other.
    """
    record = state(place)
    record["pending"] = {"to": version, "from": was, "what": what, "minds": carried}
    keep(place, record)
    if _upgrade_record(place):
        _mark_upgrade(place, phase="switching", to=version, completed=["switching"])
    _upgrade_point("during-switch")
    try:
        switch(place, version)
        _upgrade_point("after-switch")
        ready(place / "versions" / version, carried)
    except (Stop, OSError, subprocess.TimeoutExpired) as error:
        raise Stop(undo(place, str(error))) from error
    settle(place)


def ready(version: Path, carried: list[dict]) -> None:
    """Make the minds themselves ready for a version, and read each of them again."""
    for row in carried:
        run(version, "abigail.py", "--mind", row["mind"], "setup")
        if (now := held(version, row["mind"]))["memories"] < row["memories"]:
            raise Stop(f"The mind '{row['mind']}' held {row['memories']} memories, and now shows {now['memories']}.")


def settle(place: Path) -> None:
    """The switch is done: write that down, and clear away what is older."""
    record = state(place)
    done = record.pop("pending")
    if done["from"] != done["to"]:
        record["previous"] = done["from"] or record["previous"]
    record["current"] = done["to"]
    record["history"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": done["what"], "version": done["to"], "from": done["from"], "minds": done["minds"]})
    keep(place, record)
    if _upgrade_record(place):
        _mark_upgrade(place, phase="switched", to=done["to"], completed=["settled"])
    prune(place, record)


def undo(place: Path, why: str) -> str:
    """Go back to the version before an unfinished switch, with its minds. What to tell the person."""
    record = state(place)
    done = record["pending"]
    old = place / "versions" / done["from"] if done["from"] else None
    if old is None or done["from"] == done["to"] or not (old / "manifest.json").is_file():
        # There is nothing to go back to. The minds were saved, and this version stays, so that it can say what is wrong.
        settle(place)
        saved = "".join(f"\n  A copy of '{row['mind']}' from before is in {row['saved']}" for row in done["minds"])
        return f"{why}\nVersion {done['to']} is installed, but not every mind is ready for it. There is no earlier version here to go back to.{saved}\n'digital-mind status' says how each mind is."
    switch(place, done["from"])
    told = [why, f"So version {done['from']} is in use again."]
    trouble = False
    for row in done["minds"]:
        said, sound = opened_again(old, row)
        told.append(said)
        trouble |= not sound
    record = state(place)
    record.pop("pending")
    record["history"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": "undone", "version": done["from"], "from": done["to"], "why": why[:500], "minds": done["minds"]})
    keep(place, record)
    prune(place, record)
    if not trouble:
        told.append("Nothing is lost.")
    return "\n".join(told)


def opened_again(old: Path, row: dict) -> tuple[str, bool]:
    """Make one mind ready for the earlier version. If that cannot read it any more, its copy takes its place and it is set aside."""
    name = row["mind"]
    try:
        ready(old, [row])
        return f"  The mind '{name}' opens: {held(old, name)['memories']} memories.", True
    except (Stop, subprocess.TimeoutExpired) as error:
        why = str(error)
    try:
        folder = next(Path(one["folder"]) for one in json.loads(run(old, "abigail.py", "minds", "--json")) if one["name"] == name)
        aside = minds() / "set-aside" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
        aside.parent.mkdir(mode=0o700, exist_ok=True)
        patiently(lambda: os.replace(folder, aside))
    except (Stop, OSError, StopIteration) as error:
        return f"  The mind '{name}' needs attention: {why} It could not be set aside ({error}). A copy from before is in {row['saved']}", False
    try:
        run(old, "abigail.py", "restore", row["saved"], "--as", name)
        ready(old, [row])
    except (Stop, subprocess.TimeoutExpired) as error:
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            os.replace(aside, folder)
        return f"  The mind '{name}' needs attention: {error} A copy from before is in {row['saved']}", False
    return f"  The mind '{name}' was brought back from the copy made before: {row['memories']} memories. What the newer version had made of it is in {aside}", True


def recover(place: Path) -> None:
    """End a switch that was interrupted: finish it if everything is ready, and undo it if not.

    A pause can outlive the pending line. That record is finished too, and a second call does not replace the version it started from.
    """
    done = state(place).get("pending")
    upgrade = _upgrade_record(place)
    if not done:
        if upgrade and upgrade.get("phase") not in ("released", "restored"):
            _recover_upgrade(place, upgrade)
        else:
            _recover_from_minds(place)
        return
    say(f"A change from {done['from'] or 'nothing'} to {done['to']} was interrupted. Ending it first.")
    here = current(place)
    if here == done["to"]:
        try:
            ready(place / "versions" / here, done["minds"])
            settle(place)
            notes = _resume_recorded(place, "upgrade-release")
            if _upgrade_record(place):
                if _release_unresolved(notes):
                    _mark_upgrade(place, phase="unresolved", uncertain=["the worker was not shown to have resumed"])
                else:
                    _mark_upgrade(place, phase="released", completed=["released"], uncertain=[])
            say(f"  Version {here} is in use, and its minds are ready.")
        except (Stop, OSError, subprocess.TimeoutExpired) as error:
            say(undo(place, str(error)))
            _resume_recorded(place, "upgrade-restore")
            if _upgrade_record(place):
                _mark_upgrade(place, phase="restored", uncertain=["the software change was not finished"])
        return
    if (whole := done["from"] if done["from"] and (place / "versions" / done["from"] / "manifest.json").is_file() else done["to"]) and here is None:
        switch(place, whole)  # Windows has a moment without a link, and that is where it stopped
    if whole == done["to"] != done["from"]:
        return recover(place)
    record = state(place)
    record.pop("pending")
    keep(place, record)
    _resume_recorded(place, "upgrade-restore")
    if _upgrade_record(place):
        _mark_upgrade(place, phase="restored", uncertain=["the software change was not finished"])
    say(f"  Version {whole} is in use, as before. The minds were not touched.")


def recovered(_args) -> None:
    """End whatever was interrupted, and see that a version is in use."""
    place = root()
    with alone(place):
        if state(place).get("pending"):
            recover(place)
        elif current(place) is None and (name := state(place)["current"]) and (place / "versions" / name / "manifest.json").is_file():
            switch(place, name)
            say(f"Version {name} is in use again.")
        else:
            say("Nothing was interrupted.")
    if (version := current(place)) is None:
        raise Stop(f"No version in {place} can be used. Run the installer of a package. Your minds are not affected.")
    say(f"Digital Mind {version} is in use.")


# --- without installing ----------------------------------------------------------------------

def beside() -> Path:
    """Where the minds of an unpacked folder are kept: beside it, so that a newer folder put there finds them."""
    return HERE.parent / "digital-mind-data"


def unpacked() -> bool:
    """Whether this runs from an unpacked folder, and not from the installed software."""
    return HERE.parent != (root() / "versions").resolve()


def portable(_args) -> None:
    """Get an unpacked folder ready to be used where it is. Nothing outside the folder that it is in is changed."""
    if not unpacked():
        raise Stop("This is the installed software. Run the command 'digital-mind' in an unpacked package instead.")
    if HERE.parent == Path.home() or HERE.parent.parent == HERE.parent:
        raise Stop(f"Put this folder into one of its own first. The minds are kept beside it, and that would be in {HERE.parent}.")
    say("Checking the package.")
    found, new = verify(HERE), not beside().exists()
    say("Trying it on a mind made for this.")
    tried(HERE)
    try:
        beside().mkdir(mode=0o700, exist_ok=True)
    except OSError as error:
        raise Stop(f"{beside()} cannot be made ({error.strerror}). The folder has to be one that you can write to.") from error
    os.environ["ABIGAIL_HOME"] = str(beside())
    with alone(beside()):
        for row in (carried := carry(HERE, None, found["version"])):
            run(HERE, "abigail.py", "--mind", row["mind"], "setup")
    end = ".cmd" if WINDOWS else ""
    say(f"\nDigital Mind {found['version']} is ready, and nothing was installed. Its minds are kept in {beside()}" + ("" if new else ", as before") + ".")
    say(f"Use the commands in this folder:\n  {HERE / ('abigail' + end)}\n  {HERE / ('noah' + end)}\n  {HERE / ('digital-mind' + end)} status")
    if not carried:
        say(f"Begin a mind:\n  \"{HERE / ('abigail' + end)}\" new personal --domain \"My own research and projects\" --participant YOUR-NAME")
    say("To move everything, close all sessions and move the folder that holds both.")


def launchers(place: Path, record: dict, no_path: bool) -> str:
    """The three commands, and a way to find them."""
    folder = place / "bin"
    folder.mkdir(exist_ok=True)
    for name, script in COMMANDS.items():
        path, tail = folder / (name + (".cmd" if WINDOWS else "")), script
        if WINDOWS:
            # Windows reads a command file by position while it runs, and an upgrade replaces the one that started it. So the first line
            # never changes, not by a byte, and what follows it has to be right after any command.
            text = f'@"%~dp0..\\current\\python\\python.exe" -I -X utf8 "%~dp0..\\current\\{tail}" %*\r\n'
            if name == "digital-mind":  # if a switch was cut off, there may be no link. Any version then starts the manager, which mends it
                text += ('@if exist "%~dp0..\\current\\manifest.json" exit /b %errorlevel%\r\n'
                         '@if not exist "%~dp0..\\installed.json" exit /b %errorlevel%\r\n'  # it was just removed
                         '@for /d %%v in ("%~dp0..\\versions\\*") do @if exist "%%~fv\\manifest.json" set "digital_mind_any=%%~fv"\r\n'
                         '@"%digital_mind_any%\\python\\python.exe" -I -X utf8 "%digital_mind_any%\\digital_mind.py" %*\r\n')
        else:
            text = ('#!/bin/sh\nhere=$(dirname -- "$(readlink -f -- "$0")")/../current\n'
                    f'exec "$here/python/bin/python3" -I -X utf8 "$here/{tail}" "$@"\n')
        temporary = path.with_name(path.name + ".new")
        temporary.write_text(text, encoding="utf-8", newline="")
        temporary.chmod(0o755)
        os.replace(temporary, path)
    if no_path:
        return f"The commands are in {folder}"
    if WINDOWS:
        if user_path(folder, add=True):
            record["path"] = True
            keep(place, record)
        return "Open a new terminal, so that it finds the commands abigail, noah and digital-mind."
    links = Path.home() / ".local" / "bin"
    links.mkdir(parents=True, exist_ok=True)
    others = []
    for name in COMMANDS:
        link = links / name
        if os.path.lexists(link) and not (link.is_symlink() and Path(os.readlink(link)).parent == folder):
            others.append(name)
        else:
            link.unlink(missing_ok=True)
            link.symlink_to(folder / name)
    told = "" if str(links) in os.environ.get("PATH", "").split(os.pathsep) else f"Open a new terminal. If it does not find the commands, add {links} to your PATH.\n"
    return told + (f"There is already another {' and '.join(others)} in {links}, which was left alone. Use {folder} instead." if others else "The commands are abigail, noah and digital-mind.")


def user_path(folder: Path, *, add: bool, where: str = "Environment") -> bool:
    """Put a folder on this Windows user's own path, or take it off. Whether anything changed."""
    import ctypes
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, where, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            value, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            value, kind = "", winreg.REG_EXPAND_SZ
        parts = [part for part in value.split(";") if part]
        here = [part for part in parts if part.rstrip("\\").lower() == str(folder).lower()]
        if add == bool(here):
            return False
        parts = [*parts, str(folder)] if add else [part for part in parts if part not in here]
        winreg.SetValueEx(key, "Path", 0, kind, ";".join(parts))
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 2000, None)  # so that new terminals see it
    return True


def prune(place: Path, record: dict) -> None:
    """Keep this version and the one before it. What a session still has open stays until the next time."""
    for path in (place / "versions").iterdir():
        if path.name not in (record["current"], record["previous"]) and path != HERE:
            shutil.rmtree(path, ignore_errors=True)
    for path in [*place.glob(".incoming-*"), *place.glob(".unpacked-*"), *place.glob(".replaced-*")]:
        if path.exists() and not HERE.is_relative_to(path):
            shutil.rmtree(path, ignore_errors=True)


def upgrade(args) -> None:
    """Unpack a newer package, and let it install itself."""
    place = root()
    place.mkdir(parents=True, exist_ok=True)
    source = args.file.expanduser().resolve()
    if source.is_dir():
        new, clear = source, None
    else:
        new = unpack(source, place)
        clear = new.parent
    try:
        verify(new)
        if not WINDOWS:
            for name in manifest(new)["programs"]:
                (new / name).chmod(0o755)
        command = [str(new / PYTHON), "-I", "-X", "utf8", str(new / "digital_mind.py"), "install", *(["--no-path"] if args.no_path else [])]
        code = subprocess.run(command).returncode
    finally:
        if clear:
            shutil.rmtree(clear, ignore_errors=True)
    if code:
        sys.exit(code)


def rollback(_args) -> None:
    """Go back to the version before, if it can read the minds as they are now."""
    place = root()
    with alone(place):
        recover(place)
        record, was = state(place), current(place)
        before = record["previous"]
        if not before or not (place / "versions" / before / "manifest.json").is_file():
            raise Stop("There is no earlier version here to go back to.")
        old = place / "versions" / before
        verify(old)
        if was and manifest(place / "versions" / was)["data"]["writes"] not in manifest(old)["data"]["reads"]:
            saved = [row["saved"] for row in next((row for row in reversed(record["history"]) if row["version"] == was and row["what"] != "undone"), {}).get("minds", [])]
            raise Stop(f"Version {before} cannot read what {was} has written, so nothing was changed. These copies are from before: {', '.join(saved) or 'none'}.")
        with at_rest(place, old):
            go(place, before, was, "went back", carry(old, place / "versions" / was if was else None, before))
    say(f"Digital Mind {before} is in use again. The minds are as they were, with everything they learned since.")


def status(args) -> None:
    """What is installed, and whether it and every mind are sound."""
    if IN_PLACE:
        place, here, record, problems = HERE.parent, HERE, {"previous": None}, []
        if not os.environ.get("ABIGAIL_HOME") and not beside().is_dir():
            say(f"This folder is not set up to be used where it is, so its commands use the minds in {minds()}. 'digital-mind portable' sets it up.")
    else:
        place = root()
        record, problems = state(place), []
        if (version := current(place)) is None:
            raise Stop(f"Nothing is installed in {place}, or its 'current' link is broken. " + (
                "'digital-mind recover' mends that." if record["current"] or record.get("pending") else "Run the installer again.") + " Your minds are not affected.")
        here = place / "versions" / version
        if record.get("pending"):
            problems.append(f"A change to version {record['pending']['to']} was interrupted. Run 'digital-mind recover'.")
    try:
        data = verify(here)
    except Stop as error:
        data = manifest(here)
        problems.append(str(error))
    version = data["version"]
    found = {"version": version, "installed": not IN_PLACE, "platform": data["platform"], "folder": str(here), "previous": record["previous"], "minds_folder": str(minds()),
             "components": {name: f"{row['version']} ({row['revision'][:12]})" for name, row in data["components"].items()},
             "python": data["python"]["version"], "optional": data["optional"], "minds": []}
    for name in names(here):
        try:
            found["minds"].append({"name": name, **held(here, name)})
        except Stop as error:
            found["minds"].append({"name": name, "problem": str(error)})
            problems.append(str(error))
    found |= {"hosts": {name: bool(shutil.which(program)) for name, program in (("Claude Code", "claude"), ("Codex", "codex"), ("Kiro CLI", "kiro-cli"))},
              "problems": problems}
    if args.json:
        say(json.dumps(found, indent=2))
    else:
        say(f"Digital Mind {version} on {data['platform']}, in {place}")
        say("  " + ", ".join(f"{name} {row['version']}" for name, row in data["components"].items()) + f", Python {found['python']}")
        for row in found["minds"]:
            say(f"  Mind '{row['name']}': " + (row.get("problem") or f"{row['memories']} memories, and its records check out."))
        say("  AI hosts found: " + (", ".join(name for name, there in found["hosts"].items() if there) or "none"))
        say(f"  Minds are kept in {minds()}" + ("" if found["minds"] else ", where there are none yet"))
        say("\n".join(["Something is wrong:", *problems]) if problems else "Everything is in order.")
    if problems:
        sys.exit(1)


def remove(args) -> None:
    """Take away the software, and nothing else."""
    place = root()
    if not (place / "installed.json").is_file():
        raise Stop(f"Nothing is installed in {place}.")
    if minds().is_relative_to(place):
        raise Stop("The minds are inside the software's folder, so nothing was removed.")
    if not args.yes:
        raise Stop(f"This removes {place} and the three commands. The minds in {minds()} stay. To do it: digital-mind remove --yes")
    with alone(place):
        if version := current(place):  # nothing may go on using what is taken away, or start it at the next sign-in
            for name in names(place / "versions" / version):
                now = by_itself(place / "versions" / version, name)
                if now["indeterminate"]:
                    raise Stop(f"It is not known whether '{name}' is still at work, so nothing was removed.")
                if not now["capable"]:
                    continue
                for wanted, words in ((now["running"], ("stop",)), (now["at_login"], ("at-login", "off"))):
                    if wanted:
                        run(place / "versions" / version, "abigail.py", "--mind", name, "exchange", *words)
        if WINDOWS:
            user_path(place / "bin", add=False)
        else:
            for name in COMMANDS:
                link = Path.home() / ".local" / "bin" / name
                if link.is_symlink() and Path(os.readlink(link)).parent == place / "bin":
                    link.unlink()
        if WINDOWS:
            if os.path.lexists(place / "current"):
                os.rmdir(place / "current")  # the link only
            (place / "installed.json").unlink()
        else:
            shutil.rmtree(place)
    say(f"The software is removed. Your minds are still in {minds()}. Projects connected to Kiro still name it: delete their .kiro/hooks/abigail.json.")
    if WINDOWS:  # a running program cannot delete itself, so this is done once it has ended
        subprocess.Popen(f'cmd.exe /d /c "ping -n 4 127.0.0.1 >nul & rmdir /s /q "{place}""', creationflags=0x08000000 | 0x00000200, cwd=str(Path.home()),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    parser = argparse.ArgumentParser(prog="digital-mind", description="Look after the Digital Mind's software. Your minds are kept apart from it.")
    actions = parser.add_subparsers(dest="action", required=True)
    put = actions.add_parser("install", help="Install the package that this command is part of.")
    put.add_argument("--no-path", action="store_true", help="Do not make the commands available everywhere.")
    actions.add_parser("status", help="Check what is installed, and every mind.").add_argument("--json", action="store_true")
    up = actions.add_parser("upgrade", help="Go to the version in a downloaded package.")
    up.add_argument("file", type=Path)
    up.add_argument("--no-path", action="store_true")
    actions.add_parser("recover", help="End an installation that was interrupted.")
    actions.add_parser("portable", help="Use an unpacked package where it is, without installing it. Its minds are kept beside it.")
    actions.add_parser("rollback", help="Go back to the version before.")
    actions.add_parser("remove", help="Remove the software. Minds stay.").add_argument("--yes", action="store_true")
    args = parser.parse_args()
    global IN_PLACE
    IN_PLACE = args.action in ("status", "portable") and unpacked()
    try:
        {"install": install, "status": status, "upgrade": upgrade, "rollback": rollback, "recover": recovered, "portable": portable, "remove": remove}[args.action](args)
    except (Stop, subprocess.TimeoutExpired) as error:
        sys.exit(f"digital-mind: {error}")
    except (OSError, ValueError, KeyError, TypeError) as error:  # whatever it was, say where it leaves the person
        what = str(error) if isinstance(error, OSError) else f"Something unexpected was answered ({type(error).__name__}: {error})"
        sys.exit(f"digital-mind: {what}. " + ("The version that was in use still is." if current(root()) else "Nothing was installed."))


if __name__ == "__main__":
    main()
