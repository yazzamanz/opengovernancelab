# How the duty reader is judged

The reader in `ogl_ontology.duties` marks sections of law whose words put a duty on a kommune. This folder holds the test of it: which sections were drawn, how a reader judges one, and what each reader answered. The questions and the draw of the three sampled groups were committed before any section was judged. The citations from the KOSTRA guide and the mark `gives_a_right_without_a_duty_in_words` were added in the same commit as the builder's answers.

## The draw

Sections are put in the order of `sha256("duty-test-1|" + section id)` and taken from the top. Nobody picks.

| Group | Drawn from | Number |
|---|---|---|
| `marked` | every section the reader marks | 80 |
| `marked_nynorsk` | marked sections written in Nynorsk that are not in `marked` | 30 |
| `unmarked` | sections the reader does not mark, whose text has the letters `kommun` | 60 |
| `kostra_guide` | the sections of law that chapter 7 of the KOSTRA guide cites | all |

`sample.json` holds the section ids. `python core/ontology/lab/run_duty_pattern_test.py draw` writes the text of each section for the readers, into a folder outside the repository.

### The draw for version 2 (issue #254)

Version 2 marks every section version 1 marked, and more. The labels of the first `marked` group therefore still hold for that part. Two groups are new, in `sample_2.json`:

| Group | What it is | Number |
|---|---|---|
| `newly_marked` | every section version 2 marks and version 1 did not, not a draw | 98 |
| `unmarked_2` | sections version 2 does not mark that have the letters `kommun` or name a body the reader knows, in the order of `sha256("duty-test-2|" + section id)` | 60 |

## The two questions

**1. `duty`: does the section say that a kommune or fylkeskommune must do something?**

- `yes`: the text says the kommune or fylkeskommune must do, give, decide, pay or see to something. A ban ("kommunen skal ikke") is a duty too.
- `no`: the kommune may but need not ("kan"); or the duty is on someone else and the kommune is only named; or the words describe what applies to the kommune without telling it to act.
- A duty on a body or service of the kommune (kommunestyret, kommunedirektøren, barnevernstjenesten) is `yes`, whether or not the section says whose the body is. It is `no` where the law uses the same name for somebody else's body.

**This definition was widened with version 2.** Until then a duty on a body counted as `yes` only when the section itself said that body was the kommune's. The reader left out the same sections, so the test could not show that it missed them (failure mode F-08). `labels.json` and `labels_builder.json` were given under the narrow definition, and `labels_2*.json` under this one.

**2. `kind`, only when `duty` is `yes`: what is the duty?**

- `service`: to give, offer or pay for something to persons, households or businesses. A place, teaching, care, help, a benefit, transport, housing, guidance to a person.
- `authority`: to decide cases, approve, supervise, inspect, enforce, register or collect.
- `organisation`: about how the kommune runs itself or deals with other public bodies. Plans, councils, accounts, reports to the state, cooperation, internal control, staff, paying another public body.
- `other`: a duty that is none of these, including a ban.

When a section holds several duties, the label is the first that applies in the order service, authority, organisation, other.

## The files

- `labels_builder.json`: the builder session's answers.
- `labels.json`: the QA session's answers, read without the builder's.
- `labels_2_builder.json`: the builder session's answers for version 2. `labels_2.json`: a QA reader's, given without seeing the builder's, the change or the reader's output. The two differ on three sections, and neither's answers were changed. On veglova § 43 the builder had read the text cut short and was wrong.
- Each is `{section id: {"duty": "yes" or "no", "kind": … or null, "note": optional}}`.
- `gives_a_right_without_a_duty_in_words: true` may be added where the section gives a person a right ("har krav på", "har rett til") and puts no duty on a kommune in words. Such a section is `duty: no`. It is counted apart, because it is the kind of section a list of services needs and this reader cannot find.
- `counts.json`: one entry per version of the reader, with checksums of the draw and the labels it was counted from, and the headline figures.

All readers are AI sessions. No lawyer has judged a section.

## When the reader changes

A change to what the reader marks is a new `METHOD_VERSION`, and it comes in the same pull request as a new count (issue #259). `tests/test_labelled_counts.py` fails until then.

1. Raise `METHOD_VERSION` and commit the reader.
2. Run `draw` on a law graph, put the ids it prints into a new `sample_N.json` for version N, and commit the draw before anyone judges a section.
3. Two readers judge the sections, each without the other's answers, into `labels_N_builder.json` and `labels_N.json`. The files of earlier versions stay.
4. Run `count GRAPH.json --out DIR --record YYYY-MM-DD`, with the day the labels were read. It adds an entry to `counts.json`. The entries of earlier versions stay, so that old labels cannot stand in for new ones.
5. Change the figures the API and the documents state, and `MEASURED_VERSION` in `core/publish/ogl_publish/steps/duties.py`.

The rights reader does not follow this one's version. It was counted with the rule of version 1 and keeps it (`kommune_beside_duty_verb`). A change to that rule is a new version of both readers.

A reader whose rules are changed while `METHOD_VERSION` is left as it was fails in `tests/test_reader_rules.py`, that shared rule included. After step 1, run `python core/ontology/lab/reader_rules.py record subject_beside_duty_verb` (issue #289).

## What is counted

`python core/ontology/lab/run_duty_pattern_test.py count` writes `duty_pattern_test.json`:

- of marked sections, the share that put a duty on a kommune, and the share where that duty is a service
- of unmarked sections that name a kommune, the share that put a duty on a kommune all the same, and from it a rough count of the sections the reader misses
- the same for Nynorsk and Bokmål apart
- of the sections the KOSTRA guide cites, how many the reader marks
- how often the two readers agree

Each share has a range (Wilson, 95 per cent), because the samples are small.

## What the test cannot tell

- A section that gives a person a right and never names a kommune is in no group here. The KOSTRA guide's citations are the only check on those.
- The unmarked group is drawn on the letters `kommun`, which also stand in "kommunikasjon". Many drawn sections have nothing to do with a kommune. That makes the group a weaker test than its size suggests. It does not push the count of missed sections up or down.
- The author of version 2 read the 94 rows of the failure battery that have a body beside a verb of duty, and changed the reader until it left out the false ones. The share of `newly_marked` that is right is therefore not a test on unseen sections.
- The reader was written after its author had seen what an earlier version marked in six sections the project already uses. Those six are not in the count.
