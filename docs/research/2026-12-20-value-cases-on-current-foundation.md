---
title: "Value cases the present foundation supports, and the order of work"
type: research
date: 2026-12-20
status: proposed
source: "research the owner asked for in chat, done by the builder session (AI) with research sub-agents over published sources and the project's own data; delivered to the owner as a report on 2026-12-20 and filed here on 21 Dec 2026 so that it is not only on one machine"
related:
  issues: [116, 117, 118, 119, 120, 121, 122, 123, 124]
  prs: []
---

# Show what the graph already knows

> **Read this first (added 21 Dec 2026).** This report was written on 20 Dec 2026, before several of the project's rules were settled, and is filed as a record of the research. Every figure of the project's own comes from single runs on that day, by AI sessions, with small samples and no lawyer. Where `docs/contract/CONTRACT.md`, the project's rules or the live build (`data/build.json` on the portal) say otherwise, they hold. A statement about a licence is the publisher's own unless the contract says the licence is verified. "Nobody" and "no service" mean that a search of a few hours found none. This report supersedes the counts in the report of 19 Dec on service-to-law linking. The portal has been live since 20 Dec 2026, so "a public address" is no longer missing. Two of the value cases listed here, an answer in plain words and simplification proposals written by an AI agent, are ruled out by the project's rules as they now stand.

The Open Governance Lab can realize five value cases now, because the data joins already run and give measured results; what they lack is a page a user can open. They are: what refers to a law section, reporting forms with their legal basis, EU acts named in Norwegian rules, the history of a section, and residents and users per section and kommune. Seven more cases are close, meaning days to a few weeks of work on sources that are open: cost in the section view, change alerts, following a law from consultation to vote, an overview of kommune duties, marking which rules implement an EU act, a screening list for simplification, and word search. Five are further away, among them question answering for kommuner and an agent that proposes simplification. **The largest single finding is the distance between what is computed and what is visible**: nine data layers exist as programs a person runs, and the site shows six law sections on one static page ([portal design note](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/design/2026-12-19-open-portal-api-forecast-simulation.md)). The best documented need is an overview of kommune duties: a government commission states that no such overview exists ([NOU 2026: 1](https://www.regjeringen.no/contentassets/edf80b0fe8604da4baf52a06d4093851/no/pdfs/nou202620260001000dddpdfs.pdf)). The evidence is thin in three places, and the report says so where it matters. No source asks for a law graph as such; sources document problems, and every step from a problem to a graph feature is an inference. Measured accuracy of legal question answering is poor. And nobody has documented how drafters or kommune staff find the rules that apply today.

## Nine layers run today, and one page shows six sections

The project is a set of batch programs. A person runs them. They write files with checksums. There is no server, no database in use, no API, no search and no schedule ([portal design note](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/design/2026-12-19-open-portal-api-forecast-simulation.md)). Almost no derived data is committed to the repository, so the counts below are measurements from runs on 18 and 19 December 2026, as the project's own files state them.

The law graph holds **620,837 nodes and 668,180 edges**. It covers 749 law documents and 5,276 documents from the central regulations pack, of which 3,572 are regulations. It has 22,483 links from a regulation to the law it is issued under ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)). Around it sit eight more layers: the national service catalogue (1,610 services), Brønnøysund's register of reporting forms (908 forms), population groups and users for 357 kommuner, kommune accounts, the state budget for 2014 to 2026, Storting cases and decisions, the law-making chain, and regions over time ([ontology README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/ontology/README.md)).

The site is one static page. It offers six law sections and 357 kommuner. For a section it shows the regulations under it, the service areas resting on it, and residents and users now and to 2050 ([site page](https://github.com/yazzamanz/opengovernancelab/blob/main/site/index.html)). When this was written the repository did not say whether the page was deployed anywhere public; the portal has been live since 20 Dec 2026.

Four conditions apply to every value case below. They are listed once here.

| Shared condition | What the project files say | How to resolve it | Rough effort (inferred) |
|---|---|---|---|
| Nothing is served | No API, no search, no committed data files ([portal design note](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/design/2026-12-19-open-portal-api-forecast-simulation.md)) | Publish static pages and data files from a run; no server is needed for the first cases | Days per lookup |
| Licences are not verified | Only the two law packs are confirmed NLOD 2.0. SSB, the catalogue, the form register, Stortinget and Norsk Lovtidend are "claimed, not verified". DFØ and the Altinn registry state none ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)) | Write to each owner and record the answer. Until then, show links and counts, and hold back bulk downloads of source data | Days of writing, weeks of waiting |
| No domain person has reviewed anything | Every hand-written link, service type, duty and right record is `unreviewed`. No reviewer is appointed ([issue #96](https://github.com/yazzamanz/opengovernancelab/issues/96)) | Build the review screen and name a reviewer. Until then, show such content as drafts, marked as not reviewed | Screen: days to a week. Review: weeks |
| The law data is pinned by hand | Packs dated 16 and 18 December 2026. One day later the laws pack had 13 new and 38 changed files ([law graph agent README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/agents/law_graph_agent/README.md)) | A scheduled daily pull with the same checksum checks | Days |

All effort figures in this report are estimates by the researchers, taken from the gap notes (the builder session's working notes, not in the repository) or inferred here. None is measured.

## The five proposal examples sit at five different distances

The proposal to Digdir names five "verdieksempler". None is finished as the proposal words it. Each has a narrower form that the foundation supports. The table gives the short answer; the cases follow in order of readiness.

| Verdieksempel in the proposal | Narrow form | Where the narrow form stands | Full form as proposed |
|---|---|---|---|
| 1. Consequence analysis when a law changes | Case 1: what refers to this section | Now | Further away (case 14: circulars, judgments, preparatory works) |
| 2. Regulation navigation for kommuner | Case 12: word search over law text | Close | Further away (case 16: question answering) |
| 3. EEA regulation linking | Case 3: EU acts named in Norwegian rules | Now | Close (case 10) for whole rules; further away at article level |
| 4. Legal AI agent for simplification | Case 11: a screening list for human review | Close | Further away (case 17) |
| 5. Law graph linked to public services | Case 2: reporting forms and their legal basis | Now | Close (case 7: alerts); further away (case 13: services people receive) |

## Five value cases the foundation supports now

"Now" means this: the join exists, it has been run, and its output is measured. What is missing is a page or a published file, and in some cases a check.

### 1. What refers to this law section? (verdieksempel 1, narrow form)

**Value.** A user gives a law section. The answer is every other law and central regulation that refers to it or is issued under it, by kind of document.

**For whom, and the evidence.** The users are people who draft and analyse rules in ministries and directorates. Documented: regulatory proposals are the weakest analysed state measures. **65 per cent of consultation cases do not examine alternatives at all, and about 70 per cent do not answer, or only partly answer, the question on effects.** Staff name finding and judging effects as the hardest of the six required questions. The picture has barely moved since 2015 ([DFØ-rapport 2025:1](https://dfo.no/sites/default/files/2025-03/dfo-rapport-2025-1-tilfredsstiller-statlige-utredninger-utredningsinstruksens-krav-uu.pdf)). In Denmark, a government evaluation found that 39 per cent of bills in one session had consequences for how authorities carry them out ([Danish evaluation, 2021](https://en.digst.dk/media/bepbvjou/evaluation-of-the-effort-to-make-legislation-digital-ready-accessible-version.pdf)). Inferred: a fast lookup lowers the cost of the identification step. The evidence is thin on two points. The documented causes of weak analysis are short deadlines and political direction, not missing data. And no source describes how drafters find affected rules today; interviews are needed.

**What exists today.** One command returns the referring documents and sections, each marked as a reference, an "issued under" link or a legal basis named in text. For forvaltningsloven as a whole it finds **809 other documents**: 231 laws, 510 regulations, 47 delegations and others ([ontology README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/ontology/README.md)). The parser calls no AI model.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A page or file a user can open | Write the lookup to static files per section and add a view to the site | Days to two weeks (inferred) |
| The measurable result the proposal promises | Have a person review a few sections by hand and compare with the graph's answer. No such baseline exists in the repository | One to two weeks with a legal reader (inferred) |
| About 151 citations in prose that are not linked ([architecture note](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/architecture.md)) | Extend the citation grammar, or state the limit on the page | Days |
| Circulars, judgments, preparatory works, local regulations | Not in the graph. See case 14. State the limit plainly on the page | Further away |

### 2. Reporting forms and the law each one rests on (verdieksempel 5, narrow form)

**Value.** For each of 908 reporting forms: the law or regulation section it rests on. In the other direction: for a section, the forms that rest on it. A third output is a list of forms whose stated legal basis is not in the current law pack.

**For whom, and the evidence.** The users are the 53 bodies that own the forms, Brønnøysundregistrene, and business organisations. Documented: an interest-group survey puts the cost of reporting at about 20 billion kroner a year for firms with up to 100 employees ([NTB press release](https://kommunikasjon.ntb.no/pressemelding/18366505/skjemaveldet-koster-smabedriftene-20-milliarder?lang=no)). The government's simplification strategy for 2026 to 2029 names less reporting when rules change as one of five areas ([regjeringen.no](https://www.regjeringen.no/no/dokumenter/strategi-for-forenklinger-for-naringslivet-2026-2029/id3167327/)). Inferred: a list of forms per law section helps a form owner see what to update. The evidence is thin: the survey measures the total reporting burden, not the cost of finding which rules apply, and the business sources are mostly advocacy. No evaluation in any country isolates the value of linking a service to its legal basis.

**What exists today.** Every form states its legal basis: 2,202 links. **1,261 land on a section in the graph and 1,879 on a document in a pack.** 171 law links point at a law that is not in the current pack; 33 forms cite the 1989 statistics act. Ten links write one law's title and another law's code ([form register connector README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/connectors/oppgaveregisteret/README.md)). The project marks such a target as "not in the current pack". It does not call it repealed, because the pack does not say why a law is absent.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A page per form and per section, and the list of outdated links | Static pages from the existing output | Days (inferred) |
| Licence for the form register is not confirmed from a primary page | Ask Brønnøysundregistrene in writing | Days of writing |
| 2,410 regulation sections share a number within one document ([issue #114](https://github.com/yazzamanz/opengovernancelab/issues/114)) | A parser fix, so that a link to a regulation section points at one section | Days (inferred) |
| Services people receive are not covered | See case 13. Say on the page that these are duties of businesses to report | Further away |

### 3. Which EU acts a Norwegian law or regulation names (verdieksempel 3, first step)

**Value.** From an EU act to every Norwegian law and central regulation that names it, and back.

**For whom, and the evidence.** The users are EEA coordinators and drafters in ministries, firms in regulated sectors, and kommuner. Documented: after the EEA Joint Committee meeting of 10 December 2026, 555 acts waited to be taken into the agreement ([regjeringen.no](https://www.regjeringen.no/no/aktuelt/nye-rettsakter-i-eos-avtalen-10.-desember/id3196790/)). About 40 per cent of the business rules the former Regelrådet reviewed came from the EEA, and "EØS-saker er dårligere utredet enn nasjonale saker" ([DFØ-rapport 2025:1](https://dfo.no/sites/default/files/2025-03/dfo-rapport-2025-1-tilfredsstiller-statlige-utredninger-utredningsinstruksens-krav-uu.pdf)). No open table links an EU act to the Norwegian rule that carries it out. The EU's own data on national measures covers 28 countries and not Norway, and EFTA's EEA-Lex shows an act's status in the EEA without naming the Norwegian rule ([CELLAR endpoint](https://publications.europa.eu/webapi/rdf/sparql); [EEA-Lex factsheet](https://www.efta.int/eea-lex/32016R0679)). Inferred: this is where the distance between available identifiers and available tools is widest. The evidence is thin: no source states that tracing is hard today, and no evidence of demand was collected.

**What exists today.** A command lists EU acts by CELEX number, with the documents and sections that name them and a EUR-Lex address ([ontology README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/ontology/README.md)). A check of the two pinned packs on 20 December 2026 found the links are in the files themselves, with the CELEX number in each link. The laws pack has **1,856 such links to 557 different EU acts in 173 files**. The regulations pack has **47,665 links to 9,418 different EU acts in 870 files** (pack check (the builder session's working notes, not in the repository)). A link is a mention. It does not say that the rule carries out the act.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A page per EU act and per Norwegian rule | Static pages from the existing command | Days (inferred) |
| Published counts and a checked sample | Write the counts down; have a person check a sample of links | Days |
| The step from "names" to "implements" | See case 10 | Close |

### 4. The history of a section: which acts changed it, and the Storting decision behind each

**Value.** For a law section: the acts that changed it, and for each act the proposition, the committee recommendation and the law decision.

**For whom, and the evidence.** The users are researchers, legal staff, and policy staff in organisations who follow one field. Documented: other countries build services around this. An annual report on official legislation publishing in the United Kingdom records 28,887 amendments in one year and treats up-to-date text as its core measure of quality ([King's Printer for Scotland, annual report 2024-25](https://www.gov.scot/publications/kings-printer-for-scotland-annual-report-2024-to-2025/pages/activities-and-developments/)). Inferred: the same need exists in Norway. The evidence is thin: no Norwegian source was found that documents this need.

**What exists today.** Lovdata's notes under each section give **30,888 links from 13,940 parts of laws to 3,082 amending acts**. 25,086 of these can be followed to a Storting law decision, for acts from 2001 on. From 2022, Lovdata also marks which section each act changes: 4,360 links from 326 acts to 3,176 sections ([ontology README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/ontology/README.md); [law graph agent README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/agents/law_graph_agent/README.md)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A view per section | Add the history to the section page | Days (inferred) |
| Earlier wording of the section | Not in the open packs. See case 15 | Further away |
| Renumbering before 2022 is not seen | State the limit; case 15 resolves it | Further away |

### 5. Residents and users per section and kommune (the proposal's headline question, in part)

**Value.** "If this section changes, who does it concern?" For a section: the service areas that rest on it, residents in the target group, and users, per kommune, now and projected to 2050.

**For whom, and the evidence.** The users are drafters, kommune planners, KS and the ministry responsible for kommuner. Documented: consultation papers mostly describe effects as budget effects for the drafter's own agency, and only a small share put numbers on effects ([DFØ-rapport 2025:1](https://dfo.no/sites/default/files/2025-03/dfo-rapport-2025-1-tilfredsstiller-statlige-utredninger-utredningsinstruksens-krav-uu.pdf)). Each requirement is studied by one sector ministry, "mens kommunen møter summen" ([Menon-rapport 143/2026](https://www.ks.no/contentassets/72f2d3a7ca674a9bb507f6951b67369a/Menon-rapport-143-2026-Godt-begrunnet-hver-for-seg.pdf), a report commissioned by KS). Inferred: base figures per kommune make a minimum analysis easier inside a short deadline.

**What exists today.** The page works for six sections in four laws and seven service areas, for 357 kommuner ([impact data](https://github.com/yazzamanz/opengovernancelab/blob/main/site/data/impact.json)). The figures rest on eight hand-written links from a service area to a section, all marked as not reviewed. The page says it gives base figures, not a simulation.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A public address | Deploy the static page | Days (inferred) |
| Review of the eight links | The review screen and a named reviewer ([issue #96](https://github.com/yazzamanz/opengovernancelab/issues/96)) | Days for eight links, once a reviewer exists |
| Only seven service areas | 49 proposed service types wait for review. See case 13 | Further away |
| Small counts are withheld by SSB, so kommune sums fall below national figures | State it on the page, as the contract already does | Done in the contract; a line on the page |

## Seven value cases within weeks of work

"Close" means the sources are open and the method is known. Each case needs a join, a new run or a review, counted in days or weeks.

### 6. Cost in the section view (the headline question, the cost part)

**Value.** What the service area under a section costs a kommune, per resident and per user, and which state budget lines finance it.

**For whom, and the evidence.** The same users as case 5. Documented: in France, the National Assembly runs a funding simulator for all municipalities, used by members directly; no usage figures are published ([Modern Parliament newsletter, 2025](https://modparl.substack.com/p/leximpact)). Inferred: cost per kommune beside the people figures is the part of the headline question that drafters most often leave unanswered.

**What exists today.** Cost per kommune for eight cost lines mapped to KOSTRA functions, and the state budget with 11 hand-written links. For 2026, 13 transfer posts with 73 per cent of the money sent to kommuner have a link ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)). The page still says accounts and budget are not connected. "The pieces exist apart" ([issue #18](https://github.com/yazzamanz/opengovernancelab/issues/18)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Cost joined into the section view | Join on the shared service-area keys; correct the page text | Days (inferred) |
| 85 transfer posts (96.8 billion kroner) have no link | A person who reads the budget proposition writes the mapping ([issue #14](https://github.com/yazzamanz/opengovernancelab/issues/14)) | Weeks |
| A mapping from KOSTRA functions to laws | None is published. Read the ministry's guide to the functions, then curate about 100 functions by hand | Three to six weeks |
| The limit of the answer | Spending cannot be split per section without assumptions. Say "this service sits within function X, on which the kommune spent Z" | A wording rule, no work |

### 7. An alert when a law that a form or service rests on changes (verdieksempel 5, second part)

**Value.** A form owner or service owner hears that a section they rest on has changed, with the date it takes effect.

**For whom, and the evidence.** The users are form owners, service owners, and professionals who follow one field. Documented: the alert is the proven feature of tracking tools. The British site TheyWorkForYou sends about 400,000 alert emails a month, and 16 per cent of surveyed alert users were professionals, mostly in public or charity jobs ([mySociety, 2023](https://www.mysociety.org/2023/07/04/learning-from-the-way-people-use-theyworkforyou/)). New Zealand built its legislation API so developers get updates when a law changes ([legislation.govt.nz](https://www.legislation.govt.nz/learn-more/legislation-data/developer-api/)). Inferred: the same holds at section level in Norway. No Norwegian source asks for it.

**What exists today.** Both link sets exist apart: act to changed section (3,176 sections, from 2022) and form to section (295 law sections). The size of the overlap is not measured. Each law's header in the pack names the act that last changed it.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| The overlap between changed sections and sections that forms rest on | Run the join once and publish the count | Days |
| A daily signal | The current-year file of Norsk Lovtidend is updated daily, under NLOD 2.0 as the publisher states it (not verified by the project) ([data.norge.no](https://data.norge.no/en/datasets/c0c6a87c-f597-3735-965f-650be23426a0/norsk-lovtidend-avdeling-i)). Or compare two downloads of the law pack | Law level: two to five days |
| Alerts per section | Walk from the changed section to regulations and forms. The project already reads Lovdata's change markings | Two to three weeks |
| A way to deliver | A feed file on the static site first; email needs a server | Days for a feed (inferred) |
| Early warning | Stortinget's API lists law decisions but carries no law id; the join is by title | About one week, imperfect |

### 8. Following a law from consultation to vote

**Value.** One trail: consultation, proposition, committee hearing, vote count, law decision, law, changed sections.

**For whom, and the evidence.** The users are researchers, data journalists and policy staff in organisations. Documented: Stortinget has offered open data since 2012, and researchers maintain a package to read it ([Stortinget](https://stortinget.no/no/Stortinget-og-demokratiet/statistikktjenester/Statistikk-og-aapne-data/)). A research dataset covers 4,062 ministry consultations with 251,153 submissions from 2009 to 2023 ([European Journal of Political Research, 2025](https://www.cambridge.org/core/product/FE8FD9DE2313A394DFCB11742061142D/core-reader)). The evidence is thin, and this is a real gap: no survey or report was found showing that citizens, organisations or journalists struggle to follow a law across the boundary between government and Storting. That the join is done by hand today is an inference.

**What exists today.** For the two sessions read, 110 laws have a law decision and 109 meet exactly one case. 3,107 law-to-decision links exist back to 2001. For consultations sent in 2025, ministries' own pages give 93 result links, 40 of them to a proposition. Hearings for 2025-2026 are read, with organisations only and no person-level output ([ontology README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/ontology/README.md); [regjeringen connector README](https://github.com/yazzamanz/opengovernancelab/blob/main/core/connectors/regjeringen/README.md)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| 2,997 law decisions come from sessions not read | Read the remaining sessions from Stortinget's API (100 calls a minute). The join gives no case before October 2009 | Days to a week (inferred) |
| The step from consultation to proposition exists only where a ministry linked it | Read consultation pages for more years. The date-matching method has not been measured, so it stays unpublished until it has been | One to two weeks for more years; the method needs a test set |
| One program that walks the whole trail, and a page | Join the existing files | One to two weeks (inferred) |
| Reuse terms for regjeringen.no | No licence is stated. Link to the pages; do not republish text | A wording rule |

### 9. An overview of kommune duties in law

**Value.** One maintained list of the duties that laws place on kommuner, each with its section, the regulations issued under it, and the service it belongs to.

**For whom, and the evidence.** The users are the staff of kommunedirektører, service managers and municipal lawyers, above all in small kommuner; and KS, the ministry and the commission, who want to see the sum. This is the best documented need in the notes. "Det finnes ingen samlet oversikt over alt kommunesektoren har ansvar for." A one-off count found **at least 450 tasks in law and at least 550 in regulation**. No kommune meets all legal requirements; the average is a little over 80 per cent, lower in small and remote kommuner ([NOU 2026: 1](https://www.regjeringen.no/contentassets/edf80b0fe8604da4baf52a06d4093851/no/pdfs/nou202620260001000dddpdfs.pdf)). A report for KS adds that none of the six questions drafters must answer asks which requirements a kommune already has ([Menon-rapport 143/2026](https://www.ks.no/contentassets/72f2d3a7ca674a9bb507f6951b67369a/Menon-rapport-143-2026-Godt-begrunnet-hver-for-seg.pdf)). Inferred: a list built from the law text meets this need. The sources ask for an overview; they do not ask for a graph. How kommuner look rules up today is not documented.

**What exists today.** A reader has marked **416 sections in 81 laws** as placing a duty on a kommune, and 394 sections as candidates for a right. These are candidates in a queue, not links. Both readers are AI sessions; no lawyer has judged a section. Precision was 0.88 to 0.89, and the reader found 0.64 to 0.69 of the duty sections that name a kommune, on the samples the contract describes with their sizes, judged by AI sessions; and seven in ten marked sections are not a service ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Review by a person with the right competence | The review screen, and a named reviewer ([issue #96](https://github.com/yazzamanz/opengovernancelab/issues/96)). Until then, publish the list as a draft marked as not reviewed | Screen: days to a week. Review of 416 sections: weeks (inferred) |
| About a third of duty sections are not found | Improve the reader against a fixed test set; show the measured recall on the page | One to two weeks (inferred) |
| Duties in regulations (at least 550 in the one-off count) | Run the same reader on the 3,572 regulations already in the graph | One to two weeks plus review (inferred) |
| Guides and circulars (over 400 counted by KS in 2023) | Not in the graph. See case 14 | Further away |

### 10. Marking which rules carry out an EU act (verdieksempel 3, second step)

**Value.** The step from "this rule names the act" to "this rule carries out the act". With it come two checks: acts in the agreement with no linked Norwegian rule, and Norwegian rules resting on an act no longer in force.

**For whom, and the evidence.** As case 3. Documented: the Ministry of Justice's guide requires an EEA reference when an implementing law or regulation is announced, and says such references "hjelper bare et stykke på vei" for finding which provisions carry out which parts of an act ([Lovteknikk og lovforberedelse](https://www.regjeringen.no/contentassets/60ba043ef0cf4413ac2a5a8951c77e45/lovteknikk-og-lovforberedelse-gjennomforing-av-eos-avtalen-i-norsk-rett-oppdatert.pdf)).

**What exists today.** In the laws pack, 136 of 754 files carry a header field that names the EEA annex and links each EU act. The regulations pack has no such header field; 652 of its 5,276 files have the words "EØS-avtalen vedlegg" in the text (pack check (the builder session's working notes, not in the repository)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| "Implements" for laws | Read the header field in the 136 law files | Days (inferred) |
| "Implements" for regulations | Parse the fixed clause "gjelder som forskrift" and the EEA reference in the text. Keep base acts apart from amending acts | Two to four weeks in the gap notes; less now that the CELEX number is in the link |
| A measured error rate | A hand-checked sample for one annex area | Days to a week |
| Status of each act in the EEA | EEA-Lex has a factsheet per CELEX number but states no API and no reuse terms. Ask the EFTA Secretariat first | Days of writing, then days of slow reading |
| Mapping at article level for directives | Exists only in prose tables and propositions. No open structured source was found | Months; further away |

### 11. A screening list for simplification (verdieksempel 4, first step)

**Value.** A ranked list of places to look: sections many documents depend on, sections with many regulations under them, references to rules no longer in the pack, terms defined differently in different laws. The list is input for human review. It is not a finding that a rule is unclear or outdated.

**For whom, and the evidence.** The users are ministries working on simplification, KS and business organisations. Documented: a KS-commissioned review found 90 concrete proposals to remove or simplify a state requirement, covering 40 requirements ([Menon-rapport 143/2026](https://www.ks.no/contentassets/72f2d3a7ca674a9bb507f6951b67369a/Menon-rapport-143-2026-Godt-begrunnet-hver-for-seg.pdf)). The national audit office reports that one term can mean different things in different laws, and that this has hindered data sharing ([Dokument 3:14 (2024–2025)](https://www.stortinget.no/globalassets/pdf/dokumentserien/2024-2025/dok3-202425-014.pdf)). Denmark's evaluation names review of the existing stock of law as the part that has not happened ([Danish evaluation, 2021](https://en.digst.dk/media/bepbvjou/evaluation-of-the-effort-to-make-legislation-digital-ready-accessible-version.pdf)). The limits are also documented. A count of binding words weighs every requirement the same and counts duties on the state as burdens; one academic critique concludes that such counts give "no rational basis for policymaking" ([The Regulatory Review, 2018](https://theregreview.org/?p=15549)). No published method exists for Norwegian legal text.

**What exists today.** A ranking of sections and documents by how many other documents refer to them. It is a count, not a judgement ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Structural indicators | Regulations per enabling section, references to documents not in the pack; the graph holds the edges | Days |
| Duty and reporting counts, with who bears the duty; differing definitions of one term | Keyword patterns ("skal", "plikter", "meldeplikt"; "Med X menes") with a hand-checked sample | Two to four weeks |
| A trained classifier for reporting duties | A study on EU acts reached about 0.89 F1 with about 3,000 labelled examples ([arXiv 2606.02971](https://arxiv.org/abs/2606.02971), a preprint). Norwegian labels are needed | One to two months |

### 12. Word search across laws and regulations (verdieksempel 2, first step)

**Value.** Find a section by its number, a defined term or a law's short name.

**For whom, and the evidence.** The users are case officers in kommuner and state bodies. Documented, from Sweden: public case officers often lack access to commercial legal databases because of licence limits ([Domstolsverket, 2025](https://www.domstol.se/globalassets/filer/gemensamt-innehall/rapporter/redovisning_en-saker-och-effektiv-tillgang-till-rattsinformation.pdf)). That this holds in Norway is not documented. Norwegian laws and regulations are already free to read at the publisher's site, so plain search adds little by itself. Its value here is as an entry point to the lookups in cases 1 to 5.

**What exists today.** Section and paragraph text in the graph. No search.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A search index that needs no server | Pagefind builds a static index with Norwegian word stemming ([Pagefind](https://pagefind.app/docs/multilingual/)). It needs one HTML page per section or law | One to three days |
| Bokmål and nynorsk are indexed apart by default | Search both indexes from the page | Days |
| Search by meaning | No published test of any model on Norwegian legal text exists. Build 100 to 200 test questions from forms with a stated legal basis, then compare three open models | One to two weeks for the test; two to four weeks for hybrid search |

## Five value cases that are further away

These cases need sources the project does not read, review rounds with domain experts, or methods whose measured accuracy is not yet good enough.

### 13. The services people receive, linked to law (verdieksempel 5, full form)

**Value.** Each public service a person receives, linked to the section that gives the right or sets the duty. This is what "which services must be updated" needs.

**For whom, and the evidence.** Service owners in kommuner and state bodies, and advisers who help people find their rights. Documented: the national audit office found that the need for rule changes delayed the life-event work, and that ministries lack legal staff for work across sectors ([Dokument 3:14 (2024–2025)](https://www.stortinget.no/globalassets/pdf/dokumentserien/2024-2025/dok3-202425-014.pdf)). 65 per cent of agencies name missing legal bases as a barrier to sharing data ([Dokument 3:8 (2023–2024)](https://www.stortinget.no/globalassets/pdf/dokumentserien/2023-2024/dokument-3-8-20232024.pdf)). The evidence is thin for citizens: the documented problems are scattered services and uneven practice between kommuner, not that people fail to find the legal basis.

**What exists today.** In the national catalogue, 8 of 1,610 services state a legal basis, and all 8 are business forms. 49 proposed municipal service types rest on 86 law sections; all are drafts, and 19 carry an open point. No suggested link is published ([contract](https://github.com/yazzamanz/opengovernancelab/blob/main/docs/contract/CONTRACT.md)).

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Reviewed service types | The review screen and a reviewer; check KOSTRA functions against the ministry's guide ([issue #9](https://github.com/yazzamanz/opengovernancelab/issues/9)) | Weeks |
| Suggested links for services without a stated basis | Small samples gave 0.87 to 0.94 at law level on high-confidence picks; "section level is not good enough". A frozen test set and 200 to 400 judged suggestions come first. Much of the catalogue is message boxes, so the owner must decide whether to build it ([issue #8](https://github.com/yazzamanz/opengovernancelab/issues/8)) | Weeks to months |
| State services such as benefits | No open list pairs them with law sections. Build from the law side, as for kommune services | Months (inferred) |

### 14. Circulars, guidance, preparatory works and judgments linked to sections (verdieksempel 1, full form)

**Value.** The full list the proposal promises for a section. It also lets a user tell a binding rule from guidance.

**For whom, and the evidence.** Drafters, kommuner and Statsforvalteren. Documented: guides are sometimes read as binding without being so, and one KS report documents supervision that tested decisions against circulars instead of the law ([NOU 2026: 1](https://www.regjeringen.no/contentassets/edf80b0fe8604da4baf52a06d4093851/no/pdfs/nou202620260001000dddpdfs.pdf); [Menon-rapport 143/2026](https://www.ks.no/contentassets/72f2d3a7ca674a9bb507f6951b67369a/Menon-rapport-143-2026-Godt-begrunnet-hver-for-seg.pdf)). That a graph would change supervision practice is not shown by any source.

**What exists today.** None of these documents is in the graph. Proposition ids are read from Stortinget's cases.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Preparatory works linked to laws | Stortinget's API links each case to its proposition, recommendation and law decision, under NLOD as Stortinget states it (not verified by the project); the data is already read | Days to two weeks |
| A citation parser shared across sources | No source gives cited sections as a structured field. Patterns plus a table of short titles, with an evaluation | Two to three weeks |
| Health circulars and guidelines | Helsedirektoratet has a content API, under NLOD as the publisher states it (not verified); a key is needed ([Helsedirektoratet](https://www.helsedirektoratet.no/om-oss/apne-data-api/om-api-tjenesten)) | About one week |
| Ministry circulars | regjeringen.no has feeds by document type but states no API and no licence for text | Two to four weeks |
| Supreme Court decisions | PDF only, no feed, no stated terms, and personal data. Link the citation and the cited sections only; wait for a statement on reuse | Weeks, after terms are clear |

### 15. The law as it stood on a given date

**Value.** "What applied when?" It is also the base for reliable question answering.

**For whom, and the evidence.** Case officers handling older cases, researchers, and any AI tool on top. Documented: a 2026 study on German statutes found that retrieval which filters by the relevant date and version improves answers on all question types; its abstract gives no numbers ([arXiv 2605.23497](https://arxiv.org/abs/2605.23497)). No Norwegian source documents the need.

**What exists today.** A change log per section (case 4). Earlier wording is not in the packs. The packs carry no end date for a rule.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Earlier wording | Norsk Lovtidend from 2001 is published under NLOD 2.0, as the publisher states it (not verified by the project). Start from today's text and undo each amending act in reverse order | Three to six months, with some acts handled by hand |
| Laws from before 2001 | Their original text is not in the open packs | Not reachable from open data |

### 16. Question answering for kommuner, with references (verdieksempel 2, full form)

**Value.** A case officer asks a question in plain words and gets an answer with references to sections. The project's rules as of 21 Dec 2026 do not allow this: nothing is answered or summarised by a model.

**For whom, and the evidence.** Case officers in kommuner, above all small ones. The need for competence is documented: access to the right competence is a problem throughout, and compliance is lowest where specialised staff are needed ([NOU 2026: 1](https://www.regjeringen.no/contentassets/edf80b0fe8604da4baf52a06d4093851/no/pdfs/nou202620260001000dddpdfs.pdf)). The measured accuracy of the method is poor, and this must be said plainly. A peer-reviewed study in 2025 found that leading commercial legal research tools gave false or unsupported answers in more than 17 per cent of queries ([Stanford Law](https://law.stanford.edu/publications/hallucination-free/)). A 2026 test of eight legal systems found rates from under 10 per cent to nearly 50 per cent ([arXiv 2608.14210](https://arxiv.org/abs/2608.14210), a preprint). Retrieval sets the ceiling: changing the retrieval model moved correctness by 17.5 points ([arXiv 2603.01710](https://arxiv.org/abs/2603.01710), a preprint). No published accuracy test of a deployed public service of this kind was found in the Nordic countries.

**What exists today.** None of the named parts: no search, no served model, no versions in time, no case law, no local regulations. The proposal's own example, building permits in the shore zone, falls in a law the service-type draft has not gone through.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| Retrieval that is measured | Case 12 first: the test set and the model comparison | Weeks |
| Local regulations | Norsk Lovtidend Avdeling II is published under NLOD 2.0, as the publisher states it (not verified by the project) ([data.norge.no](https://data.norge.no/en/datasets/13e488a6-8729-393c-81af-ae5c19dda813)) | Weeks (inferred) |
| Answers that quote and link, and decline when nothing relevant is found | Build on retrieval; most of the work is evaluation | One to two months |
| Versions in time; guidance and case law | Cases 15 and 14 | Months |

The defensible form is narrower than the proposal's: find and cite the provision, with the answer text secondary and checkable. No source supports presenting such a service to case officers as authoritative.

### 17. An agent that proposes simplifications (verdieksempel 4, full form)

**Value.** Proposals for simplification, written by an AI agent and judged by experts. The project's rules as of 21 Dec 2026 do not allow this: nothing is proposed by a model.

**For whom, and the evidence.** As case 11. No source found validates automated simplification proposals against outcomes. The project's own contract says that no suggestion is generated today and that a count is not a finding.

**What exists today.** The ranking in case 11. No AI model is called when the ranking is made. Elsewhere in the build the duty candidates and the service types are drafted by AI sessions, and are marked for that reason.

| Missing item | How to resolve it | Rough effort |
|---|---|---|
| A method lawyers accept as a basis for proposals | Review rounds with domain experts on the screening list from case 11 | Months |
| A tool server for AI agents | Proposed in the portal design; not built | Weeks, after an API exists (inferred) |

## Recommended order of work

The order follows one rule: show stated links first, measure before suggesting, and let review by a person decide what counts as fact. The first step is a publishing step, not a data step. Publish a snapshot of derived data and deploy the static site, set up the scheduled daily pull, and send the licence questions to Brønnøysundregistrene, DFØ, SSB, Digdir and the EFTA Secretariat. Fix the parser fault that lets 2,410 regulation sections share a number ([issue #114](https://github.com/yazzamanz/opengovernancelab/issues/114)), since every lookup of a regulation section depends on it.

The second step is to put the four finished lookups on the site as static pages: what refers to a section, forms and their legal basis with the list of outdated links, EU acts named, and section history. Add word search over the same pages. Each takes days. Together they turn three of the five verdieksempler into something a reader at Digdir can open and test.

The third step is the cost join in the section view, which completes the headline question for six sections. The fourth is the change feed: first per law by comparing packs, then per section, and at the same time the one count nobody has yet, namely how many changed sections have a form resting on them.

The fifth step needs a decision more than code. Build the review screen and name the reviewer. Then publish the kommune duties list as a draft and run the duty reader on regulations. This case has the strongest documented need in the whole set, and it is held up by a person, not by a program. The sixth and seventh steps are reading the remaining Storting sessions for the law trail, and marking which rules carry out an EU act, with a hand-checked sample. The screening indicators for simplification come eighth.

The further cases wait in this order: preparatory works and the citation parser, then Helsedirektoratet's circulars, then the law as it stood on a date. Question answering comes last and only after a Norwegian test set shows what retrieval achieves.

Two things run beside the build, because the evidence needs them. First, five to ten interviews with drafters and kommune staff, since no source documents how they find applicable rules today; the whole case for the "what refers to this" lookup rests on an inference about that. Second, a manual baseline for a handful of sections, so the project can state how many references a person finds and how many the graph finds. A published accuracy figure on Norwegian law text, for links or for retrieval, would be new evidence in the Nordic countries. That is a value the project can deliver that none of the comparable services reviewed has delivered: not a larger graph, but measured statements of what its links get right.
