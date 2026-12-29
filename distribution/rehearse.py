"""Drive a built package through its whole life, on the machine this runs on, in a folder of its own.

    PYTHON rehearse.py PACKAGE [--part failures|undone|life|portable|exchange|alone|found|earlier|carried] [--from EARLIER-PACKAGE]

It uses the real package and no stand-in. A later version, and packages with faults, are made from it by changing single
files. No AI host and no model takes part: what is said and kept goes through the hook and the tool server that a host uses.
In one part a small program sits where the host would be. It is started as a host is, by what goes by itself, and calls the same tools.
Nothing outside the folder it makes is touched. The parts are independent, and can run side by side. With --from, the upgrade
and the way back are done with the real earlier release too.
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
        folder.mkdir(exist_ok=True)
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

    def program(self) -> Path:
        return self.root / "current"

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
        self.process = subprocess.Popen([str(rehearsal.program() / "python" / ("python.exe" if WINDOWS else "bin/python3")), "-I", "-X", "utf8",
                                         str(rehearsal.program() / "abigail.py"), "--mind", mind, "mcp", "--everything"],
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


def until(true, seconds=60):
    end = time.monotonic() + seconds
    while not (there := true()) and time.monotonic() < end:
        time.sleep(0.5)
    return there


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


def status(r, ok=True):
    return json.loads(r.tool("digital-mind", "status", "--json", ok=ok).stdout)


LIVE = '        if args.action == "setup":\n'


def undone(r):
    """What happens after the switch goes wrong, and is undone."""
    begin(r)
    trial = 'if args.action == "setup" and not any(name in str(mind.home) for name in ("digital-mind-copy-", "digital-mind-trial-")):\n            '
    for what, version, does, said in (
            ("a mind that cannot be made ready after the switch", "9.0.3", 'raise ValueError("no room for this")\n', "no room for this"),
            ("a mind that the new version spoils after the switch", "9.0.4", '(mind.home / "log" / "records.jsonl").write_text("spoiled")\n            raise ValueError("stopped")\n', "brought back from the copy")):
        place = r.variant("late", version, {"lib/abigail/everyday.py": (LIVE, f"        {trial}{does}{LIVE}")})
        done = r.install(place, ok=False)
        shutil.rmtree(place)
        now = status(r)
        check(f"{what} brings {r.version} and both minds back", done.returncode != 0 and said in done.stderr and "is ready." not in done.stdout and now["version"] == r.version
              and [row["memories"] for row in now["minds"]] == [1, 1] and not now["problems"] and BOAT in r.message("personal", "Is the boat wet?", session=version), done.stdout[-900:] + done.stderr[-900:] + str(now))

    # The process is killed just after the switch, while the minds are being made ready.
    slow = r.variant("slow", "9.0.5", {"lib/abigail/everyday.py": (LIVE, f"        {trial}(mind.home.parent / 'reached').touch(); __import__('time').sleep(20 if not (mind.home.parent / 'go-on').exists() else 0)\n{LIVE}")})
    cut = subprocess.Popen([str(slow / ("python/python.exe" if WINDOWS else "python/bin/python3")), "-I", "-X", "utf8", str(slow / "digital_mind.py"), "install", "--no-path"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=r.environment)
    until = time.monotonic() + 120
    while not list(r.home.rglob("reached")) and time.monotonic() < until:
        time.sleep(0.1)
    cut.kill()
    cut.wait()
    shutil.rmtree(slow, ignore_errors=True)
    now = status(r, ok=False)
    check("a kill during the switch is reported", now["problems"] and "digital-mind recover" in now["problems"][0], str(now))
    for path in list(r.home.rglob("reached")):
        path.with_name("go-on").touch()
    r.tool("digital-mind", "recover")
    now = status(r)
    check("and it is then finished, with both minds", now["version"] == "9.0.5" and [row["memories"] for row in now["minds"]] == [1, 1] and not now["problems"], str(now))

    # The link is gone, as Windows leaves it for a moment.
    if WINDOWS:
        os.rmdir(r.root / "current")
    else:
        (r.root / "current").unlink()
    manager = [str(r.root / "bin" / "digital-mind.cmd")] if WINDOWS else [str(r.root / "versions" / "9.0.5" / "digital-mind")]
    r.run([*manager, "recover"])
    check("a lost link is mended", status(r)["version"] == "9.0.5")


def portable(r):
    """An unpacked folder that is used where it is, moved, and replaced by a newer one."""
    del r.environment["ABIGAIL_HOME"]
    r.environment |= {"HOME": str(r.folder / "home"), "USERPROFILE": str(r.folder / "home")}
    place, end = r.folder / "a stick", ".cmd" if WINDOWS else ""
    place.mkdir()
    r.package.rename(place / r.package.name)
    r.package = place / r.package.name

    def use(name, *arguments, **more):
        return r.run([str(r.package / (name + end)), *map(str, arguments)], **more)

    use("digital-mind", "portable")
    use("abigail", "new", "personal", "--domain", "Rowing", "--participant", "Rowan")
    r.tool = lambda name, *arguments, **more: use(name, *arguments, **more)
    r.program = lambda: r.package
    kept = r.keep("personal", BOAT)
    data = place / "digital-mind-data" / "minds"
    check("a mind keeps something, and is kept beside the folder", "reference" in kept and (data / "personal" / "log" / "records.jsonl").is_file(), str(kept))
    place.rename(moved := r.folder / "another place")
    r.package = moved / r.package.name
    now = json.loads(use("digital-mind", "status", "--json").stdout)
    check("moved elsewhere, it still knows it", BOAT in r.message("personal", "Is the boat wet?", session="moved") and not now["installed"] and not now["problems"], str(now))
    newer = r.variant("newer", "9.4.0")
    newer.rename(moved / "digital-mind-9.4.0")
    older, r.package = r.package, moved / "digital-mind-9.4.0"
    said = use("digital-mind", "portable").stdout
    check("a newer folder beside it goes on with the same mind", BOAT in r.message("personal", "Is the boat wet?", session="newer") and "a copy of it opens" in said, said)
    shutil.rmtree(older)
    noah = use("noah", "--version").stdout
    check("Noah starts from it too", noah.strip(), noah)
    check("nothing was installed, and nothing is in the home folder", not r.root.exists() and not (r.folder / "home").exists(), "")


def exchange(r):
    """A conversation from elsewhere, as far as it goes without a model."""
    begin(r)
    place = r.folder / "Synchronised" / "Rowing"
    place.parent.mkdir()
    r.tool("abigail", "--mind", "personal", "exchange", "connect", place)
    words = "I measured the stern plank, and it is 14 millimetres."
    (place / "Inbox" / "talk.json").write_text(json.dumps({
        "format": "abigail.exchange/1", "kind": "conversation", "id": "talk-1", "source": {"platform": "ChatGPT"}, "participants": [{"id": "r", "name": "Rowan", "role": "human"}],
        "contributions": [{"by": "r", "kind": "transcript", "text": words}]}), encoding="utf-8")
    r.tool("abigail", "--mind", "personal", "exchange", "import")
    r.tool("abigail", "--mind", "personal", "exchange", "import")
    with r.server("personal") as server:
        part = server.call("abigail.exchange_next")
        kept = server.call("abigail.retain", statement="The stern plank is 14 millimetres thick.", kind="observation", attribution="speaker", turn=part["turn"], quote=words,
                           pertinence={"consequentiality": "New planks have to match."})
        done = server.call("abigail.exchange_next", done=part["turn"])
    found = json.loads(r.tool("abigail", "--mind", "personal", "exchange", "status", "--json").stdout)["conversations"]
    check("a conversation is imported once, read once, and understood", "reference" in kept and done["status"] == "all taken in" and len(found) == 1 and found[0]["drawn"] == 1, str((kept, done, found)))
    receipt = json.loads(next((place / "Receipts").iterdir()).read_text(encoding="utf-8"))
    check("its receipt says so, and the file is still there", receipt["status"] == "processed" and (place / "Inbox" / "talk.json").is_file(), str(receipt))
    r.tool("abigail", "--mind", "personal", "exchange", "brief", "--about", "the stern plank", "--send")
    sent = [path.read_text(encoding="utf-8") for path in (place / "Outbox").iterdir()]
    check("a briefing about it is in the Outbox", len(sent) == 2 and all("14 millimetres" in text for text in sent), str(sent)[:600])
    check("the other mind has nothing of it", "millimetres" not in r.message("work", "How thick is the stern plank?") and r.held("work") == 1)


# It sits where Claude Code would be, in what goes by itself. Started as WORKER it looks once for each session it is allowed. As HOST it does what a model would have been asked to do.
STAND_IN = """
import json, sys
from pathlib import Path

if sys.argv[1] == "WORKER":
    sys.path.insert(0, str(Path(sys.argv[2]) / "lib"))
    from abigail import hosts, minds, unattended, worker
    from abigail.interactive import LocalMind
    real = unattended.command
    hosts.find = lambda name, path=None: name
    unattended.command = lambda *given, **more: [sys.executable, "-I", "-X", "utf8", __file__, "HOST", *real(*given, **more)[1:]]
    one = worker.Worker(LocalMind(minds.place(sys.argv[3])))
    for _ in range(12):
        one.step()
    print(json.dumps({"unwritten": one.unwritten, "sessions": [[row["kind"], row.get("outcome"), row.get("detail") or row.get("said")] for row in worker.status(one.mind)["sessions"]]}))
    sys.exit()

import subprocess
given = sys.argv[2:]
with open(next(part.partition("=")[2] for part in given if part.startswith("--mcp-config=")), encoding="utf-8") as config:
    server = json.load(config)["mcpServers"]["abigail"]
tools, ask, number = subprocess.Popen([server["command"], *server["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8"), given[given.index("-p") + 1], 0

def call(method, **params):
    global number
    number += 1
    tools.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}) + chr(10))
    tools.stdin.flush()
    return json.loads(tools.stdout.readline())["result"]

def use(name, **arguments):
    text = call("tools/call", name="abigail." + name, arguments=arguments)["content"][0]["text"]
    if text[:1] != "{" or json.loads(text).get("status") in ("refused", "error"):
        sys.exit(name + ": " + text)
    return json.loads(text)

call("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "stand-in", "version": "1"})
why = {"consequentiality": "New planks have to match."}
if "exchange_next" in ask:
    part = use("exchange_next", conversation=ask.split("'")[1])
    while part["status"] == "read this":
        for row in part["contributions"]:
            heard = use("retain", statement=row["text"], kind="experience", attribution="speaker", quote=row["text"], turn=part["turn"], pertinence=why)["reference"][1]
            if "14 millimetres" in row["text"]:
                use("retain", statement="Is a plank of 14 millimetres thick enough for the stern?", kind="question", attribution="self", turn=part["turn"], grounds=[heard], pertinence=why)
        part = use("exchange_next", done=part["turn"])
elif "cognition_begin" in ask:
    turn, about = ask.split("Pass turn '")[1].split("'")[0], ask.split("about ")[1].split(": ")[0].split(", ")
    doing = use("cognition_begin", turn=turn, process="research", matter="Whether the plank is thick enough", because="It was open.", about=about)["id"]
    found = use("retain", statement="A plank of 14 millimetres is thinner than the stern needs, since it carries the rudder.", kind="inference", attribution="self", turn=turn, grounds=about,
                relates=[{"key": about[0], "relation": "answers"}], pertinence=why)["reference"][1]
    while left := [row["step"] for row in use("cognition_find", undertaking=doing)["next"]]:
        use("cognition_advance", turn=turn, undertaking=doing, done=[{"step": left[0], "found": "Worked through."}])
    use("cognition_advance", turn=turn, undertaking=doing, finish={"account": "It is too thin.", "remains": "Nothing."})
tools.stdin.close()
tools.wait(timeout=20)
print(json.dumps({"type": "result", "is_error": False, "result": "Done.", "usage": {"input_tokens": 100, "output_tokens": 10}, "permission_denials": []}))
"""


def found(r):
    """What Abigail works out by herself can be found in the folder by an assistant that was not there, and only what may be."""
    begin(r)
    place, log = r.folder / "Synchronised" / "Rowing", r.folder / "Synchronised" / "Rowing" / "Outbox" / "developments"
    place.parent.mkdir()

    def said(*words):
        return r.tool("abigail", "--mind", "personal", "exchange", *words).stdout

    def talk(name, platform, words, **more):
        (place / "Inbox" / f"{name}.json").write_text(json.dumps({
            "format": "abigail.exchange/1", "kind": "conversation", "id": name, "source": {"platform": platform}, "participants": [{"id": "r", "name": "Rowan", "role": "human"}],
            "contributions": [{"by": "r", "kind": "transcript", "text": words, **more}]}), encoding="utf-8")

    def works():
        done = json.loads(r.run([str(r.program() / "python" / ("python.exe" if WINDOWS else "bin/python3")), "-I", "-X", "utf8", str(r.folder / "stand_in.py"), "WORKER", str(r.program()), "personal"]).stdout)
        check("every session ended well, and nothing went wrong in writing", not done["unwritten"] and all(row[1] == "done" for row in done["sessions"]), str(done))

    def there():
        """All that an assistant sees that can read the folder and nothing else."""
        return {path.name: path.read_text(encoding="utf-8") for path in log.iterdir()}

    (r.folder / "stand_in.py").write_text(STAND_IN, encoding="utf-8")
    said("connect", place)
    said("automatic", "on", "--host", "claude", "--every", "2", "--no-limits")
    talk("talk-1", "ChatGPT", "I measured the stern plank, and it is 14 millimetres.")
    works()
    sessions = [row["kind"] for row in json.loads(said("status", "--json"))["automatic"]["sessions"]]
    look, answer = json.loads(there()["what-changed.json"]), "".join(path.read_text(encoding="utf-8") for path in (place / "Outbox").glob("*.md"))
    worked_out = next((row for row in look["understood"]["shown"] if "carries the rudder" in row["says"]), None)
    check("she read a conversation, and then thought by herself", "think" in " ".join(sessions) and "carries the rudder" not in answer, str(sessions) + answer[:800])
    check("what she worked out alone stands in the folder, with whose view it is and what it rests on", worked_out and worked_out["from"] and worked_out["rests_on"] and "carries the rudder" in there()["what-changed.md"], str(look)[:1500])
    index = json.loads(there()["index.json"])
    held = json.loads(there()[index["files"][0]["file"] + ".json"])["developments"] if "file" in index["files"][0] else json.loads(there()["developments-0001.json"])["developments"]
    check("the same development, with the same id, is in the log that the index names", worked_out["id"] in [row["id"] for row in held], str(index))
    check("the guide tells an assistant where to look", "what-changed.md" in (place / "START-HERE.md").read_text(encoding="utf-8"), "")
    check("what was said to her at this computer, and never there, is not in it", BOAT not in str(there()) and BILL not in str(there()), "")

    talk("talk-2", "Claude", "So the plank is too thin, and I will buy a thicker one.", refs=[worked_out["id"]])
    before = {path.name: path.stat().st_mtime_ns for path in log.glob("developments-*")}
    works()
    became = json.loads(said("digest", "--about", worked_out["id"].partition("@")[0], "--json"))["became"]
    check("a conversation with another assistant that names it is known as having looked at it", [row["conversation"] for row in became["inspected"]] == ["talk-2"] and became["published"], str(became))
    works()
    after = {path.name: path.stat().st_mtime_ns for path in log.glob("developments-*")}
    works()
    check("what is there is not written again", after == {path.name: path.stat().st_mtime_ns for path in log.glob("developments-*")} and set(before) <= set(after), str((before, after)))

    r.install(new := r.variant("new", "9.1.0"))
    shutil.rmtree(new)
    works()
    check("an upgrade leaves the log as it was", after == {path.name: path.stat().st_mtime_ns for path in log.glob("developments-*")}, str(there())[:800])
    r.tool("abigail", "--mind", "personal", "withdraw", worked_out["id"].partition("@")[0])
    works()
    check("words that are withdrawn are taken out of every file, and the entry says so", "carries the rudder" not in str(there()) and "withdrawn" in there()["developments-0001.md"], str(there())[:1500])


def alone(r):
    """What goes by itself: it answers, survives a kill and an upgrade, and ends with the software. The reading is done here, so no host is started."""
    begin(r)
    place = r.folder / "Synchronised" / "Rowing"
    place.parent.mkdir()

    def said(*words):
        return r.tool("abigail", "--mind", "personal", "exchange", *words).stdout

    def now():
        return json.loads(said("status", "--json"))["automatic"]

    def answers():
        return [path for path in (place / "Outbox").iterdir() if path.suffix == ".md"]

    said("connect", place)
    said("automatic", "on", "--host", "claude", "--sessions-a-day", "1")
    said("pause")
    words = "I measured the stern plank, and it is 14 millimetres."
    (place / "Inbox" / "talk.json").write_text(json.dumps({
        "format": "abigail.exchange/1", "kind": "conversation", "id": "talk-1", "source": {"platform": "ChatGPT"}, "participants": [{"id": "r", "name": "Rowan", "role": "human"}],
        "contributions": [{"by": "r", "kind": "transcript", "text": words}]}), encoding="utf-8")
    said("start")
    time.sleep(8)
    check("while it is paused it leaves everything where it is", now()["running"] and not list((place / "Receipts").iterdir()) and not now()["sessions"], str(now()))
    said("import")
    with r.server("personal") as server:
        part = server.call("abigail.exchange_next")
        server.call("abigail.retain", statement="The stern plank is 14 millimetres thick.", kind="observation", attribution="speaker", turn=part["turn"], quote=words,
                    pertinence={"consequentiality": "New planks have to match."})
        server.call("abigail.exchange_next", done=part["turn"])
    said("resume")
    check("what was taken in is answered without anybody asking, and without a host", until(answers) and "14 millimetres" in answers()[0].read_text(encoding="utf-8") and not now()["sessions"], said("status"))

    process = now()["process"]
    subprocess.run(["taskkill", "/F", "/PID", str(process)] if WINDOWS else ["kill", "-9", str(process)], capture_output=True, check=True)
    check("a kill is seen", until(lambda: not now()["running"], 15) and "does not run" in str(now()["attention"]), str(now()))
    said("start")
    time.sleep(8)
    check("started again, it does not answer twice", now()["running"] and len(answers()) == 1, said("status"))

    said("pause")
    new = r.variant("new", "9.1.0")
    before = now()["process"]
    told = r.install(new).stdout
    shutil.rmtree(new)
    check("an upgrade stops it for the moment, and has it go on", "9.1.0 is ready" in told and until(lambda: now()["running"], 20) and now()["process"] != before and now()["settings"]["paused"], told + str(now()))
    r.tool("digital-mind", "rollback")
    check("so does going back", now()["running"], str(now()))
    process = now()["process"]
    r.tool("digital-mind", "remove", "--yes")
    gone = until(lambda: not r.root.exists(), 30)
    listed = subprocess.run(["tasklist", "/FI", f"PID eq {process}", "/NH"] if WINDOWS else ["ps", "-p", str(process)] if shutil.which("ps") else ["ls", f"/proc/{process}"], capture_output=True, text=True, check=False).stdout
    check("and it ends when the software is removed", gone and "python" not in listed and str(process) not in listed, listed)


def carried(r, package):
    """A mind of the earlier release that is connected to a folder and at work there: upgraded while it runs, taken back, and brought forth again."""
    before = Rehearsal(package, r.folder / "before")
    before.root, before.home, before.environment = r.root, r.home, r.environment
    begin(before)
    place = r.folder / "Synchronised" / "Rowing"
    place.parent.mkdir()
    log = place / "Outbox" / "developments"

    def said(*words):
        return r.tool("abigail", "--mind", "personal", "exchange", *words).stdout

    def now():
        return json.loads(said("status", "--json"))["automatic"]

    def answers():
        return sorted(path.name for path in (place / "Outbox").iterdir() if path.suffix == ".md")

    def written():
        return {path.name: path.stat().st_mtime_ns for path in log.glob("developments-*")}

    said("connect", place)
    said("automatic", "on", "--host", "claude", "--sessions-a-day", "1")
    said("pause")
    words = "I measured the stern plank, and it is 14 millimetres."
    (place / "Inbox" / "talk.json").write_text(json.dumps({
        "format": "abigail.exchange/1", "kind": "conversation", "id": "talk-1", "source": {"platform": "ChatGPT"}, "participants": [{"id": "r", "name": "Rowan", "role": "human"}],
        "contributions": [{"by": "r", "kind": "transcript", "text": words}]}), encoding="utf-8")
    said("import")
    with r.server("personal") as server:
        part = server.call("abigail.exchange_next")
        server.call("abigail.retain", statement="The stern plank is 14 millimetres thick.", kind="observation", attribution="speaker", turn=part["turn"], quote=words,
                    pertinence={"consequentiality": "New planks have to match."})
        server.call("abigail.retain", statement="A plank of 14 millimetres is thinner than the stern needs.", kind="inference", attribution="self", turn=part["turn"], quote=words,
                    pertinence={"consequentiality": "New planks have to match."})
        server.call("abigail.exchange_next", done=part["turn"])
    kept = r.keep("personal", "The new planks are of oak.")["reference"][1]
    with r.server("personal") as server:
        done = server.call("abigail.task_suggest", what="Say how long the new planks last.", whom=["abigail"], evidence=[kept], because="They were asked about.", serves="Keep the boat afloat",
                           enough_when="The years are known.", found="Thirty years.", turn=r.message("personal", "How long do they last?", turn="last").split("pass turn '")[1].split("'")[0])
    r.tool("abigail", "--mind", "personal", "correct", kept, "The new planks are of pine.")
    said("resume")
    said("start")
    logs = tuple(map(int, before.version.split("."))) >= (0, 8, 0)  # what came of the work stands in the folder since 0.8.0
    check(f"{before.version} answers a conversation, and is at work", until(answers) and now()["running"] and (until((log / "index.json").is_file) if logs else not log.exists()), str(now()))
    settings, sent = now()["settings"], answers()

    r.tool("digital-mind", "upgrade", r.archive, "--no-path")
    there = until(lambda: (log / "index.json").is_file() and (log / "what-changed.md").read_text(encoding="utf-8"))
    check(f"after the upgrade to {r.version} it runs on, and what it had worked out before stands in the folder, without a host and without anybody asking",
          there and "thinner than the stern needs" in there and now()["running"] and not now()["sessions"] and BOAT not in there, str(there)[:900] + str(now()))
    waits = json.loads(r.tool("abigail", "--mind", "personal", "waiting", "--json").stdout)
    check("work that was finished, and rests on what was put otherwise since, waits to be looked at again", done["standing"] == "realised" and done["task"] in [row["name"] for row in waits["waiting"]] and "work" in waits["only_when_asked"], f"{done} {waits}"[:900])
    kept = {name: value for name, value in now()["settings"].items() if name in settings}
    check("with the settings as they were, no answer sent twice, and a guide that says where to look", kept == settings and answers() == sent and "what-changed.md" in (place / "START-HERE.md").read_text(encoding="utf-8"), f"{settings} {now()} {answers()}")
    first = written()
    r.tool("digital-mind", "rollback")
    time.sleep(8)
    check(f"{before.version} works on beside the log" + ("" if logs else " that it does not know"), now()["running"] and answers() == sent and written() == first and not now().get("problems"), str(now()))
    r.tool("digital-mind", "rollback")
    time.sleep(8)
    check("and forth again nothing is written anew", now()["running"] and answers() == sent and written() == first, str(now()))
    said("stop")


def earlier(r, package):
    """From the real earlier release to this one, and back, and forth again."""
    before = Rehearsal(package, r.folder / "before")
    before.root, before.home, before.environment = r.root, r.home, r.environment
    begin(before)
    done = r.tool("digital-mind", "upgrade", r.archive, "--no-path")
    check("the command that is replaced while it runs ends well", not done.stderr.strip(), done.stderr)
    now = status(r)
    check(f"{before.version} goes up to {r.version} with both minds", now["version"] == r.version and [row["memories"] for row in now["minds"]] == [1, 1] and not now["problems"], str(now))
    again, thought = r.keep("personal", "The stern was caulked on Monday."), think(r)
    r.tool("abigail", "--mind", "personal", "exchange", "connect", r.folder / "Synchronised")
    r.tool("abigail", "--mind", "personal", "exchange", "automatic", "on", "--host", "claude")
    r.tool("abigail", "--mind", "personal", "exchange", "pause")
    r.tool("abigail", "--mind", "personal", "exchange", "automatic", "--no-limits", "--tells", "nothing")
    r.tool("abigail", "--mind", "personal", "exchange", "start")
    back = r.tool("digital-mind", "rollback").stdout
    now = status(r)
    check(f"and back to {before.version}, with what was learned since", "reference" in again and now["version"] == before.version and now["minds"][0]["memories"] == 2 and not now["problems"], str(now))
    limits = [json.loads(r.tool("abigail", "--mind", "personal", "exchange", "status", "--json").stdout)["automatic"]["settings"].get(name) for name in ("sessions_a_day", "think_a_day")]
    check(f"{before.version} goes by numbers where there was no limit", limits in ([20, 0], [20, None]) if tuple(map(int, before.version.split("."))) < (0, 7, 1) else limits == [None, None], str(limits))
    # The earlier version does not know relationships, undertakings or judgements of what goes first. It has to work beside them, and leave them alone.
    beside = r.keep("personal", "The oars are new.")
    listed = r.tool("abigail", "--mind", "personal", "tasks").stdout
    check(f"{before.version} remembers, keeps and lists tasks beside what it does not know", "reference" in beside and "caulked" in r.message("personal", "Was the stern caulked?", session="back") and "whether the boat" in listed.lower() and r.held("personal") == 3, str(beside) + listed)
    r.tool("abigail", "--mind", "personal", "backup", r.folder / "from-before.tgz")
    r.tool("digital-mind", "rollback")
    now = status(r)
    held = json.loads(r.tool("abigail", "--mind", "personal", "exchange", "status", "--json").stdout)["automatic"]
    knows = tuple(map(int, before.version.split("."))) >= (0, 6, 0)  # what goes by itself came with 0.6.0
    check("what goes by itself stayed as it was set, and runs on only if both versions have it", held["settings"]["on"] and held["settings"]["paused"] and held["settings"]["tells"] == "nothing" and held["allowances"]["think_a_day"]["state"] == "no limit" and held["running"] is knows, back + str(held))
    r.tool("abigail", "--mind", "personal", "exchange", "stop")
    check("and forth again", now["version"] == r.version and now["minds"][0]["memories"] == 3 and BOAT in r.message("personal", "Is the boat wet?", session="forth"), str(now))
    after = thought_of(r, thought)
    check("with the relationships, the thinking and the judgements as they were", after == thought["seen"], f"{after}\n{thought['seen']}")
    (r.home / "minds" / "personal").rename(r.folder / "aside")  # a copy cannot stand beside the mind it is a copy of
    r.tool("abigail", "restore", r.folder / "from-before.tgz", "--as", "personal")
    check("a copy that the earlier version made holds them too", thought_of(r, thought) == thought["seen"], "")


def think(r) -> dict:
    """Something of everything that came with relationships: two things, a relationship and its revision, an undertaking left half done, and a judgement."""
    turn = r.message("personal", "What lets the water in?", turn="think").split("pass turn '")[1].split("'")[0]
    boat = json.loads(r.tool("abigail", "--mind", "personal", "semantics", "find", "boat leaks", "--json").stdout)["memories"][0]["key"]
    with r.server("personal") as server:
        kept = server.call("abigail.graph_keep", turn=turn, things=[{"as": "a", "name": "Rain", "description": "Water from above.", "because": "It came up.", "grounds": [boat]},
                                                                    {"as": "b", "name": "Leak", "description": "Water inside.", "because": "It came up.", "grounds": [boat]}],
                           relationships=[{"as": "r", "from": "a", "to": "b", "label": "causes", "meaning": "The rain runs in at the stern.", "because": "It leaks when it rains.", "carries": "to the second", "grounds": [boat]}])
        key = kept["keys"]["r"].partition("@")[0]
        server.call("abigail.graph_keep", turn=turn, relationships=[{"key": key, "label": "shows", "meaning": "The rain only shows where the stern is open.", "because": "It is dry under the cover.", "carries": "to the second", "grounds": [boat]}])
        one, other = (server.call("abigail.cognition_begin", turn=turn, process="research", matter=matter, because="It is open.", about=[boat]) for matter in ("Whether the boat is open at the stern", "Whether a cover would do"))
        server.call("abigail.cognition_advance", turn=turn, undertaking=one["id"], done=[{"step": "1", "found": "Nobody looked before."}])
        judged = server.call("abigail.task_prefer", first=other["task"], then=one["task"], because="It is nearly summer.", reasons=[{"tier": "situational", "weighs": "timeliness", "because": "The season begins."}], turn=turn)
        across = server.call("abigail.work_prefer", first=other["id"], then=one["id"], because="It is nearly summer.", reasons=[{"tier": "situational", "weighs": "timeliness", "because": "The season begins."}], turn=turn)
    check("things are related, thought through and put in an order", kept["status"] == "kept" and judged.get("next") == other["task"] and across.get("status") == "judged", str((kept, one, other, judged, across)))
    found = {"key": key, "undertaking": one["id"]}
    return found | {"seen": thought_of(r, found)}


def thought_of(r, thought) -> dict:
    with r.server("personal") as server:
        shown = server.call("abigail.graph_look", ref=thought["key"], history=True)
        doing = server.call("abigail.cognition_find", undertaking=thought["undertaking"])
        order, waits = server.call("abigail.task_order"), server.call("abigail.work_find", limit=20)
        counted = {row["unit"]: row["count"] for row in server.call("abigail.mind_describe")["measures"] if row["unit"] in ("things", "relationships", "cognitive undertakings")}
    return {"means": shown["means"], "history": [row["because"] for row in shown["history"]], "found": [row["found"] for row in doing["found"]], "next": [row["step"] for row in doing["next"]], "order": [[row["task"] for row in group] for group in order["groups"]], "waits": [row["name"] for row in waits["waiting"]], **counted}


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
    until(lambda: not r.root.exists(), 20)
    check("the software is gone, and the minds are not", not r.root.exists() and (r.home / "minds" / "work" / "log" / "records.jsonl").is_file(), str(list(r.root.rglob("*"))[:5] if r.root.exists() else ""))
    r.install(r.package)
    check("installed again, it finds them", r.held("personal") == 2 and r.held("work") == 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--part", choices=("failures", "life", "undone", "portable", "exchange", "alone", "found", "earlier", "carried"))
    parser.add_argument("--from", dest="earlier", type=Path, help="The package of the release before this one.")
    args = parser.parse_args()
    parts = {part.__name__: part for part in (failures, undone, life, portable, exchange, alone, found)}
    if args.earlier:
        parts |= {"earlier": lambda r: earlier(r, args.earlier.resolve()), "carried": lambda r: carried(r, args.earlier.resolve())}
    if args.part and args.part not in parts:
        parser.error("this part needs --from")
    for name, part in parts.items():
        if args.part in (None, name):
            began = time.monotonic()
            with tempfile.TemporaryDirectory(prefix="digital-mind-rehearsal-", ignore_cleanup_errors=True) as folder:
                part(Rehearsal(args.package.resolve(), Path(folder)))
            print(f"{name}: all of it, in {time.monotonic() - began:.0f} s", flush=True)


if __name__ == "__main__":
    main()
