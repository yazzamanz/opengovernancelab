# How the rights reader is judged

The reader in `ogl_ontology.duties.rights` marks sections of law whose words give someone a right, and calls a section a candidate when the law around it speaks of the kommune. This folder holds the test of it. The questions and the draw were committed before any section was judged.

## The draw

Sections are put in the order of `sha256("right-test-1|" + section id)` and taken from the top. Nobody picks.

| Group | Drawn from | Number |
|---|---|---|
| `candidates` | every candidate section | 80 |
| `rights_not_candidates` | sections with the words of a right, not only in a denial, that are not candidates | 50 |
| `neither` | sections that neither this reader nor the duty reader marks, in laws where the duty reader marks at least three sections | 40 |

Nine sections the author of the reader had seen before writing it are taken out before the draw. They are listed in `sample.json` under `seen_before`.

## The questions

**1. `right`: does the section give a person, a household or a business a right to get something?** `yes` or `no`. It is `no` when the words deny a right, only point to a right given elsewhere, give the right to a public body, or use "rett" for something else.

**2. `from_kommune`, only when `right` is `yes`: is a kommune or fylkeskommune the one that must give it?** `yes`, `no` or `unclear`. The reader may use the rest of the law to see who must give it, and says so in a note when the section alone does not tell.

**3. `kind`, only when `from_kommune` is `yes`:**

- `service`: a place, teaching, care, help, a benefit, transport, housing, guidance to a person.
- `procedure`: a right in how a case is handled. To complain, to be heard, to see papers, to take part, to choose, to get an answer in time.
- `other`: anything else.

When a section holds several, the label is the first that applies in the order service, procedure, other.

**4. `service_in_other_words: true`**, on any section, when it makes a kommune give persons something without the words of a right. It is what the `neither` group is drawn to find.

## The files

- `labels_builder.json`: the builder session's answers. `labels.json`: the QA session's, read without the builder's.
- Each is `{section id: {"right": …, "from_kommune": … or null, "kind": … or null, "service_in_other_words": optional, "note": optional}}`.
- `counts.json`: one entry per version of the reader, with checksums of the draw and the labels, and the headline figures.

Both readers are AI sessions. No lawyer has judged a section.

This reader uses the rule of version 1 of the duty reader (`kommune_beside_duty_verb`) and does not follow later versions. A new `METHOD_VERSION` here, or a change to that rule, needs a new count in the same pull request. The steps are in [`duty_pattern_test/README.md`](../duty_pattern_test/README.md), under "When the reader changes".

## What is counted

`python core/ontology/lab/run_right_pattern_test.py count GRAPH.json --out DIR` writes `right_pattern_test.json`: of candidates, the share that give a right, the share where a kommune must give it, and the share that are a service; of rights that are not candidates, the share where a kommune must give it all the same; of sections neither reader marks, the share that make a kommune give persons something; and how often the two readers agree. Each share has a range (Wilson, 95 per cent).

## A question the readers answered differently

Question 1 says `no` when a section "only points to a right given elsewhere". A section such as "Fylkeskommunen skal oppfylle retten til … for innsette i fengsel" points to a right given elsewhere and also says who must meet it. The builder answered `no` and set `service_in_other_words`. QA answered `yes`. The question does not settle it, and neither reader's answers were changed.

## What the test cannot tell

- Who must give what a right is to is often not in the section. A reader who does not know the law well may answer wrongly, and both readers here are AI sessions.
- The `neither` group is drawn only in laws where the duty reader marks at least three sections. A service in a law with fewer is in no group.
