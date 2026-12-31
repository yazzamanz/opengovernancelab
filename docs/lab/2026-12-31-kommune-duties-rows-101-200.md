---
title: "The places AI has read as a duty for the kommune: rows 101 to 200"
type: lab
date: 2026-12-31
status: proposed
source: "core/publish/drafts/duty_finds.jsonl at main 479982bc (1,839 rows); the sections' text from the portal's own data files, data/doc/<kind>-<id>.json at forvaltningstvilling.no, build bd05f2a3a4a71b6fb (Lovdata's open packs: laws of 24 December 2026, regulations of 29 December 2026), fetched 30 and 31 December 2026"
related:
  issues: [745]
---

# The places AI has read as a duty for the kommune: rows 101 to 200

**Of rows 101 to 200 in the fixed order, this reading finds a duty on the kommune in the section of 91: 91 %, with a 95 % interval (Wilson) from 84 to 95 %. For the 49 rows marked `borderline` it is 44, or 90 % (78 to 96 %); for the 51 that are not, it is 47, or 92 % (82 to 97 %).**

**For all rows read so far, 1 to 200, it is 177 of 200: 88 % (83 to 92 %). Marked `borderline`: 90 of 104, or 87 % (79 to 92 %). Not marked: 87 of 96, or 91 % (83 to 95 %).** The figure depends on where three lines are drawn, as in the first note; the counts with harder lines are in the tables below.

This is an AI's reading, not a lawyer's. It was made by Claude Fable 5.2 (claude-fable-5-2), an AI model, run in Claude Code, on 31 December 2026, for the fork jedi-raa/opengovernancelab. No person has checked it. It changes no row and nothing on the portal.

**The reader is one of the two models that made the rows: the one in `confirmed_by`.** All 1,839 rows carry `generated_by` Claude Opus 5.6 and `confirmed_by` Claude Fable 5.2. This reading is Fable 5.2 again, so it is not independent of the rows.

This is the second batch. [The note on rows 1 to 100](2026-12-31-sample-of-100-kommune-duties.md) has the rules for the verdicts and the marks, how the order is made, and the formula for the interval. They are the same here, so that the batches can be added up.

## This batch: rows 101 to 200

| | Rows | A duty on the kommune | Share | 95 % interval (Wilson) |
| --- | --- | --- | --- | --- |
| All rows | 100 | 91 | 91 % | 84 to 95 % |
| Marked `borderline` | 49 | 44 | 90 % | 78 to 96 % |
| Not marked `borderline` | 51 | 47 | 92 % | 82 to 97 % |

The other 9:

| Verdict | Rows | Of them `borderline` |
| --- | --- | --- |
| A rule on who has authority | 4 | 2 |
| A duty on somebody else | 3 | 2 |
| A right or a possibility | 1 | 0 |
| Not in force | 1 | 1 |
| Cannot tell | 0 | 0 |
| Not found | 0 | 0 |

Of the 100 rows, 32 are in laws (29 duties) and 68 in regulations (62 duties). Marks among the duties: "limit" 18 (17 of them `borderline`), "elsewhere" 6, "not named" 31.

| What is counted as a duty on the kommune | All | `borderline` | Not `borderline` |
| --- | --- | --- | --- |
| The section has a duty | 91 of 100 (84 to 95 %) | 44 of 49 (78 to 96 %) | 47 of 51 (82 to 97 %) |
| Only where the quoted words are the duty (without "elsewhere") | 85 of 100 (77 to 91 %) | 41 of 49 (71 to 91 %) | 44 of 51 (74 to 93 %) |
| Without the rows marked "limit" | 73 of 100 (64 to 81 %) | 27 of 49 (41 to 68 %) | 46 of 51 (79 to 96 %) |
| With no mark at all | 44 of 100 (35 to 54 %) | 15 of 49 (20 to 45 %) | 29 of 51 (43 to 69 %) |
| Duties and rules on who has authority together | 95 of 100 (89 to 98 %) | 46 of 49 (83 to 98 %) | 49 of 51 (87 to 99 %) |

## All rows read so far: 1 to 200

| | Rows | A duty on the kommune | Share | 95 % interval (Wilson) |
| --- | --- | --- | --- | --- |
| All rows | 200 | 177 | 88 % | 83 to 92 % |
| Marked `borderline` | 104 | 90 | 87 % | 79 to 92 % |
| Not marked `borderline` | 96 | 87 | 91 % | 83 to 95 % |

The other 23:

| Verdict | Rows | Of them `borderline` |
| --- | --- | --- |
| A rule on who has authority | 10 | 4 |
| A duty on somebody else | 6 | 5 |
| A right or a possibility | 3 | 1 |
| Not in force | 3 | 3 |
| Cannot tell | 1 | 1 |
| Not found | 0 | 0 |

| What is counted as a duty on the kommune | All | `borderline` | Not `borderline` |
| --- | --- | --- | --- |
| The section has a duty | 177 of 200 (83 to 92 %) | 90 of 104 (79 to 92 %) | 87 of 96 (83 to 95 %) |
| Only where the quoted words are the duty (without "elsewhere") | 165 of 200 (77 to 87 %) | 85 of 104 (73 to 88 %) | 80 of 96 (75 to 89 %) |
| Without the rows marked "limit" | 140 of 200 (63 to 76 %) | 54 of 104 (42 to 61 %) | 86 of 96 (82 to 94 %) |
| With no mark at all | 83 of 200 (35 to 48 %) | 23 of 104 (15 to 31 %) | 60 of 96 (53 to 72 %) |
| Duties and rules on who has authority together | 187 of 200 (89 to 96 %) | 94 of 104 (83 to 95 %) | 93 of 96 (91 to 99 %) |

In each cell the interval is Wilson's 95 % interval for that count.

## How this batch was done

1. **The rows.** The same order as in the first note: all 1,839 rows of `core/publish/drafts/duty_finds.jsonl` sorted by the SHA-256 of the `id` string in UTF-8, as lower-case hex, ascending. This batch is rows 101 to 200 in that order, from `duty-2005-06-17-101-51bc2e94` to `duty-2017-09-01-1334-3d8874a5`. 49 of them are `borderline`.
2. **The text.** The 100 rows are in 66 laws and regulations. 25 of the files were kept from the first batch; the other 41 were fetched once each from `https://forvaltningstvilling.no/data/doc/<kind>-<id>.json`. All are of the same build. No program asked for lovdata.no or for Lovdata's packs.
3. **Found, and word for word.** All 100 sections are in the data files, and every quote stands word for word in its section (a program compared them, with spaces evened out and nothing else changed).
4. **The reading.** I read the sections ten at a time, each one whole, wrote the ten verdicts, and committed before the next ten. For some rows I opened another section of the same document to see who a role is or what the document covers; the notes in the table name the section.
5. **Not in force.** One row (163) is in the motorferdsel law of 2026, which has no date. Row 198 is in a regulation the data file gives as in force in part; its own § 25 shows that it is in force, and it is read so. Rikspolitiske retningslinjer for barn og planlegging (row 109) has no date in the data and is read as in force.

## What to know about this batch

- **Not blind, one reader, one pass,** as in the first note. I saw each quote and its `borderline` mark beside the section.
- **A line I drew more strictly here than in the first batch.** Rules for a kommune enterprise, an inter-kommune political council or a task community hold only for kommunes that have chosen to have one. Here such rows have the mark "limit" (116, 121, 132, 143, 147). In the first batch row 21, on the accounts of kommune enterprises, has no mark. By the rule it should have had "limit"; the first note's count "without the rows marked limit" would then be 66 and not 67. The tables above use the first note's marks as they stand.
- **Six rows are rules that have most likely done their work:** applications and offers for fish farming capacity in 2017–2018, 2020, 2022 and 2024 (rows 105, 128, 148, 183, 196) and a transition rule from 2009 (row 146); row 85 in the first batch is of the same kind. They are counted as duties, since the sections stand in the regulations in force, but nobody has anything left to do under them.
- **Two rows are one sentence.** Rows 115 and 189 quote the same sentence of the planning guideline for the shore zone: the data has point 10 whole as one section and its sub-point 10.1 as another. Both are counted.
- **Boards beside the fylkeskommune.** Rows 107 and 149 are duties on yrkesopplæringsnemnda and prøvenemnda, which the fylkeskommune appoints. They are counted for the fylkeskommune with the mark "not named". Counted as somebody else's, the batch has two fewer.
- **Rights.** Row 171 is a right for pupils with no word on who must meet it, and has the verdict "a right", as rows 5 and 16 did. In opplæringslova nobody but the kommune or the fylkeskommune can be meant, so a reader may well count it as a duty.
- **The interval is for this reader's verdicts,** and rows from the same law are not independent of each other: nine of these 100 are in opplæringsforskrifta and eight in kommuneloven.

## The rows

"Marks" are as in the first note. "limit": the section's main rule is a "kan", or a scheme the kommune has chosen to have, and the duty is a limit or a form for it. "elsewhere": the duty stands in another sentence of the section than the quoted words. "not named": the section names a role or nobody where the duty stands, and another section says that it is the kommune or the fylkeskommune, or the duty is on a wider group that a kommune is one of. The last column gives the reason for every row that is not a duty on the kommune, and a short note for a row with a mark.

| # | `id` | Section | `borderline` | Verdict | Marks | Why, or a note |
| --- | --- | --- | --- | --- | --- | --- |
| 101 | `duty-2005-06-17-101-51bc2e94` | Matrikkellova, § 23 | no | a duty on the kommune |  |  |
| 102 | `duty-2024-06-03-900-74eb2548` | Opplæringsforskrifta, § 9-14 | no | a duty on the kommune |  |  |
| 103 | `duty-2024-11-05-2662-e5ee60aa` | Valgforskriften, § 7-4 | no | a duty on the kommune | not named | "Stemmemottakeren" is the person who takes in advance votes for the kommune's election board; the section does not say so. |
| 104 | `duty-2019-06-07-714-6b4a07f5` | Budsjett- og regnskapsforskriften for kommuner og fylkeskommuner mv., § 5-7 | no | a duty on the kommune |  |  |
| 105 | `duty-2017-12-20-2397-4c2747d1` | Forskrift om kapasitetsøkning for tillatelser til akvakultur, 2017–2018, § 13 | no | a duty on the kommune |  | About applications that had to be sent by 31 January 2018; the rule has most likely done its work. |
| 106 | `duty-1963-06-21-23-66b48e4e` | Veglova – vegl, § 6 | yes | a rule on who has authority |  | Says only who decides that a public road is built: Stortinget, the fylkeskommune or the kommune. |
| 107 | `duty-2024-06-03-900-eae4234e` | Opplæringsforskrifta, § 6-23 | no | a duty on the kommune | not named | A duty on yrkesopplæringsnemnda, a board that the fylkeskommune appoints (§ 6-22) and that advises it; most of its members come from working life. Counted as a body of the fylkeskommune; that line could be drawn the other way. |
| 108 | `duty-2018-06-22-83-1c4a5a02` | Kommuneloven, § 10-3 | yes | a duty on the kommune | limit | A duty on the members of the council to meet in kommunestyret. Holds only where the kommune has chosen a parliamentary system. |
| 109 | `duty-1995-09-20-4146-def56ed8` | Rikspolitiske retningslinjer for barn og planlegging, § Punkt-4c.-Utarbeide-bestemmelser | yes | a duty on the kommune | limit, elsewhere | A state planning guideline of 1995. The kommune may write its own detailed rules; the quoted words say that it is for each kommune to do. The duty is in the last sentence: when it does, weight shall be put on the demands in point 5. |
| 110 | `duty-2014-02-14-137-f1cd2a0c` | Forskrift om kontantytelser fra folketrygden, § 3 | yes | a duty on the kommune | not named | A duty on the management and the doctor of the institution; the kommune's nursing homes are among the institutions (§ 1), and long-term psychiatric institutions of the state too. |
| 111 | `duty-2000-01-18-46-2a18cdca` | Forskrift om etablererprøve – serveringssted, § 5 | yes | a duty on the kommune | not named | Says how the test is held; § 3 says that the kommune holds it. |
| 112 | `duty-2023-10-13-1632-72b0333d` | Forskrift om fosterhjem, § 15 | no | a duty on the kommune |  |  |
| 113 | `duty-2023-11-15-1848-388d1564` | Forskrift om tilskudd til tiltak i statlig sikrede friluftslivsområder og områder vernet som friluftslivsområder etter markaloven, § 5 | yes | a duty on the kommune | limit, not named | A limit on when a grant may be given. "Tilskuddsforvalter" is Miljødirektoratet or the fylkeskommune (§§ 7 to 9). |
| 114 | `duty-2024-06-03-900-3f4678bb` | Opplæringsforskrifta, § 9-62 | no | a duty on the kommune | elsewhere | The quoted words say who decides. The section gives the candidate a right to an adapted test and names the fylkeskommune as the one to apply to, so the duty to adapt it is the fylkeskommune's. |
| 115 | `duty-2021-05-28-1666-8f1136d5` | Statlige planretningslinjer for differensiert forvaltning av strandsonen langs sjøen, kap. 10 | yes | a duty on the kommune |  | A state planning guideline, as row 19; most of its sentences are "bør". |
| 116 | `duty-2018-06-22-83-8d7f4088` | Kommuneloven, § 14-12 | no | a duty on the kommune | limit | Holds for kommunes that have chosen to have an enterprise, a political council or a task community of this kind. |
| 117 | `duty-2008-06-27-71-777eba82` | Plan- og bygningsloven – pbl, § 3-2 | no | a duty on the kommune |  | Shared with the regional planning authority and the King; the third paragraph is a duty on every public body. |
| 118 | `duty-2024-11-05-2662-e5e465f0` | Valgforskriften, § 11-5 | no | a duty on the kommune |  |  |
| 119 | `duty-2023-06-09-30-34eac7b4` | Opplæringslova, § 6-1 | no | a duty on the kommune | not named | Worded as what the pupils shall have; the fylkeskommune that gives upper secondary teaching is not named. |
| 120 | `duty-2019-06-21-70-291315f7` | Havne- og farvannsloven, § 46 | yes | a duty on the kommune | limit, not named | "Myndigheten etter loven" is the kommune in its own sea area (§ 14) and the state elsewhere. It may change or withdraw a permit; if it does, it must weigh the holder's loss. |
| 121 | `duty-2018-06-22-83-50583652` | Kommuneloven, § 18-1 | yes | a duty on the kommune | limit | Kommunes may set up such a council; if they do, its name must hold these words, and it may not be given power to make individual decisions. |
| 122 | `duty-2023-11-15-1832-d9a0e43c` | Forskrift om tilskudd til friluftslivsaktivitet, § 8 | no | a duty on somebody else |  | The duty is the applicant's: to tell of errors, wrong payments and delays. The quoted words say only that Miljødirektoratet or the fylkeskommune decides whether a change can be approved. |
| 123 | `duty-2025-06-20-96-2ebf8cb2` | Arkivlova, § 12 | yes | a duty on the kommune | not named | No body is named; the law holds for the state, fylkeskommunes and kommunes (§ 3). |
| 124 | `duty-2005-12-16-1477-729332de` | Forskrift om saksbehandling ved barnehageopptak, § 5 | no | a duty on the kommune |  |  |
| 125 | `duty-2009-12-18-131-4db710a0` | Sosialtjenesteloven – sotjl, § 3 | no | a duty on the kommune |  |  |
| 126 | `duty-2024-06-03-900-51a53d37` | Opplæringsforskrifta, § 9-28 | yes | a duty on the kommune | not named | Says when pupils must be told and how exams are held; the school or its owner is not named. |
| 127 | `duty-1975-06-06-31-90d9fdbb` | Fjellova – fjell, § 5 | no | a duty on the kommune |  | Holds where the King has decided that a state common in more than one kommune shall have a joint board. |
| 128 | `duty-2022-06-07-972-199f8adb` | Forskrift om kapasitetsjusteringer for tillatelser til akvakultur med matfisk i sjø av laks, ørret og regnbueørret i 2022, § 22 | yes | a duty on the kommune | limit, not named | About offers made in 2022; the fylkeskommune sends the offers (§ 20) and so sets the new time limit, but is not named here. The rule has most likely done its work. |
| 129 | `duty-2025-12-19-2729-a79c3e10` | Bevaringsforskrifta, § 59 | no | a duty on the kommune |  |  |
| 130 | `duty-2023-06-09-30-a6385a14` | Opplæringslova, § 29-4 | no | a duty on the kommune |  |  |
| 131 | `duty-2013-10-08-1212-9c4af6cd` | Forskrift om ledninger i offentlig veg, § 21 | no | a rule on who has authority |  | Says only where a complaint goes: Vegdirektoratet, the fylkeskommune or the kommune, by whose road it is. |
| 132 | `duty-2018-06-22-83-f3765183` | Kommuneloven, § 9-5 | yes | a duty on the kommune | limit | Holds for a kommune that has chosen to have an enterprise: its board must have three members, and kommunestyret itself elects them. |
| 133 | `duty-2001-06-28-795-9eb7fc33` | Forskrift om stønad til behandling hos ortoptist, § 5 | no | a duty on the kommune |  |  |
| 134 | `duty-2025-02-28-375-6c6ef78d` | Vegdata- og trafikkinformasjonsforskriften, § 12-1 | no | a duty on the kommune | not named | "Vegmyndighetene" are the kommune for kommune roads and the fylkeskommune for fylkesveg, with the state for the rest. |
| 135 | `duty-2023-06-09-30-562f29a2` | Opplæringslova, § 15-5 | no | a duty on the kommune | not named | Worded as what the pupils shall have; the kommune or fylkeskommune that must give it is not named. |
| 136 | `duty-2024-06-03-900-0d3bbc94` | Opplæringsforskrifta, § 19-7 | yes | a duty on the kommune |  | The duty is on the schools that are drawn, and on their pupils. |
| 137 | `duty-2016-11-23-1360-b44fef5c` | Skatteforvaltningsforskriften, § 7-10-32 | yes | a duty on somebody else |  | A duty on anyone who has paid a fee to the maker of a work (§ 7-10-30): publishers and other payers. Kommunes are among them when they pay such a fee, but the rule is not about kommunes. |
| 138 | `duty-2008-12-19-1480-cc124d12` | Forskrift om valg til Sametinget, § 85 | no | a duty on the kommune |  |  |
| 139 | `duty-2021-06-18-97-b55369c5` | Barnevernsloven – bvl, § 1-5 | yes | a duty on the kommune |  | "Barnevernet" is both the kommune's service and the state's, as in row 50. |
| 140 | `duty-2019-10-18-1412-453d45c4` | KOSTRA-forskriften, § 4 | no | a duty on the kommune | not named | No body is named; § 1 says the reporting is from kommunes, fylkeskommunes and their enterprises and joint bodies. |
| 141 | `duty-2022-06-22-1110-02b6eb93` | Forskrift om individuell plan ved ytelse av velferdstjenester, § 4 | yes | a duty on the kommune | elsewhere, not named | The quoted words are a right. The duty is in the next sentence: "ansvarlig tjenesteyter" shall make it possible to take part, and the child shall be heard. That is a kommune body for most of the laws in § 1, and a state body for some. |
| 142 | `duty-2025-12-19-2729-ee895a79` | Bevaringsforskrifta, § 68 | no | a duty on the kommune | not named | As row 25: no body is named; the chapter is for kommunes and fylkeskommunes. |
| 143 | `duty-2018-06-22-83-a14b34ea` | Kommuneloven, § 14-8 | yes | a duty on the kommune | limit | Holds for kommunes that have chosen to have a political council or a task community of this kind. |
| 144 | `duty-2025-12-17-2647-11bff9ab` | Arkivforskrifta, § 44 | yes | a duty on the kommune | not named | A duty on any public body that is responsible for the data; kommunes are among them. |
| 145 | `duty-2008-12-19-1480-5e4c80da` | Forskrift om valg til Sametinget, § 59 | no | a duty on the kommune | not named | No body is named; it is the Sami election board of the kommune, or the counting board, that opens the votes (§ 58). |
| 146 | `duty-2009-06-15-669-823e86b8` | Forskrift om samvirke mellom bestemmelsen i plan- og bygningsloven 14. juni 1985 nr. 77 og bestemmelsene i plan- og bygningsloven 27. juni 2008 nr. 71, § 13 | yes | a duty on the kommune |  | A transition rule for applications sent before the planning part of the 2008 law came into force on 1 July 2009. The rule has most likely done its work. |
| 147 | `duty-2018-06-22-83-8f0efe1d` | Kommuneloven, § 9-9 | yes | a duty on the kommune | limit | Rules for board meetings in a kommune enterprise; holds for a kommune that has chosen to have one. |
| 148 | `duty-2024-03-22-515-da0a9ac1` | Forskrift om kapasitetsjusteringer for tillatelser til akvakultur med matfisk i sjø av laks, ørret og regnbueørret i 2024, § 8 | yes | a duty on the kommune |  | About offers in 2024; the rule has most likely done its work. The duty is shared with Fiskeridirektoratet. |
| 149 | `duty-2024-06-03-900-7a2879a4` | Opplæringsforskrifta, § 9-60 | yes | a duty on the kommune | not named | A duty on prøvenemnda, an examination board that the fylkeskommune appoints (§ 9-59). Counted as a body of the fylkeskommune, as row 107. |
| 150 | `duty-2019-06-07-714-d7135ab4` | Budsjett- og regnskapsforskriften for kommuner og fylkeskommuner mv., § 5-9 | no | a duty on the kommune |  |  |
| 151 | `duty-2006-12-15-1446-b686a501` | Vannforskriften, § 27 | no | a duty on the kommune | not named | "Vannregionmyndigheten" is a fylkeskommune (§ 20), as in row 76. |
| 152 | `duty-2018-06-22-83-37d18cdc` | Kommuneloven, § 5-1 | yes | a duty on the kommune |  |  |
| 153 | `duty-2002-06-26-922-75ff2d61` | Forskrift om fyrverkeri og pyrotekniske varer, § 9-2 | no | a rule on who has authority |  | Says who gives the permit to trade: the state directorate for explosives, the kommune for fireworks. Kommunestyret may set a fee. The time limit of 1 May is for the applicant. |
| 154 | `duty-1975-06-06-31-2799e27a` | Fjellova – fjell, § 7 | no | a duty on the kommune |  |  |
| 155 | `duty-2021-09-15-2755-75429f42` | Brann- og redningsvesenforskriften, § 39 | yes | a duty on the kommune | not named | A demand on the training of those who work at the emergency call centre; the kommune that employs them is not named. |
| 156 | `duty-2025-12-19-2729-d382a894` | Bevaringsforskrifta, § 53 | yes | a duty on the kommune |  |  |
| 157 | `duty-2024-06-03-900-74de2fbb` | Opplæringsforskrifta, § 5-7 | yes | a duty on the kommune | not named | Worded as what the pupils shall get; the kommune or fylkeskommune that must give it is not named. |
| 158 | `duty-2025-12-02-2405-2a7f032e` | Fastlegeforskriften, § 15 | no | a duty on the kommune |  | Also on each self-employed doctor with an agreement. |
| 159 | `duty-1999-07-02-63-7c1b5006` | Pasient- og brukerrettighetsloven – pbrl, § 3-1 | yes | a duty on the kommune | elsewhere, not named | The quoted words are a right, and nobody is named who must meet it. The duty is in the second paragraph: great weight shall be put on what the patient thinks when services under three sections of helse- og omsorgstjenesteloven are shaped, and those are the kommune's. |
| 160 | `duty-1980-12-05-4938-3e9eabb3` | Forskrift om målbruk i offentleg teneste, § 8 | yes | a duty on the kommune | limit | Holds when kommunestyret or fylkestinget has chosen to make a decision on language form. The section names a law and a ministry that no longer have those names. |
| 161 | `duty-2006-06-16-20-cdf607ce` | Nav-loven, § 15a | yes | a duty on the kommune |  | The Nav office is run by the state and the kommune together, as in row 56. |
| 162 | `duty-2009-02-13-205-41d067c3` | Tuberkuloseforskriften, § 3-2 | yes | a duty on the kommune | not named | Says when the examination must be done; nobody is named who must do it. § 4-2 puts the control programme on the kommune's doctor. The last sentence is a duty on employers and schools. |
| 163 | `duty-2026-06-19-53-06ffc45a` | Motorferdselloven, § 28 | yes | not in force |  | Found, but not in force: the motorferdsel law of 2026, as rows 14 and 66. As worded it is a limit on a permit the kommune may give. |
| 164 | `duty-2016-12-20-1681-4a07deb2` | Forskrift om lavutslippssoner for biler, § 3 | yes | a duty on the kommune | limit | Holds for kommunes that have chosen to set up a low-emission zone together. |
| 165 | `duty-1981-03-13-6-3bf4a0a5` | Forurensningsloven – forurl, § 47 | no | a duty on the kommune |  |  |
| 166 | `duty-2024-06-03-900-c474d6f5` | Opplæringsforskrifta, § 9-17 | no | a duty on the kommune |  |  |
| 167 | `duty-1983-06-03-54-fe5e9b56` | Tannhelsetjenesteloven – tannhl, § 2-2 | yes | a duty on the kommune | limit | A ban on charging certain groups for dental care, in a section on when payment may be taken. The fylkeskommune runs the service. |
| 168 | `duty-2017-06-22-1050-03c82ad0` | Forskrift om ansvar for spesialpedagogisk hjelp for barn, § 6 | no | a duty on the kommune |  |  |
| 169 | `duty-2025-12-02-2405-ef2e85db` | Fastlegeforskriften, § 28 | yes | a duty on somebody else |  | A duty on the regular doctor. Most are self-employed with an agreement with the kommune; the kommune's own duty to see to the service stands in other sections. |
| 170 | `duty-2008-06-27-71-b0d1b07b` | Plan- og bygningsloven – pbl, § 31-12 | yes | a duty on the kommune | limit | The kommune may order an owner to put a building right, under a regulation the ministry may give; only where the gain is substantial, and weighing the cost. |
| 171 | `duty-2023-06-09-30-9832764c` | Opplæringslova, § 11-5 | no | a right or a possibility |  | Rights for the pupil, in three sentences. The section does not say who must meet them, as rows 5 and 16. |
| 172 | `duty-2023-06-16-62-a5a21862` | Valgloven, § 11-4 | yes | a duty on the kommune |  | "Distriktsvalgstyret" is elected by fylkestinget (§ 4-3). |
| 173 | `duty-2012-06-28-692-9d9cdb5e` | Forskrift om oversikt over folkehelsen, § 7 | yes | a duty on the kommune | limit | Such health surveys may be held; if a fylkeskommune holds one, it must be the data controller, have consent and follow the templates. |
| 174 | `duty-2023-06-09-30-1b63a4dd` | Opplæringslova, § 14-6 | no | a duty on the kommune | elsewhere, not named | The quoted words are a right, and nobody is named who must meet it. The duty is in the last sentence: pupils who are exempted shall have other teaching of the same content. |
| 175 | `duty-2021-08-13-2510-cf1780b1` | Forskrift om tilskudd til stavkirker mv., § 13 | yes | a duty on the kommune | not named | Says how a grant is paid out; the giver is not named. It is Riksantikvaren for stave churches and the fylkeskommune or Sametinget for most medieval ruins (§§ 2 and 3). |
| 176 | `duty-2024-06-03-900-27bc3853` | Opplæringsforskrifta, § 9-56 | no | a duty on the kommune |  | The first sentence is a duty on the training company. |
| 177 | `duty-1917-12-14-17-d4096d10` | Vassdragsreguleringsloven – vregl, § 14 | yes | a duty on the kommune |  | Most of the section is about the licence holder and the state. The duty is on how the kommune or fylkeskommune uses its fund. |
| 178 | `duty-2005-10-11-1196-f79f625e` | Forskrift om smittefarlig helseavfall, § 9 | no | a duty on the kommune |  | The section names kommunehelsetjenesteloven, which is no longer the law in force. |
| 179 | `duty-2024-11-05-2662-60b7ae22` | Valgforskriften, § 10-1 | no | a duty on the kommune | not named | No body is named; the election workers are the election board's. |
| 180 | `duty-1965-06-25-1-038eefb1` | Forpaktingslova – fpl, § 11 | yes | a duty on the kommune |  | Holds where the parties to a farm lease have not agreed otherwise. |
| 181 | `duty-2009-02-13-205-fedfd0fb` | Tuberkuloseforskriften, § 2-1 | no | a duty on the kommune |  |  |
| 182 | `duty-2018-06-22-83-09da5b64` | Kommuneloven, § 8-3 | no | a duty on the kommune |  |  |
| 183 | `duty-2020-02-04-105-5926e21d` | Forskrift om kapasitetsjusteringer for tillatelser til akvakultur med matfisk i sjø i 2020, § 13 | no | a duty on the kommune |  | About applications that had to be sent in 2020, as row 105; the rule has most likely done its work. |
| 184 | `duty-2023-06-09-30-60c2c9fa` | Opplæringslova, § 15-1 | no | a duty on the kommune |  |  |
| 185 | `duty-2021-08-13-2511-73b3d17d` | Forskrift om tilskudd til fartøyvern, § 7 | no | a duty on the kommune | elsewhere | The quoted words say who decides. The duty is in the second paragraph: grants shall be given in the order of four priorities. |
| 186 | `duty-2022-06-17-1045-2cd74c59` | A-kriminformasjonsforskriften, § 3 | yes | a duty on the kommune | limit, not named | Twelve kinds of bodies may share information; if they do, it shall be in writing or in the joint system. Kommunes are among them only where they take part in such cooperation. |
| 187 | `duty-2016-12-16-1659-3899718a` | Strålevernforskriften, § 60 | yes | a rule on who has authority |  | Hands the directorate's power to supervise sunbeds to the kommunes. The duties in the section are on the business and on the directorate. |
| 188 | `duty-2025-12-19-2729-e212e1a1` | Bevaringsforskrifta, § 19 | no | a duty on the kommune | not named | As row 25: no body is named; the chapter is for kommunes and fylkeskommunes. |
| 189 | `duty-2021-05-28-1666-575cc5a7` | Statlige planretningslinjer for differensiert forvaltning av strandsonen langs sjøen, kap. 10.1 | yes | a duty on the kommune |  | A state planning guideline. The same sentence is in row 115: the data has point 10 whole as one section and its sub-point 10.1 as another. |
| 190 | `duty-2026-06-05-1024-3c2ffe34` | Anleggsforskriften, § 18 | yes | a duty on the kommune | limit | The fylkeskommune may give more than the ordinary grant; not more than 15 per cent of its frame. |
| 191 | `duty-2018-05-23-747-d0824c34` | Forskrift for distrikts- og regionalpolitiske virkemidler, § 19 | yes | a duty on the kommune |  | The manager of the grants is the fylkeskommune; it must report and tie the use to regional goals. |
| 192 | `duty-2010-03-26-488-43ca7222` | Byggesaksforskriften (SAK 10), § 14-5 | yes | a duty on the kommune | limit | The kommune may give an exemption from independent control; if it does, the permit must say so. |
| 193 | `duty-2012-08-08-797-a98de599` | Geodataforskriften, § 12 | no | a duty on the kommune | not named | A duty on "deltakende virksomheter"; the third paragraph says it holds for kommunes and fylkeskommunes when another law makes them collect or pass on such data. |
| 194 | `duty-2021-05-31-1825-09e872e3` | Forskrift om rammeplan for skolefritidsordningen, kap. 2.1 | no | a duty on the kommune |  |  |
| 195 | `duty-1995-03-15-254-8c757cd6` | Forskrift om tilfluktsrom, § 7 | no | a duty on the kommune |  | The section names bodies that no longer have those names. |
| 196 | `duty-2022-06-07-972-74344540` | Forskrift om kapasitetsjusteringer for tillatelser til akvakultur med matfisk i sjø av laks, ørret og regnbueørret i 2022, § 24 | yes | a duty on the kommune |  | A ban on conditions of the fylkeskommune's own. About the adjustment in 2022; the rule has most likely done its work. |
| 197 | `duty-2024-11-05-2662-d5690dd1` | Valgforskriften, § 6-8 | no | a duty on the kommune | not named | The same words as row 103, for voting just outside the polling place. |
| 198 | `duty-2026-03-23-454-420abe51` | Finansieringsforskriften, § 24 | no | a duty on the kommune |  | The data file gives the regulation as in force in part. Its § 25 says it came into force on 1 August 2026; the two later dates are for the old regulation and for § 26 to lapse. Read as in force. |
| 199 | `duty-2011-12-21-1471-a799a4a8` | Forskrift om kvalifiseringsprogram og -stønad, § 1 | no | a duty on the kommune | not named | Says what the programme must hold and that a certificate must be given; the kommune that runs it is not named. |
| 200 | `duty-2017-09-01-1334-3d8874a5` | Forskrift om funksjons- og kvalitetskrav for fysioterapeuter med kommunal driftsavtale, § 17 | yes | a duty on the kommune |  | The quoted sentence is on the kommune and the physiotherapist together. The other duties in the section are the physiotherapist's. |
