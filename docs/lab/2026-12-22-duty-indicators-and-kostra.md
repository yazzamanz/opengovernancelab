---
title: "Menon 2022's indicators beside today's sections and KOSTRA tables: what can be counted for each duty"
type: lab
date: 2026-12-22
status: proposed
source: "Menon Economics, rapport 46/2022, as typed in menon2022_indicators.json; SSB's KOSTRA tables 11787, 12058, 12594, 13026, 13124 and 13533 (updated 15 June 2026); Lovdata's packs of current laws and central regulations fetched 22 December 2026"
related:
  issues: [233, 232, 122]
  prs: []
sources:
  - id: ssb-pxwebapi
    url: https://data.ssb.no/api/pxwebapi/v2/tables
    kind: government
  - id: lovdata-packs
    url: https://api.lovdata.no/v1/publicData/list
    kind: government
---

# Menon 2022's indicators beside today's sections and KOSTRA tables

**The report names a section for 37 of its 40 indicators. For 23 of them every section is in today's law graph. For 9 of the 23, an open KOSTRA table answers a yes or no question about each kommune.**

This is the first slice of issue #233. Every link is a draft made by an AI session, and no person has checked one (`review_status: unreviewed`). No count in this record is on the portal.

## The counts, for 2025

| Indicator | Section | Question | Table | Yes | No | Cannot tell | Does not apply | No figure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M22-01 | helse- og omsorgstjenesteloven § 3-2 | Any man-years of ergoterapeut? | 13533 | 323 | 1 | 0 | 0 | 33 |
| M22-01 | the same | A jordmor, employed, shared or bought? | 13533 | 352 | 5 | 0 | 0 | 0 |
| M22-02 | regulation on helsestasjon § 3 | A health station for young people? | 13533 | 321 | 36 | 0 | 0 | 0 |
| M22-18 | helse- og omsorgstjenesteloven § 3-2 second paragraph | Psychologist competence, employed, shared or bought? | 13533 | 309 | 48 | 0 | 0 | 0 |
| M22-21 | drikkevannsforskriften § 9 | A readiness plan for all its own waterworks? | 11787 | 327 | 24 | 0 | 0 | 6 |
| M22-24 | plan- og bygningsloven § 25-1 | At least one supervision under § 25-1 reported? | 13124 | 202 | 26 | 0 | 0 | 129 |
| M22-25 | plan- og bygningsloven § 21-7 | Start of work: average of 21 days or less? | 13026 | 269 | 42 | 0 | 14 | 32 |
| M22-26 | plan- og bygningsloven § 21-7 | Completion certificate: average of 21 days or less? | 13026 | 289 | 36 | 0 | 2 | 30 |
| M22-31 | plan- og bygningsloven § 10-1 | Planning strategy adopted after 2023? | 12594 | 298 | 34 | 5 | 0 | 20 |
| M22-33 | plan- og bygningsloven § 11-1 | Economic plan part of the action part? | 12594 | 214 | 124 | 0 | 0 | 19 |

Each row adds up to the 357 kommuner. The kommuner report the figures to SSB themselves. For the four questions SSB answers with yes or no, the "yes" count equals SSB's own figure for the whole country: 352, 321, 309 and 214.

## How to read them

A count answers its own question. It is not Menon's measure, and it does not say how many kommuner meet the duty.

- **Supervision (§ 25-1) is the weakest row.** 117 kommuner have SSB's mark `.` in each of the three supervision cells we looked at (`KOStilsynbyggsak0024`, `0027` and `0028`; the connector fetches the last two), so nobody can say from this table whether they did any. The 26 with "no" all report supervision of another kind. The section asks for supervision on a scale that can reveal breaches; one supervision is not that.
- **Case times (§ 21-7) are averages.** An average within three weeks can hide late cases. The count of kommuner is not a count of late cases.
- **Ergoterapeut** is counted at the host kommune. One that shares with its neighbours can show zero.
- **The economic plan** can be part of the action part by § 11-1; the section does not say that it must. The 124 are not breaches.
- **The planning strategy** is given with a year and no date. The five with 2023 can be from before or after the election.

## Table numbers that do not fit

*Settled as far as SSB can settle it, later on 22 December 2026.* Read from SSB's own table metadata and figures at `data.ssb.no/api/pxwebapi/v2`.

| Number in our rows | For | SSB's title | Does it fit? |
| --- | --- | --- | --- |
| 07420 | building supervision, § 25-1 (M22-24) | "Bygge- og anleggsvirksomhet. Hovedtall, etter næringshovedgruppe (SN2007). Foretak. Foreløpige tall (avslutta serie) 2007-2017" | No. It counts construction enterprises, has no kommune in it, and ended in 2017 |
| 13124 | the two case times, § 21-7 (M22-25 and M22-26) | "Utøvelse av tilsyn i byggesaker, etter eksisterende/nye tiltak (K) 2015-2025" | No. All six figures in it are about supervision; none is a time |
| 13124 | building supervision, § 25-1 | the same | **Yes, and the report's own shares come out of it** |
| 13026 | the two case times | "Omfang og saksbehandlingstid for igangsettingstillatelser, midlertidige brukstillatelser og ferdigattester, etter søknadstype (K) 2015-2025" | Yes, by its title. No share from the report was at hand to test it with |

**The supervision figure is from 13124, or from a table with the same figures.** Issue #215 quotes the report: 36.7 % of kommuner in 2020, against 1.5–2.6 % in 2015–2018. In 13124, the kommuner with 0 in "Byggesaker med tilsyn i alt (antall)", as a share of those with a figure, are:

| 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.6 % | 1.5 % | 2.5 % | 2.6 % | 35.0 % | 36.7 % | 1.9 % | 0.4 % | 0.4 % | 1.7 % | 7.9 % |

Table 12676 has the same counts under the name "Byggesaker med tilsyn (antall)", so the two cannot be told apart from the shares.

Two things follow:

- **It is a count of building cases with supervision, not man-years.** Our notes say "no man-years on supervision". No SSB table found in a search of its list has man-years for building supervision.
- **The jump in 2019 and 2020 may be a matter of recording.** In 2018, 273 kommuner had a figure and 7 of them had 0. In 2019 it was 389 and 136, and in 2021 it was 211 and 4. When the zeros go away, about as many kommuner have SSB's mark `.` instead. SSB's metadata does not explain it, so 36.7 % should not be read as a fall in supervision.

**Still open:** whether the report printed the wrong numbers or our typing of it did. That needs the report. The rows in `menon2022_indicators.json` are left as they were typed.

The build now has 13124 beside § 25-1, for 2025: 240 of 357 kommuner have a figure for building cases with supervision, 19 of them 0, and 117 have none. The sums over the kommuner, 4,899 cases and 4,199 supervisions "etter pbl § 25-1", equal SSB's own figures for the whole country. The table and its route are in the contract.

For the 9 indicators the report names the table used here in 2 (M22-31 and M22-33). This project chose the other tables. For three more (M22-19, M22-20 and M22-22) the report names a table whose figure does not answer yes or no, and no count is made.

## The sections

| | |
| --- | --- |
| Indicators with a section in the report | 37 of 40 |
| Without one | M22-07, M22-12, M22-32 |
| Every section in the graph | 23 |
| Sections in the graph | 22 |
| Of them marked by the duty reader (laws and regulations) | 13 |

All 10 sections of laws are marked, and 3 of the 12 sections of regulations. The duty reader looks for a kommune beside a verb of duty. Drikkevannsforskriften § 9, for example, puts the duty on the owner of the waterworks.

The other 14 indicators name at least one section that is not in the packs. They stand in five documents: barnevernloven of 1992 and the regulations 2002-06-26-729, 2003-12-18-1659, 2006-06-23-724 and 2017-12-15-2105. The graph has newer documents on the same subjects. Which section took over from which is not worked out here.

## The order of work

The rules for yes and no were written from SSB's metadata and pushed in commit `d22e8ee` before any figure was fetched; this last part is the session's own account, and the history cannot prove it. No rule was changed afterwards. One sentence on the missing supervision figures was added to a note after the count.

## Not done

- The report itself was not read again; the sections are as typed on 21 December 2026.
- The figures of Udir, Bufdir, DSB and Arkivverket (17 indicators with a section) are not read.
- KOSTRA tables for M22-03, M22-04, M22-05, M22-06 and M22-23 are not chosen.
- This record gives no figure per kommune. The build has them for § 25-1 only, and the section's page does not show them yet.

## Run it again

```
python -m ssb_pxweb duty-indicators --out DIR
python core/ontology/lab/run_duty_indicators.py GRAPH.json --figures DIR/ssb_duty_indicators.jsonl --out DIR
```

SSB's figures are used under CC BY 4.0, as SSB states it; the contract does not mark the licence verified. Lovdata's packs are under NLOD 2.0 (sha256 of the laws `2668bc57…147c`, of the regulations `621e94d7…c20af`).
