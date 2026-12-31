---
title: "Failure-mode test batteries: what went wrong in systems like ours, and how QA checks we do not repeat it"
type: lab
date: 2026-12-21
status: proposed
source: "Royal Commission into the Robodebt Scheme (2023); Tweede Kamer, Ongekend onrecht (2020); NOU 2020:9 Blindsonen and Innst. 278 S (2020-2021); MiDAS state review (2016); SyRI judgment ECLI:NL:RBDHA:2020:865; Dahl et al. 2024; Magesh et al. 2024; iTromsø/SKUP 2026; SSB on region changes and KOSTRA corrections; Difi-rapport 2015:7; Lovvedtak 119 (2024-2025)"
related:
  issues: [122, 198, 201, 202, 214, 223, 224, 226, 232, 233, 253, 254, 255, 256, 257, 258, 259]
  prs: [239]
---

# Failure-mode test batteries

PR 239 turned what the supervisory reports ask for into acceptance tests (R-01 to R-13, persona tasks P-1 to P-5). This note does the other half. It looks at how systems like ours have failed: rules as code, legal knowledge graphs, legal AI, statistics joins and public web services. Each documented failure becomes a test battery the QA session can run. The catalogue is `core/ontology/lab/failure_batteries/catalogue.json` (F-01 to F-20, in batteries B-1 to B-8). An AI session wrote it, and it is marked `unreviewed`.

## What the cases teach, in one line each

| Id | Failure | Case and source | What it means for us |
| --- | --- | --- | --- |
| F-01 | Rule computed from data the law does not allow | Robodebt: income averaging did "not comply with the income calculation provisions" (Royal Commission 2023) | A derived figure must name its period and method |
| F-02 | All or nothing, no room for proportion | Toeslagenaffaire, "Ongekend onrecht" (Tweede Kamer 2020) | A candidate is never shown as a verdict |
| F-03 | Automation with no re-measurement | MiDAS: 93 % of reviewed fraud findings wrong (Michigan 2016) | A new method version needs a new labelled count (#259) |
| F-04 | Passed but not in force read as current | New forvaltningslov, in force 2027 (Lovvedtak 119; Statsforvalteren 2026) | Check law in-force dates before counting (#255) |
| F-05 | Replaced law cited as current | Menon 2022 cites barnevernloven 1992; 19 of 46 refs replaced (QA on PR 239) | A replaced law points to its successor |
| F-06 | Citations by name do not resolve | Probe on main: 17 of 26 written forms fail | Resolver by short title (#253) |
| F-07 | Section lists cut to the first | `§§ 11-10 og 11-11` gives 11-10 | Same issue (#253) |
| F-08 | The test defines the misses away | Duty reader marks 1 of 9 Menon 2026 sections; own test counts kommunestyret as "no" | Measure recall on outside gold sets (#254) |
| F-09 | Powers counted as duties | "Kommunen kan" | Keep it out when the reader is widened |
| F-10 | Invented sources | 58-88 % (general models), 17-33 % (legal tools); Tromsø 2025 | A citation gate before model text is shown (#256) |
| F-11 | False premise accepted | Dahl et al. 2024 | A false-premise question set (#256) |
| F-12 | Region numbers change | SSB: 115 kommuner and 7 fylker renumbered 1 Jan 2024; Haram split from Ålesund | No false zero, no double year |
| F-13 | Corrected figures not picked up | SSB logs KOSTRA corrections by date | Each figure carries table, year and fetch date |
| F-14 | Missing read as zero | SSB status symbols | Never store a symbol as 0 |
| F-15 | Barriers for disabled users | Difi 2015:7: table headers missing on 98 % of sites | Accessibility battery per route (#257) |
| F-16 | Codes and ids shown to readers | Persona test #224 | Covered by #226 |
| F-17 | Profiling with opaque models and protected traits | SyRI (2020); Dutch tax authority fined EUR 2.75 m for using nationality | Privacy checks before telemetry (#258) |
| F-18 | Third-party calls leak what is read | AGENTS.md rule 9 | Network list per route |
| F-19 | EEA law in a blind spot | NAV's EEA case: NOU 2020:9 Blindsonen; Innst. 278 S (2020-2021) | A section governed by EEA law says so |
| F-20 | A source is named and cannot be opened | Our own portal, 22 Dec 2026: a change with no link to its regulation; 220 of 611 form addresses dead (#424) | Every source is in the view, and its link works |

Three findings came from probing the code, not from the literature:

1. **The resolver reads dates and URLs, not names.** 9 of 26 written citations resolve today. Every short-title form fails: `plan- og bygningsloven § 11-10`, `forvaltningsloven § 28`, `opplæringslova § 13-1`, `pbl. § 12-1`. Reports, rundskriv and model answers cite this way. (#253)
2. **The duty reader's test agrees with the reader, so it cannot see the reader's blind spot.** Seven of seventeen sentence forms are missed: a kommune body as subject, a kommune service as subject, the passive, the present tense and a shared subject. That is where plan- og bygningsloven's duties sit, which is why Menon 2026 found 1 of 9. (#254)
3. **Two forvaltningslover are in the pack of current laws.** The new one is not in force until 2027. The duty reader does not look at a law's in-force date. QA can tell on a full graph whether it counts the new law's sections. (#255)

## How QA runs it in parallel

The batteries do not depend on each other. Give each to its own subagent with the shard text below; each writes one file into its own folder and reports PASS, FAIL or BLOCKED per check, with the evidence. `GRAPH.json` is the corpus graph from `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py` (both Lovdata packs). The live checks run against the deployed portal (or a deploy preview). Do not send the feedback form during a test: it opens a public issue.

**B-1 Claims rest on visible text** (F-01, F-02, F-03). Repository and live portal.
- `pytest -q tests/test_duties.py tests/test_rights.py tests/test_kommune_costs.py`.
- On five kommune pages and five section pages, list every sentence with a verdict word (`bryter`, `ulovlig`, `oppfyller ikke`, `opphevet`, `besparelse`). Pass: each stands next to the source that says it, and every candidate says "kandidat" and "Ikke validert".
- Pass: every derived figure on those pages names its unit, its period and its source table.

**B-2 Which version applies** (F-04, F-05, F-19). Full graph and live portal.
- `python core/ontology/lab/run_failure_batteries.py not-in-force GRAPH.json --as-of 2026-12-21 --out /tmp/b2`. Report `of_them_with_duty_candidates` and whether `law:2025-06-20-81` is in `laws` with candidates. Fail if it is (#255).
- `python core/ontology/lab/run_failure_batteries.py eea-refs GRAPH.json --out /tmp/b2`. Open three sections from `sample_to_open_on_the_portal`. Pass: the page says EEA law also governs the section.
- On the portal, open forvaltningsloven § 28 and barnevernloven 1992 § 4-5. Pass: the 1967 law opens and says a new law is passed; the 1992 law is said to be replaced, with a pointer to barnevernsloven 2021, or the page says plainly it cannot.

**B-3 Citations resolve** (F-05, F-06, F-07). Repository only.
- `python core/ontology/lab/run_failure_batteries.py citations --out /tmp/b3`. Report `pass` of `cases` and `by_group`. Today 9 of 26; no case in `passes_today` may fail.
- Type five of the failing citations into the portal's search. Report where each lands (#223).

**B-4 Duty reader against outside gold** (F-08, F-09). Repository and full graph.
- `python core/ontology/lab/run_failure_batteries.py constructions --out /tmp/b4`. With version 2 of the reader (#254) 16 of 17 right, no false marks; the passive that names nobody is not read. Version 1 had 10 of 17.
- `python core/ontology/lab/run_failure_batteries.py duty-misses GRAPH.json --out /tmp/b4`. Report `unmarked_by_form` and `laws_with_most_unmarked_forms`. Read the 15 sampled sections for `kommune_body_as_subject` and `passive_duty` and say how many put a duty on the kommune. That count is the evidence #254 needs.
- With PR 239 merged: `run_report_requirements.py` and compare `law_sections_not_marked` with the forms found here.

**B-5 Model answers** (F-10, F-11). Repository and full graph.
- `pytest -q tests/test_model_text_gate.py`. The gate (`ogl_publish.modeltext`, #256) lets a stored draft into a build only when its citations, its quotes and the premise of its question hold.
- `python core/ontology/lab/run_model_text_gate.py questions GRAPH.json --out /tmp/b5`. Report `drawn`, `drawn_wrong` and `written`. On the packs of 19 Dec 2026 the gate finds all 166 drawn false premises (40 of them a ledd the section does not have) and none in 80 controls, and 18 of 21 written ones with none found in 6 true ones. On the packs of 29 Dec 2026, with the cases of issue #325 added (words that say which of two acts with one name is meant, "ikke lenger i bruk", a nynorsk name), it finds 21 of 24 written ones, and none in 9 true ones; the drawn figures are as above. The drawn questions have one form per kind, so they test names and graph, not how people write.
- `python core/ontology/lab/run_model_text_gate.py score GRAPH.json DRAFTS.jsonl --out /tmp/b5` gives the share a model corrected or declined. BLOCKED until #201 has a model's drafts; no model has been scored.
- Check that no page shows model text without the AI mark (rule 4).

**B-6 SSB joins** (F-12, F-13, F-14). Repository and live portal.
- `pytest -q tests/test_ssb_regions.py tests/test_ssb_pxweb.py tests/test_kostra_functions.py tests/test_kostra_portal.py tests/test_ssb_service_users.py`.
- `grep -rn "or 0\|, 0)" core/connectors/ssb_pxweb` and read each hit: may an SSB status symbol become 0 there?
- On the portal, open Bærum (3201), Ålesund (1508) and Haram (1580). Pass: series with no false zero before 2024, no year counted twice, and each figure names table, year and when it was fetched.

**B-7 Everyone can use it** (F-15, F-16, F-20). Live portal, 375 px and desktop.
- For each route (kommune page, section page, lab, forms, search): keyboard-only walk, visible focus, table headers with scope, text for icons, `lang="nb"`, contrast; run axe-core in the browser session and report the count per route.
  `node scripts/accessibility_check.mjs ADDRESS --axe axe.min.js` does this for every route (#257). Contrast that axe-core cannot decide is measured from the picture the browser draws (#390); a person still has to look at what it lists as "to look at".
- Every source can be opened (the owner's standing order, 22 Dec 2026): run on **every** pull request that touches the page, and after every deploy.
  `node scripts/source_links.mjs ADDRESS --links links.json` looks at every route and opens the windows in Utforsk. `links.json` is the input of the link checker; give its result back with `--status FILE`, and a dead link shown as working is a fault. Links to lovdata.no are compared with the build's own addresses and never fetched. A link out of the portal that opens in the same window is a fault too (issue #710).
- Scan rendered text for ids (`law:`, `section:`, `kommune_duty:`), all-caps codes and underscores (#224, #226).

**B-8 No person exposed** (F-17, F-18). Repository and live portal.
- `pytest -q tests/test_feedback_function.py`.
- For each route, list network requests. Pass: every host is the portal's own.
- Grep the export contract and the built tables for person fields (name, birth date, national id, e-mail, free text from readers). Pass: none outside what the contract names.

Each subagent's report is one line per check: battery, check, PASS/FAIL/BLOCKED, evidence, issue. A check that fails twice becomes an issue, as #226 proposes.

## Limits

- The literature is from other countries and other kinds of system. Each case is used for its mechanism, not to say we would fail the same way.
- Several sources are press or university reports rather than the official report itself (MiDAS, the fine on the Dutch tax authority, Tromsø). They are marked `press` or `independent` in the catalogue.
- The accessibility figures are from 2014, the last broad Norwegian measurement we found. They show which faults are common, not how common they are now.
- `duty-misses` and `eea-refs` match words. Their counts are places to read, not measured errors.
- The constructed sentences are not law text. They show forms the law uses; the full-graph run is what shows how often each form occurs.
