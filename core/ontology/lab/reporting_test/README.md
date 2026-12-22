# How the reporting reader is judged

The reader in `ogl_ontology.reporting` lists sections of laws and central regulations whose words make a kommune report, document or keep a register (issue #235). This folder holds the test of it.

**The order of work.** The reader, this question and the draw were committed and pushed in one commit, and the labels came in a later one. The history shows that order. What it cannot show is the builder's own account: the rules were written from the marked sentences in one half of the sections (`reporting-half-1` in the runner), and no output for the other half was looked at while they were written. The draw was run once before the commit, and only its ids and the size of its pools were looked at.

## The draw

Only sections in the half kept for the test are drawn. They are put in the order of `sha256("reporting-test-1|" + section id)` and taken from the top. Nobody picks.

| Group | Drawn from | At most |
|---|---|---|
| `report` | sections the reader marks with `report` | 40 |
| `document_or_register` | sections it marks with `document` or `register` only | 30 |
| `duty_not_marked` | sections a duty reader marks and this one does not, with a word of reporting, documents, notices or registers | 40 |
| `no_duty_marked` | sections no duty reader marks, with such a word, that name a kommune or a body of one | 40 |

`sample.json` holds the ids and the size of each pool. `python core/ontology/lab/run_reporting_test.py draw GRAPH.json --out DIR` writes the texts for the readers, in one order that does not show the group, and the ids by group to a file of their own; a reader opens only the first. Until QA's first round the command printed the ids by group too, so QA's own reader saw them on the screen; it labelled from the mixed file.

## The question

**Does the section itself put a duty on a kommune or fylkeskommune, or on a body or service of one, to report, to document or to keep a register?** `asks_for` is a list and can hold several, or none:

- `report`: to give a report, an annual report or statistics to anyone, or to give a state body data, information or a notice about something in the kommune or about what the kommune has done or decided.
- `document`: to write down what is done, assessed or decided, to keep records or an archive, or to be able to show that a requirement is met.
- `register`: to enter something in a register, a database or the matrikkel, or to keep a register, a journal or a list.

Not any of these: sending on an application, a complaint or a case for others to decide; telling the people a case is about; an answer or a statement in a hearing; making a plan, a budget or accounts; looking something up in a register; having an overview of something without a word about writing it down.

- A duty that names nobody counts when the section makes it plain that the kommune is the one ("Det skal føres journal" in a section about what barnevernstjenesten shall do).
- A duty that falls on everyone who does a thing, private or public, does not count unless the section names the kommune as one of them.
- A section that lets a ministry make rules about reporting does not count.
- Judge from the section and what the act is about. Do not look in other sections.

`recipients` is a list: `state` when a `report` or an entry in a `register` goes to a state body or into a register the state keeps, `own_council` when it goes to kommunestyret or fylkestinget. Empty when the section does not say, or when `asks_for` is empty.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the reader.
- `labels.json`: a second reader's, a separate AI agent that got this question and the texts, and was not told which sections the reader marks. It is not the QA session.
- `counts.json`: the figures, with checksums of the draw and the labels.

Both readers are AI sessions. No lawyer has judged a section. When the reader changes, raise `METHOD_VERSION` and follow the steps in `../duty_pattern_test/README.md`.
