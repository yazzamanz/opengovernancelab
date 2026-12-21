---
title: "Hand reading of passive duties the duty reader does not mark"
type: lab
date: 2026-12-21
status: proposed
related:
  issues: [254]
---

# Hand reading of passive duties (issue #254)

The failure battery's form `passive_duty` (`../run_failure_batteries.py duty-misses`) finds 7,600 sections in force that the duty reader does not mark and that hold "skal (det) … -es/-ast". This folder holds a hand reading of a sample of them and the rules tested against it. The note with the results is [docs/lab/2026-12-21-passive-duties-hand-reading.md](../../../../docs/lab/2026-12-21-passive-duties-hand-reading.md).

## The draw

`python core/ontology/lab/run_passive_duty_test.py draw GRAPH.json --out DIR` puts the 7,600 sections in three strata and takes them in the order of `sha256(salt + section id)`. Nobody picks.

| Stratum | What | Population | Read |
| --- | --- | --- | --- |
| `names_kommune` | the text has the letters `kommun` | 791 | 80 |
| `kommune_law_no_kommune_word` | no `kommun`, but the law has a section the reader marks | 1,056 | 50 |
| `other_law` | the rest | 5,753 | 40 |

After the rules below were written, the same command drew a holdout with a second salt, from the sections not yet read: 50 sections where a rule fires (of 155) and 30 `names_kommune` sections where none fires (of 601).

## The question

`passive_duty`: does a passive sentence in the section put a duty on a kommune, a fylkeskommune or one of their bodies, read with the law around it? `yes`, `no` or `unclear`. Unlike `duty_pattern_test/`, a duty on kommunestyret, barnevernstjenesten or "skolen" counts as the kommune's when the law makes that body the kommune's, and a passive with no agent counts when the chapter makes the kommune the acting authority. A power ("kan") is `no`. A kommune that is only heard, paid or named is `no`. `kommune_duty_in_other_form: true` marks a section whose passive is not the kommune's but where another sentence puts a duty on the kommune in a form the reader misses. `bearer` says on whom the passive duty falls.

## The files

- `sample.json`: the drawn ids, the pool sizes and the salts.
- `labels.json`: one label per drawn section, with a note. One AI reader (Claude Code, claude-opus-5-5); no lawyer has judged a section. `review_status: unreviewed`.
- `authority_map.json`: chapters where the kommune is the authority that acts, each with the section that says so. Used by rule R5 only.

## The rules

All rules look only at passive sentences that are not excluded. A sentence is excluded when it has "kan"/"kunne" before "skal" (a power), or names another agent ("av departementet", "av nemnda", "Kongen … kan").

| Rule | Fires when |
| --- | --- |
| R1 | the passive has the kommune or a kommune body as agent: "skal besørges av kommunen" |
| R2 | the section is in kommuneloven |
| R3 | the chapter title names a kommune (left out of the proposal: 6 of 14 right on the holdout) |
| R4 | the passive sentence names a kommune instrument: kommuneplan, "kommunens …" |
| R5 | the chapter is in `authority_map.json` |
| R6 | the section also has a kommune body as subject of "skal" (the battery's `kommune_body_as_subject`) |

`python core/ontology/lab/run_passive_duty_test.py count GRAPH.json --out DIR --report-requirements report_requirements.json` checks that the draw still gives these ids, and writes `passive_duty_test.json`. The rules are proposals for the builder. Nothing here changes the duty reader.

## Limits

- One AI reader, read once. A second reader on the same ids would give an agreement figure.
- The rules were written after reading the sample. The holdout is the fair test of precision; the in-sample figures flatter.
- The battery's passive form misses short verbs in -as ("skal vedtas", "skal tas"): 170 sections hold only such a passive and are in no stratum here.
