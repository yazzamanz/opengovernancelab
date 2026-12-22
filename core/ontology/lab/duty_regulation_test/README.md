# How the duty reader is judged on regulations

`ogl_ontology.duties.regulations` looks for the duty reader's words (version 2) in central regulations (issue #122). It marks 719 sections in 208 regulations of the packs of 19 December 2026. This folder holds the count of its hits and misses. The figures for laws, in `duty_pattern_test/`, say nothing about regulations and are not used for them.

## The draw

Sections are put in the order of `sha256("duty-regulation-test-1|" + section id)` and taken from the top. Nobody picks. A section is told by its id: two sections with the same number in one regulation are two sections.

| Group | Drawn from | Number |
|---|---|---|
| `marked` | every section the reader marks | 80 |
| `unmarked` | sections the reader does not mark, whose text has the letters `kommun` (not counting `kommunikasjon`) or names a body the reader knows | 80 |

`sample.json` holds the ids. `python core/ontology/lab/run_duty_regulation_test.py draw GRAPH.json --out DIR` writes the texts, mixed so that the order does not say which group a section is in.

## The question

The questions are those of `duty_pattern_test/README.md`, in the definition of version 2:

**1. `duty`: does the section say that a kommune or fylkeskommune must do something?**

- `yes`: the text says the kommune or fylkeskommune, or a body or service of one, must do, give, decide, pay or see to something. A ban is a duty too.
- `no`: it may but need not ("kan"); or the duty is on someone else and the kommune is only named; or the words describe what applies to the kommune without telling it to act.
- A passive that names nobody ("skal sendes") is `yes` only when the section itself makes clear that the kommune is the one who acts.

**2. `kind`, only when `duty` is `yes`:** `service`, `authority`, `organisation` or `other`, the first that applies in that order, as described there.

## The order of work

1. The reader was committed.
2. The draw and this question were committed. No drawn section had been judged.
3. Two readers judged the sections, each without the other's answers: the builder session, which wrote the reader (`labels_builder.json`), and a second AI session, which was given the question and the texts and not told which sections the reader marks (`labels.json`). The second reader was started by the builder and is not the project's QA session. `labelled_counts.py` files its answers under `qa`, its name for whoever reads second.
4. The reader was not changed afterwards.

No lawyer has judged a section.
