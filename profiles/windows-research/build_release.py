"""Assemble a Windows research release folder and its manifest. Composition only.

    python build_release.py --out RELEASE --ed ~/domains/Ed --explorer-zip ed-explorer-windows-x64.zip \
        --witness-zip ed-witness-windows-x64.zip --ci-run 50262595736 \
        --english-index english-wordnet-2026.sqlite --lexicon Ed/research/biblical-lexicon

The release folder holds the two application archives, the replaceable datasets
that are small enough to ship (the English index, the biblical lexicon as a zip),
and ``release-manifest.json``: every file's SHA-256, the Ed commit and CI run that
built the applications, the supporting products' pins, the data formats this Ed
version reads, and each dataset's source and licence. The corpus is not shipped:
it is large, and the installer references an existing verified copy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_digest(root: Path) -> str:
    """A digest of every file's relative path and bytes, in order: equal trees, equal digest."""
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + bytes.fromhex(sha256(path)))
    return digest.hexdigest()


def pins(ed: Path) -> dict[str, str]:
    found = {}
    for line in (ed / "requirements" / "corpus.txt").read_text(encoding="utf-8").splitlines():
        match = re.match(r"(\w+) @ git\+(\S+)@([0-9a-f]{40})", line.strip())
        if match:
            found[match.group(1)] = {"repository": match.group(2), "commit": match.group(3)}
    return found


def formats(ed: Path) -> dict:
    code = "import json, sys; sys.path.insert(0, sys.argv[1]); from ed.formats import FORMATS, READS; print(json.dumps({'formats': FORMATS, 'reads': READS}))"
    return json.loads(subprocess.run([sys.executable, "-c", code, str(ed / "src")], check=True, capture_output=True, text=True).stdout)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--ed", required=True, help="The Ed checkout the applications were built from")
    parser.add_argument("--explorer-zip", required=True)
    parser.add_argument("--witness-zip", required=True)
    parser.add_argument("--ci-run", required=True)
    parser.add_argument("--commit", help="The Ed commit the archives were built from, when the checkout has moved on")
    parser.add_argument("--english-index", required=True)
    parser.add_argument("--lexicon", required=True)
    args = parser.parse_args()
    out, ed = Path(args.out), Path(args.ed)
    out.mkdir(parents=True, exist_ok=True)
    commit = args.commit or subprocess.run(["git", "-C", str(ed), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    version = f"{time.strftime('%Y%m%d')}-{commit[:7]}"
    files = {}
    for role, source in (("explorer", args.explorer_zip), ("witness", args.witness_zip), ("english_index", args.english_index)):
        target = out / Path(source).name
        shutil.copy2(source, target)
        files[role] = {"file": target.name, "sha256": sha256(target), "bytes": target.stat().st_size}
    lexicon = Path(args.lexicon)
    archive = out / "biblical-lexicon.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as handle:
        for path in sorted(p for p in lexicon.rglob("*") if p.is_file()):
            handle.write(path, path.relative_to(lexicon).as_posix())
    files["lexicon"] = {"file": archive.name, "sha256": sha256(archive), "bytes": archive.stat().st_size, "tree_sha256": tree_digest(lexicon)}
    index_meta = json.loads(subprocess.run(
        [sys.executable, "-c", "import json,sqlite3,sys; print(json.dumps(dict(sqlite3.connect(sys.argv[1]).execute('select key,value from meta').fetchall())))",
         args.english_index], check=True, capture_output=True, text=True).stdout)  # fmt: skip
    manifest = {
        "format": "noa-release/1",
        "profile": "windows-research",
        "version": version,
        "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ed": {"commit": commit, "ci_run": args.ci_run, "repository": "gellsmore-svg/Ed"},
        "supporting_products": pins(ed),
        **formats(ed),
        "files": files,
        "datasets": {
            "english_index": {"kind": "derived index", "source": f"Open English WordNet {index_meta.get('source_version')}",
                              "source_sha256": index_meta.get("source_sha256"), "license": index_meta.get("license"),
                              "attribution": index_meta.get("attribution"), "rebuild": "mahalath english build SOURCE english.sqlite"},
            "lexicon": {"kind": "semantic knowledge", "lexicon_id": json.loads((lexicon / "lexicon.json").read_text(encoding="utf-8")).get("lexicon_id"),
                        "note": "Research changes it; it is backed up before every update and never replaced by one."},
            "corpus": {"kind": "replaceable dataset", "shipped": False,
                       "note": "Large. The installer references an existing corpus and records its SHA-256; ed-witness doctor reports its layers and the command that renews any that is behind."},
        },  # fmt: skip
    }
    (out / "release-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    for name in ("Install-EdResearch.ps1", "Test-EdResearch.ps1", "Update-EdResearch.ps1", "EdResearch.psm1", "profile.json", "README.md"):
        shutil.copy2(Path(__file__).with_name(name), out / name)
    print(json.dumps({"release": str(out), "version": version, "files": {k: v["file"] for k, v in files.items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
