---
title: "One product for seven personas: a UI concept for Lovgraf Norge on office screens"
type: design
date: 2026-12-21
status: proposed
source: "the owner's request on 21 Dec 2026 ('optimize the user surfaces for the key personas; start with exploring the whole scope to make a total concept that makes sense'); a walk of every route of the live portal at 1920, 1440 and 375 px on 21 Dec 2026, and a read of the portal source, the persona research and the backlog, by a UI session (AI). No interviews and no user test.; the owner's word on the five working answers on 22 Dec 2026, as recorded by the UI session (PR #404); the owner's principle of 22 Dec 2026 on AI analysis with people in control, written in by a project session (AI)"
related:
  issues: [159, 160, 161, 162, 163, 164, 181, 185, 201, 202, 226, 256, 257, 266, 267, 281, 296, 297, 298, 299, 300, 301, 302, 303, 304, 305, 306, 307, 308, 316, 318]
  prs: []
depends_on: "issue #281 (the layout shell on office screens, with another builder); the persona research in docs/research/2026-12-21-personas-and-interaction-ideas.md"
---

# One product for seven personas: a UI concept for Lovgraf Norge

The portal answers each persona's question somewhere, and makes most of them hard to reach. This note proposes one frame that every page shares: navigation by the five things the data holds, a start page that opens with search and tasks, one page template for every law, section, service, kommune and form, and Utforsk and Lovlab as two tools that open from any of those pages. Nothing in it needs a new source, a new dependency or a run-time call. It ends in sixteen small steps, each its own issue and pull request.

Everything under "What the live site shows" was measured or read on the live site (`forvaltningstvilling.netlify.app`, data read 19.12.2026) on 21 December 2026 with a scripted browser. The screenshots are in [`2026-12-21-ui-concept-personas/`](2026-12-21-ui-concept-personas/). Those named "-1920" were taken at 1920×1080 and scaled to 1440 px wide to keep the folder small. The figures are the portal's as of that day, before pull request #311 widened the layout on office screens; several of the widths and heights below have changed since. The proposals are this session's judgement. No user has tested them, and the persona research they build on has no interviews either (issue #166).

**Added 22 Dec 2026: AI analysis comes first on a persona's page.** The owner set the principle that the portal is more than a static one: it summarises what is going on, points out significant changes and the decisions they call for, and proposes alternatives across fields, with people in control. It stands in [AGENTS.md](../../AGENTS.md#what-we-build-ai-analysis-with-people-in-control). Sections 2, 6 and 8 below are changed to match it. How the summary looks in detail is not designed here.

A note on order. Issue #267 puts portal and UX work at priority 3, after measuring what the graph gets right. The owner asked for this concept the same day. The steps below are sized so they can be taken between the priority 1 items, and none of them changes data.

## 1. What the live site shows

### It works, and it is honest

These are strengths to keep.

- **Every page says what it is not.** Each task card has a "limits" line, each draft carries "Første utkast" and "Ikke validert" at the top, and figures name their source and year.
- **A citation finds its section.** Searching "matloven § 7" puts "Gå til Matloven § 7 Etablering, utforming og drift" above the word hits. That is the utreder's main task in two steps.
- **No page calls another host.** Across 34 routes at three widths the browser made no request outside the portal's own address.
- **The basics of accessibility are there:** a skip link, `lang="nb"`, labelled search, 44–48 px controls, a dark colour scheme, reduced-motion rules, and a list under every diagram.
- **Utforsk has the best desktop component on the site:** a table of what is in view, with a filter per column, sorting, column choice, selection, copy and CSV.

### Half of an office screen is empty, and a quarter is chrome

- **The content column is 1088 px wide at both 1920 and 1440 px.** At 1920 px, 43 % of the width is unused (issue #281; screenshots 01 and 02).
- **The header and the search band take 272 of 1080 px on every page.** After them come a history trail, status tags, a breadcrumb, the heading and the "Ta med videre" box. On the lab page for barnehageloven § 16 the first figure starts about 960 px down, at the bottom edge of the first screen (screenshot 06). On a law's page the first list starts 1,773 px down; on a form's page 1,654 px.
- **Pages are very long.** The front page is 6,552 px tall at 1920 px and 13,615 px at 375 px. Others at 1920 px: a kommune's page 11,618 px, forms 10,036 px, the catalogue 17,801 px, forvaltningsloven § 28 22,370 px, and the Barnehage service area 50,474 px with 726 links, because every kommune is listed on one page.
- **Figures stand in prose.** Of the 34 routes, one uses a table (a service area in one kommune). Lists of forms, duties, changes, counts and kommuner are bullet lists, which cannot be sorted, filtered or compared across a wide screen.
- **The main area gets a thick dark frame after every navigation** (issue #281; screenshots 04 to 06).

### The way in follows the project's history, not the reader's task

- **The menu names no thing a reader looks for.** It reads "Utforsk, Bruksområder, Om dataene, Si fra, Bidra". Two of the five are places on the front page and two are about the project. Laws, services, kommuner, Stortinget and forms are reached only through cards. No item shows where the reader is.
- **The front page opens with five count tiles, then sixteen cards in one flat grid.** The cards stand in the order they were built, under overlines such as "Verdieksempel 1 · grunnlag for konsekvensanalyse", "Verdieksempel 3", "Verdieksempel 2 · første steg". Those are the project's own names for its milestones.
- **The first-ranked persona's entry is the ninth card.** "Hva må kommunen levere, hvordan og hvorfor?" starts 2,050 px down at 1920 px, on the third screen. Four cards cover the kommune's services from different angles (services and legal basis, users and cost, "for kommunen", possible duties) without saying how they relate.
- **"Vis som" changes the front page only, and choosing a role sends the reader there.** A reader on a section's page who picks "Utreder" loses the page. The kommune page shows the banner "Kommuneleder · arbeidsflate" also when "Vis som" is "alle" (screenshot 04).
- **Two trails compete.** "Din sti" lists the pages visited, whatever they were: "§ 16 Barnehageloven › § 28 Forvaltningsloven › Barnehageloven › EU 32016R0679 › Kommunens oppgaver › Oppgaver: Fyresdal". It repeats entries ("Hva henger det mest på › Hva henger det mest på"), wraps to two lines, and on the lab page stands above the page's own breadcrumb.
- **The search field keeps the last query on every later page**, so "matloven § 7" stands above Fyresdal's services (screenshot 04).
- **The browser tab says the same on every route.** Only Utforsk sets its own title. The search result page has no `h1`.

### Utforsk is a second product

Utforsk (issue #185) opens as a full-screen layer over the page, with its own look: translucent panels, glowing spheres, a dark strip of scrolling news (screenshot 07). It has its own search field beside the main one, and it cannot be opened on the law or service the reader stands on. The detail panel shows an internal id ("Id: service_type:grunnskoleopplaering") and says "AI-sesjon" where the rest of the portal says "KI-økt". Its "Høringer" button opens a dialog that says consultations are not in the build (screenshot 08), and the Stortinget perspective is greyed out. The news strip moves on its own; it stops on hover and focus, but has no pause control, and some of its labels are 11 px.

### Words and codes a reader cannot use

- "Lest fra: metadata basedOn" under every reference in a list.
- "Lov2005-06-17-64" as the overline of a law, "Barnehageloven – bhl", and "Kjennemerke (ELI)".
- "EU-rettsakt 32016R0679" as the heading of the page for the General Data Protection Regulation.
- Agency names in capitals ("REGISTERENHETEN I BRØNNØYSUND") and a form's code before its name ("BR-1080Samordnet registermelding …").
- "KOSTRA-funksjon 244, 251, 252" with no names.
- The project's reasoning on a service type in English, under "Skrevet på engelsk av KI-økten" (issue #181).

### Each persona's main task, as walked

| Persona | Task (from issue #226) | On the live site today |
|---|---|---|
| Kommuneleder | What does Fyresdal spend on care for the elderly, and what do more elderly mean? | Reached, with work. Front page, scroll to the ninth card, open it; scroll 1,377 px to a list of 357 kommuner and pick one; scroll to the sixth heading; follow "Se kostnadselementer og framskriving". The answer page is good: net cost, share of the budget, inhabitants aged 80 and over, and the projection with its caveat. |
| Utreder | Matloven § 7: what is issued under it? | Works in two steps through search. The section page then puts the "Ta med videre" box above the answer. |
| Høringsinstans | Which consultations close in the next two weeks? | Not possible; the data is not in the build (issue #121). The only mention is a button inside Utforsk. |
| Stortingsrådgiver | What happened to lovvedtak 31? | Works: documents, the steps by date, and the votes. The steps repeat with no explanation ("Komitebehandling" four times), as Stortinget gives them (screenshot 12). |
| Næringsrådgiver | Which forms rest on bokføringsloven? | Fails. The forms page is one list of 908 forms with no filter, the search covers laws and regulations only, and the law's own page does not mention forms (screenshot 10). |
| Kommunejurist | Which duties does barnehageloven put on the kommune? | Works in three steps: 17 of 76 sections, each with the sentence the program reacted to. |
| Skjemaeier | Which forms state a legal basis that is not in the data? | Works in one step from the role's start. The list cannot be narrowed to one agency. |

### At 375 px

The header takes about 345 px before the search field (screenshot 03). The catalogue page and the assistant page scroll sideways. Utforsk stacks into a readable column (screenshot 09).

## 2. The concept: five things, two tools, one frame

The data holds five kinds of thing a reader looks for, and two tools that work on any of them.

| | Norwegian name in the menu | What is behind it today |
|---|---|---|
| Thing | **Lover** | search, a law or regulation, a section, EU acts, latest changes, "what hangs on most" |
| Thing | **Tjenester** | service types (drafts), service areas with users and cost, KOSTRA functions, the catalogue |
| Thing | **Kommune** | one kommune's services, cost and projection; duty candidates |
| Thing | **Stortinget** | law decisions and the case behind them; consultations when issue #121 lands |
| Thing | **Skjemaer** | reporting forms and the legal basis each states |
| Tool | **Utforsk** | the graph, the filters and the table, opened on whatever the reader stands on |
| Tool | **Lovlab** | "what is touched if this changes", for a section and later for a law |

"Om dataene", "Si fra" and "Bidra" move to a quieter second row or the right end of the header, with "Vis som". The menu marks the current item with `aria-current`.

### The start page

In this order, on one screen at 1080 px:

1. **Search, as the page's main act.** One field under the heading. Under it, three or four real examples as links ("matloven § 7", "rett til plass i barnehage", "Fyresdal"). A later step lets the same field find kommuner, service types and forms by name; until then the examples lead to the right list.
2. **Tasks in the reader's words, grouped under the five things.** Two or three sentences per group, each a link: "Se hva en kommune må levere, og hva det koster", "Se hva som henger på en paragraf", "Se hva som skjedde med en lov i Stortinget", "Se hvilke skjemaer som hviler på en lov". Each keeps its status tag ("Kan brukes", "Første utkast"). The limits line moves to the page the task opens, where it already stands.
3. **"Vis som" moves the reader's group to the top** and opens it. Nothing is hidden (issue #159, option B of the research).
4. **"Sist sett":** the reader's last pages, from their own browser. This is what "Din sti" becomes.

The count tiles, "Dette arbeider vi med" and the source list move to "Om dataene", which becomes its own route. The front page then fits in about two screens.

### One page template for every thing

A law, a section, a service type, a service area, a kommune, a law decision and a form all get the same parts in the same places:

1. **Head:** one breadcrumb (where the thing sits, never the reader's history), the kind of thing, its name in plain words, the status tags, and "Data lest {dato}".
2. **Key facts:** three to five counts for this thing, each a link to its list further down. These are real counts from the build, as today's tiles and lab layers are.
3. **"Det viktigste nå"** (working title; on the pages made for a persona, first of all the kommune page): a KI block (section 6) that says in a few sentences what is going on, which significant changes this reader should know of, and which decisions they call for, then the alternatives with what speaks for and against each. It stands above the lists, on the first screen, and the key facts it builds on stand beside it or right above it.
4. **Main column:** the content. Prose and law text at a reading width; lists as tables.
5. **Side rail** (on wide screens; below the content on narrow ones):
   - "Ta med videre" (copy as note, and to the reader's own assistant);
   - "Åpne i Utforsk" and "Prøv i Lovlab", with this thing chosen;
   - "Slik er dette laget": today's "Les dette først" text, folded, with the sources;
   - "Si fra om denne siden".

Moving "Ta med videre" and the method text to the rail brings the answer up by 170 px or more on every page, and keeps the caveat visible beside the content instead of above or below it.

### Utforsk and Lovlab as tools of the same product

- **Utforsk gets the shared header, type and colour tokens, and the graph becomes the page.** The owner pointed to a force graph of a network on a dark canvas as the direction for the graph surfaces (21 Dec 2026; a look to aim for, not something to copy). For Utforsk that means:
  - a force layout of everything in view on a canvas that fills the window, with hardly any other chrome;
  - at night, a dark navy ground, thin translucent edges that brighten where they are dense, and small round points sized by their number of links and coloured by kind; by day, a light variant from the same tokens;
  - a slim top bar with the real counts of what is in view (372 punkter and 521 koblinger on the build of 19.12.2026), which is where the start page's count tiles find their echo;
  - a small toggle at the bottom centre between "Graf" and "Liste". The list holds the same items and actions and is the keyboard and screen-reader path;
  - filters and the detail of a chosen point as panels that open over the canvas and close again.
- **No translucent panels and no moving strip.** "Siste endringer" becomes a still list.
- **A map of kommuner is a later step of its own** (C3). It needs kommune boundaries from Kartverket, read at build time with the publisher, address and licence stated. The owner's standing yes to open external sources on issue #209 covers it.
- **It opens on a thing:** `#utforsk/<id>` centres the graph on that law, section or service, and every page's rail links there. Its search field goes; the header's search serves both.
- **Its table becomes the portal's table.** The same component shows forms, duty candidates, changes, counts and kommuner on their own pages.
- **What is not in the data is said once, in place:** "Høringer er ikke i dataene ennå" as a line under Stortinget, with no button that opens an empty dialog.
- **Lovlab opens from a section's and a law's rail.** The lab for a whole law (issue #181) uses the counts the screening list already has.

### Roles as a lens, everywhere

"Vis som" stays in the header and no longer navigates. On the start page it orders the groups. On a thing's page it orders the key facts and the sections of the page, and picks the note template. For example, on a section's page the Utreder gets "Gitt med hjemmel her" first, the Stortingsrådgiver the history and the votes, the Næringsrådgiver the forms. The banner "… · arbeidsflate" shows only when a role is chosen. The chosen kommune is shown beside the role ("Fyresdal") and is used wherever a page has kommune figures.

## 3. Each persona's path in the concept

| Persona | Top tasks | Path |
|---|---|---|
| Kommuneleder | What must we deliver and what does it cost; what does the population change mean; what has changed in the laws behind our services | **Kommune** → type the kommune's name (remembered after that) → a table of service areas with net cost, share of budget and users → one area: cost elements and projection. "Endringer" is a tab on the same page. Two clicks after the first visit. |
| Utreder | What is issued under a section; what refers to it; who is affected | Search "matloven § 7" → the section, with "Gitt med hjemmel her" as the first key fact → "Prøv i Lovlab" in the rail for the layers and the reader's own percent. |
| Høringsinstans | Is this ours to answer; what does the proposal rest on; what came of it | **Stortinget** → law decisions today; the consultation list when issue #121 has data, with the deadline as a date and days left as a count. Until then the page says what is missing. |
| Stortingsrådgiver | Background of a section; what hangs on a law | Search → section → the history and votes first under this lens; "Hva henger på loven" as key facts on the law's page. |
| Næringsrådgiver | Which forms rest on a law; what has changed that carries a reporting duty | **Skjemaer** → filter the table on the law's name or the agency. The law's page shows "Skjemaer (n)" among its key facts. Two steps. |
| Kommunejurist | Which duties does a law put on the kommune; what changed | **Kommune** → "Plikter" → the table of candidates filtered on a law, with the sentence in a column and "Ikke validert" on every row; download as CSV to verify. |
| Skjemaeier | Which forms state a basis that is not in the data | **Skjemaer** → "Hjemmel ikke i dataene" as a saved filter on the same table, narrowed to one agency. The wording stays "oppgitt hjemmel finnes ikke i dataene". |

## 4. The layout system for wide screens

Issue #281 builds the shell; another builder has it. This section is the target the later steps assume, and they do not touch the column width before #281 is merged.

| Width | Layout |
|---|---|
| under 640 px | One column. The menu folds into one "Meny" button, so the header is under 120 px. The rail's parts follow the content. |
| 640–1099 px | One column, as today. |
| 1100–1599 px | Main column and a 22 rem rail. Search sits in the header row; the separate search band goes. |
| 1600 px and up | A shell up to 100 rem (1600 px) at 1920 px and 120 rem at 2560 px: an optional 16 rem local menu (the chapters of a law, the areas of a kommune), the main column, and a 24 rem rail. |

Rules that hold at every width:

- **Prose and law text stay at 70 to 90 characters a line.** Tables and lists use the full main column.
- **The header is one row of about 64 px on wide screens** and stays at the top when the page scrolls. The date of the data moves into it as a quiet line.
- **A list of more than about 50 rows is a table with a filter, and shows 50 at a time.** The Barnehage area's 357 kommuner become one table, not 726 links.
- **Dense zones use a 15 px text and 40 px rows; reading zones keep 17 px.** Nothing is set under 13 px.
- **No sideways scrolling at 320 px and up.** A wide table scrolls inside its own frame.

## 5. Visual language, type and components

The base stays: the neutral surfaces, the blue accent, the 4 and 8 px corners and the token names in `styles.css`. Utforsk is brought onto them.

**Day and night.** The owner asked for a day/night toggle on every page and in the graph views (21 Dec 2026). A button in the header ("Dag" / "Natt") switches. The first visit follows the system's setting; the reader's choice is then kept in their own browser and wins both ways. Both themes come from one set of colour tokens, so each component is styled once and no component rule holds a colour of its own. Night is the navy look of the graph; day is today's light look. Both meet AA contrast, the graph's points, the edges that carry meaning and the focus ring included, and a test computes the contrast of the token pairs in use. Every later step builds on the tokens, so this is its own early step.

**Type scale** (rem, on a 17 px base): page title 2.0; start-page title 2.6; section heading 1.5; sub-heading 1.19; body 1.0; dense body and tables 0.88; meta and tags 0.8. Figures use tabular numbers. One weight for headings (500) and one for emphasis (600).

**Colour by meaning, used the same way everywhere:**

- green "Kan brukes"; blue "Første utkast"; amber "Ikke validert" and "Lisens ikke bekreftet"; grey for neutral facts ("Lov", "Forskrift");
- one set of five colours for the kinds of thing in diagrams and legends (law, regulation, section, service, form), always with a text label or a line pattern as well;
- the accent blue for links, the primary button and key figures only.

**Components**, each built once and used on every page:

| Component | Replaces |
|---|---|
| Page head (breadcrumb, kind, name, tags, data date) | the trail, the overline, the loose tags |
| Key fact tile (count, label, link to its list) | stat tiles, lab layers, count chips |
| Data table (sort, filter per column, column choice, select, copy, CSV, 50 rows a page) | bullet lists of figures; Utforsk's own table |
| Relation list (grouped by kind of link, with counts) | reference lists with "Lest fra: metadata basedOn" |
| Law text block (quoted source text, with source line) | `.text`, `.lawquote` |
| Method drawer "Slik er dette laget" | "Les dette først" paragraphs |
| Take-away box | the box above the content |
| Kommune picker (a text field with suggestions, native `datalist`) | the 357-option list far down the page |
| Role banner | the workspace banner |
| KI block (section 6) | "Prosjektets begrunnelse", and what issues #201, #202 and #266 will add |

**Plain words.** A page shows a name before a code, and a code only where a reader may need to quote it, under "Detaljer for gjenbruk" in the rail (the ELI, the law's id, the form's code, the CELEX number). "Verdieksempel n" leaves the pages. Evidence is said in words: "oppgitt i forskriftens hode", "står i teksten". The portal says "KI", never "AI".

## 6. How AI-written text is shown (rule 4)

The portal has three kinds of content, and a reader must be able to tell them apart at a glance and in a copied note.

| Kind | Examples | How it looks |
|---|---|---|
| Source text and measured figures | law text, SSB's accounts, Stortinget's votes | plain, with a source line |
| Drafts a program or an AI session made as data | service types, duty candidates, the links to service areas | the row or page carries "Ikke validert"; as today |
| Text a model wrote | today: "Prosjektets begrunnelse" and "Det prosjektet selv er usikker på" on a service type; later: answers (issue #201), simplification proposals (#202), summaries of reports (#266), and the summary, points to notice and alternatives on a persona's page | the **KI block**, below |

The KI block:

- **Is a box of its own**, with a dashed border and a tinted head row that no other component uses. It is never laid out as a key fact, a law quote or a table of counts.
- **Says in its head, in words:** the kind ("Forslag fra KI", "Svar fra KI", "Oppsummert av KI"), the model and version, the date, and "Ikke validert". The same line is repeated at the foot of a long block.
- **Keeps analysis and proposal apart.** What AI reads out of the facts stands under "Analyse fra KI", what it suggests under "Forslag fra KI". A fact quoted in the block keeps its source link and its exact figure.
- **Offers more than one way.** A proposal shows at least two alternatives, from different fields where the matter allows, with what speaks for and against each. The reader chooses.
- **Links every claim to its ground.** Each sentence or point ends in numbered links to the sections, documents or figures it rests on, listed under the text.
- **Keeps minority positions.** A summary of many voices has a part "Syn som skiller seg ut", listed apart and never folded away by default.
- **Decides nothing.** It has no button that changes data. Its only actions are "Si hva som stemmer og ikke stemmer" (the report form, kind "Faglig vurdering") and copy.
- **Keeps counts apart from scores.** A model's ranking or score is never in the same column, tile or chart as a measured count; its column head says "Modellens rangering".
- **Travels with its mark.** The copied note (short or whole) puts the head line before and after the block's text.
- **Is announced.** It is a `section` with a label such as "Forslag fra KI, ikke validert", so a screen reader says it before the text.
- **Fails closed.** The block draws only when the row has `generated_by` and `review_status: unreviewed`; without them it draws nothing, and a test holds that. New model text also waits for the citation gate in issue #256.

The first use is the text that is already there: the reasoning on a service type becomes a KI block, in Norwegian or marked `lang="en"` until it is translated.

## 7. Accessibility (WCAG 2.1 AA)

Found on the live site, with the success criterion each concerns:

| Finding | Criterion | Change |
|---|---|---|
| The tab title is the same on every route | 2.4.2 Page Titled | Set the title from the page's heading |
| `main` is a live region, so a screen reader is sent the whole page on each change | 4.1.3, 1.3.1 | Remove `aria-live` from `main`; move focus to the page's `h1`; keep small live regions for results and status |
| The search result page has no `h1` | 1.3.1, 2.4.6 | Give every route one `h1` |
| The focus frame around `main` is heavy and shows after mouse use | 2.4.7 | A lighter ring, on keyboard focus only (issue #281) |
| The news strip in Utforsk moves and has no pause control | 2.2.2 Pause, Stop, Hide | A still list |
| Text at 11 px in Utforsk; translucent panels over a busy background | 1.4.3, 1.4.4 | Shared tokens; 13 px at the least; solid panels |
| The catalogue and assistant pages scroll sideways at 375 px | 1.4.10 Reflow | Wrap long words and tables |
| English text inside a Norwegian page | 3.1.2 Language of Parts | Translate, or mark `lang="en"` |
| Lists of figures are not tables | 1.3.1 | The data table, with `th scope` and a caption |
| The graph has 1,157 drawn points and no keyboard path | 2.1.1 | The list is the equal alternative, one toggle away; say so on the page, and make every action available from it |
| The graph's colours in two themes | 1.4.11 Non-text Contrast | Points and chosen edges at 3:1 against the ground in both themes; kind is also said in words in the legend, the list and the detail |
| Status is partly carried by colour | 1.4.1 | Every tag has words; diagram kinds have a pattern or label |

Issue #257 then runs the battery per route (keyboard, axe-core in the test browser, contrast) and the tilgjengelighetserklæring follows the first clean run.

## 8. Keep, change, remove

**Keep**

- the limits and source on every page, and the status tags at the top;
- the citation lookup above the word hits;
- "Ta med videre", the feeds, and the role as a lens;
- the list under every diagram, the skip link, large targets, the dark scheme;
- Utforsk's table, filters and perspectives;
- no request to another host.

**Change**

- the menu, to the five things and two tools;
- the start page, to search and grouped tasks;
- the column, to the wide layout of issue #281, with a side rail;
- the header, to one row with search in it;
- lists of figures, to the shared table;
- the kommune choice, to a field at the top that is remembered;
- "Vis som", to a lens that works on every page and does not navigate;
- Utforsk, to the shared frame and colours, opened on a thing;
- colours, to one set of tokens with a day/night toggle in the header;
- the method text, to a drawer in the rail;
- AI-written text, to the KI block.

**Remove**

- "Verdieksempel n" overlines and the count tiles on the start page (the counts move to "Om dataene");
- "Din sti" as a history trail above the page (it becomes "Sist sett" on the start page);
- internal ids and "metadata basedOn" in running text;
- the moving news strip and the "Høringer" button that opens an empty dialog;
- the workspace banner when no role is chosen;
- the search field's memory of the last query on other pages;
- the report form at the foot of every page (a link in the rail opens it; the form stays on its own route).

**Not built, by rule:** a statutory minimum cost, a league table of kommuner, a score for burden or automation, a bare urgency label from a model, and pasting a draft for a model to judge.

**Changed 22 Dec 2026:** this list used to include "a suggestion of what to cut". Under the owner's principle a model may propose what to change, simplify or stop, as one of several alternatives in a KI block with its sources. A model may also point out what the reader should look at first, inside a KI block with its head line and "Ikke validert", when it says why and shows the source; a label such as "Haster" with no reason is still not built.

## 9. The plan: sixteen steps, one issue and one pull request each

Each step ships alone, adds no dependency, and has a test for the behaviour it changes and screenshots at 1920, 1440 and 375 px.

**Phase A: the frame**

| Step | What | Issue |
|---|---|---|
| A0 | The layout shell on office screens and the lighter focus ring (another builder) | #281 |
| T1 | The day/night toggle and one set of colour tokens, on every page and in Utforsk | #316 |
| A1 | A page title and one `h1` per route; focus to the heading; no live region on `main`; the search field cleared outside search | #296 |
| A2 | The menu by thing and tool, with the current item marked; "Om dataene" as its own route | #297 |
| A3 | One header row with search in it on wide screens; a folded menu at 375 px | #298 |
| A4 | The start page: search, grouped tasks, "Sist sett"; one breadcrumb per page | #299 |
| A5 | Plain words: no ids, codes or project jargon in running text; "KI" everywhere; the English reasoning | #300 |

**Phase B: the pages**

| Step | What | Issue |
|---|---|---|
| B1 | The page template (head, key facts, main, rail) on the section and law pages | #301 |
| B2 | The shared data table, first on forms (with law and agency filters) and duty candidates | #302 |
| B3 | The kommune page: the picker first and remembered, service areas as a table, the long list folded | #303 |
| B4 | "Vis som" as a lens on every page, without navigating | #304 |

**Phase C: the tools**

| Step | What | Issue |
|---|---|---|
| C1 | Utforsk in the shared frame and colours, opened on a thing, with a still change list | #305 |
| C2 | Lovlab from the rail, and the lab for a whole law | #306 |
| C3 | A map view of kommuner in Utforsk and on the Kommune page, from Kartverket's boundaries read at build time (after phase B) | #318 |

**Phase D: AI text and accessibility**

| Step | What | Issue |
|---|---|---|
| D1 | The KI block with its fail-closed test, first on the service type's reasoning | #307 |
| D2 | Reflow at 375 px on the catalogue and assistant pages; then the battery and statement | #308 and #257 |

Only D1 (one field on the service type rows) and C3 (one new file from a new source) change data; the others do not.

**Order.** T1 comes first, because every later step is styled from its tokens. B2 comes next (confirmed by the owner, see the end of this note): it turns a failing persona task into a passing one. Then A1 to A5, the rest of B, C and D. A1 touches no colours and can go in beside T1.

Two things came up while the prototype was built on the build's own files, and are written into the steps they concern:

- **No form in the build states bokføringsloven by name.** The true answer to the Næringsrådgiver's example task in issue #226 is "none". The filter in B2 must say that plainly, and the example should use a law that forms do state, such as skatteforvaltningsloven.
- **The service type rows say `proposed_by: "builder session (AI)"` and hold no model or version.** Rule 4 asks for `generated_by` with both. D1 adds the field where the project's records hold the answer and says "modell ikke oppgitt i dataene" where they do not.

## 10. What this note does not know

- **No user has seen any of it.** The menu names, "Vis som" on every page and the grouping of tasks are untested; issue #166 holds the interviews.
- **The persona tasks were walked by a script and a reader of screenshots,** not by the personas. Step counts are exact; "too many" is a judgement.
- **Contrast in Utforsk was not measured.** The translucent panels make the figure depend on what is behind them; issue #257's battery will measure it.
- **The site was walked on one day's build** (data read 19.12.2026). Pull requests open that day may already have changed a page.

## A prototype

A clickable prototype of the frame exists as a private page with the owner: the menu, the start page, the page template with its rail, the shared table, "Vis som" on every page, the KI block, day and night, and Utforsk as a force graph with its list. It is marked as a prototype on every page and holds only data from the build of 19.12.2026. It has no full-text search, Lovlab, law decision page, section history or report form.

## Questions for the owner, with the answers

The answers below began as working answers from the operator session (21 Dec 2026). On 22 Dec 2026 the owner told the UI session that made this change (PR #404; the same session that wrote this note on 21 Dec): "the working answers stand, keep going". This is that session's record of the owner's words, not the owner's own text.

| Question | Answer |
|---|---|
| Are the five menu names right: Lover, Tjenester, Kommune, Stortinget, Skjemaer? | Yes. |
| May the count tiles leave the top of the start page for "Om dataene"? | Yes. The real counts of what is in view also stand in Utforsk's slim top bar. |
| Should Utforsk give up its own look for the shared one? | It keeps a darker tool look, built from the shared tokens: night is the graph look the owner pointed to, day a light variant. |
| May the report form leave the foot of every page for its own route and a link in the rail? | Yes. |
| Should B2 (the table and the forms filter) move ahead? | Yes, right after T1. |

The day/night toggle (T1) and the graph look in section 2 are the owner's own words of 21 Dec 2026, passed on by the operator session.
