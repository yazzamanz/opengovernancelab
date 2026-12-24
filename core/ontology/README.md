# OGL-CORE

Shared cross-layer ontology named in [`docs/contract/CONTRACT.md`](../../docs/contract/CONTRACT.md).

Both tracks own this folder. A change needs a review comment from each track.

No SHACL shapes are here yet. Three cross-layer link types are emitted from this folder: `HAR_LOVHJEMMEL` (asserted), `DELER_LOVHJEMMEL` and `GJELDER_GRUPPE`. The others in the contract are proposed. None changes the law-graph schema.

## `ids/` (issue #4)

One place that builds and normalises the ids in section 2 of the contract, importable as `ogl_ontology.ids`.

| Function | Result | Status |
| --- | --- | --- |
| `canonical_eli(lov_id, kind="lov")` | `https://lovdata.no/eli/lov/2011/06/24/30` | Checked against the 781 ELIs Lovdata states in the current-laws pack. Not checked for `forskrift`: no regulation pack is on main. |
| `lov_id_from_any(ref)`, `lov_id_from_eli(eli)` | `2011-06-24-30` | Reads Lovdata URLs, ELIs, `LOV-…`/`FOR-…` document ids, `law:`/`forskrift:` node ids and written citations. |
| `law_graph_id(lov_id, kind="lov")` | `law:2011-06-24-30`, `forskrift:2011-12-16-1256`, `law:1814-05-17-0` | A law Lovdata writes without a number gets `-0`, because that is the node id the law graph emits. Checked against every law in the pack. `law:` is what main emits. `forskrift:` is what PR #26 emits; the contract on main still says `law:` for both until that PR merges. |
| `resolve_legal_ref(ref)` | `{eli, lov_id, section_number, granularity, status, …}` | Reads the reference only. It does not look the section up in the law graph. `places` has the sections, chapters and points, `unread` the words it could not read. |
| `resolve_legal_refs(text)` | `{refs, unread}` | Every document a text names with a place, such as the legal basis in a report, and the words left. |
| `service_id(uri, identifier, source=…, host_sources=…)` | `service:altinn:ssb-vedtak` | Same result as the public-service connector; a test holds the two together. |
| `region_id(klass, code, valid_from)` | `region:131:0301@2026-01-01` | Proposed in issue #5. Written on kommune profiles (`groups/`). |
| `budget_id(year, kapittel, post)` | `budget:state:2025:0571:60` | Proposed here. No emitter. |
| `kostra_id(kind, code)` | `kostra:funksjon:202` | Proposed here. No emitter. |

The ELI number is not a plain rewrite of the law id: it is padded to two digits (`1884-06-14-3` → `…/1884/06/14/03`), and a law with no number gets `0` (`1814-05-17` → `…/1814/05/17/0`).

```bash
python -m ogl_ontology.ids "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4" "lov 24. juni 2011 nr. 30 § 3-2 a"
python core/ontology/lab/check_fdk.py   # live check against Felles datakatalog, prints metrics JSON
```

The resolver reads the pinned current-laws file that ships with the public-service connector (`public_services/reference/no_current_laws.json`).

## `links/` (issue #23, first step)

`ogl_ontology.links` turns the legal links a catalogue states into `HAR_LOVHJEMMEL` records that point at law-graph nodes. Only asserted links so far: every input link gives one output link with `link_class: asserted` and `method: source_asserted`, and nothing is suggested or inferred.

- A section target is looked up in the law graph by law and section number. The id is never built from the number.
- A law that is not in the current-laws pack is kept with `target_status: not_in_current_pack`. It is not called repealed.
- A regulation target gets its `forskrift:` id. When the run is given the pack of central regulations (issue #89), the regulation is looked up there: `current` with its folder (`sf`, `del`, `ins`, `stv`) and its section where the source states one, or `not_in_current_pack`. A regulation that is not in that pack is not called repealed; local regulations were never in it. Without the pack a regulation is `unverified`, as before.
- A number written alone after a double section sign ("§§ 15-19") can be section 15-19 or sections 15 to 19. It is not looked up, for laws and regulations alike, and the link stays on the document with the note `section_not_looked_up_number_may_be_a_span`. When more follows ("§§ 12-1 flg", "§§ 11-2 til 11-5"), the number is the first of several and is looked up.
- A code is never corrected. Where the source's code says law, no current law has the number, and a regulation in the pack has it, the link is marked and still points where the code points.
- `resolution_notes` says why a link stopped short (bare `§`, section not found, ambiguous number, target not a Lovdata document).

```bash
ogl-public-services fdk --out OUT
python core/ontology/lab/run_asserted.py OUT/fdk_legal_links.jsonl gjeldende-lover.tar.bz2 OUT gjeldende-sentrale-forskrifter.tar.bz2
```

The last argument is optional.

**Regulations checked (issue #89).** Of the 893 links Oppgaveregisteret states to regulations, 743 are to a document in the pack of central regulations (715 under `sf`, 28 under `del`) and 150 are to 71 regulations that are not in it. Of 529 that state a section, 449 land on a section in the regulation; 5 state a number that is a heading over a group of sections ("§ 7-6" in skatteforvaltningsforskriften stands over §§ 7-6-1 to 7-6-7) and land on no single section; 7 state a section the regulation does not have; 9 write a number alone after a double section sign ("§§ 15-19"), which may be a span and is not looked up; and 59 were not looked up because the regulation is not in the pack. Three codes that say law carry a number a regulation has.

**A second source of stated links (issue #87).** The same resolver reads the links of the `oppgaveregisteret` connector: 908 reporting forms with 2,202 stated links, of which 812 land on a section in the law graph (19 December 2026). See `core/connectors/oppgaveregisteret/README.md`. These are forms that businesses send to the state, not services people receive.

### Laws, regulations and services joined (issue #23, second step)

`ogl_ontology.links.chain` joins two things the sources state: a service rests on a law or section (the asserted link above), and a regulation is issued under a law or section (its `basedOn` header, from `law_graph_agent.export_regulations`). Where both name the same law, it writes a `DELER_LOVHJEMMEL` record with `link_class: context`.

- `match: section` means the regulation is based on the very section the service link names. `match: law` means the same law, another section or none.
- A record says the service and the regulation share a legal basis. It does not say the regulation governs the service, and it is never written as a `HAR_LOVHJEMMEL` link.
- The join key is the law id and section number each source wrote. Nothing is matched on titles or text. A law that is not in the current-laws pack still joins, because both sides name it.

```bash
python -m law_graph_agent.export_regulations --laws gjeldende-lover.tar.bz2 \
  --forskrifter gjeldende-sentrale-forskrifter.tar.bz2 --out-dir REG
python core/ontology/lab/run_chain.py OUT/service_law_links_asserted.jsonl REG OUT
```

## `groups/` (issue #41)

`ogl_ontology.groups` counts the residents in the age band a service area is meant for, per kommune, today and as projected.

- **Groups** are age bands in `groups/data/population_groups.csv`. Eight of them cover every age once; five more overlap them (6–9, 0–17, 0–20, 67+, 80+).
- **`GJELDER_GRUPPE` links** come from `groups/data/service_areas.csv`: service area, group, the section that sets up the service and the section that states the age. They are curated by the Claude track and carry `link_class: curated`, `review_status: unreviewed`. A link whose `basis` is `not_age_limited` says the law sets no age and the group is a planning choice.
- **Kommune profiles** count each group in the registered population and in the projection for 2030, 2040 and 2050 (main, low and high national growth), from the `ssb_pxweb` connector's records.

A count is the number of residents in the age band. It is not the number of people who use the service.

**Actual users (issue #43).** `groups/data/service_area_measures.csv` names the cells of four SSB KOSTRA tables that count users: children in barnehage, pupils, children with barnevern measures, and users of three groups of care services aged 67+ and 80+. `ogl_ontology.groups.users.add_users` puts SSB's count, users per 100 residents in the group, and an estimate for 2030, 2040 and 2050 on each profile. The estimate is today's rate times the projected residents; it is this project's arithmetic, marked `is_ssb_figure: false`. There is no kommune table of users for skolefritidsordning, helsestasjon or vidaregåande opplæring, so those have no measure.

**Users per 100 residents can be above 100 (issue #62).** SSB counts children in barnehage and pupils in the kommune where the barnehage or school is. Residents are counted where they live, and on another date (users in 2025, residents on 1 January 2026). In 2025, 13 kommuner have more children in barnehage than residents aged 1–5 (Modalen 122.2 per 100) and 69 have more pupils than residents aged 6–15 (Engerdal 121.0). The measure then has `more_users_than_residents: true`. The estimate multiplies this rate by projected residents, so it carries the same effect forward.

**Where the figures came from (issue #64).** Each profile and each cost record has `source_details`: per SSB table a link a reader can open, when the table was fetched and when SSB last changed it.

**A sum of kommuner is not the country (issue #61).** SSB withholds small counts for single kommuner. Where a kommune is missing, the sum of the rest is lower than SSB's own figure for the country.

```bash
python -m ssb_pxweb population --out /tmp/ssb                 # live, about 14 MB
python -m ssb_pxweb service-users --out /tmp/ssb              # live, about 5 MB
python core/ontology/lab/run_kommune_groups.py --population /tmp/ssb/ssb_population_by_age.jsonl \
    --users /tmp/ssb/ssb_service_users.jsonl --laws-pack gjeldende-lover.tar.bz2 --out /tmp/ssb --show 0301
```

### Cost per service area (issue #13, first part)

`ogl_ontology.groups.costs` splits what each service area costs the kommune into the kommune's own production, purchased production, transfers paid, and what users pay, from SSB's KOSTRA accounts. `groups/data/service_area_costs.csv` says which KOSTRA functions make up each of the eight cost lines.

```bash
python -m ssb_pxweb accounts --out /tmp/ssb                   # live, about 45 MB
python core/ontology/lab/run_kommune_costs.py --accounts /tmp/ssb/ssb_kommune_accounts.jsonl \
    --profiles /tmp/ssb/kommune_user_groups.jsonl --users /tmp/ssb/ssb_service_users.jsonl --out /tmp/ssb --show 0301
```

- These are accounts for the latest year, not budgets.
- The general grant and tax are not earmarked, so nothing of them is attributed to a service. The record says what share of the kommune's net operating expenditure each line takes.
- Cost per resident is given only where the law sets an age. Care services are divided by users of all ages instead.
- `production` on each record is what it costs to run each of 22 services apart from what is paid out, against how much is delivered. `groups/data/service_production.csv` says which functions, payouts and counts belong to a service, and why some have no figure per unit. It is the project's own list, not reviewed.
- Benefits the state pays to households, tax deductions and the state budget are not in yet.

## `budget/` (issues #10 and #12, first part)

`ogl_ontology.budget` reads the state budget lines from the `dfo_statsregnskap` connector and gives, for one year:

- **The split** of adopted expenditure into operations and investment on the state's own posts, transfers to kommuner, transfers to others, money moved inside the state, and loans and capital. The split is the state budget's own rule: it is read off the post number. It says how money is appropriated, not who produces the service. Transfers to others hold benefits to households and grants to organisations and companies, and also grants to bodies the state owns: the regional health enterprises alone are about 237 billion kr in 2026.
- **Curated links** (`budget/data/state_budget_links.csv`) from budget lines to the general grant, to service areas (earmarked grants and the state's own spending), and to benefits paid to households, with a user group where a law states the age.

```bash
python -m dfo_statsregnskap appropriations --out /tmp/budget          # downloads DFØ's file, about 28 MB out
python core/ontology/lab/run_state_budget.py --lines /tmp/budget/state_budget_lines.jsonl --year 2026 \
    --profiles /tmp/ssb/kommune_user_groups.jsonl --costs /tmp/ssb/kommune_service_costs.jsonl --out /tmp/budget
```

- A transfer to kommuner shows up again as spending in the kommune accounts. It is the same money and is never added to it.
- The general grant is linked to the level that receives it and to no service.
- State child welfare (chapter 0855) is gross: kommuner pay part of it to the state (income chapter 3855, post 60), and that is inside the kommune cost of barnevern. The two are not added.
- A benefit per resident is the appropriation divided by all residents in the group, not what a recipient gets.
- Eleven links cover about a quarter of adopted expenditure. Tax deductions and the state accounts are not in.

### Which Stortinget case changed the budget (issue #11)

Each change to a post during the year carries DFØ's short text naming the documents behind it: `Prp: p146/24-25 i540/24-25` is Prop. 146 and Innst. 540 of 2024-2025. Stortinget's case list names the same documents in each case's reference. `budget/decisions.py` joins the two on kind of document, number and session. No title, date or amount is compared.

```bash
python -m stortinget session 2024-2025 --out ST     # one run per session
python core/ontology/lab/run_budget_decisions.py --lines DFO/state_budget_lines.jsonl --cases ST --out OUT
```

On DFØ's file for 2014 to 2026 and the sessions 2013-2014 to 2026-2027 (19 December 2026):

| | Rows |
|---|---|
| Change rows | 18,900 |
| Naming a proposition or a recommendation | 16,786 |
| Linked to a case | 16,685 (0.994): 15,809 to one case, 876 to several |
| Naming two documents that are in different cases | 101, marked and linked to neither |
| Naming no document | 2,114: wage settlements 2,024, other text 35, only a decision number 55 |

A row linked to several cases names a document that is in several, most often the budget proposition, which Stortinget handles as one case per committee recommendation. The 101 are almost all two texts from 2023 where DFØ's recommendation number is on another case than its proposition. They are not corrected.

The adopted budget itself names no document in DFØ's file, so this covers the changes during the year, not the budget decision in December.

### Transfers to kommuner, post by post (issue #14, first part)

`budget/transfers.py` lists every post 60 to 69 of the state budget for one year. Each is a transfer out (an expenditure post) or a payment in (an income post), by the side of the budget it stands on. It also says which level the post's own names mention, and which hand-written links cover it.

```bash
python core/ontology/lab/run_state_transfers.py --lines DFO/state_budget_lines.jsonl --year 2026 --out OUT
```

For 2026: 98 transfers out with 363.3 billion kroner adopted, and 3 payments in. Thirteen posts carry 73 % of the money and have a hand-written link, nearly all of it the general grant. The other 85 posts, 97 billion kroner, have none. The names say which level the money goes to for 37 posts and not for 61.

What a post pays for, as a service or a KOSTRA function, is not worked out. The names do not say it, and nothing is guessed. That mapping needs a person who reads the budget proposition.

## `impact/` (issue #18, without cost)

`ogl_ontology.impact` answers: if this law or section changes, what does it touch? It follows the links that already exist: regulations issued under it, catalogue services that state it as legal basis, service areas that rest on it, and for every kommune the residents and users in those service areas' groups.

```bash
python -m ogl_ontology.impact "LOV-2011-06-24-30 § 3-2" --regulations REG_DIR \
    --service-links OUT/service_law_links_asserted.jsonl --group-links SSB/group_links.jsonl \
    --profiles SSB/kommune_user_groups.jsonl --laws-pack gjeldende-lover.tar.bz2 --kommune 0301
```

- Each hit is marked `match: section`, `law` (the whole law was asked about) or `same_law` (another part of the law than the section asked about). A `same_law` hit is weak, and people figures never come through one.
- A national law applies in every kommune. Kommune rows are written where the project has people figures for what was asked; when there are none, `people.status` says why. An empty list does not mean that no kommune is affected.
- Cost is not answered; `not_answered` says so in the record.
- Only seven service areas are linked to laws so far, so most sections return regulations and nothing about people.

## `lawgraph/` (issue #51; value examples 1, 3 and 4 of the proposal)

`ogl_ontology.lawgraph` asks the law graph itself. It needs a law-graph file with `nodes` and `edges`, for one law or the whole corpus. The corpus file is built from the two Lovdata packs with `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py`.

```bash
python -m ogl_ontology.lawgraph GRAPH.json refs "LOV-1967-02-10 § 28"   # who refers to forvaltningsloven § 28
python -m ogl_ontology.lawgraph GRAPH.json top --level section            # most referenced sections
python -m ogl_ontology.lawgraph GRAPH.json eu --celex 32016R0679          # who cites the GDPR
python -m ogl_ontology.lawgraph GRAPH.json kinds                         # what kinds of documents the graph holds
```

| Question | Value example | What it returns | What it is not |
| --- | --- | --- | --- |
| `refs` | 1. Consequence analysis | Every other document that refers to the section or is issued under it, with the sections that do, each marked with its kind. Amendment acts and the like are counted apart. "Issued under" means the regulation's own header names the provision; a text that only says "hjemmel i" is reported apart. For a whole law, references to any of its sections are included. | Not complete: circulars, court decisions and preparatory works are not in the graph. |
| `top` | 4. Simplification, first step | Sections or documents by the number of other documents that refer to them. Amendment acts are counted apart and do not decide the order. | Not a finding that a provision is unclear, outdated or in conflict. No suggestion is generated. |
| `eu` | 3. EØS, first step | EU acts cited in Norwegian laws and regulations, by CELEX number, with the citing sections. | Not a statement of implementation, and no lookup in EUR-Lex. An act named without a link is not counted. |

**The packs hold more than laws and regulations (issue #60).** `kinds` counts what is there:

| In the graph | Documents | Of which |
| --- | --- | --- |
| Laws pack | 749 | 643 laws in their own right, 98 amendment acts, 6 repeal acts, 2 acts on entry into force |
| Regulations pack | 5,276 | 3,572 regulations (`sf`), 1,435 delegations (`del`), 186 instructions (`ins`), 83 Storting resolutions (`stv`) |

The folder is Lovdata's own, from the document's `dokid`. The kind of act is read from how the title starts, because Lovdata gives no flag for it; an amendment act titled another way is counted as a law in its own right. For forvaltningsloven, 809 other documents refer to it: 231 laws in their own right, 7 amendment or repeal acts, 510 regulations, 47 delegations, 12 instructions and 2 Storting resolutions.

## `lawchain/` (issues #70, #71 and #72)

`ogl_ontology.lawchain` takes a law to the Stortinget case it came from. It puts two statements together and infers nothing: Lovdata names the law decision of a law (`HAR_LOVVEDTAK` links from the `lovtidend` connector), and Stortinget names the law decision of a case (`storting_law_case` from the `stortinget` connector).

```bash
python -m lovtidend origin --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 --out /tmp/lt
python -m stortinget law-cases 2025-2026 --out /tmp/st
python core/ontology/lab/run_law_chain.py --lovtidend /tmp/lt --stortinget /tmp/st --session 2025-2026 --out /tmp/st
```

On 19 December 2026, with sessions 2025-2026 and 2026-2027 read from Stortinget:

- 110 laws have a law decision from those two sessions. 109 meet exactly one case. One (`law:2026-12-18-91`) has a decision that two cases name: a law case, and a member's bill that is not a law case and was handled with it. All 110 decisions are in Stortinget's own list.
- 106 of the 111 cases have a proposition from the government. All 111 have votes.
- Stortinget lists 17 law decisions from 2026-2027 that no law in the packs names. The packs may be older than the list, or the law may not be announced yet; the view does not say which.
- The other 2,997 links are from sessions that were not read from Stortinget. Nothing is said about them.

Each row has the law, the law decision, the case with its title, documents, proposition id and number of votes, and which of Stortinget's two places named the decision (`named_in`).

**From a section to the bills that changed it (issue #72, first part).** `section_history` takes the acts Lovdata's note under a section names (`HAR_ENDRINGSLOV` links from `law_graph_agent.section_notes`) and gives each act its origin from the Lovtidend packs.

```bash
python -m law_graph_agent.section_notes --laws gjeldende-lover.tar.bz2 --out /tmp/notes
python core/ontology/lab/run_section_history.py --notes /tmp/notes --lovtidend /tmp/lt \
    --part section:2003-07-04-84:kapittel-2-paragraf-1
```

For privatskolelova § 2-1 that gives the acts in its note, each with its proposition and law decision. Across the pack, the notes name 3,082 acts as amending acts. All 2,301 of them from 2001 or later have an origin, so 25,086 of the 30,888 amendment links can be followed to a law decision. The other 781 acts are older than the open Lovtidend packs. `run_section_history.py` without `--part` prints the counts.

**From an act to the sections it changes (issue #72, second part).** `change_links` takes the `law_change` records of the `lovtidend` connector and looks each section up in the law graph. A link `ENDRER_DEL` is written only where the graph has exactly one section with that number in that law.

```bash
python -m lovtidend changes --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 --out /tmp/lt
python core/ontology/lab/run_change_links.py --lovtidend /tmp/lt --graph corpus_graph.json --out /tmp/lt
```

Of the 5,771 changes read, 5,362 name a section that is in the graph today and whose number has not been moved. They give 4,360 links from 326 acts to 3,176 sections (2,855 change, 934 add, 325 repeal, 246 move). The rest: 120 name a section number that the same act or a later act moves a whole section from or to; 119 name a chapter, a part or a whole law; 95 name a section the law does not have today; 70 name a law that is not in the graph; 5 name a document the act does not list.

This is finer than the note under a section, and newer: it says whether the act changed, added, moved or repealed, and down to the paragraph and sentence, but only for acts from 2022 on.

**From a consultation to what came of it (issue #76, first part).** `consultation_result_links` takes the links a ministry puts under "Høringsresultat" on a consultation's page (`result_links` from `python -m regjeringen consultation-pages`) and writes one link `HAR_HORINGSRESULTAT` per document. The target is named from the link's address alone: a law or regulation on lovdata.no gets the law graph's id, a page on regjeringen.no gets `regjeringen:page:{id}`, and for a proposition the number, letter and session written in the address are given too. Nothing is matched on titles, dates or names.

```bash
python core/ontology/lab/run_consultation_links.py --pages /tmp/hor/consultation_pages.jsonl --out /tmp/hor
```

For the 277 consultations sent in 2025: 76 pages state at least one result, 93 links in all: 40 to a proposition, 29 to a regulation, 2 to a law, and 22 to another page on regjeringen.no. Nine more go to files and give no link. Twelve consultations state more than one result, and six results are named by more than one consultation.

**A result is what the ministry chose to link.** It can be a proposition, a law or a regulation, and it can also be a news item or another page on regjeringen.no (`target_kind` `government_page`). With `--graph corpus_graph.json` a link to a law or a regulation says in `target_in_graph` whether that document is in the law graph; a regulation of a municipality, or one since repealed, is not.

**A page without a stated result says nothing about what became of the consultation.** The section is filled in by hand, and no proposition was looked for by any other method. The other direction, a proposition's page that names its consultation, is not read.

**From a proposition back to its consultation: a method under test (issue #76, second part).** The proposition's own text often says when the proposal was sent on consultation. `consultation_dates.match_statement` points such a dated statement to a row of the consultation index: first by deadline and sending date, then by sending date and a shared word in the title. It makes no link. `lab/run_consultation_date_test.py` counts it against labels two people read from 70 sampled propositions (`lab/consultation_date_test/labels.json`).

```bash
python core/ontology/lab/run_consultation_date_test.py --statements /tmp/hor/proposition_consultation_statements.jsonl \
    --index /tmp/hor/consultations.jsonl --out /tmp/hor
```

| Group | Propositions | Pages in the labels | Pointed to | Right | Wrong | Missed | Precision (range) | Recall (range) |
|---|---|---|---|---|---|---|---|---|
| Two readers agreed | 33 | 38 | 37 | 31 | 6 | 7 | 0.84 (0.69–0.92) | 0.82 (0.67–0.91) |
| One reader | 34 | 38 | 43 | 37 | 6 | 1 | 0.86 (0.73–0.93) | 0.97 (0.87–1.00) |
| Many unrelated subjects | 3 | 10 | 10 | 7 | 3 | 3 | 0.70 (0.40–0.89) | 0.70 (0.40–0.89) |

Precision is the share of the pages pointed to that are in the label. Recall is the share of the label's pages that were found. The range is Wilson's 95 per cent interval; with this few cases it is wide.

What the count shows:

- **About one page in six pointed to is wrong.** Of the 12 wrong pages in the first two groups, 6 are consultations the proposition names without resting on them (the labels list 5 of them as referred to; the sixth was found when the wrong pages were read). The other 6 are an unrelated consultation sent on the same day: the text names a consultation paper from a directorate, Finanstilsynet, the EU Commission or another country, which is not in the index.
- **The rule with a deadline is the safer one:** 39 right and 3 wrong. Sending date and title alone: 23 right and 8 wrong.
- **Of 12 propositions with no page in the label, 3 were pointed to a page anyway.**
- **What it cannot find:** a consultation stated with a year only, one whose deadline in the index differs from the proposition's, and two consultations from the same ministry with the same deadline sent a day apart.
- **The one-reader group has one reader.** Where two readers compared, one had missed 5 of 38 pages and the other 1, so recall in that group is probably too high.

**Read the count with three things in mind.**

- **It is a count on the sample the method was written from.** The method was written by a reader who had already read the sampled propositions. The count is on that same sample and is not an estimate for propositions the method has not seen. A decision to publish suggested links needs a count on a fresh sample, drawn and labelled before the method is touched again.
- **The one-reader figures are the least sure.** In the one-reader group the reader is also the author of the method. Recall there (0.97, against 0.82 where two readers agreed) is the figure most likely to be too high.
- **The order of work.** The method was committed; a first run found 4 pages right and missed 72, because the reader of propositions read one chapter of each; the reader was fixed and the method left as it was; the second run gave the count; no variant was tried after a score.

No suggested link is published from this.

Limits:

- **Renumberings before 2022 are not seen.** Acts from before 2022 carry no change markings, so a link to a section is safe against the marked moves only.
- **No link is not no change.** Lovdata marks changes this way from 2022 on, and for most acts only from 2024 on.
- **A section is looked up by its number in today's law, and numbers move.** The acts read hold 53 moves of a whole section, in 21 laws. A change to a number that the same act or a later act moves a section from or to gets the status `section_number_changed_since` and no link: the number may mean another section today, and the format does not say whether a path in a renumbering act means the number before or after. Following the change through the move is not done yet. A section an act added and a later act repealed has no node and no link.
- **The history is what the note says.** It is not a complete list back in time, and it does not say who wrote a change.
- **Dates are set side by side and not explained.** Stortinget does not document its event codes. The event coded `LOVVEDT` carries the date in the law's id in 95 of the 95 cases where it has a date, and the view reports that count; it does not say what the event is.
- **Before October 2009 the join gives no case.** QA's baseline found that for 2001–2009 Stortinget's case reference never names the Besl. O., so those laws reach a law decision and no case this way. Those sessions were not read here.
- **A law decision can be named by more than one case** (`more_than_one_case`), and a law can have more than one decision. Neither is resolved.

## `supervision/` (issue #234)

`ogl_ontology.supervision.supervision_powers(nodes)` lists the sections of laws whose words may give a state body supervision, or a sanction, that a kommune can meet. The build runs it on the law graph and writes the table `supervision_power`. How often it is right is in [lab/supervision_test](lab/supervision_test/README.md).

## `reporting/` (issue #235)

`ogl_ontology.reporting.of_duty(record)` says whether a section the duty readers mark asks a kommune to report, document or keep a register, and who the words name as the one who gets it. The build runs it on its duty candidates and writes the table `reporting_duty`. How often it is right, and how much it lacks, is in [lab/reporting_test](lab/reporting_test/README.md).

## `duties/` (issue #90)

The value cases that end in "who is affected" need a list of the services a kommune gives people, each tied to the section of law that creates it. No open Norwegian list exists. This is the first step towards one: a reader that marks the sections of current law whose words put a duty on a kommune or fylkeskommune.

```
python -m ogl_ontology.duties GRAPH.json --out /tmp/duty
```

It writes `kommune_duty_sections.jsonl` and a report. With version 2 of the reader it marks 514 sections in 92 laws of the December 2026 packs. Opplæringslova has most (69), then plan- og bygningsloven (56), barnevernsloven (49) and kommuneloven (41).

**Central regulations** are read with the same words, as a method of its own (`duties/regulations.py`, issue #122): 719 sections in 208 regulations. The figures below are for laws. For regulations, two AI sessions read 160 drawn sections: 72 and 73 of 80 marked sections put a duty on a kommune, and so do 21 and 24 of 80 that are not marked, so it finds fewer than half (`lab/duty_regulation_test/`).

**Each marked sentence has a kind and a level** (`duties/kinds.py`, issue #271): what it asks of the kommune (a task, a plan, a rule of procedure …) and whether it steers what goes in, how the work is done or what comes out. Written rules, about 7 in 10 right in a test (`lab/duty_kind_test/`).

**A marked section is a candidate for an editor.** It is not a service and not a link. The reader looks for a kommune, or a body or service of one, in five forms of words and knows nothing more.

**How good it is, measured before anyone builds on it.** The reader was committed first, then the draw and the two questions. Then two readers judged 189 sections each: the builder session, which wrote the method, and the QA session, which did not see the builder's answers. The citations from the KOSTRA guide, and a mark for sections that give a right without a duty in words, were added together with the builder's answers and not before.

```
python core/ontology/lab/run_duty_pattern_test.py count GRAPH.json --out /tmp/duty
```

| Question (19 December 2026) | Builder | QA |
|---|---|---|
| Of marked sections, how many put a duty on a kommune? | 70 of 80 (0.88, range 0.79 to 0.93) | 71 of 80 (0.89, range 0.80 to 0.94) |
| Of marked sections, how many are a service to persons? | 24 of 80 | 23 of 80 |
| Of unmarked sections with the letters `kommun`, how many put a duty on a kommune all the same? | 6 of 60 | 5 of 60 |
| Of the duty sections that name a kommune, how much does the reader mark? | 0.64 (range 0.47 to 0.79) | 0.69 (range 0.50 to 0.84) |
| Marked sections in Nynorsk that put a duty on a kommune | 45 of 48 | 45 of 48 |
| Marked sections in Bokmål that put a duty on a kommune | 38 of 45 | 39 of 45 |
| Sections the KOSTRA guide cites that put a duty on a kommune, and how many are marked | 3 of 5 | 3 of 6 |

The two readers agree on duty in 168 of the 170 drawn sections (kappa 0.98), and on duty and kind in 157. On the 19 guide sections they agree in 18. The range on how much the reader marks moves only with the unmarked sample of 60.

The table is for version 1. **Version 2 (issue #254)** also reads bodies and services of the kommune (kommunestyret, barnevernstjenesten), a passive that names the kommune, a kommune first in a list of subjects, and the present tense of giving, paying and carrying out. It keeps all 416 and adds 98. The builder session and a QA reader, which did not see the builder's answers, each judged all 98 and a new draw of 60 unmarked sections. The builder had seen most of the 98 while writing the reader, so they are not a test on unseen sections. The two agree on duty in 155 of 158 (kappa 0.96).

| Question (21 December 2026, the wider definition; builder / QA) | Version 1 | Version 2 |
|---|---|---|
| Marked sections | 416 in 81 laws | 514 in 92 laws |
| Of the 98 new, how many put a duty on a kommune? | | 96 / 97 |
| Of all marked, how many put a duty on a kommune? | 71 / 71 of 80 drawn (0.89) | about 465 / 466 of 514 (0.90 / 0.91, range 0.83 to 0.95) |
| Of unmarked sections that name a kommune or a body of one, how many put a duty on one all the same? | | 5 / 7 of 60 |
| Of the duty sections that name a kommune or a body of one, how much does the reader mark? | 0.58 / 0.53 | 0.73 (range 0.56 to 0.87) / 0.66 (range 0.51 to 0.80) |
| Sections the KOSTRA guide cites that put a duty on a kommune, and how many are marked | 3 of 5 / 3 of 6 | 5 of 5 / 5 of 6 |

**What this means for the list of services.** Two things, and both say the reader is a start and not enough.

- Seven in ten marked sections are not a service, by either reader. An editor still has to read each one.
- The sections behind some of the largest services are not marked at all. Sosialtjenesteloven § 18 says those who cannot provide for themselves "har krav på økonomisk stønad" and never names the kommune. The same holds for §§ 29 and 35. A reader for rights is needed beside this one, and it needs its own draw and count.

The ways the reader misses a duty are listed in the contract. Both readers are AI sessions; no lawyer has judged a section. The readers differ most on what kind a duty is: 4 of their 11 differences are sections about teaching where the duty in words is to assess or decide. Which of the two decides the kind must be settled before kind is used to pick service candidates.

### Sections that give a person a right (issue #92)

The duty reader cannot see "De som ikke kan sørge for sitt livsopphold …, har krav på økonomisk stønad", because the kommune is not named. `duties/rights.py` reads the words of a right instead. The same command writes `right_sections.jsonl`.

A right can be against anyone: an employer, a court, the state. So a section is a **candidate** only when the law around it speaks of the kommune (the duty reader marks at least three of the law's sections) or the section names a kommune itself. 3,815 sections have the words of a right; 394 are candidates.

```
python core/ontology/lab/run_right_pattern_test.py count GRAPH.json --out /tmp/duty
```

| Question (19 December 2026) | Builder | QA |
|---|---|---|
| Of candidates, how many give someone a right? | 46 of 80 | 55 of 80 |
| Of candidates, in how many must a kommune give it? | 22 of 80 (0.28, range 0.19 to 0.38) | 27 of 80 (0.34, range 0.24 to 0.45) |
| Of candidates, how many are a service to persons? | 15 of 80. Multiplied up, about 70 sections | 21 of 80. Multiplied up, about 100 sections |
| Of sections with the words of a right that are not candidates, in how many must a kommune give it? | 0 of 50 (range 0 to 0.07) | 0 of 50 |
| Of sections neither reader marks, how many give such a right? | 0 of 40 | 1 of 40 |
| Of sections neither reader marks, how many make a kommune give persons something in other words? | 2 of 40 | 2 of 40 |
| Of the rights a kommune must give, how many does the duty reader also mark? | 6 of 22 | 10 of 27 |

The builder session wrote the method. The QA session read the same 170 sections without the builder's answers. They agree in 164 on "a right that a kommune must give" (kappa 0.86).

**One question they answered differently, and it is open.** Some sections say the kommune must meet a right that another section gives: "Fylkeskommunen skal oppfylle retten til grunnskoleopplæring … for innsette i fengsel." The builder wrote no, because the section only points to the right. QA wrote yes, because it names who must give it. Five of the six differences are this question. Nobody's answers were changed. It must be settled before the labels are used to pick service candidates.

**What the two readers give together.** An editor's queue of about 750 sections in which, by these counts, roughly 125 sections state a service as a duty and between 70 and 100 state one as a right, with some overlap. Outside the queue the samples found little: no missed right among 50, and 2 services in other words among 40. Both ranges are wide.

**What they do not give.** About two in three candidates are not a right a kommune must give, so the rights reader is a noisier queue than the duty reader. Who must give a right is often not in the section: "Elevane har rett til …" names no kommune, and the reader has to know that grunnskolen is the kommune's. No lawyer has judged a section.

**Two known faults, left in.** The reader sees "rett og plikt til" only after "har" and so misses 13 sections. It reads "har … krav til" as a right in 4 records. Mending either changes the reader, and a changed reader needs a new draw.

## `services/` (issue #94)

The first draft of the list the value cases need: the services a kommune or fylkeskommune gives people, each with the sections of law that create it, the KOSTRA functions its costs are booked under, and a reason in words.

```
python -m ogl_ontology.services GRAPH.json --model-drafts core/publish/drafts/service_types.jsonl --out /tmp/svc
```

**Chapters and services.** Which chapters, or whole laws and regulations, are rules about which service types is a proposal by an AI model, and stands with the other drafts in `core/publish/drafts/section_service_ties.jsonl` (see `core/publish/README.md`).

**Every entry is a proposal.** The owner asked the builder to draft and propose with a rationale. The entries are the lines of `core/publish/drafts/service_types.jsonl` (49 on 19 December 2026, 95 on 22 December) and are `unreviewed`. The owner has said the field is not theirs to judge, and that the release will have a screen for the review. So a person who knows the field, named by the owner, accepts or rejects each entry; the decision goes in `service_type_reviews.json` with who decided, and only then may an entry be shown or have figures joined to it. Who that person is has not been decided. The command writes `service_types_review.md`, the same proposals as a page to read.

**AI wrote every entry, and the entry says which model.** Each line has `generated_by` (model and version), `written_on` and `review_status: unreviewed`. The model is the one the `Co-Authored-By` line of the commit names that added the entry or last changed its words: 48 entries of 19 December, 10 of 21 December and 37 of 22 December, one model each day. The file is read only where `--model-drafts` names it (issue #495): by this command, and by the build, which stops when an entry it is given is not a line of the drafts.

**Why each service rests on its sections** is a line of its own in the same file (issue #455): `reasoning-<slug>`, of kind `reasoning`, written anew in Norwegian by a model on 23 December from the text of the sections; its `generated_by` names it, read from the record the session service keeps of the model that served the session that day. The commits name that session and not the model. Every claim cites its sections, together they cite every section the service rests on, and what is open is put as a question. It replaces the English `rationale` and `open_point`. Points that no section says anything about were not carried over: which KOSTRA function a service belongs to, and which of the two readers marks a section.

**Which sentences say what a service is** (issue #450) is a line of kind `service_type_description` in the same file. SSB was asked first, but publishes only names of the KOSTRA functions (Klass 277, 842 and 851 and the metadata of table 12367, read on 22 December 2026). So the sentences are quoted from the law where it says in its own words what the service gives, or from Helsedirektoratet's page where the law only names it (issue #454), and only then is there a text a model wrote. A model picked the sentences; each line names it, as the entries do (issue #527). The day is that of the commit that wrote the line as it stands.

**What the list covers.** The laws gone through: opplæringslova, barnehageloven, helse- og omsorgstjenesteloven, pasient- og brukerrettighetsloven, sosialtjenesteloven, boligsosialloven, integreringsloven, barnevernsloven, tannhelsetjenesteloven, krisesenterlova, folkebibliotekloven, smittevernloven, gravplassloven, ekteskapsloven, vass- og avløpsanleggslova, forurensningsloven, brann- og eksplosjonsvernloven, veglova, plan- og bygningsloven, eierseksjonsloven, matrikkellova, jordlova, konsesjonsloven, skogbrukslova, kulturlova and friluftsloven. A law that is gone through is not covered in full: the services the queue and the law's own lists make plain were picked, and nobody has checked that every service of each law has an entry. Known to be missing from helse- og omsorgstjenesteloven § 3-2: svangerskaps- og barselomsorgstjenester, medisinsk nødmeldetjeneste, and utredning, diagnostisering og behandling other than the fastlege. Plan- og bygningsloven, matrikkellova, jordlova, konsesjonsloven, skogbrukslova and friluftsloven were read only for the services in KOSTRA functions 301, 302, 303, 329 and 360. For the services kommuner have registered themselves, only the cited sections were read: in serveringsloven, alkoholloven, tobakksskadeloven, motorferdselloven, folkehelseloven, forvaltningsloven, domstolloven, vegtrafikkloven, strålevernloven, helsepersonelloven and central regulations. Kommuneloven, yrkestransportlova and the other laws in the queue were not gone through.

**Left out on purpose.**

- Grants from the kommune to private barnehager (barnehageloven §§ 19 to 19 c): money to firms, not a service a person receives.
- Duties about the kommune's own running: plans, internal control, staff.
- Grants to Den norske kirke and to other tros- og livssynssamfunn (KOSTRA 390, 392; trossamfunnsloven § 14): money to an organisation.
- KOSTRA functions for which no section in the laws read gives the kommune the task: sport (380, 381), activities for children and young people (231), rekreasjon i tettsted (335), arbeidsrettede tiltak (273), næringsliv (325), boligbygging (315), kulturminneforvaltning (365), kino (373).

Case handling was left out of the first draft. Planning, building permits, seksjonering, oppmåling and land cases came in on 21 December, since KOSTRA counts them as functions of their own (301, 302, 303, 329). The ten entries of that day were taken in the order of the kommuner's net spending, which is only the order of work.

**The KOSTRA functions.** The codes are from SSB Klass classification 277. Those of the seven hand-written service areas are from `service_area_costs.csv`. The rest are a reading of the function names and are not checked line by line against the KOSTRA guide. For the entries of 21 December, the functions are those SSB table 12367 gives without a service type, matched by name.

**What is written and what is worked out.** The model wrote the name, who gets the service, which sections it rests on and what each does (gives the right, puts the duty, places the responsibility), the KOSTRA functions and the reason. Code works out whether each section is in force in the law graph and which of the two readers in `duties/` marks it.

| On 19 December 2026 | |
|---|---|
| Proposed service types | 49 (35 kommune, 6 fylkeskommune, 8 both) |
| Sections they rest on, all found in force | 86 |
| Sections the duty reader marks / the rights reader marks | 53 / 48 |
| Sections neither reader marks | 5 |
| Services no reader would have led to | 2: folkebibliotek ("skal alle kommuner ha") and midlertidig botilbud ("er forpliktet til") |
| With KOSTRA functions / matching a hand-written service area | 45 / 8 |
| With an open point for the reviewer | 19 |

**What it shows about the readers.** Most services rest on two sections that do different things: one gives the right and names nobody, another says the kommune must meet it. Grunnskoleopplæring is opplæringslova § 2-1 and § 28-1. So the open question from the rights test, whether a section that says who must meet a right itself gives one, has a practical answer for an editor: such a section is half of a service, and the entry needs both halves.

**From what kommuner have registered (issue #191).** On 22 December 2026, 36 entries were added for services that kommuner themselves have registered in Felles datakatalog and that the list did not have. The lines of kind `service_type_catalogue_service` in `core/publish/drafts/service_types.jsonl` have every one of the 134 services registered by a kommune that day: 85 with the service types they belong to, 49 with the reason they have none (`internal`, `technical`, `no_section_found`). The catalogue states no law for any of them, so the ties and the sections are the project's reading, `unreviewed`. For these entries only the cited sections were read, not the whole law. A basis can now be a section of a central regulation (`FOR-2016-03-18-264 § 3`), since that is where some of the kommune's tasks stand; the duty reader's rule marks those sections too. A fireworks permit has no entry: the kommuner's form says the kommune gives it, and no section that says so was found.

| On 22 December 2026 | |
|---|---|
| Proposed service types | 95 (75 kommune, 6 fylkeskommune, 14 both) |
| Sections they rest on, all found in force | 182 |

**What it does not cover.** A role is enough for who decided; the file is public, and a reviewer's name is written only when that person has agreed. Seventeen laws where the queue is densest have been gone through, and a law gone through is not covered in full: the editor has not checked that every service of each law has an entry (svangerskaps- og barselomsorg and medisinsk nødmeldetjeneste in helse- og omsorgstjenesteloven § 3-2 have none); plan- og bygningsloven, kommuneloven, folkehelseloven and the rest have not. Grants to private barnehager, case handling and the kommune's own running are left out on purpose. The KOSTRA functions outside the seven older service areas are the builder's reading of the function names. No lawyer has read the list.

## `storting/` (issues #53 and #56)

`ogl_ontology.storting` sets the cases and decisions from the `stortinget` connector against the law graph and the state budget.

- **Requests to the government and law cases, with the laws they name.** A mention is a law's name found in the text. It is not a link class, and it does not say the decision changes the law. A name two laws share is reported as ambiguous and not resolved.
- **The budget check.** The amount per chapter and post in Stortinget's budget decisions next to the adopted amount in DFØ's file.
- **Follow-up status of requests** (issue #56), when the government's yearly report is given. A request is found in the report by its session and number. The status is the ministry's own: it ends its reporting, or it keeps reporting.

```bash
python -m stortinget session 2025-2026 --out /tmp/stortinget
python -m regjeringen requests 2026-2027 --out /tmp/regjeringen
python core/ontology/lab/run_storting_tracker.py --stortinget /tmp/stortinget --session 2025-2026 \
    --graph corpus_graph.json --budget /tmp/budget/state_budget_lines.jsonl --year 2026 \
    --follow-up /tmp/regjeringen/government_follow_up_2026-2027.jsonl --out /tmp/stortinget
```

The script looks for the connector's manifest next to the `--follow-up` file. It refuses records from a run that failed its checks, and warns when there is no manifest.

On 19 December 2026, sessions 2025-2026 and 2026-2027 together:

- 860 cases (993 rows: 133 cases were carried over and are listed under both sessions) and 1,627 decisions.
- 655 requests to the government. 48 name a law in the graph; in 3 of them the name is shared by two laws. 11 write a section straight after a unique name, and all 11 are in the graph. A section after an ambiguous name is not read (three requests write one after `motorferdselloven`).
- 133 law cases. The title of 112 names a law in the graph.
- 106 laws are named by a unique name at least once. One of them is Grunnloven, which the name list did not know before issue #59: its short title in the pack is "Grunnloven (bokmål) – Grl.".
- Budget 2026: 1,598 chapters and posts in Stortinget's decisions. 1,597 have the same amount as DFØ's adopted budget. One (chapter 5999 post 90) is not in DFØ's file. Four posts with an adopted amount in DFØ's file are not in the decisions' amounts: post 24 "Driftsresultat" under chapters 2445, 2460, 2470 and 5440, where Stortinget's table gives the parts on the rows below and no amount on the post row. The connector counts four such rows. A further 46 posts in DFØ's file have no adopted row; they came into the budget during the year and are counted apart.
- Follow-up, from Meld. St. 4 (2026–2027): of the 486 requests from 2025-2026, the ministries keep reporting on 271 and end their reporting on 209. Two are worded differently in the report and get no status (requests 566 and 567). One is in the report with an empty status (request 76) and three are not in it (requests 4, 43 and 455). The 169 requests from 2026-2027 were made after the report. Of the 36 requests from 2025-2026 that name a law, 26 are still reported on.
- The wording check on the 483 joined requests: 442 read the same in both sources, 31 are close (mostly bokmål against nynorsk), 5 start the same, 1 has no quote in the report, and 4 differ. Requests 566 and 567 stand under each other's numbers in the report, so each would get the other's text and status. A request with a wording that differs therefore has the status `wording_differs`; what the report says under its number is kept in `follow_up` for a person to read. Requests 58 and 437 also differ, but only because the report shortens them. They are in the reviewed list `ogl_ontology/storting/data/reviewed_wording.json`, keep `wording: differs` with a note of who reviewed them, and get the ministry's status. The list is keyed on the report's record, so it does not cover a later report. The two entries were read by the builder and QA sessions, not by a person.
- Still reported on, per ministry (requests from 2025-2026): Helse- og omsorgsdepartementet 66 of 103, Nærings- og fiskeridepartementet 29 of 36, Finansdepartementet 24 of 35, Justis- og beredskapsdepartementet 24 of 37, Forsvarsdepartementet 21 of 27.

Limits:

- **The status is the ministry's view.** "Ends reporting" means the ministry considers the request dealt with. Stortinget's control committee decides afterwards whether it agrees, and that is not read. Nothing is read out of the ministry's text.
- **One report.** Only the 2026-2027 report is read. It lists 488 rows for older sessions, which are in the connector's file and not in this view unless those sessions are given. How long a request has stayed open cannot be seen from one report.
- **Most requests name no law.** 607 of 655 do not write a law's name. Nothing is guessed from their subject.
- **The name check is a reading by hand, not a measured error rate.** I read 25 randomly drawn short-name mentions and QA read all 47 request mentions found at the time, and all full-title matches, at `c3b6a78`; none named a wrong law. Law cases that are missed are not counted as errors: 21 law cases name no law in the graph, among them new laws that are not in the pack yet.
- A case carried over is listed under both sessions by Stortinget. It is one case here, with the record of the last session given and both in `sessions`.
- Laws passed are not in Stortinget's decision list, and regulations are not matched.
