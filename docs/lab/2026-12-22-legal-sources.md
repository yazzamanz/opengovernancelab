---
title: "Circulars, court decisions and preparatory works: what is open, what is closed, and what could be tied to sections"
type: lab
date: 2026-12-22
status: proposed
source: "domstol.no and data.stortinget.no, read 22 December 2026; nine circulars from regjeringen.no, looked up one by one in stored copies; Lovdata's open packs of 22 December 2026 (NLOD 2.0)"
related:
  issues: [151, 152, 153]
---

# Circulars, court decisions and preparatory works

The owner asked why these three are not on a section's page. Two of them are partly open to programs and are now read. The third, the ministries' circulars, is not.

## What is open

| Source | What it gives | What is read |
|---|---|---|
| data.stortinget.no | the committees' recommendations on laws, whole, as XML, back to 2001; NLOD stated | the paragraphs that name a section |
| domstol.no | Høyesterett's own title, summary, list of sections and key paragraphs for each decision; no licence stated | all of that, from 1 November 2021 |

Not looked into further, though robots.txt let their pages be read on the same day: Sivilombudet, Trygderetten, Personvernnemnda, Diskrimineringsnemnda and Klagenemndssekretariatet.

## What is closed

| What | Why | What would open it |
|---|---|---|
| the ministries' circulars, 1,769 on their own list | regjeringen.no answers a program with 403 and a robot check. The project does not get around it | access from the ministries (a letter and a request for access to all circulars were sent on 22 December 2026), or files a person has downloaded |
| the proposition's own remarks to each section | the same site | the same |
| the courts of appeal and district courts | published on lovdata.no, which the project never asks for pages | an agreement with Lovdata or Domstoladministrasjonen |
| Høyesterett before November 2021 | the decisions can name private persons | a way to take the names out that a person has checked |
| Nav's circulars, among them R-35 to sosialtjenesteloven | on lovdata.no only | Nav publishing them on nav.no, or a file from Nav |

## What could be tied

The first full reading was not finished when this was written: 417 of the 1,378 decisions the sitemap lists from 2021 on, those of the full bench from 2026 back to 2023, and 1,067 of the 2,509 recommendations, the newest first (back to 2016-2017).

| | Decisions | Recommendations |
|---|---|---|
| read | 417 | 1,067 |
| tied to a section | 255 | 663 of the 946 that are behind a law or a change named in Lovdata's notes |
| rows | 395 | 8,011 |
| sections with at least one | 286 | 3,003, in 330 laws |

Three of the court's pages have a layout the reader does not know and are left out. Of the 395 rows for decisions, the court itself lists the section in 293; in 102 only the title or the summary names it.

**A drawn sample.** The AI session that wrote the program (Claude Opus 5.6) read 40 drawn rows for recommendations and 20 for decisions. In all 60 the text names that section of that law. That is a reading by the writer of the program and not an independent test, and no lawyer has read them. In some the section is only mentioned while the paragraph is about another. A risk the sample cannot show: the number is the one the recommendation uses, and a law can be renumbered before it is passed.

## The nine circulars

An AI session (Claude Opus 5.6) looked each up with its web reading tool, which gave a stored copy, and wrote down the sections it names. No program reads regjeringen.no for this, and the build reads only the file in the repository. The nine give 151 rows on 135 sections. Nobody has checked them.

| Circular | Ministry | Date | Day of the copy |
|---|---|---|---|
| [I-9/2015](https://www.regjeringen.no/contentassets/bd58818a87cc4a109a6d29b4d0dc615a/rundskriv_i-9-2015_bpa.pdf) | Helse- og omsorgsdepartementet | 2015-12-18 | not given |
| [I-3/2025](https://www.regjeringen.no/no/dokumenter/rundskriv-i-3-2025/id3141841/) | Helse- og omsorgsdepartementet | 2025-12-03 | 2026-10-01 |
| [I-6/2013](https://www.regjeringen.no/contentassets/88d93ccd50b34bddad4ae5c77ba57141/rundskivi62013.pdf) | Helse- og omsorgsdepartementet | 2013-09-25 | not given |
| [I-4/2017](https://www.regjeringen.no/contentassets/c5e5c1d7928145b3b08148482a59969f/rundskriv_i-4-2017.pdf) | Helse- og omsorgsdepartementet | 2017-06-28 | not given |
| [G-01/2026](https://www.regjeringen.no/contentassets/7dc9cefaeab54a55863112f649dbb958/rundskriv-om-samarbeid-mellom-kriminalomsorgen-og-helse-og-omsorgstjenesten-om-innsatte-med-rusmiddelproblemer-og-eller-psykiske-plager-og-lidelser.pdf) | Justis- og beredskapsdepartementet og Helse- og omsorgsdepartementet | 2026-01-27 | not given |
| [H-8/15](https://www.regjeringen.no/contentassets/109bbfc9591b47919c88c016a5eacab6/rundskriv_h_8_15_byggverks_plassering_hoyde_avstand.pdf) | Kommunal- og moderniseringsdepartementet | 2015-06-26 | not given |
| [H-5/18](https://www.regjeringen.no/no/dokumenter/samfunnssikkerhet-i-planlegging-og-byggesaksbehandling/id2616041/) | Kommunal- og moderniseringsdepartementet | 2018-10-17 | 2026-10-20 |
| [Q-05/2025](https://www.regjeringen.no/no/dokumenter/endringer-i-dispensasjonsregelen-mv/id3126759/) | Barne- og familiedepartementet | 2025-10-24 | 2026-12-17 |
| [M-1/2021](https://www.regjeringen.no/contentassets/7287f1d0ad7e461394f5808c54db5e89/justert-rundskriv-juni-2026.pdf) | Landbruks- og matdepartementet | 2026-06-23 | 2026-12-22 |

Known and not here: among others H-2/14, Q-06/2007 and A-1/2025, whose pages the tool could not give, and Nav's R-35. H-1/26 and H-5/25 were read and name no section. For the rest of the list, only the number of them is known here. Which of the 40 requirements of KS and Menon rest on circulars is in [the note on those](2026-12-21-ks-menon-40-requirements.md); finding those circulars is the next step in issue #152.

## Before it is on the live site

The weekly workflow `publisher-documents` keeps both sources in the stored copy. A run reads at most 400 decisions and 900 recommendations, so the first copy needs four runs. Until the first of them, the build goes on without the two and only the nine circulars show. Its list of names under "accept" does not have the two new sources, since this change does not touch the workflow.
