---
title: "\"Hjemmel i\" in running text: how often it is the provision's own legal basis"
type: research
date: 2026-12-21
status: proposed
source: "the law graph built on 21 Dec 2026 from Lovdata's packs fetched that day (gjeldende-lover sha256 6ac0e724…, gjeldende-sentrale-forskrifter sha256 5d554d7c…); a sample of 80 edges labelled by the builder session (AI), not by a lawyer"
related:
  issues: [174]
  prs: []
---

# "Hjemmel i" in running text: how often it is the provision's own legal basis

Issue #174 asks for two things: measure how many of the HJEMLER edges read from the words "hjemmel i" in running text are a real legal basis, and decide how the project reads them. This note gives the measurement and the decision the code now follows.

## Conclusion

**About one in ten is the provision's own basis. Nine in ten are a mention.** In a random sample of 80 edges, 7 are the provision's own basis, 70 are a mention and 3 are unclear. In this sample every edge read from a law's text is a mention.

The reading the code follows: an edge read from running text is a type of its own. It is never counted or shown as "gitt med hjemmel her". The pages show it as "Nevner dette som hjemmel i teksten" and say that the program does not tell the two apart. Only a basis that a regulation's header names (`metadata basedOn`) is "issued under". The ontology already has this split (`ISSUED_UNDER` and `HJEMMEL_IN_TEXT` in `ogl_ontology.lawgraph.relation_of`). The pages and the screening count now follow it too.

Stricter patterns are not built. One in ten is too few to justify the work for now, and a regulation's own basis is already in its header. See "What a stricter pattern would find" below.

**Settled later the same day (issue #174):** the type is now in the graph itself. A text-read edge is `HJEMMEL_IN_TEXT` in the graph, the tables, the API and the export, and `HJEMLER` is only what a header states. The counts below are from before that, when both were `HJEMLER`. On the packs of 19 Dec 2026 the 24,287 became 22,541 `HJEMLER` and 1,746 `HJEMMEL_IN_TEXT`.

## What was counted

The law graph built from the packs of 21 Dec 2026 has 24,287 HJEMLER edges:

| Evidence | Edges |
| --- | ---: |
| `metadata basedOn` (the regulation's header) | 22,541 |
| `hjemmel i` (running text) | 1,746 |

All 1,746 text-read edges start at a section. None starts at a regulation's document node. 1,230 come from sections of regulations and 516 from sections of laws. They land on a section (915), an unplaced reference (413), a whole law (387) or a whole regulation (31).

The screening count `regulations_under` only ever counted edges that start at a regulation's document node, so the text-read edges did not reach it in this build. The step now also requires the header's evidence, and a build check holds it, so a later change in the parser cannot let them in.

The pages counted every HJEMLER edge as "gitt med hjemmel her": the section page (picture, first layer of the impact count, and the list), the second layer of that count, the document page's picture, and the lab's first layer. That is the error the issue found.

## The sample

80 text-read edges, drawn with a fixed seed (174) from the 1,746. For each, the sentence around the words "hjemmel i" in the source section was read, and the edge was labelled:

- **basis**: the sentence states the basis of the provision itself, or of what the provision itself does. Example: "Fastsatt med hjemmel i fagskoleloven § 16 og fagskoleforskriften § 7."
- **mention**: the sentence says what *something else* was made under: a decision, a fine, a register, a body, other regulations. Example: "Innkrevingsmyndigheten krever inn tvangsmulkt ilagt med hjemmel i alkoholloven …"
- **unclear**: the sentence is an own basis but the edge lands on a provision the sentence does not name, or it is not clearly a basis.

| | Basis | Mention | Unclear | All |
| --- | ---: | ---: | ---: | ---: |
| From a regulation | 7 | 51 | 3 | 61 |
| From a law | 0 | 19 | 0 | 19 |
| All | 7 | 70 | 3 | 80 |

The labels, with the reason for each, are in [`data/2026-12-21-hjemmel-i-sample.jsonl`](data/2026-12-21-hjemmel-i-sample.jsonl). They are one AI session's reading and have not been checked by a person who knows the field. A sample of 80 gives a rough share, not an exact one: the share of real bases among all 1,746 is likely between about 4 and 17 per cent.

The mentions fall into a few kinds that recur:

- penal and sanction clauses: "den som overtrer forskrift gitt med hjemmel i § …"
- appeal bodies: "klager over enkeltvedtak truffet med hjemmel i …"
- collection of fines and fees: "overtredelsesgebyr ilagt med hjemmel i …"
- registers, bodies and institutions "etablert" or "opprettet med hjemmel i …"
- transitional and repeal clauses about older regulations "gitt med hjemmel i" a former law
- the case QA found: an exemption that names a service "gitt med hjemmel i sosialtjenesteloven § 27"

## What a stricter pattern would find

A sentence that opens with "Med hjemmel i" or "Fastsatt med hjemmel i" is the most common shape of an own basis. In the whole build, 40 of the 735 sections with a text-read edge have such a sentence, giving 115 of the 1,746 edges. That pattern would still miss own bases written another way ("Opptakskravene i dette kapittel er fastsatt med hjemmel i …", "gjøres det med hjemmel i … følgende endringer"). It would also catch sections where the opening sentence is a basis but a later "hjemmel i" in the same section is a mention. If a stricter reading is wanted later, it should work per sentence, not per section, and be measured on a fresh labelled sample before anything is shown as "issued under".

## What this does not settle

- Whether a person who knows the field agrees with the labels.
- The 413 text-read edges that land on an unplaced reference, which no page shows as a link.
- HJEMLER edges from headers that are themselves wrong. This note did not look at them.

## How to repeat it

Build the graph with `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py` on the two packs. Take the `HJEMMEL_IN_TEXT` edges (before issue #174: the HJEMLER edges whose evidence is `hjemmel i`), shuffle them with `random.Random(174)` and take the first 80. Read the sentence around "hjemmel i" in the paragraphs of each source section. The packs change nightly, so a later run draws a different sample.
