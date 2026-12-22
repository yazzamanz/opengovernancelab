# How the duty reader is judged on regulations

`ogl_ontology.duties.regulations` looks for the duty reader's words (version 2) in central regulations (issue #122). It marks 719 sections in 208 regulations of the packs of 19 December 2026. This folder holds the count of its hits and misses. The figures for laws, in `duty_pattern_test/`, say nothing about regulations and are not used for them.

## The draw

Sections are put in the order of `sha256("duty-regulation-test-1|" + section id)` and taken from the top. Nobody picks. A section is told by its id: two sections with the same number in one regulation are two sections.

| Group | Drawn from | Number |
|---|---|---|
| `marked` | every section the reader marks | 80 |
| `unmarked` | sections the reader does not mark, whose text has the letters `kommun` (not counting `kommunikasjon`) or names a body the reader knows | 80 |

`sample.json` holds the ids by group, so whoever opens it sees which sections the reader marks. `python core/ontology/lab/run_duty_regulation_test.py draw GRAPH.json --out DIR` writes the texts, mixed so that the order does not say which group a section is in. A blind reading rests on being given that file alone.

## The question

The questions are those of `duty_pattern_test/README.md`, in the definition of version 2:

**1. `duty`: does the section say that a kommune or fylkeskommune must do something?**

- `yes`: the text says the kommune or fylkeskommune, or a body or service of one, must do, give, decide, pay or see to something. A ban is a duty too.
- `no`: it may but need not ("kan"); or the duty is on someone else and the kommune is only named; or the words describe what applies to the kommune without telling it to act.
- A passive that names nobody ("skal sendes") is `yes` only when the section itself makes clear that the kommune is the one who acts.

**2. `kind`, only when `duty` is `yes`:** `service`, `authority`, `organisation` or `other`, the first that applies in that order, as described there.

Three things the question leaves open, and how both readers answered them. A later count should say the same or say that it differs:

- **The present tense for an assigned task** ("Kommunen gir tillatelse", "Kommunen behandler søknader", "Fylkeskommunen avgjør klage") is `yes`. A reader who calls it `no` finds fewer missed sections.
- **"Har ansvaret for" and "er ansvarlig for"** are `yes`.
- **A duty that holds only when the kommune has chosen something** ("Vedtar kommunen forskrift …, skal forskriften …") is `yes`. A requirement that is only a condition for an exemption was read differently by the two.

## Who read, and in what order

By the builder's own account, the reader was committed, then the draw and the question, and the drawn sections were judged after that. The history cannot show it: the builder's 160 answers were committed 73 seconds after the draw, and nothing in the repository says when they were written.

Before the reader was committed, the builder had run it on the packs and seen the counts, the titles of the regulations with most marks and a few marked sentences. No word was added or taken out because of that: the words are those of version 2 for laws, and `reader_rules.json` holds them to that version. Which regulations are left out for only changing other rules was set after seeing their titles.

- `labels_builder.json`: the builder session, which set the reader up for regulations.
- `labels.json`: a second AI session, which was given the question and the texts, and not the builder's answers or which sections are marked. The second reader was started by the builder and is not the project's QA session. `labelled_counts.py` files its answers under `qa`, its name for whoever reads second.

No lawyer has judged a section.
