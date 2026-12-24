---
title: "Acceptance tests from the reports: what the supervisory and government reports ask for, and how QA checks it"
type: lab
date: 2026-12-21
status: proposed
source: "Riksrevisjonen Dokument 3:15 (2025-2026); Innst. 53 S (2026-2027); NOU 2026: 1; Menon 46/2022; Menon 143/2026; DFØ 2017:1 and 2025:1; the Danish evaluation of digitaliseringsklar lovgivning (2025)"
related:
  issues: [122, 198, 214, 215, 216, 217, 219, 220, 226, 232, 233, 234, 235]
  prs: []
---

# Acceptance tests from the reports

The backlog rests on a handful of reports that say what the state and kommuner lack. This note turns what they ask for into tests the QA session can run. It has three layers:

1. **A catalogue of needs**, `core/ontology/lab/report_requirements/requirements.json`. Each need (R-01 to R-13) has where it is written, what would show it is met, how it is checked and which issues build it. Quotes are verbatim; summaries are our English wording and are marked as such.
2. **Fixtures from the reports**, in the same folder. The 40 indicators of Menon 46/2022 (law section → indicator → data source), the 13 candidate changes of Menon 143/2026, and seven outside counts of kommune duties, each with what the count left out.
3. **Tests at three depths**:
   - `tests/test_report_requirements.py` runs in CI with no packs. It checks the fixtures are whole and traceable, that every cited section parses to a Lovdata id, that replaced laws are flagged, and that the runner reports the right thing on a hand-made graph.
   - `core/ontology/lab/run_report_requirements.py GRAPH.json --out DIR` runs on the full law graph. It reports, for each cited section, whether the graph has it as exactly one section, whether the duty reader marks it, and how many laws and regulations refer to it. It sets our duty count beside the outside counts.
   - The persona tasks below are done on the live portal, by a person or a browser session (issue #226).

Nothing here says a need is met. Most are not yet built; the catalogue says so in `state_today`.

## What the reports ask for, in one line each

| Need | Strongest source | How it is checked | Issues |
| --- | --- | --- | --- |
| R-01 One overview of kommune duties from the law text | Riksrevisjonen Dok. 3:15 ch. 12.6.2: "det ikke foreligger noen totaloversikter"; Menon 2022 ch. 11.2 | lab run | #122, #214, #232 |
| R-02 Each requirement traced to section, indicator and data source | Menon 2022 table 7.1 | pytest | #232, #233 |
| R-03 Requirements outside law kept apart | Menon 2026 p. 14 (18 of 40 outside law and regulation) | pytest | #214, #216 |
| R-04 Replaced laws never counted as current | Menon 2022 cites barnevernloven 1992 | pytest | #232 |
| R-05 Our count beside the others, with what each left out | Dok. 3:15, NOU 2026: 1, Menon 2022 | pytest, lab run | #122, #214 |
| R-06 How far kommuner meet each duty | Menon 2022: average a little over 80 per cent | persona P-2 | #233 |
| R-07 Who supervises each duty, with what powers | Dok. 3:15 ch. 5.8 | lab, not written | #234 |
| R-08 Reporting duties, for "tell us once" | Menon 2026 measure 20 | lab, not written | #235 |
| R-09 Every provision that refers to a rule before it changes | Innst. 53 S; Menon 2026 table 3-2 | lab run | #216 |
| R-10 Impact assessments see alternatives and who is hit | DFØ: alternatives not assessed in 65 per cent of cases (2023) | persona P-4 | #216, #219 |
| R-11 Legal terms defined once | Danish evaluation ch. 4 | lab, not written | #217 |
| R-12 Model output shown as such, never deciding | AGENTS.md rule 4; AI Act | pytest (existing) | #220 |
| R-13 Gains measured, not claimed | Danish evaluation; Menon 2026 | manual | #198, #219 |

## How QA runs the lab check

```
# GRAPH.json is the corpus graph from core/agents/law_graph_agent/benchmarks/build_corpus_graph.py (both Lovdata packs)
python core/ontology/lab/run_report_requirements.py GRAPH.json --out /tmp/rr
```

Read three numbers first:

- `menon2022_indicators.summary.refs_by_graph_status`: how many cited sections the graph has. Everything other than `ok` and the three replaced-law references is a gap to explain.
- `share_marked` and its interval: the share of cited law sections the duty reader marks. A low share is not a failure of Menon; it is how much the reader misses on duties a report found important.
- `counts_side_by_side`: our count next to 420/564, 450/550 and the others. The point is to explain the difference (#214), not to win.

`law_sections_not_marked` is the list to read by hand: each is a duty an outside report measured that our reader does not find.

## Persona tasks for the live portal

Each task has a pass mark a person can judge in a minute. Do them after each deploy (issue #226). Do not send the feedback form during a test: it opens a public issue.

**P-1 Kommunedirektør: "What must my kommune do in helse og omsorg?"** (R-01)
From the page for one kommune, find the duties in helse- og omsorgstjenesteloven. Pass: the list shows section numbers, each leads on to the law at Lovdata (from the list or from the section's own page), the list says how it was made and that a person has not checked every row, and § 3-2 is on it.

*Changed 22 Dec 2026.* The pass mark first asked for "section numbers that link to Lovdata". The data holds Lovdata's address for each law and regulation (its ELI) and none for a single section, so that could only be met by building an address the data does not have. Decided by the operator session on 22 Dec 2026, on the owner's delegation: the mark is "leads to the law at Lovdata". A link per section comes only if Lovdata's open packs turn out to carry what its addresses are built from; no request is made to lovdata.no pages to find out.

**P-2 Byggesaksleder: "Do we meet the supervision duty?"** (R-06, #215)
Find plan- og bygningsloven § 25-1 and the KOSTRA figure for byggtilsyn for one kommune. Pass: the section, the table number (13124 or its successor) and the year of the figure are on one page. Menon 2022 found 36.7 per cent of kommuner reported no time spent on supervision in 2020; the page should make that kind of gap visible.

**P-3 Kommunejurist: "This duty moved to a new law. Where is it now?"** (R-04)
Search for barnevernloven § 4-5 (1992). Pass: the portal says the law is replaced and points to barnevernsloven (2021), or says plainly that it cannot.

**P-4 Utreder in a ministry: "Who is hit if we change this section?"** (R-09, R-10)
Two sections. Helse- og omsorgstjenesteloven § 3-2, in a sector: its page leads to the service area it is tied to, where the kommune cost tables are. Forvaltningsloven § 28: in under ten minutes the adviser finds the laws and regulations that refer to it without leaving the portal, and the page says plainly that the data ties the section to no service area, so that the missing cost is not read as "none".

*Changed 22 Dec 2026.* The pass mark first asked for "the kommune cost tables that bear on the area" from forvaltningsloven § 28 alone. That could not be met: the data ties that section to no service area, and a cost table set beside it would be a measured figure saying something it does not (AGENTS.md rule 5). The operator session decided that the mark should change and not the data; the owner had told the UI session to take open questions to the team. QA, reviewing PR #406, judged the same and asked for an example in a sector. Both are here. The page says only what the data holds: it does not call § 28 a general rule, which is a legal reading.

**P-5 Any user: "Was this written by a model?"** (R-12)
Open any summary or proposal text. Pass: it says it was made by AI and has not been checked by a person, where that is so.

## The persona tasks as a script

`scripts/persona_tasks.mjs` walks P-1 to P-5 in a browser and judges each against its pass mark (issue #405):

```
node scripts/persona_tasks.mjs https://forvaltningstvilling.netlify.app            # the live site
node scripts/persona_tasks.mjs https://forvaltningstvilling.netlify.app --page site/portal   # this checkout's page over the live data
```

Each task is a few checks. A check is `ok`, `FAIL` or `not judged` (the program could not get far enough to look), and says what it saw. A task passes only when every check is ok; "not judged" is never a pass. The script only reads: it sends no form, and a request to any other host is stopped, so the link to Lovdata is read and never followed. It needs Playwright where it is run.

A program reads words on a page. A pass means the pass mark's own words are met; it does not say that a kommunedirektør finds the page useful. A person still does the tasks (#226).

**First run, 22 Dec 2026**, main at `d33b5eb` over the live site's data: 1 of 5 tasks pass.

| Task | Verdict | What fails |
| --- | --- | --- |
| P-1 | FAIL | Three of four checks hold: a kommune's page links to the duty candidates, § 3-2 is on the list for helse- og omsorgstjenesteloven, and the page says no row is validated. Neither the list nor the section's page leads to the law at Lovdata. |
| P-2 | FAIL | Plan- og bygningsloven § 25-1 is found. Its page names no KOSTRA table and no year. |
| P-3 | FAIL | The search for barnevernloven § 4-5 gives 24 hits from the word search. Its answer to the citation does not say the 1992 law is replaced, and does not say that it cannot. |
| P-4 | FAIL | Helse- og omsorgstjenesteloven § 3-2 leads to its service area. Forvaltningsloven § 28 is found and 135 documents that refer to it are counted, but its page does not say that the data ties it to no service area. By the first wording of the mark it failed too, and could not have passed. |
| P-5 | ok | A service type's page says its reasoning was written by a KI session, and "Ikke validert". One page is sampled, and the two are found on the same page, not tied to the same text. |

The figures are the script's reading on that day and are not kept up to date here; run it to see today's.

## Limits

- The fixtures were typed from the reports by an AI session. Each row says where in the report it stands, so a person can check it; none has been checked by a person yet.
- Forty indicators are those Menon could measure with public data. They are not a random sample of kommune duties and cannot give a recall figure for the reader as a whole.
- *Corrected 22 Dec 2026.* This note first said that the duty reader reads laws only. It reads central regulations too since PR #353: 719 sections in 208 regulations, which is fewer than half of those with a duty ([the count](2026-12-22-kommune-duties-in-regulations.md)). Further rules and a reading by two AI models add to both lists ([the count](2026-12-22-more-kommune-duties-rules-and-ai.md)). Local regulations, delegations and instructions are still not read.
- The page numbers are the report's printed numbers where we checked them, and PDF pages where marked "(PDF)".

## The workbenches as a script

The cases for each persona's workbench, from the issue to a text copied into another system, are in `core/ontology/lab/persona_workbenches/workbenches.json` and are walked by `scripts/workbench_tasks.mjs`:

```
node scripts/workbench_tasks.mjs http://127.0.0.1:8000 --kommune 4032 --without 5601
```

Unlike the battery above, it clicks, types and reads the clipboard. It sends nothing. A workbench that is not built gives "not built", never a pass; for those it says which steps today's pages hold data for.

**First run, 22 Dec 2026**, this page over the data of the preview of PR #413 (build `b4a1f6fe616947f09`): the kommuneleder's 5 cases pass, and the 12 cases of the other six personas are not built. The page was then broken in five ways, one at a time, on a small build, and the case meant to find each fault failed each time (`tests/test_persona_workbenches.py`).

**Second run, 22 Dec 2026**, on a full build of the same day (`b1732473e079458f1`, with 31 open committee hearings and the 100 newest ministry consultations): the kommuneleder's 5 cases and the høringsinstans's 2 pass, and the 10 cases of the other five personas are not built. Three more faults were put into the page, one at a time, and each was found. Before that run, one case failed once because two cases shared the browser's clipboard. The battery now lets one case at a time copy and read.

**Third run, 22 Dec 2026**, on a new full build after main was merged in (`b650a68bce00e4c84`): the first try failed WB-H1. The list of consultations had begun to say "Holdes" and "Frist for skriftlig innspill", while the workbench still wrote "Frist" before the day an oral hearing is held. The workbench was put right, and all seven cases passed.

**Fourth run, 23 Dec 2026**, on a new full build with #413 and #444 in main (`bba9e229a13abef0f`): all seven cases passed. The workbenches' AI text now stands in the portal's shared KI block.

**The skjemaeier's two cases**, 23 Dec 2026, on the same build (`bba9e229a13abef0f`) with the page of the pull request that built them: both passed on the forms of Registerenheten i Brønnøysund (10 of its 20 forms state a basis that is not in the data). Eight cases of the other four personas are not built.

**The utreder's two cases**, 24 Dec 2026, on a full build of the same day (`b3ab00f15ba2696d1`): both passed on helse- og omsorgstjenesteloven § 3-2 (16 regulations issued under it, 27 places that refer to it, 11 services tied to it by AI, 4 lines of cost). The page was also opened for 105 other sections, among them the most referred to, repealed ones and ones without a number, and each text held its labels and sources. All 11 cases of the four built workbenches passed; 6 cases of the other three personas are not built. Five more faults were put into the page, one at a time, and each was found.

**The kommuneleder's sixth case, other ways to give a service**, 24 Dec 2026, on a full build of the same day (`bc5f305771fbce497`): WB-K6 passed, and so did the other 11 cases that are built. All 23 ideas, the six rewritten summaries and the six decision sheets went through the build's own gates. The page behind each example was fetched and read for what the idea says of it. Four pages named by the research did not let a program in, and nothing is told from them. Three more faults were put into the page, one at a time, and each was found. The accessibility battery was run on the two kommune routes only (12 views, no faults), so the recorded run of all routes is the one before this.

**The text pasted into a word processor**, 22 Dec 2026. The kommuneleder's text (Fyresdal, one duty ticked) was copied with the page's own button in Chromium and pasted into LibreOffice Writer through the system clipboard, once with formatting and once without. Each was saved as a Word file (.docx) and read back. Both held every word of the text: labels, source numbers, addresses and dates. With formatting, the headings became Word headings and the addresses links. It has not been tried in Microsoft Word itself or in a kommune's case system.
