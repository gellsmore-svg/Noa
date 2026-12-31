# Changelog

## [Unreleased]

### Added
- `distribution/`: a versioned package of the Digital Mind for Linux x64 and Windows x64, with a lock, a reproducible builder, a manifest
  with every revision and file hash, and a manager that installs, checks, upgrades, goes back and removes without touching a mind.
- `distribution/`: a package can be used from the unpacked folder, with its minds beside it (`digital-mind portable`).
- `distribution/`: an upgrade that fails after the switch goes back by itself, with the minds, and an interrupted one is ended by `digital-mind recover`.
- `distribution/`: a mind that takes conversations in by itself rests while the software is upgraded, taken back or removed, and goes on afterwards.
- `distribution/update.ps1`: one PowerShell command that upgrades an installed Digital Mind on Windows and has its exchange go by itself.

- `distribution/`: Digital Mind 0.7.0, with Abigail 0.7.0 and Noah 0.5.0. The rehearsal follows relationships, unfinished thinking and the order of tasks through an upgrade, a way back,
  a second upgrade and a copy made in between. It is built and not released.

- `distribution/`: Digital Mind 0.7.1, with Abigail 0.7.1 and Noah 0.5.1. The limits a day can each be off, a number, or none. The rehearsal checks that an earlier version still works with a mind that has none.
- `distribution/`: Digital Mind 0.8.0, with Abigail 0.8.0 and Noah 0.6.0. Conversations, tasks and thinking are chosen from one pool, by what is lost if each waits, and what Abigail finds is told where it is used.
  Another host goes on when one stalls or cannot be used. What comes of her work is one account, which `abigail exchange digest` shows here and `Outbox/developments` shows to any assistant that can read the folder.
  This holds what was developed as 0.7.2 and 0.7.3, which were not released. Two parts of the rehearsal are new: what Abigail works out alone is found in the folder, and a mind that is at work in a folder is upgraded, taken back and brought forth again.
- `distribution/`: Digital Mind 0.8.1, with Abigail 0.8.1 and Noah 0.6.0. It takes the place of 0.8.0, which was not released. Finished work is taken up again when something that it rests on has changed, once for each new reason
  and without going round in a circle. What a stop or an upgrade cut short is taken up again too. The rehearsal finds such work after an upgrade.
- `distribution/`: Digital Mind 0.8.2, with Abigail 0.8.2 and Noah 0.6.0. It takes the place of 0.8.1, which was not released. A task that has much to say is given in a length that every host shows whole, with each changed memory once,
  and with a way to read on. What no session could read before comes back once.
- `distribution/`: Digital Mind 0.8.3, with Abigail 0.8.3 and Noah 0.6.0. It takes the place of 0.8.2, which was not released. A conversation file may name Abigail among those who took part, and may use names such as "Sam (ChatGPT)".
  A refused file is not listed any more once a later one has brought all that it says. A conversation that may bring what other work waits for is read first.
- `distribution/`: Digital Mind 0.8.4, with Abigail 0.8.4 and Noah 0.6.0. A mind can be saved at one checkpoint, brought back unable to claim work, and handed to the installation that continues. An older backup still comes back. The way a mind is stored is unchanged.
- `distribution/`: Digital Mind 0.8.5, with Abigail 0.8.5 and Noah 0.6.0. An upgrade proceeds only when the pause is durably recorded and the worker is shown to have stopped. A failed or unknown restart leaves that pause in place. Recovery keeps the original pre-upgrade record. The way a mind is stored is unchanged.

### Fixed
- `distribution/`, on Windows: the process that takes conversations in by itself no longer grows with every session, and a look at what there is to do takes about 3 seconds where it took 19 on a mind with some hundred memories. Both came of Abigail.
- The public install test ran a Python that newer versions of pipx refuse, and the installer hid why. It uses the system's Python, and the reason is shown.
- MongoDB is published on 127.0.0.1.

### Changed
- **Migrated to the Cairn split.** `cairn-lang` became `deborah` (process
  language) + `huldah` (human-systems analysis) at Deborah v0.9.0.
  - `versions.lock` / `versions.git.lock` pin `deborah 0.9.0` and `huldah 0.1.0`
    in place of `cairn-lang 0.8.2`; both are family libraries in `FAMILY_LIBS`.
  - `install_cairn_app` split into `install_deborah_app` (the `deborah-serve`
    composer, `[web]`) and `install_huldah_app` (the 14 `huldah-*` analysis
    CLIs), over a shared `_install_family_app` helper.
  - Healthcheck now probes `deborah-validate`, `huldah-galeed-observe` and
    `huldah-agent-harness-plan`.
  - The live-observer workflow calls `huldah-*` and resolves overrides from
    `HULDAH_GALEED_OBSERVE` / `HULDAH_AGENT_HARNESS_PLAN`. The legacy `CAIRN_*`
    variables are still honoured for one deprecation cycle so an existing `.env`
    keeps working.
  - Live-observer **artifact names are unchanged** (`*-cairn-report.md`,
    `*-cairn-observations.jsonl`, `*-cairn-agent-harness.md`): they name the
    observation format, `live_observer_index.py` globs them, and renaming would
    orphan every artifact already published.

## [v0.1.18] - 2026-07-11

- Extended the public Keturah MCP smoke to ingest a Hanani article and execute
  `hanani.map_relations`, proving persisted relation output as well as tool
  discovery.

## [v0.1.17] - 2026-07-11

- Promoted the public Hanani lock to `0.8.0`, including Fable's
  `FR-ANALYSIS-01` semantic atom-relation mapping and its federated Keturah
  MCP tool.

## [v0.1.16] - 2026-07-11

- Extended the public `pipx` installer smoke test to verify Keturah's
  federated Tirzah and Hanani MCP tools after all runtime injections.

## [v0.1.15] - 2026-07-10

- Split public installation verification into its own parallel CI job, reducing
  the normal workflow-test feedback time while preserving both clean-install
  checks.

## [v0.1.14] - 2026-07-10

- Added a clean public `pipx` installer smoke test to CI, including the
  cross-tool Galeed, Tirzah, Hoglah, Milcah, and Hanani/Keturah injections.

## [v0.1.13] - 2026-07-10

- Added CI coverage that installs the entire `versions.git.lock` into a clean
  virtual environment and verifies family imports plus all public CLI entry
  points.

## [v0.1.12] - 2026-07-10

- Normalised public Git lock URLs to canonical `.git` references so pip resolves
  them as the same direct requirements declared by sibling packages.

## [v0.1.11] - 2026-07-10

- Promoted the fresh-machine lock to the independently verified public family
  releases: Tirzah `1.12.0`, Hoglah `0.9.0`, Hanani `0.7.0`, and Keturah
  `0.3.0`.
- The public runtime graph now uses explicit Git release dependencies rather
  than attempting to resolve internal family packages from PyPI.

## [v0.1.10] - 2026-07-10

- Added Hanani install health coverage and Keturah MCP injection for local
  Hanani pins.

## [v0.1.9] - 2026-07-10

- Added matching Cairn agent-harness links to live-observer issue drafts.
- Included the current local family lock update for Tirzah `1.12.0`, Keturah
  `0.3.0`, and Hanani `0.4.0`.

## [v0.1.8] - 2026-07-10

- Added matching Cairn agent-harness paths to the scheduled live-observer
  Markdown and JSON indexes.

## [v0.1.7] - 2026-07-10

- Added `cairn-agent-harness-plan` to the Noa health check so missing harness
  guidance support is visible before live-observer runs.

## [v0.1.6] - 2026-07-10

- Added a companion Cairn agent-harness plan to live-observer runs so each
  report carries consuming-agent guidance for deterministic Cairn tooling,
  HCI touchpoints, cognitive aesthetic, interface overhead, and
  probability/impact/confidence/evidence separation.

## [v0.1.5] - 2026-07-10

- Updated the Cairn pin to `cairn-lang@v0.8.2`, bringing consuming-agent prompts
  for HCI touchpoints, cognitive aesthetic, interface overhead, and
  probability/impact/confidence separation into fresh Noa installs.

## [v0.1.4] - 2026-07-10

- Updated integration documentation so completed Tirzah-Mahalath work is not
  presented as an open TODO.

## [v0.1.3] - 2026-07-10

- Added Dependabot checks for GitHub Actions workflow updates.

## [v0.1.2] - 2026-07-10

- Seeded the first public Discussions announcement for the `v0.1.1` baseline.
- Linked GitHub Discussions from the README and contribution guidance.

## [v0.1.1] - 2026-07-10

- Added README badges for CI, release, and license.
- Added public `CONTRIBUTING.md` and `SECURITY.md` guidance.
- Added GitHub issue templates for bug reports and feature requests, with
  privacy reminders for traces, prompts, generated reports, and `.env` values.
- Added a pull request template with boundary, privacy, and validation checks.
- Enabled GitHub Discussions for public design/process conversations.
- Replaced public commit pins with release tags across the sibling lockfile.
- Updated the public Cairn pin to `cairn-lang@v0.8.1`.
- Promoted the Cairn -> Deborah/Huldah split note to an approved pre-execution
  roadmap.

## [v0.1.0] - 2026-07-09

First public baseline for Noa, the runtime scaffold for the family AI stack.

- Made the repository public under Apache License 2.0.
- Added public-readiness checks for license presence, tracked generated/private
  files, personal path markers, stale private wording, and optional public
  git-ref reachability.
- Added CI coverage for public-readiness, installer/workflow tests, and the
  Codex review-gate workflow.
- Added a clean public `versions.git.lock` for fresh-machine installs.
- Published the `v0.1.0` GitHub release.
