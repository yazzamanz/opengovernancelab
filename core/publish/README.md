# ogl_publish

From pinned inputs to a build the read API answers from. The decision and the reasons are in [ADR 0002](../../docs/adr/0002-builds-read-only-database-and-read-api.md).

```
python -m ogl_publish build --corpus-graph GRAPH.json --laws gjeldende-lover.tar.bz2 --forskrifter gjeldende-sentrale-forskrifter.tar.bz2 \
    --out builds/ --publish
python -m ogl_publish load builds/<build id> --out served/
python -m ogl_publish serve served/<build id>.sqlite --site site/portal     # the portal on http://127.0.0.1:8000/, the API under /v1
```

`GRAPH.json` is the combined law graph from `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py`.

| File | What it is |
| --- | --- |
| `tables.py` | What a table is. One description checks rows, creates the database table and feeds the API document |
| `build.py` | Inputs with licence flags, hard checks, the manifest `build.json`, the build id (a checksum of input bytes, what is stated about each input, tables, checks and this package's source), and `publish` |
| `plainpages.py` | The export's content as ordinary HTML pages under `les/`, for a reader that runs no script (an AI assistant that fetches an address), with `robots.txt` and `sitemap.xml` |
| `privacy.py` | No person, no small count of readers and no protected trait: hard checks over every table (`Build.write`) and every exported file (`export`). `cell` and `cells` write a count of readers |
| `steps/` | One module per layer or value case. `lawgraph.py` writes `document`, `chapter`, `section`, `reference`. `euacts.py` writes `eu_act_mention`, `eu_act_document` |
| `store.py` | Loads a build into `<build id>.sqlite`, read-only, with indexes and word search |
| `api.py` | The WSGI application. `ROUTES` is the list of everything it answers |

## Adding a value case

1. Describe its tables with `Table` and fill them in a step in `steps/`. Name the inputs the rows come from in `sources`, and add hard checks with `build.check`.
2. Add the step to `steps` in `_build` in `__main__.py`.
3. Add routes to `ROUTES` in `api.py`. A handler returns an `Answer` and names the tables it read; the envelope does the rest.
4. Add tests in `tests/test_publish*.py`. `test_every_route_answers_with_the_envelope` covers a new route by itself.

## What it does not do yet

- It reads the law graph and the two packs only. Services, forms, user groups, budget, Storting and consultations have no step.
- No schedule, no hosting, no keys or rate limits (issue #125).
- Word search has no stemming and its quality is not measured.

## EU acts (issue #118)

`steps/euacts.py` reads every link to an EU act in the two packs. Its module text is the rule: what a mention is, how a link is counted, and the two places where a mention says `carries_out`. On the pinned packs: 50,271 mentions (1,920 in 173 law files, 48,351 in 873 regulation files; 7,117 in a header), 9,882 different acts as written, 5,792 `carries_out` (3,583 from a header's EEA reference, 2,209 from an incorporation clause).

The split between `carries_out` and `names` is a rule on where the link stands and on what stands between the start of an entry and the link. QA measured the version before this one on two samples labelled by hand without seeing the output: 100 of 100 mentions of all kinds, and 57 of 60 links that stand before the clause words in an incorporation clause. The fault found there (an act named in the title of the act carried out) was then changed from a list of title words to a rule on shape. This version is not measured yet.

What the rule on shape gives up: an entry that describes its acts before naming them ("Direktivene i EØS-avtalen vedlegg XX om utslipp av farlige stoffer til vann (direktiv …") comes out as `names`, since words stand between the entry's start and the acts. Known doubt: in `forskrift:2018-12-28-2247` one clause says the annex is "endret og utfylt ved" an act and then lists 30 decisions.

## The portal page

`site/portal/index.html` and `site/portal/reader.js` are two static files. The page reads the API, or the build written as plain files: word search, a document, a section with what refers to it and what it refers to, and the documents that link an EU act. It holds no data. Since issue #179 the page is kept as parts under `site/portal/src/` (`page.html`, the styles, and one script file per group of views). `python -m ogl_publish export` and `serve` join them into the one `index.html` that is published, and `python -m ogl_publish page --out site/portal/index.html` writes it for a look on your own machine. The joined page is not committed.

## Putting it on a static host (ADR 0003)

```
python -m ogl_publish export served/<build id>.sqlite --out dist --site site/portal
```

`dist/` is then the whole site: the page, `parts/` with the large parts it fetches when they are opened, `_headers`, and `data/` with the build as plain files. The page reads `data/` when it is there and the API under `/v1` when it is not. Upload the folder; nothing is built on the host.

| Host | Upload |
| --- | --- |
| Cloudflare Pages | `npx wrangler pages deploy dist --project-name <name>` after `npx wrangler login` |
| Netlify | `npx netlify-cli deploy --dir dist --prod` after `npx netlify-cli login` |
| Any file server | copy `dist/`; for a look on your own machine: `python -m http.server --directory dist` |

The login is the account owner's to do. The two tools are the hosts' own and are not part of this repository.

**Netlify builds it itself.** `netlify.toml` names `bash scripts/netlify_build.sh` as the build command and `dist` as the folder to publish. The script fetches Lovdata's two packs of current law and its packs of Norsk Lovtidend, asks Stortinget for the law cases of the two newest sessions SSB for the figures of the service areas and Felles datakatalog for its services, builds the graph and the build (a failed hard check fails the script), and writes the plain files. A push that changes what the portal is made from starts a build; a build hook starts one whenever it is called, which is how the nightly run is done. When the workflow `portal-data` has made the data for the same code already, the script takes it and makes only the pages ([ADR 0004](../../docs/adr/0004-data-and-pages-in-two-parts.md)). To run it on your own machine: `OGL_PACKS_DIR=<folder with the two packs> bash scripts/netlify_build.sh`.

On the pinned packs: 7,276 files, 178 MB, the largest 1.2 MB; the export takes seconds. It stops with an error if a file would pass 15 MB or the folder 30,000 files.

## The front page and its look

The front page says what the portal can be used for today and what is on its way, one card per use, each with what it does not cover. Uses that work are marked "Kan brukes"; those not built are marked "Ikke bygget ennå" and link to their issue. The four key figures are the row counts of the build's tables, read from the build; no figure on the page is an example.

The look follows Designsystemet from Digdir as far as a page with no library can: neutral surface, blue accent, 4 and 8 px rounding, a visible focus ring, targets of at least 44 px, light and dark by the reader's setting. No script, style or font is fetched from another site; Inter is used where the reader's machine has it. The text is bokmål in plain language. Checked by measuring in a browser: every text against its background is at least 5.8 to 1, and the page has no sideways scroll at 375 px. A full check against WCAG 2.1 AA with a screen reader has not been done.

## The explorer

A section's page is an explorer, after the owner's demo page and on real data only. A document and an EU act have the same picture: a document with its most referred sections, the documents issued under it or referring to it, its EU acts and its last change; an EU act with the documents that say they carry it out and those that name it. The section stands at the centre of a picture of what it is connected to: the document it stands in, what is issued under it, what refers to it, what it refers to, and the EU acts linked from inside it. Every box is a link that puts that box at the centre; a trail at the top shows the path taken and leads back. The same content stands as lists under the picture, so nothing is only in the picture.

Beside it, "Hva henger sammen med § N" counts outward one layer at a time: what is issued under the section and what refers to it (layer 1), and what in turn lands, from another document, on those regulations or on sections of them (layer 2; `document.referred_by_others`). It says what is connected to the provision, not what a change would mean, and it lists what is not counted. No severity, no confidence and no proposal is shown: the build has no model behind it.

## Changes (issues #119 and #120)

`steps/changes.py` reads what the packs themselves say about change: the note under a part of a law that names the acts that have changed it (through `law_graph_agent.section_notes`), and the header's word on which act changed a document last and when that took effect. What changed a law's title is said in the header and is read as a note with no section (issue #1108): 133 notes in 129 laws on 28 December 2026. On the pinned packs, before the notes on titles were read: 55,383 links in 15,177 notes, 14,161 sections with a history, and a last change for 2,992 documents.

Routes: `/v1/sections/{id}/changes` (a section's history, newest first), `/v1/documents/{id}/changes`, and `/v1/changes` (documents by when their last change took effect, with what hangs on each). The page shows the history in a section's explorer and has a view "Sist endrede lover og forskrifter".

Before a build is made, `scripts/check_graph.py` runs on the graph the checks that must hold for any packs (the schema check, no id twice, no edge to a missing node, every section in a document and under a heading, no file left out, a size that is Lovdata's two packs whole), since the test suites run on two pinned packs and a nightly build reads the packs of that night. It also checks content that must hold any night: ten named laws are there with at least half their sections, forvaltningsloven has a § 28 with text, at least nine in ten sections have text, and at least six in ten references land on a node. After the build is loaded, `scripts/check_against_live.py` compares it with the build that is live (fetched from the site's own `data/build.json` and `data/section_ids.txt`): documents and sections within 3 per cent, and no more than 2 per cent of the live section ids gone. A real large change is let through for one build with `OGL_ACCEPT_LARGE_CHANGE=1`. When the script has a live address and the live build could not be fetched, or what came is not a build, the build is stopped; `OGL_FIRST_BUILD=1` lets the first build to a new site through. Both switches are environment variables set where the build runs. On Netlify that is the site's settings, so only the owner can use them; each is for one build and is taken away after. Forvaltningsloven stands in the pack as two acts, that of 1967 and that of 20 June 2025 no. 81. Each of them that is in the pack must meet its own floor of sections and have its § 28 with text, and at least one of them must be there.

What it is not: what a change said (the packs hold the law as it stands); what notes under regulations say of any change but the last; anything after the date of the packs; a notice to anyone.

## The Storting decision behind an act (issue #119)

With `--law-origin` the build has `act_origin`: one row per law announced in Norsk Lovtidend from 2001 on, with the proposal, the committee's recommendation and Stortinget's law decision that Lovdata's header names for it. The connector `lovtidend` reads the line; `steps/origin.py` puts it in the table. The build script fetches Lovdata's packs of Lovtidend avd. I (the file names are read from Lovdata's own list) and runs the connector. On the packs of 20 December 2026: 3,103 acts. All 2,356 acts from 2001 on that a note under a section names have a row, and so have all 437 laws of the build from 2001 on; 823 acts named in notes are older and have none.

With `--bill-remarks` the build has `bill_remark` (issue #574): what the ministry wrote of a section in the government's bill, tied by the act the bill led to, the law the headings name and the section's number (`steps/billremarks.py`). The connector `kudos` reads the bills. Measured numbers are in [the lab note](../../docs/lab/2026-12-24-bills-from-kudos.md).

With `--in-force-decrees` (`python -m lovtidend in-force`, on the same packs) the build has `in_force_decree`: Lovtidend's decrees on entry into force, set beside each law that Lovdata's field does not say is wholly in force (issue #283). The field's own reading, `document.in_force_state`, is not changed by them.

Each row of `/v1/sections/{id}/changes` and `/v1/documents/{id}/changes` now has `origin` (the row of the act it names, or null), and `/v1/documents/{id}/origin` says where a law itself came from. The page shows the line under each act in a section's history and on a law's own page, with the law decision as a link to its page at stortinget.no.

- **It is Lovdata's statement.** Stortinget is not asked. The id of a law decision (`vedtak-202526-072`, `beso-200001-015`) and its address are built from the number the way Stortinget numbers them; both shapes were opened and found on 20 December 2026, and a hard check stops a build with an id of another shape.
- **From 2001 only.** The open packs start there. An older act has `origin: null` and the page says "Kunngjort før 2001: Stortingets vedtak er ikke i dataene". Nothing says that such an act had no decision.
- **Who put the proposal forward** is kept only when the words have the shape of a ministry's name, or are "Stortinget" (`origin.is_body`). Anything else is left out, also from the words on the handling. On the real data one value is left out: "Olje og energidepartementet", written without its hyphen.
- **Licence.** Lovdata's list of its open files names no licence for the files of Lovtidend, so the input has `licence_verified: false` and the page's footer says so. The owner decided on 20 December 2026 that the source is used and named.
- **No time of fetching and no checksum of a night's pack is in the build**, so a night when no law was announced gives the same build.

What it is not: the text of the documents named; which part of a section an act changed.

## From proposal to vote (issue #121, without the consultation)

With `--law-cases` (which needs `--law-origin`) the build has `storting_case`, `storting_case_decision` and `storting_vote`: the law cases of the sessions that were read from Stortinget's data service, the law decisions each case names, and the votes of each case. The connector `stortinget` reads them (`python -m stortinget law-cases {session}`); the build script asks for the two newest sessions beside the rest of its work (about 430 requests and four minutes) and puts the files together. On 20 December 2026, sessions 2025-2026 and 2026-2027: 134 cases, 127 law decisions named, 110 of them named by an act in Lovtidend, and all 110 acts whose law decision is of those sessions have a case; 497 votes.

Routes: `/v1/law-decisions` (the decisions, newest first, with `page.sessions_read`; `case_reference` is Stortinget's own text with the proposal, the recommendation and the decision) and `/v1/law-decisions/{id}` (one decision whole: the acts Lovtidend names for it, and each case with its documents, dated events and votes). An origin now has `has_case`, and the page links from an act in a section's history to "Følg saken i Stortinget". The page has the list and one page per law decision.

- **Two sources say one thing each.** Lovdata says which law decision a law came from; Stortinget says which case a decision belongs to. The join is on the decision's id. Nothing is inferred.
- **Only the sessions read.** A decision of another session is answered with 404 and the sessions that were read. Nothing is said about that decision.
- **Event codes are Stortinget's and are not explained.** `FREMMET`, `BEH1LOV`, `LOVVEDT` and the rest are shown as given under the name Stortinget gives the step. Events without a date are not shown.
- **Votes are counts.** Who voted what is not read. For 148 of 497 votes Stortinget writes -1 where a count would stand; what that says is not documented, so the count is empty and the page says "Stortinget oppgir ingen tall for denne voteringen". It is never shown as a number.
- **A vote can stand under two cases** that were handled together (7 on the real data); the key is case and vote.
- **A law decision that became two laws** has a row per act in `storting_case_decision` (three since 2001: beso-200607-002, vedtak-201213-005, vedtak-202425-041; QA found that the first version kept one), and the decision's page lists every act.
- **Members of Stortinget are named where Stortinget names them**: 13 case titles are members' bills. They are Stortinget's own words about people in an official role and are kept as written; no field or count is made per person.
- **A case carried over** is in two sessions' lists and is one row, from the newer answer.
- **No time of asking is in the build:** the checksum of the input leaves out each record's provenance.

What it is not: the consultation before the proposal (the government's consultation pages take about 900 slow requests a year to read and are not read in a build; the link from a consultation to its proposition is the next step of issue #121); sessions before the two newest; who voted what; the text of any document.

## Open for input: hearings and consultations (issues #121 and #162)

With `--storting-hearings` the build has `storting_hearing`, and with `--ministry-consultations` also `ministry_consultation`. The build script reads Stortinget's lists for the two newest sessions (`python -m stortinget hearings {session} --list-only`, one request each) and the RSS feed of regjeringen.no (`python -m regjeringen consultation-feed`, one request, and only when the site's robots.txt answers and allows it). On 22 December 2026 that was 497 hearings and 100 consultations.

Route: `/v1/hearings`, both lists whole. The page `#horinger` shows open deadlines first, `#horinger/kommune` those that may concern kommuner, and a law decision's page shows the committee's hearings on its case.

- **The feed has no deadline.** The page says so and links to the consultation. Deadlines need the ministries' own list, which refuses programs; the owner asked for access on 22 December 2026 (`docs/outreach/regjeringen-tilgang.md`). The letter says that the feed is read in the nightly build and that this stops if they object.
- **A night without the feed is published without it.** The file is then empty, the table is not made, and the page says the ministries' consultations could not be read. If Stortinget does not answer, the build stops; only a deploy preview or a build on someone's own machine goes on, with the lists an earlier build kept.
- **The pages say when Stortinget was read** (issue #881): `retrieved_at` of the input `storting_hearings`, a day in UTC. The ministries' list has its own day, and the two are never given as one.
- **Open or closed is not in the build.** The page compares the deadline with the reader's clock. Stortinget's own word for the state is not always kept up to date: hearings with a deadline in September still said "Aktiv" in December.
- **`may_concern_kommuner` is a search for words** (`steps/hearings.py` has the three signs and the list of words), unreviewed, and how often it is right is not measured. Every row is shown with the words it rests on.
- **Who took part or answered is not read.**

**Bills on their way.** `steps/pendingbills.py` makes `pending_bill` from the cases read with `--law-cases`: those Stortinget has not finished, and those it has passed that no announced act names yet. On 26 December 2026 that was 21 unfinished cases. A case is read from the newest session only, and the same search for words says whether it may concern kommuner. Route: `/v1/pending-bills`. The page `#lovendringer` shows them between the adopted changes and the open hearings, and the menu leads there.

**On its way from the EU.** `steps/euchanges.py` makes `eu_change` from the acts read with `--eu-new-acts` (issue #577). It joins three statements: the EU says which act a new one amends or repeals, a Norwegian law or regulation says which act it carries out (`eu_act_mention`), and the Joint Committee's decisions name acts. On 27 December 2026, with the packs of 24 December, 448 of 2,503 acts were kept: 91 by the European Parliament and the Council, 43 named by a decision, and 14 behind a document that may put a duty on a kommune.

What it is not: consultations from directorates; the text of a consultation paper; what came of a consultation.

## Reporting forms (issue #117)

`steps/forms.py` adds two tables when the build is given `--forms` and `--form-links`: `form`, one row per reporting form in Brønnøysund's Oppgaveregisteret (the forms state bodies use to collect information from businesses), and `form_link`, one row per legal basis a form states, looked up in the two packs by the resolver the project already has (`core/ontology/lab/run_asserted.py`). On the register as read on 19 December 2026 and the pinned packs: 908 forms from 53 bodies, 2,202 stated bases, 603 sections and 359 documents with at least one form, and 219 forms with a basis that is not in the packs.

`steps/formrepeals.py` adds `form_basis_repeal` when the build also has `--repeals` (issue #1014): for a stated basis that is not in the packs, the act that says in its own words that it repeals it, with those words. A basis without such words is not called repealed. A quote from a section is held against the act's own file in the law packs, so that a space before a full stop or a comma is not shown as the act's when the act has none (issues #1513, #1530).

Routes: `/v1/sections/{id}/forms` and `/v1/documents/{id}/forms` (the forms that state the section, or the document or a section of it, as legal basis), `/v1/forms`, `/v1/forms/{id}` (a form with every basis it states and where each one landed) and `/v1/forms-not-in-packs`. `/v1/changes` says how many forms rest on each changed document, and then names the register as a source. The page shows forms in a section's and a document's explorer, has a view per form and two lists, and counts forms in "Sist endrede lover og forskrifter".

**No licence is confirmed, and none is needed.** Brønnøysundregistrene publishes its open data under NLOD, but the terms for this dataset are not confirmed by the publisher. Every input from the register has `licence_verified: false`, and a hard check stops a build where it is anything else. The register is a public body's own, so it is used on the ground `reuse_basis` names (AGENTS.md rule 6, the owner's rule of 22 December 2026), and no answer or page warns about the licence. The flag changes only when the publisher has confirmed in writing.

No time of fetching goes into the build. The connector writes it into every record, so the checksum of the two register inputs is made of the records without it (`forms.records_sha256`; the manifest says so in `sha256_covers`), and `as_of` is the newest approval of a form the register itself states. An unchanged register fetched another night gives the same build id and the same files: measured on two fetches, 19 and 20 December 2026.

What it is not: services and forms for citizens, or the kommuner's (the register has forms to businesses; Felles datakatalog states a legal basis for 8 of 1,610 services); a reading of a form's name or purpose (nothing is inferred); a span of sections worked out (`§§ 4-1 til 4-3` stays at the law, marked `may_be_a_span`). A basis that is not in the packs is called that and never repealed: it can be a local regulation, an act that has been replaced, or an entry the register has not updated.

## Duty candidates for kommuner (issue #122, a draft)

With `--duties` the build has `duty_candidate`: the sections of laws that this project's reader (`ogl_ontology.duties`) marks because their words put a duty on a kommune or fylkeskommune, or on a body or service of one. The build script runs the reader on the graph it has just made. On the pinned packs: 514 candidates in 92 laws (416 in 81 before version 2 of the reader), and 719 in 208 central regulations, read by a method of its own.

Routes: `/v1/duties` (laws by number of candidates, or central regulations with `kind=forskrift`), `/v1/documents/{id}/duties` (a document's candidates in the order of its text, each with the sentences that were marked) and `/v1/sections/{id}/duties` (one row or none). The page has a list by law (`#duties`) and one by central regulation (`#duties/forskrift`), each beside the outside counts with the unit in every row, a document's candidates by chapter, and a block on a section that is a candidate. The screening counts get `duty_candidates`.

**Every row is a candidate nobody has reviewed.** `review_status` is `unreviewed` and a hard check holds it there; the class of statement is `suggested`; the page shows "Ikke validert" (the owner's term, 20 December 2026) beside every list. The figures in the caveat (`DUTIES_MEASURED`) were counted once for version 1 of the reader on a drawn sample read by two AI sessions (`core/ontology/lab/duty_pattern_test`): of 80 marked sections 70 and 71 put a duty on a kommune; of 60 unmarked sections that name a kommune, 5 and 6 did so all the same. No lawyer has judged a section. A build given rows from another version of the reader is stopped, since the figures would not be about them.

What it is not: an overview of the duties of the kommuner; a list of all duties in regulations (`DUTIES_MEASURED_IN_REGULATIONS`: fewer than half are found); a reading of what a duty is about; a list of services. Review through the screen of issue #96 is not built.

**Sections the first reader misses** (issues #327, #375) are in `more_duty`, made by `steps/moreduties.py`: further word rules run on the graph, and the stored finds of a language model in `core/publish/drafts/duty_finds.jsonl` (`--model-drafts`). `scripts/netlify_build.sh` passes that file, so the finds are on the live site; the owner said yes to that on 23 December 2026. The page and its caveats name AI only in a build that has a find by it. The two are told apart on every row and are never added to the first list. What was measured, and what was not, is in `docs/lab/2026-12-22-more-kommune-duties-rules-and-ai.md`, and the check against an outside register, with lower figures, in `docs/lab/2026-12-24-kommune-duties-against-a-delegation-register.md`.

## Services of kommuner and their legal basis; the catalogue's services (issue #23, a draft)

With `--service-types` (which needs `--model-drafts`) and `--catalogue-services` the build has `service_type`, `service_type_basis`, `service_type_description` and `catalogue_service`.

- **Service types** are this project's own list (`ogl_ontology.services`, 95 entries models wrote on 19, 21 and 22 December 2026, each with the model and the day; they come only through `--model-drafts`, issue #495): a service a kommune or fylkeskommune provides, who receives it, and the sections of law it is read from, each with a role (right, duty, responsibility, procedure, may, purpose). On 20 December 2026: 98 legal bases on 86 sections in 17 laws, all found in the build.
- **Catalogue services** are what public bodies have registered in Felles datakatalog: 1,610 services from 76 bodies, 1,602 of them through Altinn. Eight state a legal basis; all eight are reporting forms that the build already has from Oppgaveregisteret, so the catalogue's row points at the form and no basis is listed twice. A hard check stops a build where a catalogue service states a basis and is no form of the build.

Routes: `/v1/service-types`, `/v1/service-types/{id}`, `/v1/sections/{id}/service-types`, `/v1/sections/{id}/services` (also the services the section's chapter or whole document is about, from `section_service_tie`, when the build was given `--model-drafts core/publish/drafts/section_service_ties.jsonl`, with SSB's spending and users), `/v1/catalogue-services?authority=`. The page has the list of service types by who provides them, a page per type with its sections, why it rests on them and what is open, in the KI block with the sections behind each claim (issue #455), a block on each of the 86 sections, and the catalogue with a search box and a choice of body.

- **Every service type is `curated` and `unreviewed`**, held there by a hard check, and shown as "Ikke validert". The owner has said the field is not theirs to judge; review is to come from a person who knows it (issue #96). No reviewer is named in any output.
- **The role at a section is the project's reading**, and the page says so beside the list.
- **A section that is not found is `in_build: false`** and the page says that this does not mean it is repealed. The build script lets the list's own check fail on such a section and goes on.
- **No legal basis is made up for a catalogue service.** "Oppgir ingen lovhjemmel" is the catalogue's silence, not a finding that there is none.
- **Contact points are not read**, so no e-mail address or name from the catalogue is in the build.
- **Licence.** The catalogue's dataset page states CC0; the contract does not mark it verified, so `licence_verified: false`. The owner decided on 20 December 2026 that the source is used and named.

**Services kommuner have registered (issue #191).** Felles datakatalog states the organisation form of each body. On 22 December 2026 it held 134 services registered by 4 kommuner; two of them (Nordre Follo, and Brønnøy for Digitale Helgeland) have 131. The project has read each one and tied 85 to one or more of its service types, and by them to sections. The other 49 have a reason: 14 are for the kommune's own people or partners, 11 are tests, mailboxes or signing steps, and for 24 no section was found. 36 service types were added for registered services the list did not have, which makes 95, of them 89 for kommuner. The ties and the new types are drafts, `unreviewed`. It says nothing about how many kommuner offer a service.

What it is not: a full list of what kommuner must provide (only some laws were gone through, and not each in full); reviewed; a legal basis for the state's services; services in Finland or elsewhere, which the connector can also read.

## Regel-IDE's open service catalogue (issue #209, a machine proposal)

With `--regelide` (the manifest `python -m public_services regelide --commit SHA --out DIR` writes, with its two `.jsonl` files beside it) the build has `regelide_service` and `regelide_service_basis`: the services of Regel-IDE's open catalogue for families with a seriously ill child, each with the section addresses (Lovdata ELI) it states as legal basis. On 21 December 2026, at commit `1837e82`: 12 services, 89 legal bases on 51 distinct addresses, all 51 set on a section of the build.

- **It is someone else's machine proposal.** The catalogue says a program made it and an AI checked it, not a person, and does not name the model. Every row is `suggested` and `unreviewed` and carries `generated_by`, held by a hard check; the page says "Forslag fra KI" and "Ikke validert" beside every service, with the catalogue's date and that the model is not named.
- **An address is set on a section only on an exact match**: the ELI of a document in the build, and one section of it with the number after §. Otherwise `section_id` is empty and `not_mapped` says why; `notes.regelide` counts and lists them.
- **Licence.** The catalogue states NLOD 2.0 for itself and every service, so `licence_verified` is true; the connector and the build fail without the statement. Attribution: "Kilde: Regel-IDE, åpen tjenestekatalog", with a link to the catalogue's own page; no person is named (rule 3).

Routes: `/v1/regelide-services` and `/v1/sections/{id}/regelide-services`. The page has the list (`#regelide`, linked from the service types) and a block on each section a service names.

What it is not: a public body's register; the catalogue's requirements, appeal bodies, channels and references at the level of the ledd (not read); the repository's actor catalogue (no licence stated). `scripts/netlify_build.sh` runs the connector at the pinned commit (`REGELIDE_COMMIT`; `OGL_REGELIDE_DIR` to build from a folder already fetched) and passes `--regelide`; it installs the `conformance` extra for it.

## Users and cost of a service area (issue #18, a draft)

With `--service-area-links` and `--kommune-costs` the build has `service_area_link`, `service_area_cost` and `service_area_cost_kommune`. The links are this project's own (`ogl_ontology.groups`): a section of a law set next to the service area it sets up and the age group the service is for. The figures are SSB's: the kommuner's KOSTRA accounts for the latest year and the users SSB counts, put on lines of cost by `ogl_ontology.groups.costs`. The build script asks SSB (about a minute and a half) and runs both. On 20 December 2026: 8 links from 6 sections to 7 service areas, 8 lines of cost for 6 of the areas, 357 kommuner, accounts for 2025.

Routes: `/v1/service-areas`, `/v1/service-areas/{id}`, `/v1/service-areas/{id}/kommuner?line=` (one line kommune by kommune) and `/v1/sections/{id}/service-areas` (empty for nearly every section). The page has a list, a page per area with a kommune list and a search box, and a block on the six sections.

- **The link is curated and unreviewed**, held there by a hard check; the class of statement is `curated`, and the page shows "Ikke validert" beside it. The owner decided on 20 December 2026 that unreviewed content is shown so marked.
- **The figures are for the service area, not the section.** Every answer and every block says so. Nothing says what one provision costs.
- **A national figure is the sum of the kommuner that have a figure**, and says how many are in it. SSB withholds small counts: 17 kommuner have no count of children with child-welfare measures, 3 none for institutions, 2 none for home care. Kroner per user is worked out over the kommuner that have both. A kommune without a count has an empty field, never 0.
- **The sums are made twice**, once from the records and once from the rows per kommune, and a hard check stops a build where they differ.
- **Accounts, not budgets**, for the kommune with its enterprises. The state's spending, what households pay outside the kommune's accounts, and the fylkeskommuner are not here; "vidaregåande opplæring" has a link and no figures.
- **Licence.** SSB states CC BY 4.0. The contract does not mark it verified, so the input has `licence_verified: false` and the footer says so. The owner decided on 20 December 2026 that the source is used and named.

What it is not: the cost of a provision; a full list of service areas (seven are written down); a forecast (the earlier page's projections are not in the build); who in the end pays.

### What the service is, and the parts of its cost (issue #18)

The owner asked on 20 December 2026 where the service description and the cost elements were. Two things were added to what was already there:

- **The description.** An answer about a service area now has `service_types`: the project's draft service types that belong to the area (`service_type.service_area_id`), each with its name, who receives it and how many sections it is read from. It is `curated` and `unreviewed`; the page shows it under "Hva tjenesten er", marked "Ikke validert", on the area's page and on a kommune's page. Such an answer names `service_types` as a source and carries the caveat on service types.
- **The cost elements.** `service_area_cost_kommune` also has `own_production`, `purchased_production`, `transfers`, `not_in_the_split`, `user_fees` and `operating_income`, as SSB gives them for the kommune. A hard check holds that the three parts and what is left over add up to the gross figure. What users paid is an income and is shown apart. Net expenditure is SSB's own figure and is not worked out from the others. The page shows them as a table on a kommune's page, and every kommune in the list has a link "Se kostnadselementer og framskriving".

### A forecast line per kommune (issue #18)

For a line of cost with an age group, the build also has `service_area_forecast_kommune`: per kommune, the residents SSB projects for the group in 2030, 2040 and 2050 in its main, low and high alternatives (MMMM, LLML, HHMH), and the line's net expenditure carried forward. The file `kommune_service_costs.jsonl` brings the projection along as `per_resident.projected_residents`; nothing new is fetched.

**The people are SSB's. The money is this project's arithmetic**: net expenditure in the accounting year times projected residents over residents today, at that year's prices. Prices, wages, the share of the group that uses the service, and what the kommune decides are held still. It is not a forecast of a budget, and a lower figure is fewer residents times the same amount, never called a saving. The three lines of omsorgstjenester have no age group in the law; they are carried forward with SSB's projection of residents aged 80 and over, the project's own planning group by the owner's decision of 21 Dec 2026 (issue #221), and the page says so next to the figure. Younger people receive these services too.

Hard checks: SSB's projection has no alternative the step does not know; a projection stands on a line the kommune has residents for; a projected cost is there exactly when the group has a resident today and the line has a net amount; cost over residents is the same in the projection as today, to the rounding.

Route: `/v1/service-areas/{id}/kommuner/{code}` gives the kommune's lines in the area, each with today's figures and `forecast`. Its statements say `link_class: derived`. The export writes `data/service_area_forecasts.json`. The page has a view per kommune, reached from the list of kommuner: per line a sentence on the last year, two line charts (residents, and net expenditure at an unchanged amount per resident; the main alternative as a line, low to high as a band, each scale from zero) and the same figures as a table. On 20 December 2026: 16,065 rows, five lines, 357 kommuner.

### Oil, gas, electricity, fish and minerals year by year

`#simnorge/ressurser` draws the reference series (issue #1120): what was measured, and with a dashed line what Sokkeldirektoratet, NVE and Statnett themselves expect. For fish and minerals no forecast was found, and the page says so. Each picture has its figures in a table, its source and the day it was read. The page says what was looked for and is not there. The same figures are in `data/reference_series.json`. Power made and used in each price area comes from SSB month by month; the page shows whole years, which this project has added up and says so. Where a source has no figure for a year, the line is broken and the page names the year.

### What a service costs to run

`#produksjon/<code>` shows, for one kommune, what it costs to run each service apart from what is paid out, how much that is per case, pupil or user, and where that lies against the middle half of the kommuner of about its size. `#produksjon/alle` shows the country. The reader can put in their own guess at how much working time better systems could free; the page works out what that time costs and says what it leaves out. Cases and applications, administration, and work done with people stand apart. The page ranks nothing and calls no lower figure a saving.

### One kommune's own page (issue #160)

`/v1/kommuner/{code}` and `data/kommune/<code>.json` give the kommune as a whole: five key figures of its economy (SSB's KOSTRA table 12143), whether it stood in ROBEK on the date of the edition in `sources/robek.json`, and its residents per age group, today and projected. The page `#kommune/<code>` sets them beside the accounts of each service area and the marks in the laws behind it (`laws` on a service area), and `#krav/<area id>` lists what those laws ask for. The page scores and ranks nothing, and says itself what it does not know: whether the kommune complies, what supervision has found, and its own budget.

The kommune the reader chooses, and the areas they follow, are kept in the reader's browser only. A link to another kommune never replaces the choice. The button that finds the kommune from the reader's place is shown only when `data/kommunegrenser.json` is beside the page; the place is compared in the browser and is not sent or kept.

## A feed of last changes (issue #120)

`python -m ogl_publish export … --site-url https://…` also writes `feed/changes.xml` and, when the build has forms, `feed/changes-with-forms.xml` (only documents some form states as legal basis): Atom 1.0, the 200 documents changed last, each with the act its header names, the day the change took effect, what refers to it, and how many forms rest on it. The build script passes Netlify's `URL` (or `OGL_SITE_URL`). The page links the feeds from "Sist endrede lover og forskrifter" when `data/build.json` lists them.

The feed is made from the build alone: an entry's time is the day the change took effect and the feed's time is the newest of those, never the time of writing, so an unchanged build gives the same bytes. An entry's id is the document, the day and the acts as a tag URI with no address in it, so a feed program shows a new entry when a document is changed again and none when the site moves. The feed cannot know what day it is read and the header's day can lie ahead, so an entry says "gjelder fra" and never that a change has taken effect.

What it is not yet (the rest of issue #120): sections found by comparing two packs, which would also give regulations and sections repealed whole; a notice sent to anyone; a feed per body or per form. It does not say what a change said.

## Which sections the last change touched, and what rests on them (issue #120)

The step `changedsections` reads nothing new. The header of a law or a central regulation names the act that changed it last (`document_change`); the note under a section names the acts that have changed that section (`section_change` for laws; `regulation_change_note` for regulations, which holds only the links to the last change, issue #754). Where both name the same act, Lovdata itself ties the act to the section. The table `changed_section` has one row per document, act and section, with the day the change applies from for that section (from the note, or from the header when the note gives none; `day_from` says which), with the day or the words the note gives for when the change has effect (`effect_from`, `effect_words`), and with counts of what the build has resting on the section: reporting forms that state it as legal basis (`forms`), the project's draft service types read from it (`service_types`) and whether it is a duty candidate (`duty_candidates`). A count is empty when the build has nothing of that kind. A chapter with no numbered sections is itself the section (issue #1036). On the packs of 28 December 2026 there were 1,737 rows in 547 laws and 6,204 rows in 2,037 central regulations. The last change of 27 more laws and 382 more regulations is in no section's note; for 8 and 198 of these it stands in a note on a chapter that holds sections, an annex or the whole document.

What it is not:

- **Not a comparison of two packs.** It is what the notes of one day say. A section the act repealed whole can be gone from the pack and has no row, so a law with no row is not said to be unchanged (the build's notes count those laws).
- **Only the last change of each document, and no local regulations.** A note under a chapter that holds sections, an annex or a whole document does not say which sections it is about, so none gets a row; such documents are counted.
- **Not what the change said**, and not a statement that a form or a service must be changed. The counts are of links. The service types and duty candidates are unreviewed drafts and the page marks them "Ikke validert".

Hard checks: every section stands in the document of its row; a row has a day exactly when it says where the day was read; each last change has as many rows as the `changes` step counted in `sections_naming_the_act`; each count is there exactly when the build has what it counts.

Routes: `/v1/changed-sections` (newest change first; `on=forms`, `on=service-types` or `on=duties` keeps the sections with at least one of that kind; `kind=law` or `kind=forskrift` keeps one of the two; `page` has the totals, together and apart) and `/v1/documents/{id}/changed-sections`. The export writes `data/changed_sections.json`. The page has the view "Paragrafer der noten nevner den siste endringen" and one per document, linked from "Sist endrede lover og forskrifter" and from a law's own page. On the kommune workspace the count of changed sections with a service type keeps to a window the reader picks (from 1 January last year unless widened; a row with no day is outside every window but "all"), each item carries the day its law's latest change applies from, and the tile says that only each law's latest change is counted (issue #222). Where a note names the act as something other than a change (its commencement, a reference), the page says so on the row. Where a law's last change is filed by Lovdata as a regulation (four laws on 20 December 2026, Grunnloven among them), the page and the feed write "vedtak ført hos Lovdata som forskrift …" and do not call it a regulation. In the feeds an entry for a law names the sections (the first twelve, the rest counted) and those a form states as legal basis.

## What is about to change, by date (issue #568)

The step `comingchanges` reads Lovdata's notes ("Endres ved lov … (i kraft 1 jan 2027)") under sections, chapters, annexes and whole documents, and the header field "I kraft fra", and keeps what lies after the day of the pack. `coming_change` has one row per part, act, change, timing and day. On the packs of 24 December 2026: 2,248 rows in 6,150 files, 508 pairs of document and day; 435 rows have no day because someone is still to decide it. 54 of 737 changes (one act, one document, one day) touch a section or words that may put a duty on a kommune or fylkeskommune.

What it is not:

- **Not everything Stortinget has passed.** A change is seen when Lovdata has written a note for it. The page says so.
- **Not a statement that a duty changes.** It says that a change is to a section where a duty may stand, and that is an unreviewed candidate.
- **Not the whole new wording.** For regulations the act's words are found by the line that opens each change, and some are missed. When a section is changed on two days by one act, both rows have all the words.

`changetexts` lets in what a language model has written about some of the changes (`change_brief`, `change_pattern` in the file of drafts). A brief rests on a checksum of the words it was written from and falls out when they change; the notes `change_texts` name each one that fell out and why.

Routes: `/v1/coming-changes?on=kommune` and `/v1/documents/{id}/coming-changes`. The page has the view `#kommende-endringer`, a short list on each kommune's page, and `les/kommende-endringer.html`.

## Counts for screening (issue #123)

`steps/screening.py` runs last and reads nothing new. It counts what the tables before it hold, per section (`section_indicator`, one row per section with a count above zero) and per document (`document_indicator`): references and legal bases that land on it from other documents and how many documents they come from, regulations that state it as legal basis, acts its note names as having changed it, and, when the build has forms, the forms that state it. On the pinned packs: 20,975 sections with a count, 5,938 with a regulation under them, 14,161 with an act in the note, 603 with a form.

Routes: `/v1/screening?by=…&kind=…` (documents by one count, largest first) and `/v1/documents/{id}/screening?by=…` (its sections). `by` is one of `regulations_under`, `referring_documents`, `references_from_others`, `acts_in_notes`, `forms`. The page has "Hva henger det mest på?" and a list per document, both marked "Første utkast".

What it is not: a score, a ranking of its own, or a proposal. The order is the one count the reader asked for. A high count says that much hangs on a provision; whether it can be made simpler is for a person who knows the field. The counts do not see circulars, court decisions, preparatory works, services for citizens, local regulations, unplaced references, the length of a text or the cost of a duty; acts in notes are counted for laws only. Duty candidates (issue #122) are not counted yet. Each count is made a second way in the build's checks and a third way in the tests.

## Reports from readers (issue #131)

Each view of the portal ends with a form. `netlify/functions/feedback.mjs` turns a report into an issue with the label `feedback`. It needs the environment variable `GITHUB_FEEDBACK_TOKEN` on the host: a fine-grained GitHub token for this repository with "Issues: read and write" and nothing else. Without it the page offers a link to GitHub instead. The design, and the rule that a reader's text is never an instruction, are in [docs/design/2026-12-20-feedback-from-the-portal.md](../../docs/design/2026-12-20-feedback-from-the-portal.md).

`scripts/rehash_drafts.py` records the drafts' hashes anew after a change of our own reader that only took spaces out before a mark (issue #1530). It needs a build made by `main` and one made by the branch, from the same inputs; its head says what it changes and on what terms.
