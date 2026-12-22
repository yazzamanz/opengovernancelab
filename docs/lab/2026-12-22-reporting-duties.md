---
title: "Sections that make a kommune report, document or keep a register: what a reader of the law text finds, and what is known of KOR"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open packs gjeldende-lover and gjeldende-sentrale-forskrifter of 19 December 2026 (sha256 6ac0e724…, 5d554d7c…, NLOD 2.0); the description of KOR in Felles datakatalog, read 22 December 2026"
related:
  issues: [235, 122, 254]
  prs: [371]
---

# Sections that make a kommune report, document or keep a register

Issue #235 asks for the reporting and documentation duties on kommuner, per section, and whether the register KOR can be a source. This is the first slice: laws and central regulations, read by a program, unreviewed.

## The answer

The reader finds 113 sections in 72 laws and regulations: 33 sections of laws and 80 of regulations.

| The section asks for | Sections | Right, of those marked in the test (builder / second reader) |
|---|---|---|
| A report, or data or a notice to a state body | 70 | 32 / 32 of 32 |
| An entry in a register, or a register | 32 | 13 / 13 of 15 |
| Documentation | 14 | 7 / 7 of 7 |

A section can ask for more than one. In 60 the words name a state body or a state register as the one who gets it, in 5 the kommune's own council.

1. **What is on the list can be used as a draft.** In the half of the sections kept for the test, all 52 marked sections were read, and 51 and 52 ask for one of the three.
2. **The list is far from whole.** Of 40 drawn sections that the duty reader marks, that have a word of reporting, documents, notices or registers, and that are not on the list, 13 and 17 ask for one of the three all the same. Scaled up, that half lacks about 56 or 73 sections (range about 35 to 196), against the 52 it has. So 113 is not a count of the reporting duties on kommuner.
3. **Sections the duty reader does not mark:** 40 were drawn and neither reader found any. That pool is large (1,096) and noisy: its rule for "names a kommune" also takes words such as "kommunikasjon". The range above holds what 0 of 40 allows.

**QA's own reading.** An AI reader of the QA session read all 132 sections before it opened anyone's answers (review of PR #371). It found the duty in 52 of the 52 marked, 16 of the 40 the duty reader marks and this list lacks, and none of the other 40. These answers are not in `counts.json`.

The two readers agree on what is asked for in 123 of 132 sections. Both are AI sessions. No lawyer has judged a section.

**The order of work.** The rules, the question and the draw were pushed in commit 9649c13, and the first labels in a later commit. That the rules were written from the other half of the sections only is the builder's own account; the history cannot show it.

## What the reader misses

- A passive that names nobody: "skal vedtaket registreres i Miljøvedtaksregisteret" (landbruksveiforskriften § 3-2), "skal dokumenteres" (oppfølgingsforskriften § 6).
- Data given in other words: "gjere … tilgjengelege for Utdanningsdirektoratet" (opplæringsforskrifta § 19-2), "legge de inn i matrikkelen" (matrikkelforskriften § 10d).
- Receivers it does not know, such as "sentral matrikkelmyndighet" (valgloven § 9-2).
- "Rapportering" after "foreta" (byggesaksforskriften § 6-6).

One marked section was found wrong by one of the readers: matrikkelforskriften § 26, where the kommune helps the statsforvalter to finish an entry.

The rules were not changed after the labels. A version 2 can read these forms, and needs a new draw.

## KOR as a source

Kommunalt rapporteringsregister is a register, by law, of the reporting duties the state has put on kommuner and fylkeskommuner (kommuneloven § 16-2 and KOR-forskriften, FOR-2019-11-18-1521).

| Question | What was found | Where |
|---|---|---|
| Who keeps it | Brønnøysundregistrene | KOR-forskriften § 2 |
| What it holds | Per duty: the body that manages it, its legal basis, its purpose, the form or register used, and the estimated time spent | KOR-forskriften § 3 |
| Is it open | Yes: access `PUBLIC`, marked as open data | Felles datakatalog |
| Licence | NLOD 2.0, stated for the data by the publisher's own entry | Felles datakatalog |
| Address | `https://data.brreg.no/kommunalt-rapporteringsregister/oppslag/rapporteringsplikter`, as HTML and JSON | Felles datakatalog |
| Date | Updated "continuously"; no date of last change is given | Felles datakatalog |

The entry in Felles datakatalog is `https://registrering.fellesdatakatalog.digdir.no/catalogs/974760673/datasets/9922b7df-4fb8-4e1e-8da9-85736e37195f`, read through its open SPARQL address.

**The register itself was not read for this note.** It has been since: `docs/lab/2026-12-22-kor-register.md`. The build environment did not allow `data.brreg.no`. So it is not known how many duties it holds, how fresh they are, or how the legal basis is written. Nothing here says that KOR agrees with the list above.

If the legal basis is written as a law and a section, KOR can give links stated by a public source, as Oppgaveregisteret does for businesses, and a measure of what this reader misses that does not rest on AI labels.

## Not done

- A connector for KOR, and the comparison with the list.
- The link to the KOSTRA tables ("this duty asks for data KOSTRA already has"). The words of a section do not say which data that is; KOR's field for the form or register may.
- A view on the portal. The rows are in the API and in the open files.

The question, the draw and both readers' answers are in `core/ontology/lab/reporting_test/`.
