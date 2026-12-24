---
title: "References in current law to provisions that are gone: what the check finds, and what it does not say"
type: lab
date: 2026-12-23
status: proposed
source: "Lovdata's open packs gjeldende-lover, gjeldende-sentrale-forskrifter, lovtidend-avd1-2001-2025 and lovtidend-avd1-2026, fetched 23 December 2026"
related:
  issues: [554, 216, 119]
---

# References in current law to provisions that are gone

Issue #554 asks for a table of the sections that cite a repealed or missing provision, with evidence for each one called repealed. `ogl_publish.steps.outdatedreferences` makes the table `outdated_reference`; `python -m lovtidend repeals` makes the evidence for whole laws and regulations.

## The answer

The check follows 127,724 links in the text in force and gives 4,650 rows. For 3,218 the words explain it, and they are kept apart (`set_aside`). The rest are candidates, and nobody has reviewed them:

| Kind, not set aside | Laws | Central regulations |
|---|---|---|
| The cited law or regulation is repealed | 100 | 923 |
| The cited section or chapter is repealed | 60 | 138 |
| The cited document is not in the packs, and no repeal was found | 18 | 159 |
| The cited section is not found | 8 | not read |
| The cited ledd is not found | 6 | 20 |
| Together | 192 | 1,240 |

A row is one section and one provision it cites. A section that cites two sections of the same repealed law is two rows.

**These are not counts of faults.** Since 24 December 2026 the portal shows the rows as possible faults that anyone can check with proof (issue #559), and says that it does not know how many are right.

## Against the first test

The first test on the same day gave 177 candidates in laws and 993 in regulations. One AI session (Claude Opus 5.6) read all 177 and a random 110 of the 993, and judged 92 and 88 to be likely faults. The check, written in the same session afterwards, finds every one of those 180, and sets none aside. That shows that nothing was lost on the way. It does not measure precision: the reader and the writer are the same.

In laws the same reading judged 52 of the 177 to cite old law on purpose, 16 to be a wrong link or a name that fits today's act, and 17 unclear. The words around them do not show it, so they are rows with `set_aside` null here too.

## The evidence for a repeal

- **A section or chapter** is called repealed when it stands in the pack as "(Opphevet)". The evidence is the note Lovdata writes under it when the note names a repeal, else the heading. Some notes name only the changes before it; the hard check found them.
- **A law or regulation** is called repealed when an act in Norsk Lovtidend says it repeals it whole. The packs give 5,789 such statements. The session that wrote the rules read 50 drawn at random among the 2,020 documents called repealed, and all 50 say so.
- **A test that does not rest on reading:** 73 of the documents repealed are still in the pack of current law. An early version of the rules had 94. Those that were wrong repealed a part ("§ 12", "for så vidt gjelder …"), and the rules now leave such sentences out. Most of the 73 go on a date still ahead. Ten were repealed by an act already in force, and the sentences do repeal the whole; why the pack keeps them was not looked into. The check never calls a document repealed while it is in the pack.

## What it does not see

- A reference Lovdata has not linked, and one whose link goes to the wrong act.
- A reference that leads to a section that exists but now says something else. The bus belt regulation (2012-12-19-1342 § 4) is found because its link goes to the repealed act of 1998; had the link gone to the act of 2023, § 13-4 would have been there.
- Acts repealed before 2001: Lovtidend's packs begin then, and the row says `document_not_in_packs`.
- Sections not found in regulations. Most were group headings of the tax regulation.

## Next

The owner decided on 23 December 2026 not to wait for a lawyer: "anyone can join in the improvement and bughunt by uploading proof". So (issue #559):

1. The nightly build makes the table, and the page `#outdated-references` lists the rows with `set_aside` null.
2. Whoever knows a row sends a report with a source. When the source has been opened and says what the report says, a line goes into `core/publish/checks/outdated_references.jsonl`, and the row shows it.
3. A share of right rows can be given when the 100 rows drawn at random (`in_sample`) are all read. Reports alone cannot give it, since people report what looks wrong.
