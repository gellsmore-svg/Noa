# The Digital Mind package

One download with [Abigail](https://github.com/gellsmore-svg/Abigail), Noah, their suppliers and a Python of their own, at exact revisions. It installs for one person, without an
administrator, Git, a repository or a network, and it keeps their minds apart from the software. [Getting started](package/GETTING-STARTED.md) is what that person reads.

The rest of Noa sets up services such as MongoDB and a job queue. A Digital Mind needs none of them, so the two are independent.

| | |
|---|---|
| [`components.json`](components.json) | The lock: a revision for each component, the Python for each platform with its SHA-256, and which data formats this version writes and reads |
| [`build.py`](build.py) | Builds the packages. It runs where every component can be read, the private ones too |
| [`package/`](package) | What goes into each package: the installer, the manager `digital-mind`, and the guide |
| [`rehearse.py`](rehearse.py) | Drives a built package through its whole life, on the machine it runs on |
| [`tests/`](tests) | The builder and manager with small stand-ins, for a machine that cannot read the private components |

## Build and release

```bash
python distribution/build.py --out DIR                       # fetches every component from GitHub, with the Git access you have
python distribution/build.py --out DIR --clones ~/domains    # or takes the same revisions from local clones
PYTHON distribution/rehearse.py DIR/digital-mind-VERSION-linux-x64.tar.gz
```

To make a new version, change the revisions and the version in `components.json`. The build stops if Abigail was tested with other suppliers, and if a component's source
seems to hold a credential, or a person's own folder or address. The same revisions give the same bytes.

**The packages hold private components. Do not attach them to a release of this repository, which is public.** They are released in `gellsmore-svg/Noah`, which is private.
Nothing here holds their source: only their names and revisions.

## What a package holds

`manifest.json` (`noa-distribution/1`) names every component's version and revision, the Python, the data formats, the optional parts, and the SHA-256 of every file. `install` and `status` check
all of them. That shows damage and change. It does not prove who made the package: compare the archive with `SHA256SUMS` from the release, over a connection you trust. Packages are not signed.

Every supplier is sealed with its revision and a digest of its source, which Abigail checks before it loads it. The components stay separate repositories, each developed and replaced on its own.

**Optional parts** are not in the package. Ed and its corpus are large and independent, so they are installed by themselves and connected to a mind with `abigail setup --ed PROGRAM --ed-corpus DATABASE`.

## What an upgrade does

1. Checks every file, the platform and the free space.
2. Begins a mind with the new version, uses it, and looks at it.
3. Saves every mind in `~/.abigail/backups`, opens a copy of each with the new version, and compares what it holds.
4. Puts the new version beside the old one, and switches one link.

A failure or an interruption before step 4 leaves the version in use as it was. `rollback` switches the link back. It refuses if the earlier version could not read what the
present one has written, and names the copies to restore. When a release changes how minds are stored, raise `data.writes`, and list in `data.reads` what it can still open.
