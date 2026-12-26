# Building-permit checklists as an outside answer key (issues #215 and #198)

A checklist for building permits (byggesak) names, for each point a caseworker checks, the section it rests on. People at a public body made that link. This makes it an answer key our own programs had no part in.

This file was committed before any checklist was read. What was changed afterwards is listed at the end.

## Goals

1. An answer key of the form **checklist point → legal basis**, copied from a public body's own checklist, with the source on every row.
2. A figure for how much of that legal basis the law graph has, and how much our citation reader reads without help.
3. A plain statement of what the duty reader can and cannot be measured on with this key.

## Requirements for the key

| # | Requirement | Held by |
| --- | --- | --- |
| K-1 | Every row has the publisher, the address it was read from, the day it was read, the publisher's own id for the point, and its version or date when it states one | test |
| K-2 | The legal basis is kept exactly as the publisher writes it (`as_written`). Nothing is corrected or filled in | test |
| K-3 | What we read from those words (document, section, ledd, letter) stands in separate fields, marked `review_status: unreviewed` with `generated_by` | test |
| K-4 | A point with no legal basis stays in the key and is counted. It is never dropped | test |
| K-5 | All process categories the publisher has are read, or the missing ones are named | README |
| K-6 | The licence is recorded as the publisher states it. `verified` is false when none is found | test |
| K-7 | No person is named | test |
| K-8 | The key is never made to fit the graph. A slip in the source is listed, not mended | review |

**Coverage.** Goal: at least 200 different points with a section, from at least one national publisher, across all its process categories. Below 100 it is called a sample, not a key.

## What is measured

- **Sections in the graph.** Of the different sections the checklists cite, how many the graph has, in force.
- **Citation reader.** Of the points that cite a section, how many `resolve_legal_ref` reads in full, in part, or not at all from the publisher's words alone.
- **Reach.** Of the cited sections, how many can be reached in the graph from plan- og bygningsloven in one step, and in two.
- **Duty reader.** How many cited sections it marks. **This is not a recall figure:** most points check what the applicant must do, and the duty reader reads duties on a kommune. A recall figure needs the points sorted by who carries the duty, by a lawyer.

A share is k of n with a Wilson 95 per cent interval. Points that share a section are not independent, so sections are counted once and points are counted apart.

## The control

A second AI session, which is not given the first one's reading, reads the legal basis of a drawn sample from the same words. The draw is the first 60 points in the order of `sha256("building-checklists-1|" + id)`. Disagreements are listed. It is a check by an AI, not by a lawyer, and is recorded as such.

## Files

| File | What it holds |
| --- | --- |
| [`ogl_ontology/checklists/data/building_permits.json`](../../ogl_ontology/checklists/data/building_permits.json) | The key: 441 points with owner, id, name, theme, categories, last update and legal basis, word for word and with the publisher's link |
| Lines of kind `checklist_reading` in [`model_drafts.jsonl`](../../../publish/drafts/model_drafts.jsonl) | What each wording names: document, section or chapter, ledd. Read by an AI session, `unreviewed`. A pattern outside the project's own citation reader made the first draft, and the session then read every row. `ogl_ontology.checklists.readings_of` puts them together |
| `control.json` | The answers of the two control readers. AI, not lawyers |

`../run_building_checklists.py copy DIR` makes the file of points from the publisher's eight JSON files. `check GRAPH.json --out DIR` makes the figures. The results are in [docs/lab/2026-12-21-building-permit-checklists.md](../../../../docs/lab/2026-12-21-building-permit-checklists.md).

**Requirement K-5 is met:** all eight categories were read. **The licence is not known (K-6).** The guidance texts, outcome texts and rules in the source are therefore left out. The owner decided on 21 Dec 2026 that the lists can be reused and published. They may be shown on the portal, with DiBK named as the source. `verified` stays false until DiBK itself states a licence (AGENTS.md rule 6).

## Changes after the first commit

- The readings hold section and ledd. Letters, sentences and numbers in a list stay in `as_written` and are not checked by the script.
- On 24 December 2026 (issue #637) the points moved into the package `ogl_ontology.checklists`, byte for byte, and the readings into the file of drafts, since AI text reaches a build only through `--model-drafts`.
- The control became two readers. The second was asked whether the cited text fits the point. Both were asked which of the cited law sections put a duty on a kommune, so that the duty reader has something to be compared with.
- "Reach" is counted as a link between the section, or its document, and plan- og bygningsloven. The count in two steps was dropped: almost every document is reached in one.
- One reading is known to be doubtful and was not changed: "TEK17 § 7-2-1" is kept as a section of that number. The first control reader took it as § 7-2.
