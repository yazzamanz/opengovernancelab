# Documentation convention

How Open Governance Lab files knowledge in this repository.

Documents record knowledge. Issues record work: an owner and acceptance criteria. A document links the issues it relates to. Filing a document does not open an issue. Opening an issue still needs Jan Eivind Danielsen's OK.

## Folders

```
docs/
  README.md                     # this convention
  INDEX.md                      # path, type, status, date, related issues/PRs
  architecture.md               # living architecture note, already on main
  adr/                          # architecture decision records
  design/                       # designs
  research/                     # research notes
  lab/                          # lab reports
  contract/                     # data contract, planned by issue #3
  notes/                        # reference material and project knowledge bases
  adopt/                        # the guide for starting the project in another country
```

Keep `docs/adr/` and `docs/lab/`. The folders `docs/design/`, `docs/research/`, `docs/contract/` and `docs/notes/` are part of the same convention. `docs/notes/` holds reference material and project knowledge bases.

The pull request that adds a governed document also adds that document's row to `docs/INDEX.md`. The docs lint requires the row in that same pull request. A later pull request does not wait for another one to merge before listing its own file.

`docs/adr/0001-national-core-vs-tenant-configuration.md` and `docs/lab/public-services-lab-2026-12-18.md` are on main. `docs/contract/CONTRACT.md` is still planned by issue #3. The pull request that adds that file also adds its index row.

## Front matter

Every document filed in `adr/`, `design/`, `research/`, `lab/`, `contract/` or `notes/` starts with YAML front matter. `type` is the folder name.

```yaml
---
title: Service catalogue to law graph ontology mapping
type: design            # adr | design | research | lab | contract | notes
date: 2026-12-18
status: draft           # draft | proposed | accepted | superseded | rejected
source: voice discussion 18 Dec 2026
related:
  issues: [3, 4, 6, 8, 9, 19, 23]
  prs: [21, 22]
depends_on: "PR #21 final field set; Phase 1B regulations pack basedOn"
sources:
  - id: example
    url: https://example.org/spec
    kind: government    # independent | government | vendor | owner
---
```

`source` is plain text for where the document came from (a voice discussion, a chat). It is not a URL.

`docs/INDEX.md` lists each document: path, type, status, date, and related issues and pull requests. The status in the index is the status in the document.

`docs/architecture.md`, this file, `docs/INDEX.md` and the guide in `docs/adopt/` sit outside those folders. They are not given this front matter.

## Status

Status is one of `draft`, `proposed`, `accepted`, `superseded` or `rejected`.

New documents start as `draft` or `proposed`. Architecture decisions become ADRs. Designs and research stay proposals until experiments on real data support them.

Only Jan Eivind Danielsen marks a document `accepted`. Moving a document to `superseded` or `rejected` is also his decision. The docs lint checks that a status is one of the five words. It does not decide that a document is accepted.

## Documents and issues

Use a document for knowledge that should stay findable: a decision, a design, a research note, a lab report, a contract, or reference material and a project knowledge base under `notes/`. Use an issue for work someone owns, with acceptance criteria. The document's `related.issues` list points at that work. The issue does not have to be opened by the same change that files the document, and opening one still needs Jan's OK.

## What waits on the owner

An issue or pull request that waits on the owner's decision carries the label `owner-decision`, and a line in its body that says what it blocks, such as `Blocks: #12, #34`. `python scripts/owner_queue.py` reads them from GitHub and prints one ranked queue, with the date each was asked and how many were asked and answered per week. Take the label off when the owner has answered; the script then counts it answered. The page is not committed.

## Learnings

What the project has learned stands in [`learning/register.yaml`](learning/register.yaml), one entry each, with where it was learned and whether anything checks it: `running` names a test or a script that is run, `prose` means nothing checks it. `python scripts/learning_check.py` checks the register and prints the counts; the test suite runs it. A pull request that adds a check for a learning moves its entry to `running` in the same change.

## Citations

Every factual claim cites a `sources` entry. Each source is labelled with `kind`:

| kind | who |
| --- | --- |
| `independent` | an independent author, a research organisation, or an open-source project |
| `government` | a government, a public body, or an intergovernmental publisher (SEMIC, the EU, Digdir, KOOP, Flanders, RIA, and the same kind of body) |
| `vendor` | a vendor (LG Inform Plus is one) |
| `owner` | this repository's owner, or a figure that exists only as our own count or note |

Judging whether a citation actually supports the claim stays with the reviewer. The lint checks that a `kind`, when a `sources` list is present, is one of these four words.

## Private pages

Never link a private page. Write a chat or a voice discussion as plain text in `source`. Do not link a private Cursor canvas, or any other page that is not public.

The docs lint rejects a private-canvas URL anywhere under `docs/`: the text `cursor.com` immediately followed by `/canvas`.

## How a document is filed

1. Put the document in the folder for its type, on a branch.
2. Add a row to `docs/INDEX.md` with the same type, status and date.
3. Open a draft pull request.
4. QA reviews it.
5. Jan accepts the document. That is the only way the status becomes `accepted`.

## What the docs lint checks

[`scripts/docs_lint.py`](../scripts/docs_lint.py) runs from [`.github/workflows/docs-lint.yml`](../.github/workflows/docs-lint.yml) when files under `docs/` change (and when the linter itself changes).

It checks:

- every markdown file under `adr/`, `design/`, `research/`, `lab/`, `contract/` and `notes/`, including subfolders and any `.md` casing, has YAML front matter and an index row
- `type` and `status` are allowed, the folder matches `type`, and the index row carries the same type, status, date, and related issues and pull requests
- every index path exists
- relative links under `docs/` resolve to a file or a directory
- no file under `docs/` contains a private-canvas URL

External links are not fetched. A missing front matter block is an error even when the file is not in the index yet.

One narrow exception: only `docs/adr/0001-national-core-vs-tenant-configuration.md` may use a metadata table instead of YAML. The table is the first block after the title. The status cell is exactly one of `draft`, `proposed`, `accepted`, `superseded` or `rejected` (any capitalisation). It is not a sentence. The table has a Date row whose cell is exactly `YYYY-MM-DD`, and a Related row in the same shape as the index. The explanation sits below the table. A table on any other file is not accepted.

```markdown
# Decision title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #3; PRs #22 |

The decision is explained here, not inside the status cell.
```

These stay human: a status change to `accepted` or `superseded` (Jan), turning a finding into an issue, judging whether a citation supports its claim, and confirming any GitHub post.
