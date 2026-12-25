"""Drive a built package through its whole life, on the machine this runs on, in a folder of its own.

    PYTHON rehearse.py PACKAGE [--part failures|life]

It uses the real package and no stand-in. A later version, and packages with faults, are made from it by changing single
files. No AI host and no model takes part: what is said and kept goes through the hook and the tool server that a host uses.
Nothing outside the folder it makes is touched. The two parts are independent, and can run side by side.
"""

import argparse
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

WINDOWS = sys.platform == "win32"


def check(what, true, said=""):
    print(f"{'ok  ' if true else 'FAIL'} {what}" + ("" if true else f"\n     {said}"), flush=True)
    if not true:
        sys.exit(1)


class Rehearsal:
    def __init__(self, package: Path, folder: Path):
        self.archive, self.folder = package, folder
        self.root, self.home = folder / "the software", folder / "minds"
        self.environment = {name: value for name, value in os.environ.items() if not name.startswith(("ABIGAIL_", "PYTHON"))}
        self.environment |= {"DIGITAL_MIND_ROOT": str(self.root), "ABIGAIL_HOME": str(self.home), "DIGITAL_MIND_QUIET": "1",
                             "ABIGAIL_PARTICIPANT": "Rowan"}  # as the launcher names the person to a host
        if WINDOWS:
            with zipfile.ZipFile(package) as archive:
                archive.extractall(folder)
        else:
            with tarfile.open(package) as archive:
                archive.extractall(folder, filter="data")
        self.package = next(path for path in folder.iterdir() if (path / "manifest.json").is_file())
        self.version = self.manifest(self.package)["version"]

    @staticmethod
    def manifest(place):
        return json.loads((place / "manifest.json").read_text(encoding="utf-8"))

    def run(self, command, given="", ok=True):
        done = subprocess.run(command, input=given, capture_output=True, text=True, encoding="utf-8", env=self.environment)
        if ok and done.returncode:
            check(" ".join(map(str, command[-4:])), False, done.stdout[-1500:] + done.stderr[-1500:])
        return done

    def tool(self, name, *arguments, **more):
        return self.run([str(self.root / "bin" / (name + (".cmd" if WINDOWS else ""))), *map(str, arguments)], **more)

    def install(self, place, ok=True):
        return self.run([str(place / ("install.cmd" if WINDOWS else "install.sh")), "--no-path"], ok=ok)

    def variant(self, name, version=None, change=None, data=None, damage=False) -> Path:
        """The package with one thing different. Unless it is to be damaged, the manifest names the change."""
        place = self.folder / name
        shutil.copytree(self.package, place)
        held = self.manifest(place)
        held["version"] = version or held["version"]
        held["data"] = data or held["data"]
        for path, (old, new) in (change or {}).items():
            text = (place / path).read_text(encoding="utf-8")
            assert old in text, (path, old)
            (place / path).write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
            if not damage:
                held["files"][path] = hashlib.sha256((place / path).read_bytes()).hexdigest()
        (place / "manifest.json").write_text(json.dumps(held), encoding="utf-8")
        return place

    def packed(self, place) -> Path:
        if WINDOWS:
            return Path(shutil.make_archive(str(place) + "-packed", "zip", place.parent, place.name))
        return Path(shutil.make_archive(str(place) + "-packed", "tar", place.parent, place.name))

    # --- a person and a host, as far as Abigail sees them

    def message(self, mind, prompt, turn="t", session="s"):
        said = self.tool("abigail", "--mind", mind, "hook", given=json.dumps(
            {"hook_event_name": "UserPromptSubmit", "session_id": session, "turn_id": turn, "prompt": prompt})).stdout
        return json.loads(said)["hookSpecificOutput"]["additionalContext"]

    def server(self, mind):
        return Server(self, mind)

    def keep(self, mind, words):
        context = self.message(mind, words, turn=words[:30])
        handle = context.split("pass turn '")[1].split("'")[0]
        with self.server(mind) as server:
            return server.call("abigail.retain", statement=words, kind="experience", attribution="speaker", turn=handle, quote=words,
                               pertinence={"consequentiality": "It affects what comes next."})

    def held(self, mind):
        found = json.loads(self.tool("abigail", "--mind", mind, "doctor").stdout)
        assert found["store"]["index_matches_log"] is True
        return found["store"]["memories"]


class Server:
    """Abigail's tool server, as a host starts it, and as a session that stays open."""

    def __init__(self, rehearsal, mind):
        self.process = subprocess.Popen([str(rehearsal.root / "current" / "python" / ("python.exe" if WINDOWS else "bin/python3")), "-I", "-X", "utf8",
                                         str(rehearsal.root / "current" / "abigail.py"), "--mind", mind, "mcp", "--everything"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                        env=rehearsal.environment)
        self.number = 0
        self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "rehearsal", "version": "1"})

    def ask(self, method, **params):
        self.number += 1
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            check(f"{method} was answered", False, self.process.stderr.read()[-1500:])
        return json.loads(line)

    def call(self, name, **arguments):
        answer = self.ask("tools/call", name=name, arguments=arguments)
        text = answer.get("result", {}).get("content", [{}])[0].get("text", json.dumps(answer))
        try:
            return json.loads(text)
        except ValueError:
            return text

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        self.process.wait(timeout=20)
        self.process.stdout.close()
        self.process.stderr.close()


BOAT, BILL = "The boat leaks at the stern when it rains.", "The invoices go out on the last Friday."


def begin(r):
    r.install(r.package)
    r.tool("abigail", "new", "personal", "--domain", "Rowing", "--participant", "Rowan")
    r.tool("abigail", "new", "work", "--domain", "Paid work", "--participant", "Rowan")
    kept = r.keep("personal", BOAT), r.keep("work", BILL)
    check("two minds each keep something", all("reference" in row for row in kept), str(kept))
    return kept[0]["reference"][1]


def failures(r):
    begin(r)

    def refused(what, place, reason, unpacked=False):
        source = place if unpacked else r.packed(place)
        done = r.tool("digital-mind", "upgrade", source, "--no-path", ok=False)
        shutil.rmtree(place)  # each is as large as the package
        if source != place:
            source.unlink()
        still = json.loads(r.tool("digital-mind", "status", "--json").stdout)
        check(f"{what} is refused, and {r.version} stays in use with both minds", done.returncode != 0 and reason in done.stdout + done.stderr
              and still["version"] == r.version and [row["memories"] for row in still["minds"]] == [1, 1], done.stdout[-900:] + done.stderr[-900:] + str(still))

    refused("a package that was changed after it was built", r.variant("damaged", "9.0.0", {"noah.py": ("main()", "main() ")}, damage=True), "damaged or was changed")
    refused("a version that does not work", r.variant("faulty", "9.0.1", {"lib/abigail/view.py": ("def hello(self) -> dict:", "def hello(self) -> dict:\n        raise ValueError('broken')\n\n    def _hello(self):")}), "could not be shown: broken", True)
    refused("a version that cannot open the minds that are here", r.variant("unfit", "9.0.2", {
        "lib/abigail/interactive.py": ('            if action == "doctor":\n', '            if action == "doctor" and data["store"]["memories"]:\n                sys.exit("abigail: cannot read this")\n            if action == "doctor":\n')}), "cannot read this", True)
    half = r.folder / f"half{'.zip' if WINDOWS else '.tar.gz'}"
    whole = r.archive.read_bytes()
    half.write_bytes(whole[:len(whole) // 2])
    done = r.tool("digital-mind", "upgrade", half, ok=False)
    check("a download that stopped half way is refused", done.returncode != 0 and "not be unpacked" in done.stderr + done.stdout, done.stderr)
    older = r.install(r.variant("older", "0.1.0"), ok=False)
    check("an older package is refused", older.returncode != 0 and "older" in older.stderr, older.stderr)
    left = [path.name for path in r.root.iterdir() if path.name.startswith((".incoming", ".unpacked", ".replaced"))]
    check("nothing is left lying about", not left and [path.name for path in (r.root / "versions").iterdir()] == [r.version], str(left))


def life(r):
    kept = begin(r)
    recalled = r.message("personal", "Why is the boat wet?", session="later")
    check("a later session in the same mind is reminded", BOAT in recalled, recalled)
    check("the other mind knows nothing of it", BOAT not in r.message("work", "Why is the boat wet?") and r.held("work") == 1)
    with r.server("personal") as server:
        turn = r.message("personal", "Somebody should look at it.", turn="go").split("pass turn '")[1].split("'")[0]
        task = server.call("abigail.task_suggest", what="Find where the boat leaks.", whom=["speaker"], evidence=[kept], because="It fills when it rains.",
                           serves="Keep the boat afloat", enough_when="The place is known.", turn=turn)
        check("a task is suggested, and not taken on for the person", isinstance(task, dict) and "task" in task, str(task))

    # An upgrade that is cut off, while another session is open.
    new, open_session = r.variant("new", "9.1.0"), r.server("personal")
    command = [str(new / ("python/python.exe" if WINDOWS else "python/bin/python3")), "-I", "-X", "utf8", str(new / "digital_mind.py"), "install", "--no-path"]
    cut = subprocess.Popen(command, stdout=subprocess.PIPE, text=True, env=r.environment)
    while "copies of the minds" not in cut.stdout.readline():
        pass
    time.sleep(0.4)
    cut.kill()
    cut.wait()
    cut.stdout.close()
    now = json.loads(r.tool("digital-mind", "status", "--json").stdout)
    check("an upgrade that is killed leaves the version in use whole", now["version"] == r.version and not now["problems"], str(now))
    done = r.tool("digital-mind", "upgrade", packed := r.packed(new), "--no-path")
    packed.unlink()
    now = json.loads(r.tool("digital-mind", "status", "--json").stdout)
    check("the same upgrade then succeeds", now["version"] == "9.1.0" and [row["memories"] for row in now["minds"]] == [1, 1] and now["minds"][0]["tasks"], done.stdout + str(now))
    check("the session that was open goes on", BOAT in json.dumps(open_session.call("abigail.recall", query="boat"), ensure_ascii=False))
    open_session.__exit__()
    check("the upgraded mind remembers, and still has its task", BOAT in r.message("personal", "Is the boat leaking?", session="new") and "Find where the boat leaks" in r.tool("abigail", "--mind", "personal", "tasks").stdout)
    check("a copy of each mind was made first", len(list((r.home / "backups").glob("*-before-9.1.0.tgz"))) >= 2)

    shutil.rmtree(new)
    again = r.keep("personal", "The stern was caulked on Monday.")
    check("the new version keeps more", "reference" in again, str(again))
    r.tool("digital-mind", "rollback")
    now = json.loads(r.tool("digital-mind", "status", "--json").stdout)
    check("going back keeps what was learned since", now["version"] == r.version and now["minds"][0]["memories"] == 2 and not now["problems"], str(now))

    r.install(later := r.variant("later", "9.2.0", data={"writes": 2, "reads": [1, 2]}))
    shutil.rmtree(later)
    back = r.tool("digital-mind", "rollback", ok=False)
    check("going back is refused when the earlier version could not read the minds", back.returncode != 0 and "cannot read" in back.stderr and "before-9.2.0" in back.stderr, back.stderr)

    saved = r.folder / "personal.tgz"
    r.tool("abigail", "--mind", "personal", "backup", saved)
    twice = r.tool("abigail", "restore", saved, "--as", "second", ok=False)
    check("a copy cannot stand beside the mind it is a copy of", twice.returncode != 0 and "is here already" in twice.stderr, twice.stderr)
    (r.home / "minds" / "personal").rename(r.folder / "lost")
    r.tool("abigail", "restore", saved, "--as", "personal")
    r.tool("abigail", "--mind", "personal", "setup")
    check("a lost mind comes back from its copy", r.held("personal") == 2 and BOAT in r.message("personal", "Is the boat leaking?", session="back"))

    asked = r.tool("digital-mind", "remove", ok=False)
    check("removal asks first", asked.returncode != 0 and "--yes" in asked.stderr and r.root.exists())
    r.tool("digital-mind", "remove", "--yes")
    until = time.monotonic() + 20
    while r.root.exists() and time.monotonic() < until:
        time.sleep(0.3)
    check("the software is gone, and the minds are not", not r.root.exists() and (r.home / "minds" / "work" / "log" / "records.jsonl").is_file(), str(list(r.root.rglob("*"))[:5] if r.root.exists() else ""))
    r.install(r.package)
    check("installed again, it finds them", r.held("personal") == 2 and r.held("work") == 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--part", choices=("failures", "life"))
    args = parser.parse_args()
    for part in (failures, life):
        if args.part in (None, part.__name__):
            began = time.monotonic()
            with tempfile.TemporaryDirectory(prefix="digital-mind-rehearsal-", ignore_cleanup_errors=True) as folder:
                part(Rehearsal(args.package.resolve(), Path(folder)))
            print(f"{part.__name__}: all of it, in {time.monotonic() - began:.0f} s", flush=True)


if __name__ == "__main__":
    main()
