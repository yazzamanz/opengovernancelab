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

## Two more circulars, 25 December 2026

The counts above are of the four documents read by 23 December and stand as they are. Two circulars from Helsedirektoratet were read on 25 December, in the same way: Claude Fable 5.2 read each whole beside the laws, a program held every quote to the text, and Claude Opus 5.6 judged each requirement without seeing the first answer. No person has checked them.

| | [Persons without permanent residence](https://www.helsedirektoratet.no/rundskriv/personer-uten-fast-opphold-i-riket--rett-til-helse-og-omsorgstjenester-og-dekning-av-utgifter) | [Child welfare and health services](https://www.helsedirektoratet.no/rundskriv/barnevern-og-helse-og-omsorgstjenester--samarbeid-til-barnets-beste), with Bufdir |
|---|---|---|
| Edition | 8 June 2026 | 19 May 2026 on the first page, 17 March 2025 on the chapters |
| Requirements | 45 | 112 |
| goes further than the law's words | 25 | 40 |
| not found in the laws they looked in | 1 | 1 |
| the law says the same | 16 | 51 |
| the document names another law | 1 | 5 |
| the two models do not agree | 2 | 15 |

- With these the file has 1,162 requirements from six documents.
- Two of the first 114 from the second circular were left out: one falls on foster parents, and one names no party and is in part the state's task.
- After the second reading, sentences that said more or less than the quote were put right (`settled_by`).
- Left out in the first reading: what falls only on hospitals, the state or the patient, and sentences that say something is "important" without asking for it.
- The circulars' rules on hospital bills (spesialisthelsetjenesteloven chapter 5) do not fall on a kommune and are not here.

## Sixteen circulars of the ministries, 25 December 2026

The owner gave the project 21 pages from regjeringen.no with their attachments and the site's robots.txt, fetched that day by a program that gave its own name. Seventeen of them ask something of a kommune and were read; sixteen are in the file. All are marked "Gyldig" by the ministry. Some are from 1996 and 2007, so that mark does not show that they fit the law of today, and both models were asked that too (`law_today`).

The method is the same: Claude Fable 5.2 read each circular whole beside the laws, a program held every quote to the circular's text and every quote from the law to the section, and Claude Opus 5.6 judged each sentence without seeing the first answer. No person has checked them. 76 requirements rested on laws the readers did not have at first (above all the regulation of 1988 on motor vehicles in utmark). Both models judged those again with the right texts; the second round is the one in the file.

| Circular | Requirements | sharper | not found | same as the law | another law | models differ | the law is another today |
|---|---|---|---|---|---|---|---|
| [I-4/2015](https://www.regjeringen.no/no/dokumenter/rundskriv-i-42015/id2409022/) | 10 | 7 | 0 | 3 | 0 | 0 | 2 |
| [I-5/2017](https://www.regjeringen.no/no/dokumenter/rundskriv-i-52017-om-a-utrede-potensialet-for-rehabilitering/id2564942/) | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| [I-4/2017](https://www.regjeringen.no/no/dokumenter/rundskriv-i-42017-om-helse--og-omsorgstjenestelovgivningens-anvendelse-ved-lavterskeltilbud--sarlig-om-krav-til-dokumentasjon-og-diagnostisering/id2563593/) | 20 | 11 | 0 | 7 | 1 | 1 | 0 |
| [I-2/2016](https://www.regjeringen.no/no/dokumenter/rundskriv-i-22016-om-forebyggende-hjemmebesok-i-kommunene/id2503186/) | 4 | 1 | 0 | 2 | 1 | 0 | 0 |
| [I-4/2021](https://www.regjeringen.no/no/dokumenter/rundskriv-I-4-2021/id2873861/) | 7 | 4 | 0 | 3 | 0 | 0 | 0 |
| [I-4/2024](https://www.regjeringen.no/no/dokumenter/om-brukerstyrt-personlig-assistanse/id3069797/) | 5 | 3 | 0 | 2 | 0 | 0 | 0 |
| [I-6/2015](https://www.regjeringen.no/no/dokumenter/rundskriv-i-62015/id2410457/) | 6 | 4 | 0 | 2 | 0 | 0 | 0 |
| [H-5/18](https://www.regjeringen.no/no/dokumenter/samfunnssikkerhet-i-planlegging-og-byggesaksbehandling/id2616041/) | 74 | 41 | 0 | 21 | 2 | 10 | 1 |
| [H-8/15](https://www.regjeringen.no/no/dokumenter/rundskriv-til-plan--og-bygningsloven--29-4.-byggverks-plassering-hoyde-og-avstand-fra-nabogrense/id2425382/) | 41 | 26 | 1 | 7 | 2 | 5 | 1 |
| [H-4/21](https://www.regjeringen.no/no/dokumenter/h-421-etablering-av-ladepunkter-og-ladestasjoner-for-elektrisk-drevne-kjoretoy-elbiler-og-fartoy-med-batterielektrisk-fremdrift-forholdet-til-plan-og-bygningsloven-mv/id2871435/) | 13 | 6 | 0 | 4 | 0 | 3 | 0 |
| [T-2/16](https://www.regjeringen.no/no/dokumenter/miljoforvaltningens-innsigelsespraksis/id2504971/) | 3 | 2 | 0 | 1 | 0 | 0 | 0 |
| [H-6/18](https://www.regjeringen.no/no/dokumenter/lover-og-retningslinjer-for-planlegging-og-ressursutnytting-i-kystnare-sjoomrader/id2616581/) | 111 | 57 | 1 | 50 | 0 | 3 | 4 |
| [M-2/2021](https://www.regjeringen.no/no/dokumenter/m-22021-driveplikt-omdisponering-og-deling-etter/id2849409/) | 118 | 67 | 10 | 14 | 14 | 13 | 0 |
| [M-1/2021](https://www.regjeringen.no/no/dokumenter/rundskriv/id3166053/) | 123 | 76 | 11 | 12 | 13 | 11 | 5 |
| [T-1/96](https://www.regjeringen.no/no/dokumenter/t-196-motorferdsel-i-utmark/id278801/) | 88 | 57 | 12 | 9 | 0 | 10 | 15 |
| [T-3/07](https://www.regjeringen.no/no/dokumenter/t-307-/id475481/) | 64 | 32 | 8 | 15 | 3 | 6 | 5 |

- "The law is another today" means that both models say so. For 19 more, one of them does.
- One row in H-6/18 was first marked too: both models saw that the duty of ports to receive vessels stands in § 27 of havne- og farvannsloven and not in § 32, as the circular writes. The duty is the same and only the number is another, so it is marked as holding (QA on #723).
- The models read the law of today and the circular, not the law as it was. That a sentence does not fit does not say when the law changed, or that it ever fitted.
- Examples: friluftsloven § 35 lets a kommune mark routes itself, where the circular says it must apply; plan- og bygningsloven § 19-2 has no rule about negative statements from other authorities; snowmobile trails are fixed by the kommune itself under motorferdselloven § 4a.
- Left out: a circular on a refund for child welfare costs up to 2016, one sentence that falls on the state, one that falls on the owner of a beach, and one that a page break cuts in two. The other four of the 21 pages are H-2/14, which was here already, A-1/2026 (rates), H-3/26 (the state grant) and one with no requirement on a kommune.
- 65 sentences by the first model said more or less than the quote; they were put right (`settled_by`).
- A new motorferdsellov of 19 June 2026 is passed but not in force. T-1/96 was not held against it.

## A third reading of 87 rows from the health circular, 25 December 2026

In issue #706 an outside agent (Claude Fable 5.2, the same model as the first reader, which did not see its answers) read again the 87 rows where the first reader said that the health circular goes further than the law's words ([its note](2026-12-25-third-reading-health-circular-sharper.md)). All 87 quotes stood on the page that day. It agreed on 70, disagreed on 16 and could not tell on one. Claude Opus 5.6 looked at the 17 beside the law's text, knowing all the answers, and found that in five the law says the same. That answer stands in `later_reading`, and the two first models' answers are kept:

| Row | Where the law says it |
|---|---|
| `384:2` no waiting list when a place is the only sound offer | helse- og omsorgstjenesteloven § 3-2 a first paragraph: the kommune must offer the place; its waiting list is for those who can live at home |
| `504:1` refer the patient on | helsepersonelloven § 4 second paragraph |
| `572:1` meet those who stay in the kommune | § 3-9 c; who the kommune answers for stands in § 3-1, which the circular names |
| `605:1` the patient, with relatives, takes part when a service is changed | kvalitetsforskriften (27 June 2003 no. 792) § 3 |
| `608:1` respect for self-determination and dignity | the same regulation § 1; the reader had pointed to the regulation for the elderly alone |

Three of the five are close to the line. Kvalitetsforskriften (`605:1`, `608:1`) covers nursing and care services, while the circular speaks of all the services, and its § 1 says what the regulation is for. In `504:1` the law puts the duty on health personnel, not on the kommune. A jurist may put these back.

The other twelve stay as they were. There the law has the duty, but the circular adds a word that is not in it: "kapasitet", "samlet", that routines must say who answers for the patient. That is what "goes further than the law's words" means here, and a jurist may draw the line in another place. The table under "How" is from before this; the health circular now has 75 that go further, 116 where the law says the same, 13 where the models do not agree and 7 that name another law.
