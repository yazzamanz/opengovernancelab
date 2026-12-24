---
title: "What circulars ask of a kommune beyond the law: R-35, H-2/14, a supervision guide and the circular to helse- og omsorgstjenesteloven, requirement by requirement"
type: lab
date: 2026-12-22
status: proposed
source: "R35-00 as last changed on 8 December 2026 (read 23 December), H-2/14 of 17 February 2014, Helsetilsynet's Internserien 2/2024 and Helsedirektoratet's Helse- og omsorgstjenesteloven med kommentarer (chapters 1 to 4), read 22 December 2026; Lovdata's open packs of 22 December 2026 (NLOD 2.0)"
related:
  issues: [152, 232]
---

# What circulars ask of a kommune beyond the law

**Four documents put 1,005 requirements on a kommune. Two AI models agree that 605 of them go further than the law's words, and that 13 are not in the laws they looked in. 285 only repeat the law.** With these read, 19 of the 40 requirements in KS/Menon 143/2026 are found in full and 8 in part. Before it was 16 and 5.

No person has checked any of it (`review_status: unreviewed`). "Goes further than the law's words" is about where the words stand. It does not say that a requirement is unlawful, unwise or unknown to the courts.

## What was read

| Document | Edition | Read from | Requirements |
|---|---|---|---|
| R35-00, Nav's circular to sosialtjenesteloven | as last changed on 8 December 2026 | [the publisher's page at lovdata.no](https://lovdata.no/nav/rundskriv/r35-00), saved by a person on 23 December 2026. Its robots.txt lets search engines in and no other program, so no program asked for it | 647 |
| H-2/14, on objections to plans (innsigelse) | 17 February 2014 | a copy at rodoy.kommune.no. The ministry's own page is on regjeringen.no, which refuses programs | 47 |
| Internserien 2/2024, the guide for the supervision of financial advice in 2024 and 2025 | 2 January 2025 | helsetilsynet.no, chapters 2 and 3 | 100 |
| Helse- og omsorgstjenesteloven med kommentarer, chapters 1 to 4 | sections changed from 26 January to 2 July 2026 | helsedirektoratet.no. The directorate says that the rest is being written | 211 |

The last one is the health directorate's circular to the law most of a kommune's health services rest on. It is open, but the directorate's sitemap does not list it, so the portal did not have it. The connector now asks for it by name (`NOT_IN_THE_SITEMAP`), and its 89 comments also stand whole under their sections.

The build gets the readings with `--model-drafts`, from `core/publish/drafts/circular_requirements.jsonl`. Each line there has its models, its day and `unreviewed`.

## How

1. Claude Fable 5.2 read each document whole beside the law and wrote down every requirement: the document's words, what it asks in one sentence, and where the law says it, in the law's words. A program held each quote to the text, and none was let through that did not stand there.
2. Claude Opus 5.6 got the quotes and the law, without the first answers, and said where each requirement stands.
3. The two give the same answer for 920 of the 1,005. Where they did not, the portal says so and gives both. Three more were settled by looking in laws the two had not been given: tolkeloven § 4, gjeldsordningsloven § 1-5 and arbeids- og velferdsforvaltningsloven § 13.
4. Left out in the first reading, of the 779 written down from the three first documents: 14 about the exceptions during covid-19, which ended on 31 December 2020, and ten where the second reader said that the words are the law's own or fall on somebody else. From the health circular, six of 217: five where the second reader said that the words fall on somebody else or say how to read a term, and one recommended way to organise. Four more were put right after its answer (`settled_by`): three sentences that said more or less than the quote, and one quote that was cut off.

| Where it stands | R-35 | H-2/14 | Internserien 2/2024 | Health circular | Sum |
|---|---|---|---|---|---|
| goes further than the law's words | 429 | 27 | 71 | 78 | 605 |
| not found in the laws they looked in | 10 | 2 | 1 | 0 | 13 |
| the law says the same | 139 | 13 | 22 | 111 | 285 |
| the document names another law | 9 | 1 | 0 | 7 | 17 |
| the two models do not agree | 60 | 4 | 6 | 15 | 85 |

The health circular follows its law more closely than R-35 does: 37 per cent of its requirements go further than the law's words, against 66 per cent in R-35. It was held against twelve laws and regulations and most of R-35 against four, so the two shares are not measured quite alike.

"Goes further" is a wide group. It has hard limits ("aldri vare i mer enn tre måneder") and also plain explanations of what a general duty means in a case. A jurist should split it.

## R-35 in 2020 and today

R-35 was first read in the edition of 1 July 2020, in a print at pvi.no, and gave 608 requirements. On 23 December 2026 the owner saved the page as it stands today, and the reading was brought up to it:

- **566 of the 608 have the same words in the circular today** (563 different quotes, since a few stand in more than one row). A program compared letters and figures only, so signs, capitals and spaces can differ; the quote we show is today's. The readings are kept, with a link to the quote's place. For 524 of them the models read the edition of 2020 and not the saved page, and the portal says so beside each. The other 42 said something about the law or the edition that no longer fits, and were read again by both models.
- **42 are changed or gone.** They are taken out. Some are in again in their new words. Among those gone: that the kommune should set up forums for general cooperation, and that internal control should be close to daily work.
- **81 are new or in new words.** A program found the sentences that were not in the edition from 2020, and the two models read those as before: Fable 5.2 first, then Opus 5.6 without seeing the answers. One was left out since the act falls on the child coordinator, and three sentences were put right after the second reading.

The new ones are mostly about: cooperation with other services, EEA citizens, prison and release, conditions on learning Norwegian, sharing of confidential information, and advance notice before a claim for refund.

What this can miss: a requirement whose own words are the same, while the text around it has changed.

## The disputed ones

A report for KS (Fra tvangstrøye til handlingsrom, 26 August 2026) lists requirements in R-35 that it asks to have removed, made advice, or given their right basis. Eleven of our rows are among them, and each has a link to the page of the report. Both models said "goes further than the law's words" for ten of the eleven, and did not agree on A4. All eleven stand in the circular word for word today, as they did in 2020.

| Point in the report | Requirement | Section |
|---|---|---|
| A2 | no conditions for support in an emergency | § 20, § 20 a |
| A3 | temporary housing for at most three months; only as an exception for families with children, young people and people who are released | § 27 |
| A4 | a decision on advice and guidance | § 17 |
| B1 | always assess § 19 when support is refused | § 19 |
| B2 | assess the person's finances before a claim is collected | § 25 |
| B3 | map the needs of a person who has moved in; ask the parents when a child causes concern | § 3, § 45 |
| C2 | map income, expenses, assets and debt | § 17 |

A1, the ban on "inntil-vedtak", is not in the circular. It came in a statement of its own from Nav.

## The 40 requirements in KS/Menon 143/2026

The [first count](2026-12-21-ks-menon-40-requirements.md) looked in laws and regulations only, and it stands. `run_menon_requirements.py` now gives a second count beside it, with the circulars that are read (`menon2026_in_circulars.json` says which).

| | Laws and regulations | With the circulars |
|---|---|---|
| Found | 16 | **19** |
| Found in part | 5 | **8** |
| Law only, no section given | 7 | 7 |
| Not found | 12 | **6** |

- **Now in full:** 28 (a decision for simple advice), 31 (three months in temporary housing), 32 (no conditions in an emergency).
- **Now in part:** 23, 25 and 30 (R-35 as a whole), 26 (H-2/14, not the later circulars on objections), 27 (one of Helsetilsynet's guides), 29 (Nav's statement "Om inntil-vedtak", dated February 2021 on Nav's page; the report says December 2021).
- **Still not found:** 22 (no document named), 34 (grant schemes), 36, 37 and 38 (agreements on urban growth), 40 (unclear).

## What it does not show

- Changes in R-35 after 8 December 2026. Nobody is told when the page changes: a person has to save it again.
- Everything the documents ask. Both models may have missed the same sentence. Nobody has counted by hand.
- What stands in laws the models were not given. `held_against` names the ones they had.
- All other circulars: about 1,770 from the ministries. A request for access to them was sent on 22 December 2026.
- Circulars on yearly grants. IMDi's 04/2026 and 05/2026 and Helsedirektoratet's IS-4/2026 are open, but they set conditions for money a kommune applies for, not requirements on every kommune, so they were left out.
