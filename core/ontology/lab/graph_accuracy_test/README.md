# How the graph's accuracy is measured (issues #198 and #116)

Two questions, one for each value case:

1. **What refers to a section (UC1).** Of the references a reader finds to a section, how many does the graph have? Of the references the graph has, how many are right?
2. **What a service states as its legal basis (UC5).** Of the legal bases the services state, how many land on the right section?

This file was written before the sample was drawn and before anything was counted, by the account of the session that counted (see "The order of work"). What was changed afterwards is listed at the end.

The way of measuring is taken from [regel-ide](https://github.com/FinnurO/regel-ide) (see `docs/research/2026-12-21-regel-ide-lessons-for-precision-and-services.md`): a figure is k of n from a stated sample, "unsure" is kept out of n and stated beside it, and every share has a Wilson 95 per cent interval.

## Who counts

An AI session reads the passages one by one and writes down its answer. No person and no lawyer has counted. Every row therefore has `review_status: unreviewed`, says who counted, and has `generated_by` with the agent, the model and the date. A count by a person is still open in #116, and can use the same sample and the same sheet.

The reader is not given the graph's answer. `draw` and `sheet` do not open the graph. The answers are written down before the graph's answer for the sample is looked up.

### The order of work

**This is the counting session's own account, and the history of this repository cannot prove it.** The session says that it wrote the rules first, then drew the sample, then wrote down the answers, and only then looked up the graph's answer for the sample. The commits were made in that order as the work went, within a quarter of an hour. They show the order of the commits. They do not show that no answer was made before the draw was committed, or what the session had seen when it wrote an answer.

What the session had seen before it wrote the rules, by the same account:

- **The graph:** it had built it, and had looked at the number of nodes and edges by type and at a few example edges, none of them to a section in the sample.
- **The form links:** it had fetched the portal's file, which holds where each link lands. It had seen totals from it: how many of the 2,202 links have a section read, how many land on a document in the packs, and how many may be a span. It had seen one row without the field for where it lands. That row is not in the sample, but it has the same reference as one that is, "§ 7-5-10 til § 7-5-12", and showed that the link had been read as § 7-5-12.
- **The word search:** in the same step as the rules were written, and before they were committed, it was tried on two sections of helse- og omsorgstjenesteloven, § 3-3 a and § 8-1. Neither is in the sample.

An independent second reading by another AI session (QA, 21 December 2026) came to the same answer for all 250 places. By its own account it had seen a few of the answers first.

## Part 1: what refers to a section

### The draw

The frame is every section of a law in Lovdata's pack of current laws that has a plain section number, that number only once in the law, and text. Acts whose title says that they amend, repeal or put into force other acts are left out, and so is the Nynorsk file of the Constitution.

Sections are put in the order of `sha256("graph-accuracy-1|" + law + "|" + anchor)` and taken from the top, at most one from each law. Nobody picks. For each, the net below is cast, and the section goes into a group by how many places the net brings up:

| Group | Places in the net | Number of sections |
|---|---|---|
| `few` | 1 to 9 | 5 |
| `some` | 10 to 39 | 4 |
| `many` | 40 to 150 | 3 |

A section with no place in the net, or with more than 150, is passed over and counted. A section whose group is full is passed over.

### The net

The reader cannot read 6,000 documents, so a word search brings up the places to read. It works on the packs' text and shares no code with the graph:

- in the section's own law: every place where the number stands after a section sign, alone, in a list, or inside a range;
- in another document: the same, when the document names the law (by its short title, its date and number, or a link) and either the same paragraph names the law, or "lov" stands close by, or Lovdata's own link goes to the section, or the document is an act that amends others;
- in a regulation's header: the legal basis it states.

A place is a section, or the header, or the part of a document that stands outside its sections. Several mentions in one place are one reference.

**What the net misses, the count misses.** A reference that names the law only by "the act mentioned above", or a section without a section sign, is not found.

### What is a reference

Counted (`yes`): the text of the place names the section by its number. A subsection, letter or sentence of it counts as the section. A list that has the number counts. A range that takes the section in counts, and has the mark `by_range`. An act that amends the section counts.

Not counted (`no`): the number belongs to another law or to the document itself; the law or a chapter is named as a whole; an earlier law of the same name; the section naming itself; a note about amendments; a footnote; a table of contents.

`unsure`: the reader cannot tell which law is meant. Kept out of every share.

### The comparison

A reference is a pair: the place, and the section it refers to. The graph's references to the section are read the same way, one for each place, whatever their type. They are sorted into found by both, only by the count, and only by the graph.

Every reference that only one side has is then read a second time, now knowing which side has it, and the reason is written down. The first count is not changed. For a reference only the graph has:

- `reader_missed`: the reference is there. The net or the reader missed it.
- `graph_wrong`: the place does not refer to the section.
- `outside`: the place names the section in a way this protocol does not count, for example in a footnote.

For a reference only the count has: `graph_missed`, or `reader_wrong`.

- **Precision** is right / (right + wrong), where right is found by both plus `reader_missed`, and wrong is `graph_wrong`.
- **Share found** is right / (right + `graph_missed`).

The figures before the second reading are published beside those after it.

## Part 2: stated legal bases of services

The frame is every legal basis stated by a form in Oppgaveregisteret, as the portal showed them on the day of the draw (`data/form_links.json`). They are put in the order of `sha256("graph-accuracy-1|" + link id)`, and the first 80 are taken.

The sheet holds what the register wrote: the form's name, the reference, the title, and the date code of the law. It does not hold what the graph made of it. The section number that the connector read is taken out of the address.

For each the reader writes:

- `stated`: `section` (one), `sections` (more than one), `document` (the law or regulation as a whole, or a chapter), or `unsure` (the text cannot be read as either, or the title and the date code name different laws);
- `document` and `numbers`: what is stated.

Whether the section exists is looked up in the pack's own markup, not in the graph. Then:

- `right`: lands on a section that is stated. If several are stated and it lands on one of them, it is right and also counted in `lands_on_one_of_several`.
- `wrong`: lands on a section that is not stated, or on another document.
- `missed`: a section is stated and exists in the packs, and the link does not land on a section.
- `right_document`: the law as a whole is stated, and the link lands on it.
- `not_in_the_packs`: what is stated is not in the packs, and the link lands on no section.

**Precision** is `right` / (`right` + links that land on a wrong section). **Share found** is `right` / (`right` + `wrong` + `missed`) among the links that state a section the packs have.

That a link lands on the stated section does not say that the section is the correct legal basis for the form. That is a legal judgement, and it is not measured.

## Limits

- The reader is an AI session, and the same project made the graph.
- References in one section are not independent of each other. The interval treats them as if they were, so the true uncertainty is wider than it says.
- The groups are not weighted. The figures are about the sample, not about all sections.
- Circulars, judgments, preparatory works and local regulations are in neither the graph nor the net.
- The figures belong to the packs, the graph and the day named in the files. A later build may be better or worse.

## Changes after the first commit

Before the count, after the draw:

- `sheet` reads the 12 drawn sections from `sample.json`. It first made the whole draw again, which took four minutes and gave the same sections.

After the count, when the graph had been opened:

- **A place in a document without sections.** For a document with no articles the graph makes sections from its parts, such as a chapter. The count calls the same text "outside its sections". `compare` treats the two as one place. This turned two differences, both in references to helseforetaksloven § 5, into references found by both.
- **A figure was added,** `uc5_whole_statement`: of the stated bases that name several sections, all in the packs, how many have a link to every one of them. The register's connector makes one link for each section, so a link that lands on one of several is not in itself incomplete. The figure takes the place of `lands_on_one_of_several`, which is not published.
- **The sheet cuts long places short.** It shows at most four passages for a place, and the reader first read three. The 12 places answered `no` that had more were read whole after the comparison. No answer changed.
- **One answer was corrected after QA's reading.** A form states "Lov om pensjonstrygd for sjømenn", paragraf 21, with the date code of an act of 2017 that only amended it. The title is the act of 1948, which is in the packs. By the rule for a title and a date code that name different laws, the answer is `unsure`. It first said that the act was not in the packs. No figure changed; one more link is now left out as unsure. Read as the act of 1948, the link would be `missed`, and the share found 52 of 56.
- **Three notes were made clearer after QA's reading.** Three remarks that name "helseregisterloven § 6" are read as the act of 2001. They do not say which act by date, and Lovdata's link goes to the act of 2014. The answer rests on what the remarks say and on when the regulations were made.
- No other answer in the count was changed.

## What was found

| Figure | k of n | Share | 95 per cent interval |
|---|---|---|---|
| UC1 precision | 53 of 57 | 0.93 | 0.83 to 0.97 |
| UC1 share found | 53 of 58 | 0.91 | 0.81 to 0.96 |
| UC5 precision | 52 of 52 | 1.00 | 0.93 to 1.00 |
| UC5 share found | 52 of 55 | 0.95 | 0.85 to 0.98 |
| UC5 every section of a statement | 20 of 22 | 0.91 | 0.72 to 0.98 |

The second reading changed none of them. Of the 58 references the count found, 34 are to one section, helseregisterloven § 6, and four of the twelve sections had none.

- **Four references the graph has are wrong.** Four of Stortinget's yearly tax resolutions name their own § 3-2, and Lovdata's link on those words goes to skatteloven § 3-2. The graph follows the link.
- **Five references are missing from the graph.** Four stand outside a regulation's sections, in the words of adoption or in the remarks, which the graph does not read. In the fifth, Lovdata's link on the words "§ 12-1" goes to another law.
- **Three stated bases stop at the document.** Two forms write "§ 8-16, 1-ledd", which the connector reads as section 1. One writes "9-3" without a section sign.
- **Two spans lose their middle.** "§ 7-5-10 til § 7-5-12" and "§ 7-10-34 til § 7-10-37" have a link to the first and the last section, and none to those between.

## What has changed since

The faults became issues #312, #313 and #314. The published figures are from before any of them was fixed.

- **#313.** A link whose words can as well mean the document's own section now carries `own_section_number`. The graph still follows it, and the four wrong references carry the mark.
- **#314.** The reader of forms now reads "§ 8-16, 1-ledd" as section 8-16, reads "9-3", and gives every section of a span a link. All five faults in part 2 were of these kinds.
- **#312 is mended in part.** The graph now reads Lovdata's links in the text outside a document's sections. Of the four references missed there it now has two: `forskrift:2001-12-21-1478` and `forskrift:2005-08-29-941`. The two that name helseregisterloven § 6 are still missing.

`compare` on a graph made with main at 6ef74be gives those two references in addition, and is otherwise the same for the whole sample.

The figures are not counted again on this sample. The code was corrected with these very cases in hand, so a better figure here would not show that it is better elsewhere. A new figure needs a new draw, with another salt.

## The files

- `sample.json`: what was drawn, and the checksums of the packs and of the form links.
- `count_sections.json`, `count_links.json`: the answers, one for each place and each link.
- `graph_answer.json`: what the graph had, written by `compare`.
- `second_reading.json`: the reason for every difference.

`python core/ontology/lab/run_graph_accuracy.py result --out graph_accuracy.json` puts them together. The nightly build runs it, and the portal shows the result at `#accuracy`.
