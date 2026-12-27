# The Digital Mind package

One download with [Abigail](https://github.com/gellsmore-svg/Abigail), Noah, their suppliers and a Python of their own, at exact revisions. It installs for one person, without an
administrator, Git, a repository or a network, and it keeps their minds apart from the software. [Getting started](package/GETTING-STARTED.md) is what that person reads.

The rest of Noa sets up services such as MongoDB and a job queue. A Digital Mind needs none of them, so the two are independent.

| | |
|---|---|
| [`components.json`](components.json) | The lock: a revision for each component, the Python for each platform with its SHA-256, and which data formats this version writes and reads |
| [`build.py`](build.py) | Builds the packages. It fetches every component at its locked revision |
| [`update.ps1`](update.ps1) | What a person on Windows runs to upgrade and start. It is published beside the packages, and finds the latest release |
| [`package/`](package) | What goes into each package: the installer, the manager `digital-mind`, and the guide |
| [`rehearse.py`](rehearse.py) | Drives a built package through its whole life, on the machine it runs on |
| [`tests/`](tests) | The builder and manager with small stand-ins, which need no component at all |

## Build and release

```bash
python distribution/build.py --out DIR                       # fetches every component from GitHub, with the Git access you have
python distribution/build.py --out DIR --clones ~/domains    # or takes the same revisions from local clones
PYTHON distribution/rehearse.py DIR/digital-mind-VERSION-linux-x64.tar.gz --from EARLIER/digital-mind-VERSION-linux-x64.tar.gz
```

To make a new version, change the revisions and the version in `components.json`. The build stops if Abigail was tested with other suppliers, and if a component's source
seems to hold a credential, or a person's own folder or address. The same revisions give the same bytes.

The packages are released in [Noah](https://github.com/gellsmore-svg/Noah/releases).
Nothing here holds their source: only their names and revisions.

## What a package holds

`manifest.json` (`noa-distribution/1`) names every component's version and revision, the Python, the data formats, the optional parts, and the SHA-256 of every file. `install` and `status` check
all of them. That shows damage and change. It does not prove who made the package: compare the archive with `SHA256SUMS` from the release, over a connection you trust. Packages are not signed.

Every supplier is sealed with its revision and a digest of its source, which Abigail checks before it loads it. The components stay separate repositories, each developed and replaced on its own.

**Optional parts** are not in the package. Ed and its corpus are large and independent, so they are installed by themselves and connected to a mind with `abigail setup --ed PROGRAM --ed-corpus DATABASE`.

## Without installing

The commands `abigail`, `noah` and `digital-mind` in an unpacked package run from there. `digital-mind portable` checks the package and makes `digital-mind-data` beside it. While that folder is there, and `ABIGAIL_HOME`
is not set, every command of every version beside it keeps its minds there. The installed software never looks for it.

## What an upgrade does

1. Checks every file, the platform and the free space.
2. Begins a mind with the new version, uses it, and looks at it.
3. Saves every mind in `~/.abigail/backups`, opens a copy of each with the new version, and compares what it holds.
4. Puts the new version beside the old one, writes down what it is about to do, and switches one link.
5. Makes each real mind ready, reads it again, and compares what it holds.

A failure or an interruption before step 4 leaves the version in use as it was. If step 5 fails, the link goes back and the earlier version is made ready again. A mind that it can no longer read is brought
back from its copy, and what stood in its place is kept in `~/.abigail/set-aside`. The command then ends with an error, and says all this. After an interruption in step 4 or 5, `digital-mind recover`, or the
next upgrade, finishes the switch or undoes it. A first installation has nothing to go back to: it stays, says which mind is not ready, and names the copy.

A mind that takes conversations in by itself is stopped before all this and started again after it, whichever version is then in use. `remove` stops it, and takes away what starts it at sign-in.

`rollback` does steps 3 to 5 with the earlier version, and comes back if that fails. It refuses if the earlier version could not read what the
present one has written, and names the copies to restore. When a release changes how minds are stored, raise `data.writes`, and list in `data.reads` what it can still open.
