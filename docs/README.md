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
```

Keep `docs/adr/` and `docs/lab/`. The folders `docs/design/`, `docs/research/`, `docs/contract/` and `docs/notes/` are part of the same convention. `docs/notes/` holds reference material and project knowledge bases.

These paths are not in this branch. They are named here so the index stays honest about them:

- `docs/adr/0001-national-core-vs-tenant-configuration.md` arrives with PR #22
- `docs/lab/public-services-lab-2026-12-18.md` and `docs/lab/results/` arrive with PR #21
- `docs/contract/CONTRACT.md` is planned by issue #3
- `docs/notes/project-knowledge-base.md` arrives with PR #24

Add an index row for a file when the pull request that introduces it merges. Do not copy the file in from that other pull request.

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

`docs/architecture.md`, this file, and `docs/INDEX.md` sit outside those folders. They are not given this front matter.

## Status

Status is one of `draft`, `proposed`, `accepted`, `superseded` or `rejected`.

New documents start as `draft` or `proposed`. Architecture decisions become ADRs. Designs and research stay proposals until experiments on real data support them.

Only Jan Eivind Danielsen marks a document `accepted`. Moving a document to `superseded` or `rejected` is also his decision. The docs lint checks that a status is one of the five words. It does not decide that a document is accepted.

## Documents and issues

Use a document for knowledge that should stay findable: a decision, a design, a research note, a lab report, a contract, or reference material and a project knowledge base under `notes/`. Use an issue for work someone owns, with acceptance criteria. The document's `related.issues` list points at that work. The issue does not have to be opened by the same change that files the document, and opening one still needs Jan's OK.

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

- front matter is present and valid on each convention document listed in `docs/INDEX.md`
- `type` and `status` are allowed, the folder matches `type`, and the index row carries the same type, status and date
- every convention document that has YAML front matter is listed in the index, and every index path exists
- relative links under `docs/` resolve to a file or a directory
- no file under `docs/` contains a private-canvas URL

External links are not fetched.

### Transition for pull requests #21 and #22

Two documents already written on open pull requests predate this convention.

- PR #22's ADR has no YAML front matter. Status and date sit in a metadata table at the top (`Status` Proposed, `Date` 2026-12-18).
- PR #21's lab report has no YAML front matter and no metadata table.

The lint enforces YAML front matter on files listed in `docs/INDEX.md`. A metadata table with a Status row is accepted in place of YAML, including after that file is indexed, and the index status has to match the table (`Proposed` in the table matches `proposed` in the index). A file in those folders that is not listed yet is not failed for missing front matter. Relative links and the private-page check still apply to it.

Requiring a metadata table on every file that lacks YAML would fail PR #21, because the lab report has neither. Leaving unindexed files out of the front-matter check is what lets both pull requests merge without a rewrite.

When those files are added to the index, the ADR is covered by its table. The lab report needs front matter or a metadata table at that point.

These stay human: a status change to `accepted` or `superseded` (Jan), turning a finding into an issue, judging whether a citation supports its claim, and confirming any GitHub post.
