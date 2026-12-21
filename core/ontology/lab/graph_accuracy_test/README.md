# How the graph's accuracy is measured (issues #198 and #116)

Two questions, one for each value case:

1. **What refers to a section (UC1).** Of the references a reader finds to a section, how many does the graph have? Of the references the graph has, how many are right?
2. **What a service states as its legal basis (UC5).** Of the legal bases the services state, how many land on the right section?

This file was committed before the sample was drawn and before anything was counted. What was changed afterwards is listed at the end.

The way of measuring is taken from [regel-ide](https://github.com/FinnurO/regel-ide) (see `docs/research/2026-12-21-regel-ide-lessons-for-precision-and-services.md`): a figure is k of n from a stated sample, "unsure" is kept out of n and stated beside it, and every share has a Wilson 95 per cent interval.

## Who counts

An AI session reads the passages one by one and writes down its answer. No person and no lawyer has counted. Every row therefore has `review_status: unreviewed` and says who counted. A count by a person is still open in #116, and can use the same sample and the same sheet.

The reader is not given the graph's answer. `draw` and `sheet` do not open the graph. The answers are committed before `compare` is run for the first time, so the order can be read from the history.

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

None so far.
