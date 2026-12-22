# How the links from a guide's own text are judged

`ogl_publish.guidancecitations` reads the running text of a publisher's guidance document and links each citation it can read to a section of the build (issue #152). This folder holds the test of it, on Bufdir's documents of 22 December 2026. The reader, this question and the draw were committed before any drawn citation was judged.

## The draw

Every citation has an id: the document, the paragraph's place in it, the section it was linked to (or the reason it was not), and a running number. They are put in the order of `sha256("guidance-citation-test-1|" + id)` and taken from the top. Nobody picks. A link the document itself makes at Lovdata (`publisher_link`) is not drawn: it is the publisher's statement.

| Group | Drawn from | Number |
|---|---|---|
| `named` | links where the act's name stands beside the § | 60 |
| `carried` | links where a bare § takes the act named before it in the same paragraph | 50 |
| `explained` | links by a short name that the document itself explains | 30 |
| `not_linked` | citations that were not linked | 60 |

A group with fewer in it is taken whole. `sample.json` holds the ids. `python core/ontology/lab/run_guidance_citation_test.py draw GRAPH.json bufdir_documents.jsonl --out DIR` writes the paragraphs for the readers, in one order that does not name the group. The paragraphs are Bufdir's text and no licence for them is known, so they are not in this repository. The draw can only be made again from the same pages: the connector's cache, or the pages if Bufdir has not changed them.

## The question

`cites` is `yes` or `no`.

- **For a linked citation: do the words cite this section of this act?** `no` when they cite another act, another section or an earlier act with the same name, or cite nothing. A ledd, letter or number inside the section that the link leaves out is no fault.
- **For a citation that was not linked: do the words cite a section of an act that is in the data, so that a link was missed?** The act must be clear from the paragraph and the document's title. An act that is not among the current laws and central regulations is `no`, for example barnevernloven of 1992. When the paragraph does not show which act a bare § belongs to, the answer is `no`, with `why` set to `act_not_clear`.

`why` is a few words, and is required for `no` on a linked citation and for `yes` on one that was not linked.

Judge from the paragraph, the document's title and its date. The linked section's own title is shown to help. Do not look at how the other reader answered.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the reader.
- `labels.json`: a second reader's, a separate AI agent that got this question and the paragraphs. It is not the QA session. `counts.json` files its answers under `second_reader`.
- `counts.json`: the figures, with checksums of the draw and the labels.

Both readers are AI sessions. No lawyer has judged a citation. When the reader changes, raise `METHOD_VERSION` and follow the steps in `../duty_pattern_test/README.md`.
