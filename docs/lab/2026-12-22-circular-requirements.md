---
title: "What circulars ask of a kommune beyond the law: H-2/14, a supervision guide and the circular to helse- og omsorgstjenesteloven, requirement by requirement"
type: lab
date: 2026-12-22
status: proposed
source: "H-2/14 of 17 February 2014, Helsetilsynet's Internserien 2/2024 and Helsedirektoratet's Helse- og omsorgstjenesteloven med kommentarer (chapters 1 to 4), read 22 December 2026; Lovdata's open packs of 22 December 2026 (NLOD 2.0)"
related:
  issues: [152, 232]
---

# What circulars ask of a kommune beyond the law

**Three documents put 358 requirements on a kommune. Two AI models agree that 176 of them go further than the law's words, and that 3 are not in the laws they looked in. 146 only repeat the law.** With these read, 16 of the 40 requirements in KS/Menon 143/2026 are found in full, as before, and 8 in part. Before it was 5 in part.

No person has checked any of it (`review_status: unreviewed`). "Goes further than the law's words" is about where the words stand. It does not say that a requirement is unlawful, unwise or unknown to the courts.

## What was read

| Document | Edition | Read from | Requirements |
|---|---|---|---|
| H-2/14, on objections to plans (innsigelse) | 17 February 2014 | a copy at rodoy.kommune.no. The ministry's own page is on regjeringen.no, which refuses programs | 47 |
| Internserien 2/2024, the guide for the supervision of financial advice in 2024 and 2025 | 2 January 2025 | helsetilsynet.no, chapters 2 and 3 | 100 |
| Helse- og omsorgstjenesteloven med kommentarer, chapters 1 to 4 | sections changed from 26 January to 2 July 2026 | helsedirektoratet.no. The directorate says that the rest is being written | 211 |

The last one is the health directorate's circular to the law most of a kommune's health services rest on. It is open, but the directorate's sitemap does not list it, so the portal did not have it. The connector now asks for it by name (`NOT_IN_THE_SITEMAP`), and its 89 comments also stand whole under their sections.

The build gets the readings with `--model-drafts`, from `core/publish/drafts/circular_requirements.jsonl`. Each line there has its models, its day and `unreviewed`.

## How

1. Claude Fable 5.2 read each document whole beside the law and wrote down every requirement: the document's words, what it asks in one sentence, and where the law says it, in the law's words. A program held each quote to the text, and none was let through that did not stand there.
2. Claude Opus 5.6 got the quotes and the law, without the first answers, and said where each requirement stands.
3. The two gave the same answer for 333 of the 358. Where they did not, the portal says so and gives both.
4. Left out: requirements where the second reader said that the words are the law's own or fall on somebody else. From the health circular that was six of 217: five where the second reader said that the words fall on somebody else or say how to read a term, and one recommended way to organise. Four more were put right after its answer (`settled_by`): three sentences that said more or less than the quote, and one quote that was cut off.

| Where it stands | H-2/14 | Internserien 2/2024 | Health circular | Sum |
|---|---|---|---|---|
| goes further than the law's words | 27 | 71 | 78 | 176 |
| not found in the laws they looked in | 2 | 1 | 0 | 3 |
| the law says the same | 13 | 22 | 111 | 146 |
| the document names another law | 1 | 0 | 7 | 8 |
| the two models do not agree | 4 | 6 | 15 | 25 |

"Goes further" is a wide group. It has hard limits and also plain explanations of what a general duty means in a case. A jurist should split it.

## R-35 was read and taken out

Nav's circular to sosialtjenesteloven, R-35, is the one KS and Menon ask most about. It was read too, and gave 608 requirements. They are not in the file and not on the portal.

The copy that was read is a PDF at pvi.no, which is not a public body's site. It is a browser print, made on 11 November 2020, of Lovdata's page for the circular (the edition of 1 July 2020). No program here asked lovdata.no for it. Still, the project reads only Lovdata's open packs, and this text is not from a pack, so it does not fit the rule. QA asked about it on pull request 557, and the requirements were taken out on 23 December 2026.

R-35 can come in when Nav gives a copy of its own, best in the edition in force. The report for KS "Fra tvangstrøye til handlingsrom" (26 August 2026) asks for changes in that circular, and the field for that (`raised_by_ks`) is kept for then.

## The 40 requirements in KS/Menon 143/2026

The [first count](2026-12-21-ks-menon-40-requirements.md) looked in laws and regulations only, and it stands. `run_menon_requirements.py` now gives a second count beside it, with the circulars that are read (`menon2026_in_circulars.json` says which).

| | Laws and regulations | With the circulars |
|---|---|---|
| Found | 16 | 16 |
| Found in part | 5 | **8** |
| Law only, no section given | 7 | 7 |
| Not found | 12 | **9** |

- **Now in part:** 26 (H-2/14, not the later circulars on objections), 27 (one of Helsetilsynet's guides), 29 (Nav's statement "Om inntil-vedtak", dated February 2021 on Nav's page; the report says December 2021).
- **Still not found:** 23, 25 and 30 (R-35 as a whole), 22 (no document named), 34 (grant schemes), 36, 37 and 38 (agreements on urban growth), 40 (unclear).

## What it does not show

- What R-35 asks. Requirements 28, 31 and 32 in KS/Menon rest on it too, and are found in part.
- Everything the documents ask. Both models may have missed the same sentence. Nobody has counted by hand.
- What stands in laws the models were not given. `held_against` names the ones they had.
- All other circulars: about 1,770 from the ministries. A request for access to them was sent on 22 December 2026.
- Circulars on yearly grants. IMDi's 04/2026 and 05/2026 and Helsedirektoratet's IS-4/2026 are open, but they set conditions for money a kommune applies for, not requirements on every kommune, so they were left out.
