# How the supervision reader is judged

The reader in `ogl_ontology.supervision` lists sections of law whose words give a state body supervision, or a sanction, that a kommune can meet (issue #234). This folder holds the test of it.

## In what order

By the builder's own account, the reader, this question and the draw were made before the drawn sections were judged. The history cannot prove it: all three came in one commit (`b12f642`), the builder's answers to the 146 sections were committed 71 seconds after it (`ef4bfcb`), and nothing in the repository says when they were written.

While writing the reader, the builder had seen most of the sections it marks as over a kommune, and the sections DFØ lists. For the builder, those are not a test on unseen sections.

## The draw

Sections are put in the order of `sha256("supervision-test-1|" + section id)` and taken from the top. Nobody picks.

| Group | Drawn from | Number |
|---|---|---|
| `over_a_kommune` | every section the reader marks as over a kommune | all |
| `law_supervision` | sections it marks only by general words, with a supervision | 25 |
| `law_sanction` | sections it marks only by general words, with a sanction and no supervision | 25 |
| `unmarked_kommune` | sections it does not mark that have a word of supervision, fine or order, and the word kommune | 40 |
| `unmarked_other` | the same without the word kommune | 30 |

`sample.json` holds the ids. `python core/ontology/lab/run_supervision_test.py draw GRAPH.json --out DIR` writes the texts for the readers, in one order that does not show the group.

## The question

**Does the section itself give a state body the power to supervise, or to use a sanction, and can a kommune or fylkeskommune be the one it falls on?** `kinds` is a list and can hold both, one or none:

- `kommuneplikt`: yes, and the power is over duties that law puts on kommuner or fylkeskommuner only (kommuneloven § 30-1).
- `aktorplikt`: yes, and the power is over duties that anyone who does the thing has, and a kommune plausibly does that thing: employs people, keeps records on persons, serves food, owns a building, a quay, a lift.
- An empty list: neither.

With an empty list, `why_not` says why: `no_power` (the section gives no such power: it only mentions one, says how it is used, gives it to a kommune, or is about something else) or `not_a_kommune` (it gives the power, and a kommune is not plausibly met by it).

- A sanction is an order to put something right, a coercive or other fine, or an administrative penalty. Criminal punishment, an appeal, and refusing or taking back a permit are not.
- A section that says who decides which body supervises counts as giving the power.
- "Tilsynsmyndigheten" counts as a state body unless the section says it is a kommune.
- Judge from the section and what the law is about. Do not look in other sections.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the reader.
- `labels.json`: a second reader's, a separate AI agent that got this question and the texts, and was not told which sections the reader marks. It is not the QA session. `counts.json` files its answers under `second_reader`.
- `dfo_2024_14_table_3.json`: the 23 laws DFØ lists, each with one section. The builder looked at these sections while writing the reader, so the number found is not a test on unseen sections.
- `counts.json`: the figures, with checksums of the draw and the labels.

Both readers are AI sessions. No lawyer has judged a section. When the reader changes, raise `METHOD_VERSION` and follow the steps in `../duty_pattern_test/README.md`.
