---
title: "A sample of 100 of the places AI has read as a duty for the kommune"
type: lab
date: 2026-12-31
status: proposed
source: "core/publish/drafts/duty_finds.jsonl at main 479982bc (1,839 rows); the sections' text from the portal's own data files, data/doc/<id>.json at forvaltningstvilling.no, build bd05f2a3a4a71b6fb (Lovdata's open packs: laws of 24 December 2026, regulations of 29 December 2026), fetched 30 December 2026 at 23:45 UTC"
related:
  issues: [745]
---

# A sample of 100 of the places AI has read as a duty for the kommune

**Of 100 rows drawn by hash, this reading finds a duty on the kommune in the section of 86: 86 %, with a 95 % interval (Wilson) from 78 to 91 %. For the 55 rows marked `borderline` it is 46, or 84 % (72 to 91 %); for the 45 that are not, it is 40, or 89 % (77 to 95 %).** The figure depends on where three lines are drawn, and the next section gives it for each of them: it is 80 % if the quoted words themselves must be the duty, and 67 % if a limit on something the kommune may choose does not count.

This is an AI's reading, not a lawyer's. It was made by Claude Fable 5.2 (claude-fable-5-2), an AI model, run in Claude Code, on 31 December 2026, for the fork jedi-raa/opengovernancelab. No person has checked it. It changes no row and nothing on the portal.

**The reader is one of the two models that made the rows.** All 1,839 rows carry `generated_by` Claude Opus 5.6 and `confirmed_by` Claude Fable 5.2. This reading is Fable 5.2 again, so it is not independent of the rows: an error the model made on 22 December it can make again today. A reading by another model, or by a lawyer, would be a harder test.

## The counts

| | Rows | A duty on the kommune | Share | 95 % interval (Wilson) |
| --- | --- | --- | --- | --- |
| All rows | 100 | 86 | 86 % | 78 to 91 % |
| Marked `borderline` | 55 | 46 | 84 % | 72 to 91 % |
| Not marked `borderline` | 45 | 40 | 89 % | 77 to 95 % |

The other 14:

| Verdict | Rows | Of them `borderline` |
| --- | --- | --- |
| A rule on who has authority | 6 | 2 |
| A duty on somebody else | 3 | 3 |
| A right or a possibility | 2 | 1 |
| Not in force | 2 | 2 |
| Cannot tell | 1 | 1 |
| Not found | 0 | 0 |

Every one of the 100 sections was found in the data files, and every quote stands word for word in its section today (a program compared them, with spaces evened out and nothing else changed). Of the 100 rows, 45 are in laws (38 duties) and 55 in regulations (48 duties).

**The same sample with the lines drawn harder.** Three marks in the table say how a duty was counted. Each takes rows away from the 86 if a reader will not count them:

| What is counted as a duty on the kommune | All 100 | `borderline` (55) | Not `borderline` (45) |
| --- | --- | --- | --- |
| As above: the section has a duty | 86 (78 to 91 %) | 46 (72 to 91 %) | 40 (77 to 95 %) |
| Only where the quoted words are the duty (without the 6 marked "elsewhere") | 80 (71 to 87 %) | 44 (68 to 88 %) | 36 (66 to 89 %) |
| Without the 19 marked "limit" | 67 (57 to 75 %) | 27 (36 to 62 %) | 40 (77 to 95 %) |
| With no mark at all | 39 (30 to 49 %) | 8 (8 to 26 %) | 31 (54 to 80 %) |

- **"limit" (19 rows):** the section's main rule is a "kan", or a scheme the kommune has chosen to have, and the duty is a limit or a form for it: a fee that may not be above cost, a regulation that must follow a goal, a time limit that must be set when an order is given. This is the kind the note of 22 December calls borderline, and all 19 are marked `borderline` in the rows. Whether they count is the question that moves the figure most. Without them the share for the `borderline` rows is 49 %, and for the others it is unchanged.
- **"elsewhere" (6 rows):** the quoted words say who decides, or give a right, and the duty stands in another sentence of the same section. The portal lists sections, so the section is counted; but the words shown beside it do not show the duty.
- **"not named" (28 rows):** the section does not say "kommunen" or name a body of one where the duty stands. It names a role ("bevillingsmyndigheten", "vannregionmyndigheten", "organet", "ansvarlig myndighet") or nobody, and another section says that this is the kommune or the fylkeskommune. In six of them (rows 3, 44, 62, 75, 94 and 95) the duty is on a wider group that a kommune is one of.

QA's 15 rows on 22 December gave 10 duties and 2 rules on who has authority. Counted that way, this sample has 86 and 6: 92 of 100 (85 to 96 %).

## How the lines were drawn

The issue gives six verdicts. These are the rules I held to:

1. **The kommune** is a kommune, a fylkeskommune or a body or service of one: kommunestyret, fylkestinget, the public school, the health station, the child welfare service, the fire service, the election board, the property tax office, a kommune-owned enterprise.
2. **The verdict is for the section,** read whole, since the portal lists places. Where the duty is not in the quoted words, the row is marked "elsewhere".
3. **A ban counts** as a duty ("kan ikke", "må ikke"), and so does a limit on a power. Where the power itself is the kommune's free choice, the row is marked "limit".
4. **A rule on who has authority** is a section that says which body decides, or where a complaint goes, and asks for nothing to be done. A bar on delegation is put here too (row 68).
5. **A right** is a section that gives a person a right and does not say who must meet it (rows 5 and 16). Where the section names the kommune as the one that must answer (row 64, sameloven § 3-3), it is counted as a duty on the kommune.
6. **A duty on somebody else** is used where the duty is on an undertaking that the state or private owners mostly run (child welfare institutions, private schools). A duty on every kindergarten is counted for the kommune, with the mark "not named", since running kindergartens is an ordinary kommune task; that line could be drawn the other way.
7. **Not in force** follows the document's `in_force_state` in the data file. `in_force_open` (arkivlova of 2025, barnevernsloven, matrikkellova: in force, with parts left for the King to set) is read as in force. Forskrift om kontrollutvalg og revisjon has the state `not_read`, because its date is written in words (from the first meeting of the councils elected in 2019); I read it as in force.

## How it was done

1. **The sample.** A program read `core/publish/drafts/duty_finds.jsonl` (1,839 rows, each `id` once), sorted the rows by the SHA-256 of the `id` string in UTF-8, as lower-case hex, ascending, and took the first 100. The first is `duty-2017-04-26-519-756cfc51` and the last `duty-2025-12-19-2729-ba3c592c`; the table is in that order. 55 of the 100 are `borderline`; in the whole file 908 of 1,839 are.
2. **The text.** The 100 rows are in 65 laws and regulations. Each one's file was fetched once from `https://forvaltningstvilling.no/data/doc/<id>.json`, after `data/build.json` and `data/documents.json`. No program asked for lovdata.no or for Lovdata's packs.
3. **The reading.** I read every one of the 100 sections whole and gave the verdict myself; no word rule made a verdict. For some rows I opened other sections of the same document to see who a role is, or whether a document covers kommunes (for example yrkestransportlova § 12, vannforskriften § 20, arkivlova § 3, the chapter headings of bevaringsforskrifta, alkoholforskriften § 5-2).
4. **The interval.** For k duties among n rows, with p = k/n and z = 1.959964: the centre is (p + z²/2n) / (1 + z²/n) and the half-width is z · √(p(1 − p)/n + z²/4n²) / (1 + z²/n). A program counted and computed; the shares are rounded to whole per cent.

## What limits it

- **Not blind.** I saw each row's quote and its `borderline` mark beside the section when I read it. I did not see any earlier reasoning, since the rows hold none.
- **One reader, one pass.** No second reader, and no person. I did not go back over the 86 a second time.
- **Only the section, and now and then its neighbours.** Other laws were not opened. Where a duty rests on another law (pasient- og brukerrettighetsloven behind row 5, plan- og bygningsloven § 6-2 behind row 19), the verdict is on what the section itself says.
- **The interval is for this reader's verdicts.** It says how far a share of 100 drawn rows can be from the share of all 1,839 by the same reader. It does not hold the reader's own errors, and rows from the same law are not independent of each other (seven of the 100 are in opplæringsforskrifta, six in opplæringslova and five in plan- og bygningsloven).
- **The sample has more `borderline` rows than the file** (55 % against 49 %). Weighted to the file's mix, the share for all rows is 86 % still (0.494 × 84 % + 0.506 × 89 %).
- **It measures only what is on the list.** It says nothing of duties the list lacks; [the check against a delegation register](2026-12-24-kommune-duties-against-a-delegation-register.md) is about those.
- The text is that of the portal's build of 29 December 2026. Whether a section has changed since the rows were written on 22 December was not looked at, beyond that every quote still stands.

## The 100 rows

"Marks" are explained under the counts: "limit", "elsewhere", "not named". The last column gives the reason for every row that is not a duty on the kommune, and a short note for a row with a mark.

| # | `id` | Section | `borderline` | Verdict | Marks | Why, or a note |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `duty-2017-04-26-519-756cfc51` | Forskrift om forvaltning av bever, § 3 | yes | a duty on the kommune | limit | The kommune may open the hunt; if it does, its regulation must follow the goal in § 2 and naturmangfoldloven § 16. |
| 2 | `duty-1999-01-29-6-f8144b84` | IKS-loven, § 38 | yes | cannot tell |  | A rule on liability for damage. It falls on the participants of an inter-kommune company, which are kommunes, and on each board member and manager alike. Whether a liability rule is a kommune duty is a lawyer's question. |
| 3 | `duty-2025-06-20-96-ff3b2c7c` | Arkivlova, § 10 | no | a duty on the kommune | not named | A ban for every public body ("eit organ"); § 3 of the law says that covers kommunes. |
| 4 | `duty-2018-10-19-1584-11f30e5a` | Forskrift om helsestasjons- og skolehelsetjenesten, § 9 | no | a duty on the kommune |  |  |
| 5 | `duty-1994-08-05-55-8974b45c` | Smittevernloven – smvl, § 6-1 | yes | a right or a possibility |  | A right for anyone to help against infection. The section does not say who must give it; § 7-1 puts it on the kommune and other sections on the state's health trusts. |
| 6 | `duty-2019-06-21-70-de483b30` | Havne- og farvannsloven, § 36 | yes | a duty on the kommune | limit | The kommune may charge the fee; if it does, the fee may cover only the costs listed. |
| 7 | `duty-2023-08-08-1312-80ec7a16` | Forskrift om midler til satsing på bærekraftig matproduksjon og verdiskaping i nord, § 9 | no | a rule on who has authority |  | Says only that Troms fylkeskommune makes the decisions on grants, and that it may give exemptions from two time limits. |
| 8 | `duty-2008-06-27-71-c2d9dc55` | Plan- og bygningsloven – pbl, § 11-15 | no | a duty on the kommune | elsewhere | The quoted words say who adopts the plan. The duties are in the next sentences: a changed part must be heard again, and the plan must be announced and sent to the state bodies. |
| 9 | `duty-2024-06-03-900-163c0fc5` | Opplæringsforskrifta, § 1-6 | yes | a duty on the kommune | not named | The duty is on whoever runs the school. |
| 10 | `duty-1917-06-01-1-2e9cbbb6` | Skjønnsprosessloven – skjl, § 14 | no | a duty on the kommune |  |  |
| 11 | `duty-2011-06-24-30-2e6b9d18` | Helse- og omsorgstjenesteloven – hol, § 8-1 | no | a duty on the kommune |  |  |
| 12 | `duty-2023-06-09-30-589b694a` | Opplæringslova, § 25-1 | no | a duty on the kommune |  |  |
| 13 | `duty-2008-06-27-71-1eea79fa` | Plan- og bygningsloven – pbl, § 18-7 | no | a rule on who has authority |  | Says that the kommune settles the assumed permitted use where no plan does, and that kommunestyret may set other factors. Nothing has to be done unless a refund case comes up. |
| 14 | `duty-2026-06-19-53-b0fd33ef` | Motorferdselloven, § 43 | yes | not in force |  | Found, but not in force: the motorferdsel law of 2026 has "Kongen bestemmer" as its date, and the data has no decree that sets it in force. As worded it is a limit on a fee the kommune may choose to charge. |
| 15 | `duty-2023-06-09-30-04724ba1` | Opplæringslova, § 11-10 | no | a duty on the kommune |  |  |
| 16 | `duty-2021-06-18-97-5a30991f` | Barnevernsloven – bvl, § 1-6 | no | a right or a possibility |  | A right for the child, in one sentence. The section does not say who must meet it. |
| 17 | `duty-2025-02-28-375-1a6441f2` | Vegdata- og trafikkinformasjonsforskriften, § 6-2 | no | a duty on the kommune |  |  |
| 18 | `duty-2024-06-03-900-b5380d7c` | Opplæringsforskrifta, § 15-29 | yes | a duty on the kommune | not named | Says what a certificate must hold; the fylkeskommune writes it, but the section does not say so. |
| 19 | `duty-2021-05-28-1666-33d5a7a3` | Statlige planretningslinjer for differensiert forvaltning av strandsonen langs sjøen, kap. 8 | yes | a duty on the kommune |  | A state planning guideline, not a section of a regulation in the usual sense. Its chapter 5 says kommunes shall build on it; several of the sentences here are "bør". |
| 20 | `duty-2005-06-08-538-f04ddb4d` | Alkoholforskriften, § 5-5 | no | a duty on the kommune | not named | "Bevillingsmyndigheten" is the kommune for this test (§ 5-2). |
| 21 | `duty-2019-06-07-714-219e7591` | Budsjett- og regnskapsforskriften for kommuner og fylkeskommuner mv., § 6-2 | yes | a duty on the kommune |  |  |
| 22 | `duty-1995-05-12-23-c9db68ed` | Jordlova – jl, § 6 | no | a duty on the kommune |  |  |
| 23 | `duty-2018-06-22-83-262ad1f4` | Kommuneloven, § 7-10 | no | a duty on the kommune |  |  |
| 24 | `duty-2019-06-07-714-1149328c` | Budsjett- og regnskapsforskriften for kommuner og fylkeskommuner mv., § 5-13 | no | a duty on the kommune |  |  |
| 25 | `duty-2025-12-19-2729-55429610` | Bevaringsforskrifta, § 55 | no | a duty on the kommune | not named | No body is named; the chapter heading says the rules are for kommunes and fylkeskommunes. |
| 26 | `duty-2022-12-22-2474-88bb925d` | Kvalitets- og godkjenningsforskriften, § 8 | yes | a duty on somebody else |  | A duty on the child welfare institution. The regulation covers state, kommune and private institutions (§ 1), so it reaches a kommune only where it owns one. |
| 27 | `duty-1975-06-06-29-c94dd22c` | Eigedomsskattelova, § 8A-4 | yes | a duty on the kommune | limit | Kommunestyret may raise the values; if it does, not by more than 10 per cent a year. Property tax itself is the kommune's choice. |
| 28 | `duty-2012-06-19-600-ffc93902` | Forskrift om kommunal håndheving av politivedtekter, § 8 | yes | a duty on the kommune | limit | Holds only for a kommune that has chosen to enforce its police by-laws itself; it must then name an appeal body. |
| 29 | `duty-1963-06-21-23-8c4d819b` | Veglova – vegl, § 29 | yes | a duty on the kommune | limit, elsewhere | The quoted words say who decides which line to measure from. The duty is in the sixth paragraph: before a fylkeskommune sets another limit it must hear the kommune and tell the owners in writing. |
| 30 | `duty-2021-05-31-1825-6a2e0fb5` | Forskrift om rammeplan for skolefritidsordningen, kap. 2.6 | no | a duty on the kommune |  |  |
| 31 | `duty-2023-10-13-1632-670fe494` | Forskrift om fosterhjem, § 16 | no | a duty on the kommune |  |  |
| 32 | `duty-2021-08-13-2511-a739512b` | Forskrift om tilskudd til fartøyvern, § 14 | yes | a duty on the kommune | limit | The fylkeskommune may claim a grant back; if it does, it must say so in writing with a time limit. The same holds for Sametinget. |
| 33 | `duty-2008-12-19-1480-c419ed83` | Forskrift om valg til Sametinget, § 58 | no | a duty on the kommune |  |  |
| 34 | `duty-2010-03-26-488-34bb4b31` | Byggesaksforskriften (SAK 10), § 6-4 | yes | a duty on the kommune | not named | Says what the kommune's permit must cover; the kommune is not named. |
| 35 | `duty-2024-11-05-2662-84facbff` | Valgforskriften, § 11-4 | yes | a duty on the kommune | not named | "Valgmyndighetene" are the election boards of the kommune and the fylkeskommune. |
| 36 | `duty-2023-06-09-30-163416ef` | Opplæringslova, § 10-7 | no | a duty on the kommune |  |  |
| 37 | `duty-2025-06-20-102-24d2baf8` | Viltressursloven, § 42 | no | a duty on the kommune |  |  |
| 38 | `duty-2008-06-27-71-3bdf13cc` | Plan- og bygningsloven – pbl, § 11-17 | yes | a duty on the kommune | limit | Holds when a small change to the plan is made on delegated authority. |
| 39 | `duty-2024-06-03-900-00814702` | Opplæringsforskrifta, § 9-52 | yes | a duty on the kommune | not named | Says what goes on a certificate; the school that writes it is not named. |
| 40 | `duty-2021-06-18-97-7312c83d` | Barnevernsloven – bvl, § 15-7 | yes | a duty on the kommune | limit | A ban: the kommune may hire private help, but not for the five tasks listed. |
| 41 | `duty-2024-06-03-900-906ea58d` | Opplæringsforskrifta, § 9-53 | yes | a duty on the kommune | not named | No body is named for the first paragraph; the fylkeskommune is named in the second, with a "kan". |
| 42 | `duty-2002-06-14-20-5d3013e4` | Brann- og eksplosjonsvernloven, § 40 | yes | a duty on the kommune | limit, not named | The supervising body (the kommune or the state directorate) may issue an order; if it does, the order must tell of the right to sue. |
| 43 | `duty-2010-03-26-9-932a709d` | Vergemålsloven – vgml, § 57 | no | a duty on the kommune |  |  |
| 44 | `duty-1992-11-20-854-7ecf1663` | Forskrift om registrering og melding av vigsel, § 1 | yes | a duty on the kommune | not named | A duty on whoever performs the wedding: four groups, of which the kommune's own (the mayor and others) is one. |
| 45 | `duty-2002-06-21-45-d4961622` | Yrkestransportlova, § 9h | yes | a duty on the kommune | limit, not named | "Løyvestyresmakta" is the fylkeskommune here (§ 12). It may order a taxi centre to put things right; if it does, it must set a time limit. |
| 46 | `duty-2026-05-29-941-962c0972` | Psykisk helsevernforskriften, § 11 | yes | a duty on the kommune |  |  |
| 47 | `duty-2020-11-06-127-a7dc38ba` | Integreringsloven, § 14a | no | a duty on the kommune | not named | Says what the programme must hold; other sections say that the kommune provides it. |
| 48 | `duty-2025-06-20-96-ac4089b1` | Arkivlova, § 18 | no | a duty on the kommune |  | Mostly duties on Nasjonalarkivet; the second paragraph is on archive institutions, those of kommunes among them. |
| 49 | `duty-2011-06-24-30-fc58e352` | Helse- og omsorgstjenesteloven – hol, § 12-6 | no | a duty on the kommune |  |  |
| 50 | `duty-2021-06-18-97-13e6e8be` | Barnevernsloven – bvl, § 1-9 | no | a duty on the kommune |  | "Barnevernet" is both the kommune's service and the state's. |
| 51 | `duty-2014-09-02-1128-05a3ba26` | Bruforskrift for fylkesveg, § 4 | yes | a duty on the kommune | limit | Holds for a fylkeskommune that wants to depart from the road standard. |
| 52 | `duty-1997-06-13-55-b2a81ecd` | Serveringsloven, § 15 | yes | a duty on the kommune | limit | The kommune may set opening hours; a decision to shorten them cannot take effect until three months later. |
| 53 | `duty-2024-06-03-901-7cc67cd2` | Privatskoleforskrifta, § 6-31 | yes | a duty on somebody else |  | The regulation is for private schools approved under privatskolelova. No kommune or fylkeskommune is named, and the duty to hold exams is the school's. |
| 54 | `duty-2018-10-19-1584-02ecd15d` | Forskrift om helsestasjons- og skolehelsetjenesten, § 8 | no | a duty on the kommune |  |  |
| 55 | `duty-2025-06-24-1643-b73bc10b` | Forskrift om høyere yrkesfaglig utdanning ved Trøndelag høyere yrkesfagskole, § 6-1 | yes | a duty on the kommune | not named | Rules for the vocational college that Trøndelag fylkeskommune owns; the college writes the diploma. |
| 56 | `duty-2006-06-16-20-e1005d21` | Nav-loven, § 14 | no | a duty on the kommune |  | A duty shared with the state's labour and welfare agency. |
| 57 | `duty-2011-12-16-1349-ad3e1421` | Forskrift om egenandel for helse- og omsorgstjenester, § 9 | yes | a duty on the kommune | limit | The kommune may charge for the service; the charge must not be above its own cost. |
| 58 | `duty-2024-06-03-900-810f08b3` | Opplæringsforskrifta, § 15-15 | no | a rule on who has authority |  | Says that the rules in §§ 9-19 and 9-24 hold for adults too, and that the kommune is the one that decides the applications. |
| 59 | `duty-2023-06-09-30-bfb794c2` | Opplæringslova, § 10-4 | no | a duty on the kommune |  |  |
| 60 | `duty-2004-06-01-931-b83b84ae` | Forurensningsforskriften, § 1-2 | yes | a duty on the kommune |  | The kommune sets the limits, and may leave it only where a leak would do no harm worth naming. |
| 61 | `duty-2016-03-18-264-1a91fbeb` | Forskrift om parkering for forflytningshemmede, § 4 | no | a duty on the kommune |  |  |
| 62 | `duty-2025-12-17-2647-c7b2ce06` | Arkivforskrifta, § 15 | yes | a duty on the kommune | not named | A duty on every public body that keeps a journal; kommunes are among them by arkivlova § 3. |
| 63 | `duty-2009-12-22-1745-f53f8efa` | Forskrift om regulering av sel på norskekysten, § 6 | yes | a duty on the kommune | limit | The fylkeskommune may give a permit to hunt seal; not in the breeding seasons. |
| 64 | `duty-1987-06-12-56-ad23b1ae` | Sameloven – samel, § 3-3 | yes | a duty on the kommune |  | Worded as a right, but the body that must answer is named: a kommune or fylkeskommune in the Sami language area. Also on state bodies. |
| 65 | `duty-2022-12-22-2474-ef25500d` | Kvalitets- og godkjenningsforskriften, § 10 | yes | a duty on somebody else |  | A duty on the child welfare institution, as row 26. |
| 66 | `duty-2026-06-19-53-8421e6b5` | Motorferdselloven, § 53 | yes | not in force |  | Found, but not in force: the same law as row 14. As worded it is a limit on a fine the kommune may choose to set. |
| 67 | `duty-2008-06-27-71-67ca6b87` | Plan- og bygningsloven – pbl, § 17-1 | yes | a duty on the kommune | limit | Two bans on how the kommune may use development agreements. |
| 68 | `duty-2018-06-22-83-44374835` | Kommuneloven, § 9-2 | yes | a rule on who has authority |  | Says what kommunestyret may hand to the council in a parliamentary system and what it must keep. It is a rule on who can decide; nothing has to be done. |
| 69 | `duty-2024-06-03-901-d9e74d18` | Privatskoleforskrifta, § 6-51 | no | a duty on the kommune |  |  |
| 70 | `duty-2005-06-17-101-5eb01673` | Matrikkellova, § 26 | no | a duty on the kommune |  |  |
| 71 | `duty-2017-04-26-519-f9c0a40b` | Forskrift om forvaltning av bever, § 4 | yes | a duty on the kommune | limit | The kommune may change or close the hunt; if it does, by regulation. |
| 72 | `duty-1992-12-04-915-5724ca4a` | Forskrift til sosialtjenesteloven, § 8-3 | yes | a duty on the kommune | limit | The kommune may set payment; not above its own cost. The wording is nearly the same as in row 57. |
| 73 | `duty-1992-06-26-86-6ac6c59c` | Tvangsfullbyrdelsesloven – tvangsloven, § 2-16 | yes | a duty on the kommune | limit | Holds when the kommune chooses to take a lien for a claim; it then follows §§ 7-17 to 7-19. |
| 74 | `duty-2024-06-03-900-14f887cc` | Opplæringsforskrifta, § 9-19 | yes | a duty on the kommune | not named | Worded as what the pupil shall get; the school that must give it is not named. |
| 75 | `duty-2005-06-17-64-d7f2c523` | Barnehageloven – bhl, § 9 | yes | a duty on the kommune | not named | A duty on every kindergarten, private ones too. It is the kommune's only where the kommune is the owner. |
| 76 | `duty-2006-12-15-1446-eaabff08` | Vannforskriften, § 23 | yes | a duty on the kommune | not named | "Vannregionmyndigheten" is a fylkeskommune (§ 20). |
| 77 | `duty-2022-07-01-1280-ed46fde3` | Forskrift om ekstrautbetaling av produksjonstilskudd i 2022, § 7 | no | a rule on who has authority |  | Says that the kommune makes the decisions on the grant and where a complaint goes. |
| 78 | `duty-2011-06-24-30-a0b982de` | Helse- og omsorgstjenesteloven – hol, § 10-8 | no | a duty on the kommune |  |  |
| 79 | `duty-2020-12-15-2912-cda4d9a7` | Integreringsforskriften, § 24 | yes | a duty on the kommune | not named | Exemption is given on application when one of five things is shown; the kommune is named only in the last paragraph. |
| 80 | `duty-2005-06-17-79-008a1ca5` | Akvakulturloven, § 8 | no | a duty on the kommune |  |  |
| 81 | `duty-2008-12-19-1480-830fb095` | Forskrift om valg til Sametinget, § 80 | yes | a duty on the kommune | not named | Sends the reader to arkivlova for how election material is kept; no body is named. |
| 82 | `duty-1975-06-06-29-543f3f4b` | Eigedomsskattelova, § 14 | yes | a duty on the kommune | limit | Holds for a kommune that has chosen to have property tax. |
| 83 | `duty-1963-06-21-23-cb3ad67b` | Veglova – vegl, § 43 | no | a duty on the kommune | elsewhere, not named | The quoted words say who decides. The duty is in the third paragraph: the road authority keeps the watercourse under an approved exit open. |
| 84 | `duty-2019-06-17-904-1feeb436` | Forskrift om kontrollutvalg og revisjon, § 6 | yes | a duty on the kommune |  |  |
| 85 | `duty-2011-12-21-1471-bfe92027` | Forskrift om kvalifiseringsprogram og -stønad, § 19 | yes | a duty on the kommune | not named | A transition rule from 1 January 2012; the kommune pays the supplement but is not named here. The rule has most likely done its work. |
| 86 | `duty-2016-01-08-12-078116af` | Forskrift om forvaltning av hjortevilt, § 36 | yes | a rule on who has authority |  | Says where a complaint goes: to statsforvalteren, Landbruksdirektoratet or fylkestinget. |
| 87 | `duty-2023-10-13-1632-a6f0db48` | Forskrift om fosterhjem, § 14 | no | a duty on the kommune |  |  |
| 88 | `duty-2023-06-09-30-8e3f5b7a` | Opplæringslova, § 5-4 | no | a duty on the kommune | elsewhere, not named | The quoted words are a right for pupils and others. The duty is in the first paragraph: upper secondary teaching, which the fylkeskommune gives, must follow the goals, the structure and the hours. |
| 89 | `duty-2017-06-21-854-33164df8` | Forskrift om konsekvensutredninger, § 6 | no | a duty on the kommune | elsewhere, not named | The quoted words say who the responsible authority is. The duty is in the first paragraph: the kommune's land-use plan must always have an impact assessment. |
| 90 | `duty-2023-06-09-30-d03c6d2c` | Opplæringslova, § 17-10 | yes | a duty on the kommune |  |  |
| 91 | `duty-2011-11-18-1115-e0b70273` | Forskrift om kommunal betaling, utskrivingsklare pasienter, § 2 | yes | a duty on the kommune |  |  |
| 92 | `duty-2008-06-27-71-b5d760e9` | Plan- og bygningsloven – pbl, § 9-3 | no | a duty on the kommune |  |  |
| 93 | `duty-2021-09-15-2755-facf94fe` | Brann- og redningsvesenforskriften, § 19 | no | a duty on the kommune |  |  |
| 94 | `duty-2025-12-17-2647-393a7851` | Arkivforskrifta, § 49 | yes | a duty on the kommune | not named | A duty on any public body that hands documentation to another. |
| 95 | `duty-2017-06-21-854-d9888aa9` | Forskrift om konsekvensutredninger, § 26 | yes | a duty on the kommune | not named | "Ansvarlig myndighet" is the kommune for its own plans (§ 6), and other bodies for theirs. |
| 96 | `duty-2021-06-18-97-bbf123e3` | Barnevernsloven – bvl, § 14-7 | yes | a duty on the kommune | not named | "Den offentlige parten" is the kommune; the section speaks of "kommunens begjæring". |
| 97 | `duty-2023-02-20-222-92b7f15b` | Forskrift om Kommunal- og distriktsdepartementets tilskudd til FoU-program innen marin bioteknologi i Nord-Norge (Mabit), § 11 | yes | a duty on the kommune | elsewhere | The quoted words say who hears complaints. The duty is in the second paragraph: at least 25 per cent of a grant is held back until the fylkeskommune has the final report. |
| 98 | `duty-2018-09-25-1474-32b9b31b` | Forskrift om fortegnelser over meddommere, § 2 | no | a duty on the kommune |  |  |
| 99 | `duty-2024-06-03-900-57285d2d` | Opplæringsforskrifta, § 1-9 | no | a duty on the kommune |  |  |
| 100 | `duty-2025-12-19-2729-ba3c592c` | Bevaringsforskrifta, § 28 | no | a duty on the kommune | not named | As row 25. |

## Files

Nothing but this note is added. The program that draws the sample and the list of verdicts were kept outside the repository; the sample can be drawn again from the one sentence under "How it was done", and the counts from the table.
