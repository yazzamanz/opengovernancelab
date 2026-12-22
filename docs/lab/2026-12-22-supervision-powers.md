---
title: "State supervision and sanctions a kommune can meet: what a reader of the law text finds, with hits and misses"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open pack gjeldende-lover of 19 December 2026 (sha256 6ac0e724…, NLOD 2.0); DFØ 2024:14 table 3 as listed in a comment on issue #234"
related:
  issues: [234, 122]
  prs: []
---

# State supervision and sanctions a kommune can meet

Issue #234 asks for a list of every provision that gives the state supervision of a kommune's duties, and every sanction. This is the first slice: laws only, read by a program, unreviewed.

## The answer

| | Rows | Checked by two AI readers |
|---|---|---|
| Supervision, the words name a kommune | 22 | right in all 22 |
| Sanction, the words name a kommune | 4 | right in all 4 |
| Supervision, general words | 56 | 9 and 11 of 25 drawn can fall on a kommune |
| Sanction, general words | 135 | 13 and 15 of 25 drawn can fall on a kommune |

1. **The list that names kommuner can be used as a draft.** It holds 26 sections. Of 70 drawn sections that have a word of supervision, fine or order and are not marked, none gives a power over duties only kommuner have.
2. **Sanctions that name a kommune are few.** The four are kommuneloven § 30-4, barnevernsloven § 17-6 and opplæringslova §§ 12-6 and 12-8.
3. **The list with general words is weak both ways.** About half of its rows concern others, and it lacks sections: 7 of the 70 drawn unmarked sections give a power a kommune can meet as an actor. It is not a count of *aktørplikter*.

## Against DFØ's table

DFØ 2024:14 table 3 names one section in each of 23 laws. The reader finds that section in 21. In el-tilsynsloven it finds § 3 and not § 5. In helseberedskapsloven it finds nothing: § 2-1 says that whoever supervises an activity shall supervise its preparedness too, and names no body. The writer looked at these sections while making the reader, so this is not a test on unseen sections.

The reader also finds supervision that names a kommune in laws that are not in DFØ's table: kommuneloven § 30-2, tannhelsetjenesteloven § 6-2, privatskolelova § 7-2, næringsberedskapsloven § 12 and helsetilsynsloven § 4.

## Known faults

- Matsvinnloven §§ 9 and 12 are marked by their general words, and a later paragraph says that they do not hold for kommuner. The reader looks at one sentence at a time.
- Folkehelseloven § 32 is marked `aktorplikt` and is about the kommuner's own duties: the kind is a guess from the words.
- Laws that are passed and not in force are in the pack; the build's note `supervision.in_laws_not_in_force` names their rows.

## Not done

- Regulations, and the state's appeal bodies, which the comments on the issue ask for.
- A field for the national authority and for who carries out the supervision. The body stands in the words of each row.
- A view on the portal. The rows are in the API and in the open files.
- No lawyer has judged a section. DFØ's report was not read again here.

The question, the draw and both readers' answers are in `core/ontology/lab/supervision_test/`.
