# Windows research profile (candidate)

Noa's composition of the integrated biblical research environment for one Windows
machine (owner direction, first release §7). It holds no product function: every
capability is Ed's, with Tirzah, Mahalath, Milcah and Keturah inside Ed's executables.
No MongoDB, no Python installation, no server.

## Install

1. Have a release folder (built by `build_release.py`): the two application archives,
   the English index, the biblical lexicon, `release-manifest.json` and these scripts.
2. Have a corpus (`ed-corpus.sqlite`). It is large and is not in the release.
3. Run once, in PowerShell:

       powershell -ExecutionPolicy Bypass -File Install-EdResearch.ps1 -Release <release folder> -Corpus <path to ed-corpus.sqlite>

4. Start **Ed Explorer** from the Start menu. No paths or commands are typed again:
   Ed reads `%LOCALAPPDATA%\Ed\ed-config.json`, which the installer wrote.

## Where things are (`%LOCALAPPDATA%\EdResearch`)

| Folder | Holds | On update |
|---|---|---|
| `app\<version>`, `app\current` | the explorer and `ed-witness` (command line and MCP) | the new version is added beside; `current` switches only after its health check passes |
| `datasets` | replaceable datasets (the corpus is referenced where it already is) | kept |
| `indexes` | the English dictionary index, rebuilt from Open English WordNet | replaced only if the release's differs |
| `knowledge` | the biblical lexicon, which research changes | backed up, never replaced |
| `config` | installed manifest, release manifests, MCP client configuration, optional `examiners.json` | backed up |
| `research` | workspaces, notes, bookmarks, exercise exports | backed up, never replaced |
| `backups\<time>` | knowledge, research and config before each update | — |

## Check, update, roll back

    Test-EdResearch.ps1            # installed files, datasets, and ed-witness doctor; -Full re-hashes the corpus
    Update-EdResearch.ps1 -Release <new release folder>
    Update-EdResearch.ps1 -Rollback

An update refuses a release that no longer reads a data format in use (exit 3), and keeps the
current version if the new one's health check fails (exit 4). An interrupted install leaves the
current version in use; its partial folder is removed next time.

## Agents (MCP)

`config\mcp-client.json` names `app\current\ed-witness\ed-witness.exe mcp`. Add `--allow-research-writes`
to let an agent record research.

## Not yet

A corpus built on the machine from sources (the release references a verified corpus); a signed
installer; per-user Start-menu removal on uninstall.
