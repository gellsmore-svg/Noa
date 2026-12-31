"""A killed upgrade is recovered from the record that was written, including when no switch is still pending.

The minds here are a journal file. Nothing in this file builds a package or reads a person's mind.
"""

import importlib.util
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

DRIVER = textwrap.dedent(
    '''
    import importlib.util, json, os
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("digital_mind_cut", os.environ["DIGITAL_MIND_SOURCE"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    place = module.root()
    journal = Path(os.environ["JOURNAL"])

    def load():
        return json.loads(journal.read_text()) if journal.is_file() else {"minds": ["garden"], "journal": {}, "started": [], "holds": []}

    def save(world):
        journal.write_text(json.dumps(world))

    def names(_version):
        return list(load()["minds"])

    def by_itself(_version, name):
        return {"running": False, "at_login": False, "capable": True, "indeterminate": False}

    def exchange(_version, name, *words):
        world = load()
        command = words[0]
        record = world["journal"].get(name) or {}
        if command == "upgrade-status":
            return record or {"held": False}
        if command == "upgrade-hold":
            if record.get("held") and record.get("previous"):
                world["holds"].append("again")
                save(world)
                return record
            made = {"held": True, "phase": "paused", "id": "pause-1", "previous": {"on": True, "paused": False, "at_login": False}, "observed": "stopped", "after": "stopped"}
            world["journal"][name] = made
            world["holds"].append("first")
            save(world)
            return made
        if command == "upgrade-release":
            if record.get("phase") == "released":
                return {"released": True, "started": bool(record.get("started"))}
            if record.get("start_begun"):
                return {"released": False, "started": False, "problems": ["a restart was already begun"]}
            made = {**record, "phase": "released", "held": False, "started": False}
            world["journal"][name] = made
            world["started"].append(name)
            save(world)
            return {"released": True, "started": False}
        if command == "upgrade-restore":
            world["journal"][name] = {**record, "phase": "restored", "held": False, "started": False}
            save(world)
            return {"restored": True, "started": False}
        raise module.Stop("no such command")

    module.names = names
    module.by_itself = by_itself
    module._exchange = exchange
    module.switch = lambda place, version: (place / "current").unlink(missing_ok=True) or (place / "current").symlink_to(Path("versions") / version)
    module.ready = lambda *_args, **_kwargs: None
    module.prune = lambda *_args, **_kwargs: None
    module.carry = lambda *_args, **_kwargs: []

    def point(name):
        if name == os.environ["CUT"]:
            os._exit(86)

    module._upgrade_point = point
    for name in ("1.0.0", "1.1.0"):
        path = place / "versions" / name
        path.mkdir(parents=True, exist_ok=True)
        (path / "manifest.json").write_text('{"format":"noa-distribution/1","name":"digital-mind"}')
    if not (place / "current").exists():
        (place / "current").symlink_to(Path("versions") / "1.0.0")
    save(load())
    try:
        with module.at_rest(place, place / "versions" / "1.1.0"):
            module.go(place, "1.1.0", "1.0.0", "upgraded", [{"mind": "garden", "saved": "copy", "memories": 1, "revision": 1, "tasks": {}}])
    except module.Stop:
        pass
    '''
)


def _run(tmp_path, point):
    root = tmp_path / "root"
    minds = tmp_path / "minds"
    journal = tmp_path / "journal.json"
    minds.mkdir()
    environment = {
        **os.environ,
        "DIGITAL_MIND_ROOT": str(root),
        "ABIGAIL_HOME": str(minds),
        "DIGITAL_MIND_SOURCE": str(HERE / "package" / "digital_mind.py"),
        "JOURNAL": str(journal),
        "CUT": point,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    done = subprocess.run([PYTHON, "-c", DRIVER], env=environment, capture_output=True, text=True)
    assert done.returncode == 86, done.stdout + done.stderr
    return root, journal, environment


def _module(environment):
    spec = importlib.util.spec_from_file_location("digital_mind_recover", environment["DIGITAL_MIND_SOURCE"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    journal = Path(environment["JOURNAL"])

    def load():
        return json.loads(journal.read_text())

    def save(world):
        journal.write_text(json.dumps(world))

    def exchange(_version, name, *words):
        world = load()
        command, record = words[0], world["journal"].get(name) or {}
        if command == "upgrade-status":
            return record or {"held": False}
        if command == "upgrade-hold":
            if record.get("held") and record.get("previous"):
                world["holds"].append("again")
                save(world)
                return record
            made = {"held": True, "phase": "paused", "id": "pause-1", "previous": {"on": True, "paused": False, "at_login": False}, "observed": "stopped", "after": "stopped"}
            world["journal"][name] = made
            world["holds"].append("first")
            save(world)
            return made
        if command == "upgrade-release":
            if record.get("phase") == "released":
                return {"released": True, "started": bool(record.get("started"))}
            made = {**record, "phase": "released", "held": False, "started": False}
            world["journal"][name] = made
            world["started"].append(name)
            save(world)
            return {"released": True, "started": False}
        if command == "upgrade-restore":
            world["journal"][name] = {**record, "phase": "restored", "held": False, "started": False}
            save(world)
            return {"restored": True, "started": False}
        raise module.Stop("no such command")

    module.names = names = lambda _version: list(load()["minds"])
    module.by_itself = lambda *_args: {"running": False, "at_login": False, "capable": True, "indeterminate": False}
    module._exchange = exchange
    module.ready = lambda *_args, **_kwargs: None
    module.prune = lambda *_args, **_kwargs: None
    del names
    return module, load


def test_the_earlier_version_saves_the_copy_it_has_to_open(tmp_path):
    """0.8.4 opens only a backup it stamped. Rolling back has to let it save the copy."""
    spec = importlib.util.spec_from_file_location("digital_mind_carry", HERE / "package" / "digital_mind.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    earlier, later = tmp_path / "0.8.4", tmp_path / "0.8.5"
    earlier.mkdir()
    later.mkdir()
    made = []

    def run(version, script, *arguments, home=None, given=None, wait=600):
        del script, home, given, wait
        if len(arguments) >= 3 and arguments[2] == "backup":
            Path(arguments[3]).write_text(version.name, encoding="utf-8")
            made.append(version.name)
            return ""
        if arguments and arguments[0] == "restore":
            stamp = Path(arguments[1]).read_text(encoding="utf-8")
            if version.name == "0.8.4" and stamp != "0.8.4":
                raise module.Stop(
                    "This backup is from Abigail 0.8.5, and this installation is 0.8.4. "
                    "A mind is restored onto the same version. Nothing was changed."
                )
            return ""
        if len(arguments) >= 3 and arguments[2] == "doctor":
            return json.dumps({"store": {"memories": 2, "revision": 1, "index_matches_log": True}, "tasks": {}})
        if len(arguments) >= 3 and arguments[2] == "setup":
            return ""
        raise module.Stop(f"unexpected {version.name} {arguments[:4]}")

    module.run = run
    module.names = lambda _version: ["personal"]
    module.minds = lambda: tmp_path / "minds"
    done = module.carry(earlier, later, "0.8.4")
    assert made == ["0.8.4"]
    assert done[0]["mind"] == "personal" and done[0]["memories"] == 2


@pytest.mark.parametrize(
    "point",
    ["before-record", "after-record", "after-pause", "during-switch", "after-switch", "before-resume"],
)
def test_a_killed_upgrade_is_recovered_once(tmp_path, point):
    root, _journal, environment = _run(tmp_path, point)
    module, load = _module(environment)
    before = json.loads((root / "installed.json").read_text()) if (root / "installed.json").is_file() else {}
    module.recover(root)
    module.recover(root)
    world = load()
    record = module.state(root).get("upgrade") or {}
    if point == "before-record":
        assert "upgrade" not in before
        assert world["started"] == [] and world["holds"] == []
        return
    assert record.get("from") == before["upgrade"]["from"] == "1.0.0"
    assert record.get("id") == before["upgrade"]["id"]
    assert world["journal"]["garden"]["previous"]["paused"] is False
    assert world["started"].count("garden") <= 1
    if point in ("after-record", "after-pause", "during-switch"):
        assert world["started"] == []
        assert record["phase"] in ("paused", "restored")
    if point in ("after-switch", "before-resume"):
        assert world["started"] == ["garden"]
        assert record["phase"] == "released"
        assert module.current(root) == "1.1.0"
