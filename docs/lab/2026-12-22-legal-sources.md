---
title: "Circulars, court decisions and preparatory works: what is open, what is closed, and what could be tied to sections"
type: lab
date: 2026-12-22
status: proposed
source: "domstol.no and data.stortinget.no, read 22 December 2026; Lovdata's open packs of 22 December 2026 (NLOD 2.0)"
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
| the courts of appeal and district courts | published on lovdata.no, whose robots.txt lets search engines in and no other program (read 23 December 2026) | an agreement with Lovdata or Domstoladministrasjonen |
| Høyesterett before November 2021 | the decisions can name private persons | a way to take the names out that a person has checked |
| Nav's circulars, among them R-35 to sosialtjenesteloven as it stands today | on lovdata.no only. An edition of July 2020 was found elsewhere and is read, see [what circulars ask of a kommune](2026-12-22-circular-requirements.md) | Nav publishing them on nav.no, a file from Nav, or a file a person has downloaded |

## What could be tied

The first full reading was not finished when this was written: 729 decisions from November 2021 on, of the 1,378 pages the sitemap lists from 2021, and 1,067 of the 2,509 recommendations, the newest first (back to 2016-2017).

| | Decisions | Recommendations |
|---|---|---|
| read | 729 | 1,067 |
| tied to a section | 360 | 663 of the 946 that are behind a law or a change named in Lovdata's notes |
| rows | 570 | 8,011 |
| sections with at least one | 384 | 3,003, in 330 laws |

Five of the court's pages have a layout the reader does not know and are left out. Of the 570 rows for decisions, the court itself lists the section in 423; in 147 only the title or the summary names it.

**What is left out of a summary.** The first version of the reader took a paragraph with "mot å" early in it for the line that names the parties, and left it out without counting it. QA found it in HR-2026-1009-A, where the paragraph was the dissent. The rule now takes only the line itself, and anything else left out is counted and said on the page. Read again with both versions, 731 pages gave back 30 paragraphs or lines in 28 decisions. In 58 of them something is still left out, and the page says so: most often a paragraph that seems to hold a person's full name, else a line the reader does not know.

**A drawn sample.** The AI session that wrote the program (Claude Opus 5.6) read 40 drawn rows for recommendations and 20 for decisions, before the change above. In all 60 the text names that section of that law. That is a reading by the writer of the program and not an independent test, and no lawyer has read them. In some the section is only mentioned while the paragraph is about another. A risk the sample cannot show: the number is the one the recommendation uses, and a law can be renumbered before it is passed.

## The ministries' circulars are not in the build

An earlier version of this change had nine circulars from regjeringen.no, with the sections an AI session noted in them. They are taken out. The session read them with its web reading tool, at regjeringen.no's own addresses, and that site answers programs with a refusal. The project manager decided on 22 December 2026, on pull request 459, that text read that way is not used, whatever tool did it. No section, heading or tie from that reading is left. The circulars can come in when the ministries open the site to programs, or from files a person has downloaded, or from a copy published where programs may read it.

The nine, so that a person can open them:

| Circular | Ministry | Date |
|---|---|---|
| [I-9/2015](https://www.regjeringen.no/contentassets/bd58818a87cc4a109a6d29b4d0dc615a/rundskriv_i-9-2015_bpa.pdf) | Helse- og omsorgsdepartementet | 2015-12-18 |
| [I-3/2025](https://www.regjeringen.no/no/dokumenter/rundskriv-i-3-2025/id3141841/) | Helse- og omsorgsdepartementet | 2025-12-03 |
| [I-6/2013](https://www.regjeringen.no/contentassets/88d93ccd50b34bddad4ae5c77ba57141/rundskivi62013.pdf) | Helse- og omsorgsdepartementet | 2013-09-25 |
| [I-4/2017](https://www.regjeringen.no/contentassets/c5e5c1d7928145b3b08148482a59969f/rundskriv_i-4-2017.pdf) | Helse- og omsorgsdepartementet | 2017-06-28 |
| [G-01/2026](https://www.regjeringen.no/contentassets/7dc9cefaeab54a55863112f649dbb958/rundskriv-om-samarbeid-mellom-kriminalomsorgen-og-helse-og-omsorgstjenesten-om-innsatte-med-rusmiddelproblemer-og-eller-psykiske-plager-og-lidelser.pdf) | Justis- og beredskapsdepartementet og Helse- og omsorgsdepartementet | 2026-01-27 |
| [H-8/15](https://www.regjeringen.no/contentassets/109bbfc9591b47919c88c016a5eacab6/rundskriv_h_8_15_byggverks_plassering_hoyde_avstand.pdf) | Kommunal- og moderniseringsdepartementet | 2015-06-26 |
| [H-5/18](https://www.regjeringen.no/no/dokumenter/samfunnssikkerhet-i-planlegging-og-byggesaksbehandling/id2616041/) | Kommunal- og moderniseringsdepartementet | 2018-10-17 |
| [Q-05/2025](https://www.regjeringen.no/no/dokumenter/endringer-i-dispensasjonsregelen-mv/id3126759/) | Barne- og familiedepartementet | 2025-10-24 |
| [M-1/2021](https://www.regjeringen.no/contentassets/7287f1d0ad7e461394f5808c54db5e89/justert-rundskriv-juni-2026.pdf) | Landbruks- og matdepartementet | 2026-06-23 |

## Before it is on the live site

The weekly workflow `publisher-documents` keeps both sources in the stored copy. A run reads at most 400 decisions and 900 recommendations, so the first copy needs four runs. Until the first of them, the build goes on without the two. Its list of names under "accept" does not have the two new sources, since this change does not touch the workflow.
