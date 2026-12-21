---
title: What regel-ide already does that we can learn from for #198 and #23
type: research
date: 2026-12-21
status: proposed
source: "a read of https://github.com/FinnurO/regel-ide at commit 1837e82 (19 Dec 2026); no code copied"
related:
  issues: [23, 116, 198, 201, 202]
  prs: []
sources:
  - id: regel-ide
    title: regel-ide (Regel-IDE), repository
    url: https://github.com/FinnurO/regel-ide
    kind: independent
    note: private initiative; the owner of this project and the author share their work
  - id: regel-ide-presisjon
    title: regel-ide, the precision register (data/fasit/PRESISJON.md)
    url: https://github.com/FinnurO/regel-ide/blob/main/data/fasit/PRESISJON.md
    kind: independent
  - id: regel-ide-katalog
    title: regel-ide, open service catalogue for families with a seriously ill child (CPSV-AP-NO 1.2, NLOD 2.0)
    url: https://finnuro.github.io/regel-ide/katalog/tjenester/
    kind: independent
  - id: regel-ide-eid
    title: regel-ide docs/35, lasting element identity across versions
    url: https://github.com/FinnurO/regel-ide/blob/main/docs/35-varig-elementidentitet-og-punkter.md
    kind: independent
---

# What regel-ide already does that we can learn from for #198 and #23

regel-ide is a Norwegian tool (.NET and Postgres) that goes from legal text to actors, competences, legal bases and services. The owner of this project and its author share what they build, and the owner asked us on 21 Dec 2026 to take inspiration from it. This note says what is worth taking, and where. Nothing here is built yet. Credit regel-ide wherever an idea from it is used.

## Conclusion

1. **#198 should reuse regel-ide's way of measuring precision** rather than invent one. It already does what #198 asks for.
2. **#23 can use regel-ide's open service catalogue as a second gold set**: 12 services with their legal basis down to the subsection, checked by a lawyer review.
3. **The temporal work in the law graph should read regel-ide docs/35** before it picks an identity scheme for sections across versions.
4. regel-ide does not cover UC2 (questions and answers, #201), UC4 (simplification proposals, #202), the "Foreslå" step, EUR-Lex links or SSB consequences. Those stay ours.

## 1. Measuring precision (#198, #116)

regel-ide keeps a register of every machine rule (pattern, AI suggestion, deterministic rule) with its measured precision, shown next to each machine-made item in the app, for example "0,91 (0,80–0,97), n=46, 2026-12-03". A rule without a measurement is shown as "ikke målt". What we can copy as method:

- **A figure is k of n from a stated sample.** Precision = right / (right + wrong). "Unsure" is kept out of the denominator and reported beside it.
- **Wilson 95 % interval** (z = 1.96) is always shown, so small samples read as small. This fits AGENTS.md rule 5 and the "small numbers included" line in #198.
- **The register is checked by a script** that fails if a figure does not follow from k and n.
- **A review of corrected suggestions is not a measurement.** Only a count made on what the app actually shows counts. A simulated effect never counts.
- **Lawyer rounds in two passes:** the reviewer judges first without the modeller's reasons; the modeller answers each objection; only real disagreement goes to the owner.

For #198 this means: write the protocol first, draw the sample with a fixed seed, count found-by-both / only-person / only-graph, and publish each figure as k/n with a Wilson interval and the date.

## 2. A second gold set for service-to-law links (#23)

The catalogue covers 12 rights for families with a seriously ill or disabled child (pleiepenger, opplæringspenger, omsorgsdager, hjelpestønad, grunnstønad, hjelpemidler, pasientreiser, avlastning, omsorgsstønad, BPA, barnekoordinator, individuell plan). It is published as CPSV-AP-NO 1.2 JSON-LD with a DCAT catalogue under NLOD 2.0.

Counted from the published file `nettside/katalog/tjenester/catalog-full.jsonld` at commit 1837e82 (the `eli:LegalResource` nodes under the services): 89 legal-basis links to 51 distinct addresses.

| Act or regulation | Links |
| --- | ---: |
| folketrygdloven (LOV-1997-02-28-19) | 52 |
| pasient- og brukerrettighetsloven (LOV-1999-07-02-63) | 16 |
| helse- og omsorgstjenesteloven (LOV-2011-06-24-30) | 7 |
| spesialisthelsetjenesteloven (LOV-1999-07-02-61) | 2 |
| forskrift 2015-06-25-793 | 7 |
| forskrift 2022-06-22-1110 | 3 |
| forskrift 1997-04-15-318 | 2 |

The source file behind it, `data/fasit/tjenester/sykt-barn.json`, lists 90 links in its `hjemler` fields, with other per-act counts; use the published catalogue, which is what a connector reads. Its precision register (`data/fasit/presisjon.json`, rule `tjenestefasit-sykt-barn`) records 103 of 111 statements right (0.93, Wilson 95 % 0.86–0.96) on 11 Dec 2026, from `data/fasit/tjenester/juristrunde/sykt-barn/runde2-utfordringer.json`.

For #23 it can be a second gold set beside the QA set of 130 services: the links are stated by a source, not inferred, so they test our resolver from a stated link to a canonical ELI section node. It also tests the path through regulations. The owner gave a standing yes on 21 Dec 2026 to openly available sources whose origin is stated, so it can be used with regel-ide named as the source.

## 3. Sections across versions

regel-ide found that a new consolidated version gives every element a new node id, so links stay on the old version. Its plan (docs/35) keeps a lasting element id (the eId) and flags a link "hjemmel endret" when the text under it changes. Phase 1C (amendment history) in #23 needs the same thing to flag services when a law changes.

## 4. Running an open model

regel-ide talks to any OpenAI-compatible endpoint. The provider and model are configuration only, and it has been run against open-weight models hosted in the EU. Every AI suggestion goes into a queue that a person approves or rejects, with the model version stored. This matches the softened rule 4 and is a pattern #201 and #202 can follow.
