# The integrated environment: ownership and composition

Status: architectural proposal, 2026-12-17. It answers the owner direction in
[`owner-integrated-environment.md`](owner-integrated-environment.md). Nothing here
is approved. The IOMR proposals named below carry it, unapproved.

## What is being composed

People and AI agents should reach one body of linguistic, semantic and research
knowledge through cooperating products. The biblical application is the first
use: open Scripture in English, select a word or a phrase, and follow it into the
original language, its grammar, its meanings and the research on it.

No product does all of that, and none should. Each keeps its own responsibility,
model, tests and releases. What is new is a way to install them together and to
move from what one product knows to what another knows.

## Who owns what

| Responsibility | Owner | Already there | Added by this direction |
|---|---|---|---|
| Installing, configuring and running the products together, profiles, updates that keep user data | **Noa** | Pinned stack, health checks, upgrade with backup | The integrated environment's intent, distribution profiles, the one-capability principle |
| Scripture, the linguistic atlas, translation editions, alignment, word and phrase exploration of the Bible, biblical research | **Ed** | Corpus, atlas, research exercises, parallels | English editions, many-to-many alignment, word and phrase exploration, contextual meaning for an occurrence |
| Identity, revision, typed assertions, traversal | **Tirzah** | Persistent identity, typed assertions with lifecycle, one-hop `traverse` | Bounded traversal across several hops that returns the path and the assertion behind each step |
| Meanings, definitions, revisions, semantic relationships, applicability | **Mahalath** | Entries, articulations, exact revisions, typed mappings with status | Exploring the dictionary on its own, the applicability of a meaning to an occurrence, an English dictionary as a separate instance |
| Capability description, discovery and access | **Keturah** | Manifest, cross-product registry, MCP projection and stdio server | A capability can declare which kinds of identity and relationship it takes and returns |
| Scrutiny of reasoning | **Milcah** | Examination, coherence, dissonance | Nothing new. A contested relationship is examined as any claim is |
| Process, model execution, traces | Deborah, Hoglah, Galeed | | Optional. Nothing in the integrated environment requires them |
| Governance | SCL | | Validates the proposals |
| General autonomous cognition | Abigail | | Not part of this environment, and not a dependency of Ed |

## Why Noa, and not a new product

The direction asks whether an independent composition layer is needed, and warns
against creating a product just for a common executable. Noa already is that
layer for the family's Linux stack. It pins versions, installs, configures,
checks health and upgrades with a backup, and it contains no product code. The
integrated environment extends that charter. It does not need a new product.

Two things pull against this, and are left as open questions:

- Noa's stack is Linux with MongoDB. Ed's Windows distribution is self-contained
  and keeps its corpus in SQLite through Tirzah's ledger. A Windows profile in Noa
  would be a second way of running the same products.
- Noa is maintained as a stack, not as an application. A graphical application
  needs a home for its own code. The proposal here is that the first biblical
  slice lives in Ed as an optional extra that the CLI never imports, because it
  shows Ed's knowledge. A general explorer of every product's knowledge would be a
  different, later decision.

## One capability, several interfaces

Every interface calls the same function. For the biblical application that
function lives in Ed, in one module, and returns one JSON-shaped result:

```
ed.explore.word(...)    ed.explore.phrase(...)    ed.explore.related(...)
        │
        ├── ed-witness explore …             (CLI, JSON out)
        ├── Keturah registry → MCP tools/call (agents)
        └── graphical slice                   (people; consumes the same calls)
```

The CLI is a thin adapter, as is the MCP handler and the window. None of them
computes evidence. A person selecting "created" in Gen 1:1 and an agent asking
for the same token receive the same result, and a test compares them.

Products do not import each other to compose. Ed already reads Tirzah's ledger
and Mahalath's lexicon through their libraries, which it declares. Keturah's
registry lists each product's own manifest. Noa installs them side by side.

## Identities

Existing identities are kept. New ones are added only where none exists.

| Thing | Identity | Owner | New? |
|---|---|---|---|
| Product, capability | model id, `product.capability` name | SCL, Keturah | no |
| Source edition and revision | `source:…`, source revision SHA-256 | Ed | no |
| Book, chapter, verse | `Book.c.v` (OSIS) | Ed | no |
| Original-language occurrence | `occ:<edition>:<id>` | Ed | no |
| Grammatical component | MACULA id (`o…`, `n…`) | witness, held by Ed | no |
| Lexical entity | `lex:<lang>:<number>` | Ed | no |
| Root | asserted only where a source states it | Ed | no root dataset is loaded yet |
| Expression | the pattern, or an exercise subject | Ed | no |
| Semantic identity and revision | Mahalath label, `mahalath:<label>:<revision>` | Mahalath | no |
| Translation edition | `edition:<code>` | Ed | **yes** |
| Translation revision | SHA-256 of the files read | Ed | **yes** |
| Translated token and span | `tok:<edition>:<token>`, a span is its first and last token | Ed | **yes** |
| Alignment | `align:<edition>:<source>:<group>` | Ed | **yes** |
| Research question, exercise, finding, decision | `exercise:…`, `decision:…` | Ed, Milcah | no |
| Process, trace | Deborah, Galeed | | no |

An identity is logical. Where the data is stored, and which file or database is
opened, is configuration. The same `occ:` id names the same word in the research
and the principal database. A Mahalath revision id names the same wording whether
the lexicon is files or a Tirzah ledger.

## Relationships

Every relationship that an exploration returns carries the same fields:

| Field | Meaning |
|---|---|
| `type` | from a closed list for each kind of exploration, such as `same_form`, `same_lexical_id`, `aligned_to`, `assigned_meaning`, `septuagint_parallel` |
| `from`, `to` | identities |
| `direct` | true when one stored record says it. False when it was reached through other steps, with `path` giving them |
| `basis` | the stored record, dataset or rule it comes from |
| `standing` | supplied, derived, perceived, examined, contested or unresolved |
| `revisions` | the source and semantic revisions it holds for |

A relationship being returned does not make it true. Contested and competing ones
are returned side by side. Nothing is scored by similarity. Traversal is bounded
in depth and page size, and nothing computes a closure over the whole corpus.

## English editions and alignment

The first edition is the Berean Standard Bible. Its text was dedicated to the
public domain on 30 April 2023. Clear Bible's manual alignments of it to the
MACULA Westminster Leningrad Codex and to the SBL Greek New Testament are CC BY 4.0
(`Clear-Bible/Alignments`, commit `c99bd0ae6946775f932517656308ca19fc706921`).
They give 270,398 Hebrew and 115,008 Greek alignment groups, most of them not one
to one, all marked manual.

That is a supplied foundation. Ed does not build an alignment by hand.

- Hebrew sources are MACULA ids, which Ed's component layer already ties to OSHB
  occurrences. The mapping is deterministic.
- Greek sources are SBLGNT words, and Ed's Greek text is Scrivener 1894. Words are
  matched within each verse by their letters. A word that differs is a named gap,
  never matched by position.
- The KJV is a candidate second edition. It is public domain in most countries,
  but in the United Kingdom it is under Crown letters patent, so it is not the
  first edition this product distributes. Young's Literal Translation, also in the
  same dataset, can show that a second edition needs no redesign.

An alignment says which English words were set for which original words. It never
says they mean the same.

## Distribution

The direction lists four profiles. They are kept as one installer with optional
parts, to avoid four products:

| Part | Required by |
|---|---|
| Ed with Tirzah, Mahalath and Milcah libraries | every profile |
| Keturah and its MCP server | agents |
| The graphical explorer | people, optional |
| Hoglah, Deborah, Galeed | optional; never required to explore |

Application files, source datasets, derived indexes, semantic knowledge, user
research and configuration are kept in separate places, so that updating the
application never touches research.

### Windows, as built now

Ed's CI builds two directories for Windows and runs both on a second Windows
machine with no Python on its path:

- **`ed-witness`.** The command line and the MCP server. It carries no Qt.
- **`ed-explorer`.** The graphical explorer. It carries PySide6 and the Hebrew font
  with its licence. A `--self-test` mode lets CI check it without a screen.

Both read the same corpus (SQLite through Tirzah's ledger) and the same Mahalath lexicon
folder, from paths given by `--path` and `--lexicon` or `ED_CORPUS` and `ED_LEXICON`.
Neither folder is inside a program directory. On 2026-12-17 the explorer built by CI
opened the full 14 GB corpus on a Windows host, on Windows' own display. The command
line had already passed case L there.

This is two unpacked directories, not an installer. Nothing is signed. The corpus is
not yet initialised or updated by the distribution itself (case V).

## Dissonance found

| Point | Pull | Proposed handling |
|---|---|---|
| Contextual applicability of a meaning | Ownership puts it in Mahalath. Today Ed stores which meaning each biblical occurrence has, in its own ledger, because the evidence is biblical | Mahalath defines what an applicability record is. Ed keeps biblical assignments as research records and exposes them. Open question in Mahalath's proposal |
| English dictionary | ADR-009 makes English a rendering language. The owner wants to explore English meaning too | A separate Mahalath instance for English, with its own identities and revisions, which never governs a biblical meaning. ADR-009 is reviewed, not reversed |
| Noa and Windows | Noa runs a Linux stack | Proposed: the Windows profile is Ed's two directories over SQLite, with no MongoDB and no service. Noa describes and checks it rather than building a second Windows stack. Still open: whether Noa's installer should carry them |
| A Greek text for alignment | The alignment is to SBLGNT, Ed's text is Scrivener | Matched by letters within a verse, with gaps named |
