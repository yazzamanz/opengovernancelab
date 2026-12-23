---
title: "The 40 requirements in KS/Menon 143/2026 as an outside test set: how many the law graph finds"
type: lab
date: 2026-12-21
status: proposed
source: "Menon Economics, rapport 143/2026, Godt begrunnet, hver for seg, for KS; Lovdata's packs of current laws and central regulations of 19 Dec 2026"
related:
  issues: [116, 122, 152, 198, 214, 216, 232, 253, 254, 255, 319]
  prs: [239, 282, 285]
sources:
  - id: menon-143-2026
    url: https://www.ks.no/contentassets/72f2d3a7ca674a9bb507f6951b67369a/Menon-rapport-143-2026-Godt-begrunnet-hver-for-seg.pdf
    kind: independent
  - id: lovdata-packs
    url: https://api.lovdata.no/v1/publicData/list
    kind: government
---

# The 40 requirements in KS/Menon 143/2026 as an outside test set

**The graph finds 16 of the 40 requirements in full. It finds 5 in part. For 7 it has the law, but the report gives no section. It finds nothing for 12.**

An AI session copied the rows from the report and read them into sections. No person has checked them (`review_status: unreviewed`). The counts are made by a script and hold no score from a model.

## Sources

| Source | Publisher | Address | Licence |
| --- | --- | --- | --- |
| Report 143/2026, *Godt begrunnet, hver for seg* (sha256 `144f6837…2081`) | KS; written by Menon Economics | the PDF at ks.no, in the front matter | None stated in the report. We quote only the name and legal basis of each measure, with the page |
| Current laws (sha256 `6ac0e724…64c3`) and central regulations (sha256 `5d554d7c…471a`) | Lovdata | api.lovdata.no, open packs | NLOD 2.0 |
| Comments to sections, read 21 Dec 2026 | Helsedirektoratet | www.helsedirektoratet.no/rundskriv | NLOD for its open data; not marked verified for these pages |

## What was counted

`core/ontology/lab/report_requirements/menon2026_requirements.json` holds all 40 measures of table 2-4 (p. 14), each with the words of its legal basis in appendix C (pp. 52–55). For the 13 candidates it also holds where table 3-6 (pp. 21–22) places the requirement. All 53 bases were compared with the words in the PDF's own table columns.

The groups are set by rule in `run_menon_requirements.py`:

| Group | Rule | Requirements | Numbers |
| --- | --- | --- | --- |
| Found | Every part of the basis is a section or chapter, and the graph has each one, down to the ledd or letter cited | **16** | 1, 2, 4–11, 13, 16, 17, 19, 21, 33 |
| Found in part | A section is found, and another part of the basis is not in the graph | **5** | 3, 24, 28, 31, 32 |
| Law only | The basis names a law or regulation the graph has, and describes the rule without a section | **7** | 12, 14, 15, 18, 20, 35, 39 |
| Not found | The graph has nothing the basis names | **12** | 22, 23, 25–27, 29, 30, 34, 36–38, 40 |

By where the report places the requirement:

| Placed in | Found | In part | Law only | Not found | Sum |
| --- | --- | --- | --- | --- | --- |
| Law | 13 | 1 | 4 | 0 | 18 |
| Regulation | 2 | 0 | 1 | 1 | 4 |
| Circular or interpretation | 1 | 4 | 0 | 6 | 11 |
| Grant terms | 0 | 0 | 1 | 1 | 2 |
| Agreement | 0 | 0 | 0 | 3 | 3 |
| Practice | 0 | 0 | 1 | 0 | 1 |
| Unclear | 0 | 0 | 0 | 1 | 1 |

## Why the rest are missed

- **No cited section is missing.** The bases name 36 sections and chapters, counting repeats, and the graph has all 36.
- **The source is not a law or regulation (15 requirements).** The basis is, in whole or part, a circular (R-35 alone is behind six), an interpretive statement, a guide, an agreement, grant terms or a practice. The graph has no such documents. The script searches the titles in the graph for each named one, except the practice in 39. The one title it found, for 34, is a regulation on kontantstøtte from 2000 and not the grant schemes meant. This is the largest gap, and the one #152 is about.
- **The report gives no section (7).** We did not fill one in. Table 3-6 gives one for two of these, 12 and 14, and the graph has both. With them, 18 of 40 are found.
- **The report names no document (4).** For example "tilsynshjemlene i særlovgivningen" (3) and "Anskaffelsesregelverkets krav" (22).

One requirement can have more than one reason.

## What our own citation reader makes of the same words

The count above looks up places that were read from the text by an AI session. The project's citation reader (`resolve_legal_refs`) is given the same words with no help. Of the 21 requirements that cite a section or chapter it now reads **18 in full, 1 in part and 2 not at all** (issue #319). A place counts only with the right document, ledd and letter. It reads no place that is not in the basis.

| Run on the same 21 bases | In full | In part | Not at all |
| --- | --- | --- | --- |
| Before (#253), sections only, ledd and letter not compared | 6 | 3 | 12 |
| After (#319) | 18 | 1 | 2 |

- **The three it does not read in full are 4, 5 and 7.** Each cites "forvaltningsloven", and two current laws share that name. The reader gives both as candidates and picks neither (right by design, #253 and #255). In 7 it reads the second law.
- **What it now reads:** a list after "andre ledd og" (8), chapters (3, 8, 10, 11, 16), regulations by their title (19, 21, 33), a second document in the same text (7, 19), and a law named after other words (24, 28, 31, 32).
- **What it cannot read, it says.** In six bases words are left, and the reader gives them as `unread`: for example "tilsynshjemlene i særlovgivningen" (3) and "Rundskriv R-35, kravet om enkeltvedtak" (28). None of them is a section or chapter.

The rules were written with these 21 bases in view, and each is now a test case. 18 of 21 is therefore not a measure of how the reader does on other texts.

## Slips in the source

- **21, tettbebyggelse.** Appendix C cites forurensningsforskriften § 11-3 letter k, and table 3-6 says chapter 14. They have no section in common. The definition is in § 11-3 letter k.
- **19, the content of the introduction programme.** The measure is to remove the detailed content requirements. Integreringsloven § 8 says who the programme is for, and integreringsforskriften § 3 is about parental guidance only, so neither sets the programme's overall content. In the current text the minimum content is in § 14 a, which the report does not cite; § 14 is about participants without upper secondary education.
- **33, the amount limit.** The report cites point 6.3.6 of Bestemmelser om økonomistyring i staten. The point exists, but in the current text it holds no amount. The limit for reporting on earmarked grants is in point 6.4.1, and is now 1 000 000 kroner. The report's appendix D (p. 64) quotes a rise from 100 000 to 500 000 kroner, from NOU 2026: 1 point 7.6.4, so the current limit is already above the one it quotes.
- The readings of 19 and 33 are an AI session's, for a person to check.
- **4, 5, 7, forvaltningsloven.** The sections are those of the 1967 act. The act of 2025 is passed and not in force.

Of the 13 candidates, both tables give a place for five: two agree, in two one place lies inside the other, and one is the slip in 21. The other eight cannot be compared.

## What hangs on the places found

Of the 21 requirements with a place in the graph:

- 17 have another law or regulation that refers to the place. The four without are 1, 21, 24 and 33.
- 10 have a regulation issued under it.
- 1 has a comment from Helsedirektoratet (7, pasient- og brukerrettighetsloven § 7-7).
- 4 rest on a section that one of our proposed service types also rests on (16, 19, 28, 31).

Version 2 of the duty reader marks 4 of the 24 law sections cited by number; version 1 marked 3, without plan- og bygningsloven § 12-1. Several of these sections set powers, definitions or procedure, so 24 is not the number it should mark (#254).

## All 40

| Nr | Basis as the report writes it | Page | Outcome | Why not fully | Refer (laws / regulations) | Issued under |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Forsøksloven § 4 første og andre ledd | 52 | found | – | 0 / 0 | 0 |
| 2 | Forsøksloven §§ 1 og 3 | 52 | found | – | 0 / 1 | 1 |
| 3 | Kommuneloven kapittel 30 og tilsynshjemlene i særlovgivningen | 52 | found in part | no document named | 18 / 4 | 1 |
| 4 | Forvaltningsloven § 28 andre ledd | 52 | found | – | 13 / 147 | 42 |
| 5 | Forvaltningsloven § 34 fjerde ledd | 52 | found | – | 6 / 6 | 0 |
| 6 | Opplæringslova § 12-4 tredje ledd | 52 | found | – | 1 / 2 | 0 |
| 7 | Forvaltningsloven § 34 andre ledd og pasient- og brukerrettighetsloven § 7-7 | 52 | found | – | 5 / 7 | 1 |
| 8 | Kommuneloven §§ 19-1 andre ledd og 19-4 og kapittel 20 | 52 | found | – | 4 / 1 | 1 |
| 9 | Plan- og bygningsloven §§ 5-4 og 5-7 | 52 | found | – | 4 / 2 | 1 |
| 10 | Kommuneloven 2018, samarbeidsmodellene i kapitlene 17 til 20 | 52 | found | – | 5 / 5 | 1 |
| 11 | Kommuneloven kapittel 20 | 53 | found | – | 3 / 1 | 1 |
| 12 | Kommuneloven, reglene om særskilt klagenemnd | 53 | document only | no place stated | – | – |
| 13 | Plan- og bygningsloven §§ 11-9 til 11-11 og § 12-7 | 53 | found | – | 2 / 4 | 0 |
| 14 | Plan- og bygningslovens regler om forenklet planprosess | 53 | document only | no place stated | – | – |
| 15 | Plan- og bygningslovens krav til byggesøknad og saksbehandling | 53 | document only | no place stated | – | – |
| 16 | Plan- og bygningsloven § 12-1 tredje ledd og kapittel 19 | 53 | found | – | 1 / 10 | 5 |
| 17 | Kommuneloven §§ 27-1 og 27-3 | 53 | found | – | 0 / 2 | 2 |
| 18 | Folkehelseloven, ansettelseskravet for kommuneleger | 53 | document only | no place stated | – | – |
| 19 | Integreringsloven §§ 8 og 14 med integreringsforskriften § 3 | 53 | found | – | 3 / 1 | 0 |
| 20 | Rapporteringskravene hjemlet i kommuneloven og forskrifter | 53 | document only | no document named, no place stated | – | – |
| 21 | Forurensningsforskriften § 11-3 bokstav k | 53 | found | – | 0 / 0 | 0 |
| 22 | Anskaffelsesregelverkets krav om 30 prosent miljøvekting | 53 | not found | no document named | – | – |
| 23 | Rundskriv R-35, kategori A og strykningslisten i kapittel 9 | 54 | not found | not a law or regulation | – | – |
| 24 | Nasjonale faglige retningslinjer og veiledere etter helse- og omsorgstjenesteloven § 12-5 | 54 | found in part | not a law or regulation | 0 / 0 | 0 |
| 25 | Rundskriv R-35 og Arbeids- og velferdsdirektoratets tolkningsuttalelser | 54 | not found | not a law or regulation | – | – |
| 26 | Rundskriv H-2/14 og senere innsigelsesrundskriv | 54 | not found | not a law or regulation | – | – |
| 27 | Helsetilsynets nasjonale tilsynsveiledere og Internserien 2/2024 | 54 | not found | not a law or regulation | – | – |
| 28 | Rundskriv R-35, kravet om enkeltvedtak etter sosialtjenesteloven § 17 | 54 | found in part | not a law or regulation | 1 / 0 | 0 |
| 29 | Arbeids- og velferdsdirektoratets tolkningsuttalelse fra desember 2021 | 54 | not found | not a law or regulation | – | – |
| 30 | Rundskriv R-35, prosedyre- og dokumentasjonskravene | 54 | not found | not a law or regulation | – | – |
| 31 | Rundskriv R-35, tremånedersgrensen og gruppeforbudet etter sosialtjenesteloven § 27 | 54 | found in part | not a law or regulation | 0 / 1 | 0 |
| 32 | Rundskriv R-35, forbudet mot vilkår etter sosialtjenesteloven § 20 | 54 | found in part | not a law or regulation | 2 / 0 | 0 |
| 33 | Bestemmelser om økonomistyring i staten pkt. 6.3.6 | 54 | found | – | 0 / 0 | 0 |
| 34 | Øremerkede tilskuddsordninger rettet mot kommunesektoren | 55 | not found | title to read by hand | – | – |
| 35 | Bestemmelser om økonomistyring i staten, søknads- og rapporteringskravene | 55 | document only | no place stated | – | – |
| 36 | Arealindikatorene i byvekstavtalene | 55 | not found | not a law or regulation | – | – |
| 37 | Arealindikatorene og de nasjonalt definerte områdeavgrensningene | 55 | not found | not a law or regulation | – | – |
| 38 | Nullvekstmålet i byvekstavtalene | 55 | not found | not a law or regulation | – | – |
| 39 | Statsforvalterens praksis i tilsyn og klagesaker etter sosialtjenesteloven | 55 | document only | no place stated, not a law or regulation | – | – |
| 40 | Dokumentasjonskravene tilsynsmyndighetene stiller i tilsyn | 55 | not found | no document named | – | – |

"Refer" counts other documents, not references. For a chapter it counts references to any section in it. A dash means no place was found.

## Limits

- Forty requirements that KS's own reports asked to change are not a random sample. 16 of 40 is not a recall figure for the graph.
- "Found" means that the text cited is in the graph. It does not mean that the report cites the right place, or that the graph knows it is a duty.
- The report says appendix C was made by AI (p. 52), and that the bases in table 3-6 must be checked (p. 22).
- References are those Lovdata's source links. One written in running text may be missing.

## Run it again

```
python core/ontology/lab/run_menon_requirements.py GRAPH.json --out DIR --comments helsedirektoratet_commentaries.jsonl --model-drafts core/publish/drafts/service_types.jsonl
```

`GRAPH.json` is made by `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py` from the two packs. The run takes about ten seconds. `tests/test_menon_requirements.py` checks the fixture and the rules without the packs.
