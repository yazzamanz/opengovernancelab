---
title: "Persona workbenches: from one issue to a text the reader can paste"
type: design
date: 2026-12-22
status: proposed
source: "the owner's order of 22 Dec 2026 (a workbench per persona that ends in a text for the reader's own system); the requirements in core/ontology/lab/persona_workbenches/workbenches.json; the portal source and deploy preview 413 (#kommune/4032) looked at in a scripted browser at 1440 and 375 px, day and night, on 22 Dec 2026; published guidance listed in section 7. Written by a UI session (AI). No interviews and no user test."
related:
  issues: [160, 161, 162, 163, 164, 166, 307, 409]
  prs: [413]
---

# Persona workbenches: from one issue to a text the reader can paste

Changing the layout or the design of what is built? Start with [Rebuilding the workbenches](../notes/2026-12-28-rebuilding-the-workbenches.md).

`workbenches.json` says **what** a workbench must do (W-01 to W-14). This note says **how**. The first to build is the kommuneleder's. Nothing here has been tried on a user. Requirements this design finds unclear are listed at the end of section 6.

Words used below: the *matter* is the one decision the reader works on; the *text* is what is copied; the *preview* is the text as shown on the page.

## 1. The pattern in short

One page, four steps in reading order, and one text that is built while the reader works. The reader can start anywhere, skip anything and copy at any time. The text says what was skipped.

At 1440 px (content about 1336 px wide):

```text
+----------------------------------------------------------------------------------+
| header (sticky, as today)                                                        |
+----------------------------------------------------------------------------------+
| < Tilbake til {kommune}                                                          |
| Arbeidsbenk · {kommune}                                                          |
| Sak foreslått av KI   (the decision and Når: stand in the KI block under 1)      |
| [1 Saken] [2 Analysen] [3 Alternativene] [4 Teksten]                             |
|                                                    |                             |
| 1 Saken                                            | 4 Teksten        (sticky)   |
| + - KI · model, date · Ikke validert - - +         | Innstillingen er ikke       |
| ' (Analyse fra KI) why it matters        '         | fylt ut.                    |
| + - - - - - - - - - - - - - - - - - - - -+         | [Kopier teksten]            |
| 2 Analysen                                         | {status}                    |
|   Fakta · Kostnad og innbyggere · Mulige plikter   | +-------------------------+ |
| 3 Alternativene                                    | | Saksframlegg (utkast)   | |
|   Fortsette som i dag        [x] Ta med            | | Saken gjelder           | |
|   Vårt eget alternativ       (fields)              | | Analyse fra KI: ... [1] | |
| + - KI · model, date · Ikke validert - - +         | | ...                     | |
| ' proposal / For / Mot       [x] Ta med  '         | | Kilder                  | |
| + - - - - - - - - - - - - - - - - - - - -+         | | [1] ...                 | |
|   Hva anbefaler dere?  ( ) ( ) ( )                 | +-------------------------+ |
|                                                    | Slett utkastet              |
+----------------------------------------------------------------------------------+
```

At 375 px: one column, nothing sticky, the text last and at its full height.

```text
+---------------------------+
| < Tilbake til {kommune}   |
| Sak foreslått av KI       |
| [step row, wraps]         |
| 1 Saken     (KI block)    |
| 2 Analysen                |
| 3 Alternativene           |
| 4 Teksten                 |
|   what is missing         |
|   [Kopier teksten       ] |
|   {status}, whole text    |
|   Slett utkastet          |
+---------------------------+
```

## 2. Design decisions

Numbers in braces, such as {S1}, point to the source list in section 7. "Judgement" means this session's own, with no source behind it.

| # | Decision | Why | Rejected |
|---|---|---|---|
| D1 | **One page, not a wizard.** Four headed steps, all open. | NN/g: staged disclosure is a problem when steps depend on each other and the user must go back and forth {S1}. Here a fact changes an alternative and both change the text. GOV.UK's one-question-per-page is a starting point for public forms, and it names internal services with repeated tasks as a case for grouping {S2}. | A wizard: hides the facts while the reader weighs alternatives. A task list page: GOV.UK keeps it for long transactions over several sessions {S3}. |
| D2 | **The step row is a way to move, not progress.** No ticks, no percent. | No step is required, so "done" would be a claim the page cannot back (judgement). | "2 av 4 fullført". |
| D3 | **Wide: the preview stands to the right and stays in view, with its own scroll.** It moves itself to the part that just changed. | The reader sees what a tick does to the text (judgement, from {S1}). | Preview only at the end: the link between choice and text is lost. A pop-up: covers the facts. |
| D4 | **Narrow: the preview is step 4, at full height. No sticky copy button.** | A button that is always there invites copying a text nobody has seen, against W-05. It also takes height and can cover the focused field {S4}. | A bar at the bottom with "Kopier". |
| D5 | **Each kind of statement has its label in words, first in the statement.** On the page: today's `ki-kind` tag with a solid, dashed or dotted border. In the text: the same words, a colon, then the statement. | Same words in both places, so the reader learns them once. A colon survives every paste. Square brackets are kept for source numbers only. | Colour or icons alone. `[Fakta]` in brackets: mixes with `[1]`. Footnotes that explain the labels. |
| D6 | **Six labels:** "Fakta", "Gjengitt av KI fra kilden", "Regnestykke fra Forvaltningstvilling Norge", "Mulig plikt, ikke validert", "Analyse fra KI", "Forslag fra KI". A seventh, "Vår tekst", marks the reader's own. | A fact with `from: "source"` in the brief is an outside page as AI retold it, and CONTRACT.md says the gate does not check that the page says so. Calling it plain "Fakta" promises too much. | Three labels, as in the brief today. |
| D7 | **On the page a source is a link in words** ("Kilde: SSB, tabell 14746"). **Numbers exist only in the text,** given in order of first use. | What the reader ticks changes the numbering. Numbers that jump on the page, or gaps in the list, would look like errors (judgement). W-06 wants no unused row. | One fixed numbering for everything on the page. |
| D8 | **The reader's own thought comes before AI's proposals.** Order: "Fortsette som i dag", "Vårt eget alternativ", then the KI block. AI's proposals are visible, not locked. | People who had to think before or while using AI relied on it less when it was wrong, but liked those designs least {S5}. This is the mild form: order, not a lock. Whether the mild form works is not known. | Locking the proposals until the reader has written something: strongest effect, but one more hurdle for a busy reader and it stops a reader with nothing to add. |
| D9 | **Nothing is recommended beforehand, and no alternative is singled out.** Same card, same size. "Rekkefølgen er ikke en rangering." No numbers on the alternatives. | Defaults steer choices, more so when seen as advice {S6}. | A "beste valg" mark; the first radio chosen; numbered alternatives. |
| D10 | **All alternatives are ticked "Ta med i teksten" at the start,** the no-change one too. | Leaving in is not recommending, and all start alike. KS found that two of three political case papers do not discuss alternatives {S7}; leaving some out should be an act. The cost: AI text goes into the case unless the reader takes it out. Its label goes with it. | All unticked: the default text would lack alternatives (WB-K1). Only some ticked: a ranking. |
| D11 | **AI can be dismissed in one act per block:** untick a proposal, or untick "Ta med analysen fra KI". | "Support efficient dismissal" {S8}. | Editing AI's words on the page: then nobody can tell whose they are. The reader edits after pasting. |
| D12 | **Possible duties start unticked, and the page and the text always say how many were left out.** Zero ticked gives a sentence too, never an empty part. | A short list looks complete. The count and the reservation are what stop that. "The mere presence of sources can make users trust AI outputs more" {S9}, so sources alone do not do it. | All ticked: dozens of rows nobody has read. Leaving the heading out when nothing is ticked. |
| D13 | **"Ikke validert" as a tag stands once per block:** in the head of each KI block and in the head of the duty list. In the text: once at the top for all AI text, and on every duty. | A mark on every line stops being read (judgement). A duty is the statement most likely to be lifted out alone, and WB-K2 asks for it there. The words "fra KI" stay on every AI statement. | The amber tag on each row. One mark at the top of the page only. |
| D14 | **The button says "Kopier teksten", before and after.** The result stands beside it in a status line. | Name what is copied, confirm only when the copy has happened, say it in a live region {S10}. A label that changes under the finger is read twice or missed (judgement). | "Kopiert!" as the button's new name. An icon alone. |
| D15 | **Missing parts are said above the button and never block it.** | An unfinished draft is a fair thing to copy; W-04 wants the gap said in the text. | A disabled button. A dialog "Er du sikker?". |
| D16 | **Clipboard refused:** the status says so and today's text box from `share.js` opens with the text selected. | Do not fail silently, give a manual way {S10}. | A browser alert. |
| D17 | **"Slett utkastet" deletes at once and offers "Angre".** The undo copy is held in memory only. | W-10 wants one button. Undo protects against a slip without a dialog. On a shared machine the words are gone from storage right away. | A confirmation dialog. |
| D18 | **Sticky parts:** today's header and, from 80 rem wide and 40 rem high, the preview column. Nothing else. | WCAG 2.2, 2.4.11: a focused control must not be wholly hidden, and sticky headers and footers are the usual cause {S4}. The header already has `scroll-padding-top: 8rem`. | A sticky step row. |

## 3. Component spec: the kommuneleder

### 3.1 Choosing the matter: `#arbeidsbenk/<kommune code>`

1. Link `Tilbake til {kommune}` to `#kommune/<code>`; `p.overline` `Arbeidsbenk · {kommune}`; `h1.small` `Hva vil du lage en sak om?`; `p.lead`: `Velg én sak. Du får fakta, alternativer og en tekst du kan lime inn i saksbehandlingssystemet.`
2. If the browser holds drafts for this kommune: `h2.small` `Utkast i denne nettleseren`, `ul.list` with the title as a link and `Sist endret {dato}`.
3. With a brief: `h2.small` `Dette må dere ta stilling til`, inside the shared KI block (`kiBlock("proposal", …)` in `ki.js`). `ul.list` of links, each the decision's title, with its `when` under. The order is the brief's.
   Without a brief: `p.note` `Det finnes ingen KI-tekst vi kan vise om {kommune}. Du kan lage en sak med tallene for et tjenesteområde.`
4. `h2.small` `Lag en sak om et tjenesteområde`: `ul.list` of links, one per area of a kommune, in the build's order.

On the kommune page each open decision gets a link last in its fold, class `open`: `Lag en sak av dette`. That gives WB-K1 in four actions: open the decision, `Lag en sak av dette`, choose the area, copy.

No code in the address: use the reader's own kommune if one is remembered, else show the kommune page's field for choosing. An unknown code or matter: `h1` `Fant ikke saken`, `Saken finnes ikke i oppsummeringen lenger, eller adressen er feil.`, a link to the list, and any draft stored under that address so the reader's words can still be copied.

### 3.2 The workbench: `#arbeidsbenk/<kommune code>/<matter>`

**A decision sheet as the matter** (issue #584). When `<matter>` is the id of a decision sheet for that kommune, the workbench takes the question, the facts, the alternatives and what nobody has assessed from the sheet, word for word, and links back to the comparison on `#decision/<id>`. That page has "Lag saken", which leads here. Every statement of the sheet is labelled as AI's, also where it retells a source or stands round a figure ("Tall fra SSB, gjengitt av KI", "Regnestykke fra Forvaltningstvilling Norge, gjengitt av KI"); on the page those figures stand in AI's own frame. The source's own words follow it where the sheet has them.

DOM order is reading order at every width. The grid only places the last section to the right.

```text
p > a                              Tilbake til {kommune}
p.overline                         Arbeidsbenk · {kommune}
h1.small                           Sak foreslått av KI   (from an area: the question)
div.tabs.wb-steps[role=group]      four buttons
div.wb
  div.wb-work
    section#wb-saken               h2 "1. Saken"
    section#wb-analysen            h2 "2. Analysen"
    section#wb-alternativene       h2 "3. Alternativene"
  section#wb-teksten.wb-text       h2 "4. Teksten"
```

The page does not get the "Ta med videre" box: two copy buttons with different content would confuse. Leave `arbeidsbenk` out of `takeAway`, and add it to `MENU_OF` and `AREA_OF` under `kommune`.

**Step row.** Buttons, not links: an address with `#` would change the route. `aria-label` on the group: `Gå til en del av saken`. A press scrolls to the section and moves focus to its `h2` (`tabindex="-1"`).

**1. Saken**

- From a decision: the shared KI block, `kiBlock("description", …)`: head `Skrevet av KI`, model and date, `notReviewed()`, and the same again in the foot. The decision's title (`h3`) and `Når:` stand first inside it, since AI proposed both (QA's review of `3ca9513`). Under it two fields, `Egen tittel på saken` and `Egen frist`, which take their place in the text. Body: tag, the `why` text, sources.
- Older than 90 days: the same `p.note` as in `brief.js`, also in the text.
- Field `Hvilket tjenesteområde gjelder saken?`, a `select`: `Velg område`, the areas, `Ingen av disse`. Needed because a decision in the brief does not name its area. When the brief gets such a field, the choice is filled in and can be changed.
- From an area (no AI text): `h1` is `Hva skal {kommune} gjøre med {område}?`. `Når:` reads `ikke fylt ut`. Two fields: `Hva skal avgjøres?` (text) and `Når må det avgjøres?` (text). They fill the text's title and date; the `h1` stays.

**2. Analysen**

- `h3` `Tall saken bygger på`: `ul.wb-facts`, the build's own figures and sums named by the `why` and by the proposals, each once. Tag, statement, source link. Over five: the rest in `details.more`.
- What AI has retold from other pages, in the shared KI block (`kiBlock("summary", …)`) with the head `Oppsummert av KI`, the model, the date and `Ikke validert`. Each statement in it has the label `Gjengitt av KI fra kilden`. It never stands under a heading or a label that begins with `Fakta` (QA's review of PR #475).
- `h3` `Kostnad og innbyggere`: for the chosen area. One `Fakta` row for net cost with year; one per age group with today and 2040; one `Regnestykke fra Forvaltningstvilling Norge` for the change with the same amount per resident, followed by `Dette er ikke en budsjettprognose. Priser, lønn og kommunens egne valg er holdt uendret.`
  No area: `Velg et tjenesteområde under «Saken» for å se kostnad, innbyggere og mulige plikter.`
  No figure: `SSB har ikke et samlet tall for {område} i {kommune}.` Never `0` and never a dash alone.
- With a brief: checkbox `Ta med analysen fra KI i teksten`, ticked. It governs the `why` statement.
- `h3` `Mulige plikter` + `notReviewed()`:
  - `p`: `Et program har funnet {m} paragrafer i {lover} som kan legge en plikt på kommunen. Det tar feil, og det finner ikke alle. Forskrifter er ikke med. Kryss av for dem som betyr noe for saken.`
  - `label` `Finn en mulig plikt`, `input[type=search]`, hint `Søk etter et ord, for eksempel «dagtilbud» eller «plan»`.
  - `p[role=status]`: `{k} treff. Du har valgt {n} av {m}.`
  - `fieldset.wb-duties`, `legend` `Mulige plikter i lovene bak {område}`. One checkbox per section. Label: law's short name, `§`, heading. Under it, tied with `aria-describedby`, the sentence in «» and the source link. Ticked rows stay first and stay visible when the search changes, under the words `Valgt`. A row does not jump while it has focus; rows are ordered again at the next search.
  - Ten rows, then a button `Vis alle {m}`. No hits: `Ingen treff på «{ord}». Det betyr ikke at det ikke finnes en plikt.`

**3. Alternativene**

`p`: `Alle er med i teksten til du tar dem ut. Rekkefølgen er ikke en rangering.`

Each alternative is an `article.wb-alt` with an `h3` and, last, a checkbox `Ta med i teksten` (`aria-label` `Ta med «{tittel}» i teksten`).

1. `Fortsette som i dag`. Shows the arithmetic row for the area again, or `Vi har ikke tall for dette.` Two fields under `Vår tekst`: `Hva taler for?` and `Hva taler mot?`
2. `Vårt eget alternativ`. Three fields under `Vår tekst`: `Hva vil dere gjøre?`, `Hva taler for?`, `Hva taler mot?` No checkbox: it is in the text when the first field has words.
3. The shared KI block, `kiBlock("proposal", …)`: head `Forslag fra KI`, model, date, `notReviewed()`. One `article` per option: field in words (`Bolig`), `h3` title, `For:`, `Mot:`, sources.
   Without a brief the block is not drawn. In its place, `p.note`: `KI har ikke skrevet alternativer for denne saken. Beskriv gjerne minst ett eget.`

Fewer than two alternatives in the text: `p.note` `Teksten har bare ett alternativ. De som skal avgjøre saken, bør ha noe å velge mellom.`

Then `fieldset.wb-choice`, `legend` `Hva anbefaler dere?`: one radio per alternative that is in the text, none chosen. A radio cannot be undone, so a button `Fjern valget` shows once one is chosen. Field `Hvorfor?` (textarea). If the chosen alternative is taken out of the text, the choice is cleared and the status says `Anbefalingen er fjernet fordi alternativet ikke er med lenger.`

**4. Teksten**

In this order: what is missing, the button, the status, the box for copying by hand, the preview, the draft line.

- `ul.wb-missing` when it applies: `Innstillingen er ikke fylt ut.` / `Ingen mulige plikter er valgt.` / `Tjenesteområde er ikke valgt.` / `Frist er ikke fylt ut.` / `Når saken bør avgjøres, er et forslag fra KI. Dere har ikke skrevet en egen frist.`
- A title AI proposed has `(forslag fra KI)` after it wherever it stands outside the KI block: the text's title, its alternatives and recommendation, the choices under `Hva anbefaler dere?`, and the list of drafts.
- `button.primary` `Kopier teksten`
- `p[role=status]`, empty at first:
  - copied: `Kopiert, {n} tegn. Lim inn i saksbehandlingssystemet. Merking og kilder er med.`
  - changed after copying (once): `Teksten er endret etter at du kopierte. Kopier på nytt.`
  - refused: `Nettleseren ville ikke kopiere. Teksten står i boksen under: merk den og kopier selv.`
- `textarea[readonly][hidden]`, `aria-label="Teksten som skulle kopieres"`, as in `share.js`. When it opens it gets focus and its text is selected.
- `div.wb-preview`, `role="region"`, `aria-label="Teksten slik den blir kopiert"`, `tabindex="0"` where it scrolls. Its title is an `h3`, its parts `h4`. It is **not** a live region: it changes on every key press.
- `p.soft`: `Det du skriver, lagres bare i denne nettleseren. Andre som bruker samme nettleser, kan se det. Skriv ikke navn på privatpersoner eller noe som er taushetsbelagt.`
- `button` `Slett utkastet`. After: status `Utkastet er slettet.` and a button `Angre` right after it. Focus stays on `Slett utkastet`, which is then `aria-disabled="true"`, not `disabled`, so focus is not lost. `Angre` goes away when the reader writes something new or leaves.

### 3.3 One model, three outputs

Build the text once as a list of blocks (`{ level | null, label | null, text, refs[] }`), and draw the preview, the plain text and the rich text from that list. Do not read the text back out of the page with `asText`. That is what makes W-05 and W-07 hold by construction. `toClipboard(text, html)` is used as it is.

### 3.4 The draft in the browser

- Key: `lovgraf.arbeidsbenk.<code>.<matter>`, a JSON object with a version, the time, the decision's title, the brief's `written_on`, the reader's fields, the ticks and the choice. Save 300 ms after the last key press and when the page is hidden. No facts and no AI text are stored: they come from the build.
- **The matter needs a stable id.** Decisions in the brief have none today; a place in the list would tie a draft to the wrong matter when the brief is rewritten. Add an `id` per decision. Until then use the place in the list and compare the stored title.
- Title or `written_on` differs: `p.note` `KI-oppsummeringen er skrevet på nytt siden sist. Det du skrev, er beholdt. Se over valgene dine.` Drop ticks and a choice that point to something that is gone.
- `keep.set` swallows errors. Check that the value can be read from `localStorage` after the first save. If not: `Nettleseren lagrer ikke utkastet. Kopier teksten før du lukker siden.`

### 3.5 Layout and look

No new colour token. New rules carry the prefix `wb-`; everything else is reused.

| Part | Rule |
|---|---|
| `.wb` | `display:grid; gap:32px 48px`. From `80rem`: `grid-template-columns: minmax(0,1fr) minmax(0,min(44%,44rem)); align-items:start` |
| `.wb-text` | From `80rem` and `min-height:40rem`: `position:sticky; top:8rem; max-height:calc(100vh - 9rem); display:flex; flex-direction:column` |
| `.wb-preview` | `background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px 20px; overflow-wrap:anywhere; font-size:.95rem`. `overflow:auto; min-height:12rem` only where `.wb-text` is sticky |
| `.wb-work > section` | `margin:0 0 44px`; `h2` 1.6rem, `h3` 1.15rem |
| `.wb .ki` | the shared block with `margin:12px 0`; an `h2` inside has the class `small`, since `.ki h2` is set at headline size |
| `.wb-alt` | `padding:16px 0; border-top:1px solid var(--line)`. The same outside and inside the KI block |
| Tags | `ki-fakta` solid, `ki-analyse` dashed, `ki-forslag` dotted, as today. `wb-regnestykke`: `border:3px double var(--soft)`. `wb-egen` ("Vår tekst"): `border:2px solid var(--ink)`. All `white-space:normal` so long labels wrap at 375 px |
| Fields | `width:100%; max-width:40rem`; label above, always visible, no placeholder in place of a label |
| Checkboxes, radios | 22 px with `accent-color:var(--accent)`, in a label at least 44 px high |
| Copy button | full width under `40rem` |

`.tag` and `.ki` rules that depend on `.ki .ki-kind` must also work outside `.ki`, since facts stand outside the block here. The dashed block means "AI wrote this" and nothing else, so facts and the reader's fields never go inside it.

Under `80rem` everything is one column. Print: hide the work column and the controls, show the preview at full height.

### 3.6 Keyboard and screen reader

- Tab order is DOM order; the step row is the short way to the text. After a change of route, focus goes as on every other page. No other action moves focus, except the step buttons and the box for copying by hand.
- The preview's own scroll to the changed part sets `scrollTop` on the preview only, never `scrollIntoView`, and does nothing while focus or a text selection is inside it. With reduced motion it jumps.
- Status lines speak on: copying, deletion, undo, search hits, a cleared choice. Not on saving and not on each key.
- Labels are text inside the statement, so a screen reader says "Analyse fra KI" before the sentence.

## 4. The copied text

Plain text. Words in braces are filled in; no figure here is real. A line whose content is missing is replaced by its "missing" sentence, never dropped.

```text
SAKSFRAMLEGG (UTKAST)
{Hva skal avgjøres?}
{Kommune}. Laget {dato} med Forvaltningstvilling Norge, et privat initiativ.
Tekst merket «fra KI» er skrevet av {modell og versjon}, {dato}. Ingen fagperson har validert den. Kontroller kildene før saken sendes videre.

SAKEN GJELDER
Forslag fra KI, når saken bør avgjøres: {når} [1]   (or, where the reader has written one: Vår tekst, frist: {frist})
Analyse fra KI: {hvorfor det må avgjøres} [1] [2]

BAKGRUNN
Fakta: {utsagn} [1]
Gjengitt av KI fra kilden: {utsagn} [2]

LOVKRAV
Mulig plikt, ikke validert: {lov} § {nummer} {overskrift}. «{setningen i loven}» [3]
Valgt er {n} av {m} paragrafer et program har funnet i {lover}. Listen er ikke komplett. Programmet finner ikke alle plikter, og forskrifter er ikke med. Teksten viser ikke om kommunen følger loven.

ALTERNATIVER
Rekkefølgen er ikke en rangering.

Fortsette som i dag
Regnestykke fra Forvaltningstvilling Norge: Med samme beløp per innbygger som i dag endrer utgiften seg med {beløp} fra {år} til 2040. Dette er ikke en budsjettprognose. [4] [5]
Vår tekst, for: {tekst}
Vår tekst, mot: {tekst}

Vårt eget alternativ: {tittel}
Vår tekst, for: {tekst}
Vår tekst, mot: {tekst}

{Tittel på forslaget}
Forslag fra KI ({fag}), for: {tekst} [6]
Forslag fra KI ({fag}), mot: {tekst} [6]

ØKONOMI
Fakta: Netto utgift til {område} i {år}: {beløp} [4]
Fakta: Innbyggere {aldersgruppe}: {tall} i {år}, {tall} i 2040 i SSBs hovedalternativ [5]
Hva det koster å gjøre bare det loven krever, finnes det ikke tall for i dataene.

INNSTILLING
Vår tekst: Vi anbefaler «{tittel}».
Vår tekst: {hvorfor}

USIKKERHET
Forslagene fra KI er ikke validert av en fagperson.
Framskrivingen er usikker, mest for små kommuner.

KILDER
[1] {Utgiver}: {tittel}. {https-adresse}. Lest {dato}.
[2] ...
```

Sentences for what is missing:

| Where | Sentence |
|---|---|
| Deadline; area not chosen | `Frist: ikke fylt ut.` and `Tjenesteområde er ikke valgt, så kostnad og innbyggere er ikke med.` |
| No figure | `SSB har ikke et samlet tall for {område} i {kommune}.` |
| No duty ticked | `Ingen av de {m} mulige pliktene er valgt. Det betyr ikke at ingen av dem gjelder.` followed by the reservation. Where there is one: `Den ene mulige plikten …, er ikke valgt. Det betyr ikke at den ikke gjelder.` |
| For or against on "Fortsette som i dag" and the own one | `Vår tekst, for: ikke fylt ut.` |
| No AI text | `Det er ikke skrevet alternativer fra KI for denne saken.` The line on AI at the top, and all AI labels, are left out |
| Recommendation | `Innstillingen er ikke fylt ut. Den som legger fram saken, må skrive den.` |

Rules:

- **References:** numbered by first use. The same address and title is one source. A figure from the build uses the publisher's address and the build's date for that source. Where the build holds no such date, the row says `Dato for lesing er ikke i dataene.`
- **The reader's own statements have no number;** their label is their source. **Headings are in capitals,** since a case system may drop everything else.
- **Rich version:** the same words in the same order. It adds `h2` for the title and `h3` for the parts, `h4` for each alternative, `strong` around the label, and links on the addresses, which are also written out. Headings keep the same letters, capitals included. No class, style, colour, table or `ol`: automatic list numbers can be lost or restarted when pasted, so `[1]` is typed text. The reader's words are put in as text, never as markup.

The order follows `workbenches.json`. One kommune's guide asks for facts kept clearly apart from the case worker's own assessment, alternatives weighed against each other, and a conclusion with a proposal for decision {S11}. The labels do the first, and "Hvorfor?" gives the reader a place for the last. Templates differ between kommuner; this is one order, not a standard.

## 5. The same pattern for the other six

What stays: the decision first, the four steps, the labels, the no-change alternative, the preview, the copy part, the draft in the browser. Every alternative without AI or reviewed text shows as missing, as in 3.2.

| Persona | Opens with | Analysis | Alternatives control | The text | Where the pattern bends |
|---|---|---|---|---|---|
| **Utreder** (#161) | The section to change, and `Hva skal endringen føre til?` in the reader's words | Counts first: regulations under it, references, services, cost with spread, forms, EEA law. Each count opens its list; `Ta med` per list | Cards by type: ingen endring, veiledning, penger, avtale, smalere regel | `Konsekvenskapittel` with the six questions of utredningsinstruksen as headings {S12} | Many parts are open on purpose: `Må fylles ut av dere: {hva}`. The no-change card is the baseline the rest is measured against. Built, see 5.2 |
| **Høringsinstans** (#162) | One consultation: who asks, and the deadline or `Kilden oppgir ikke fristen` | The sections the reader says it concerns, picked with the duty search, and their own kommune's figures | Two questions, not one: `Vil dere svare?` (alone, with others, no) and `Hva mener dere?` (support, support with changes, oppose) | `Høringssvar (utkast)`: own view first, then facts, then changes asked for | Choosing not to answer ends in a short note for the file, not an answer. AI never writes the view |
| **Stortingsrådgiver** (#163) | One section or law decision and where in Stortinget it stands | A dated timeline, newest first, with the decision behind each change; votes as Stortinget gives them | Ask, ask for an assessment, propose a change, support | `Bakgrunnsnotat` on about one page, with questions | Length is the main limit, so facts are ticked in, not out. No party is named as the one who should act. Built, see 5.7 |
| **Næringsrådgiver** (#163) | One changed section that a form rests on, with the date | Forms, who must report as the register says, how often, what changed | Warn now, wait for the date, ask the agency | `Kundevarsel (utkast)`: hva er endret, hvem gjelder det, hva bør du gjøre, kilder | The reader at the other end is a client: short sentences, AI label written out in full. No client list is asked for. Built, see 5.8 |
| **Kommunejurist** (#163) | One law: `{n} av {m} er ikke sett på` | One duty at a time beside the law's own text | Per duty, four radios: `Er en plikt`, `Er ikke en plikt`, `Gjelder ikke oss`, `Må sees nærmere på`. None chosen | `Pliktoversikt` as a table: section, sentence, verdict, date, address; then what is left | **Bends most.** See below, and 5.9 as built |
| **Skjemaeier** (#163) | One form: `Oppgitt hjemmel finnes ikke i dataene` or `er endret {dato}` | The basis as stated beside what the data holds; other forms on the same section; hours as the source gives them | Correct the basis, ask once with another agency, simplify, end the form | `Endringsmelding` for one form | Built, see 5.1. One form at a time. Never say the form lacks a basis |

**The kommunejurist works through a list, not one matter.** Steps 2 and 3 become one: a list to the left, the chosen duty with the law's text to the right, `Forrige` and `Neste` under it. Under 80 rem the list folds and one duty shows at a time. A choice does not move on by itself, since that takes away the chance to check it. The order is the law's own. The count is of rows looked at, `{n} av {m} sett på`, never a share of duties met. The text has to be a table: the rich version holds a `table`, the plain one tabs between cells so it lands in a spreadsheet, and D14 to D17 hold as they are. The label is `Vurdert av oss {dato}`; everything else reads `Ikke vurdert`. The list ends with what share of duties the program was measured to find.

**The høringsinstans as built** (`site/portal/src/workbench_hearing.js`). It opens from "Lag et svar" on the list of consultations, `#horinger`, which has the deadlines. Two things differ from the table above. The possible duties come from the service area the reader picks and from the laws the consultation names, not from a section search. There is a fourth view, comments without taking a side. No AI text is written: the consultation paper itself is not read, so what speaks for and against is the reader's own to write, and the page says so. The text is one that can be sent (issue #1024): an empty field, a chapter without figures and a list where no duty is ticked are left out of it. What is missing, what to check before sending, and a link to the consultation's own page, where the way to answer stands, are on the page by the copy button. This is an exception to W-04 and W-09, which otherwise ask that the copied text also says what is missing.

Build order: høringsinstans second, skjemaeier third, utreder fourth, stortingsrådgiver fifth, næringsrådgiver sixth, folkevalgt seventh, kommunejurist eighth and departementsleder ninth (all built).

### 5.1 The skjemaeier's workbench, as built (23 Dec 2026)

- **Addresses.** `#arbeidsbenk/skjema` asks for the agency and remembers it in the browser. `#arbeidsbenk/skjema/etat-<organisasjonsnummer>` is the way straight to one agency. `#arbeidsbenk/skjema/<form>` is one form. The role's start on the front page, the list of forms with a basis that is not in the data, and each form's own page lead here.
- **The list** has the agency's forms by name: first those with a stated basis that is not in the data, with the count of all beside it, and the rest folded.
- **1. Saken** has the matter in one sentence (how many bases, how many not in the data, and which), then the register's own words of the form.
- **The time the form takes** stands in the matter and beside "Forenkle skjemaet": the body's own estimates as facts, and the hours of a year as the project's sum of them. Where the register has none, the page and the text say so.
- **2. Analysen** has each basis as stated, what the data holds of each, whether the last change of the law names the section, and other forms with the same basis. Those of another owner are named, since they are the ones to ask with.
- **3. Alternativene** are the same five for every form, and the reader's own. AI has written nothing, and the page says so. What speaks for and against is the reader's. Under "Rette hjemmelen" the reader finds the law or regulation of today by its name and picks it; the page does not guess which one has taken the place of the old.
- **An eighth label, `Funnet av et program`,** is for what the program found when it held the register against the law data. It is neither the source's word nor AI's. It has the look of `Regnestykke fra Forvaltningstvilling Norge`, the project's other label. It was first called `Kontroll fra Forvaltningstvilling Norge`, which could be read as "verified" (QA on PR #555).
- **A basis is looked up by the act the register leads to, never by its name.** The text cites that act ("Registeret viser til lov 3.6.1994 nr. 15"), since an act of today often has the same name as the one it took the place of. Where the register's link has a date and no number, or could not be read, the page says that we do not know whether the basis is in the data.
- **4. Teksten** is an `ENDRINGSMELDING FOR ET SKJEMA (UTKAST)`. It ends with what only the form's owner can confirm.

### 5.2 The utreder's workbench, as built (24 Dec 2026)

- **Addresses.** `#arbeidsbenk/paragraf` finds a section by its citation, lists the drafts in the browser, and offers the sections that also have the kommuner's accounts. `#arbeidsbenk/paragraf/<section>` is one section. The role's start on the front page, the section's own page and the lab lead here. The code is `site/portal/src/workbench_section.js`.
- **1. Saken** opens with the section, how many regulations and places rest on it, and what the kommuner spend. The reader writes the problem and the goal. The text of a new rule is never asked for.
- **2. Analysen** is eleven lists, each folded behind its count: regulations, references, forms, services, cost, requirements in circulars, guidance, possible duties, EU acts, recommendations from Stortinget, and court decisions. `Ta med` takes a list out of the text, and the text then says which ones are out. A list the build lacks says "Ukjent", never 0.
- **What AI has read** (services tied to the section, requirements in circulars) stands in AI's frame, one frame for each model and day.
- **Cost** is the sum for the kommuner with accounts, and the span that half of them lie in, per resident of the age group. The page and the text say that the figure is for the service area and not for the section, and that nobody has validated the tie.
- **3. Alternativene** are no change, changing the rule, guidance, money, an agreement, a narrower rule, and the reader's own. What speaks for and against is written by AI (`/v1/change-alternatives`), with its sources, model and day. It is the same for every section and written for rules that bind kommuner; the page and the text say so. Beside it, under `Om denne paragrafen`, stands what the data holds of this one. For the fifty most cited sections AI has written what two of the alternatives could be there (`/v1/sections/{id}/change-alternatives`, #202). They stand in place of the general words, and the page says which are for this section. When a later law with the same name is made and not in force, the first step says so, before the reader proposes a change in the law of today.
- **4. Teksten** is a `KONSEKVENSKAPITTEL (UTKAST)` with the six questions of utredningsinstruksen punkt 2-1 as headings. What only the reader knows says `Må fylles ut av dere: …`. It ends with what is not in the data.
- **Without AI's text** the workbench works, and asks the reader for the reasons.

**Open:** text for the alternatives that is written for the section at hand, or reviewed (#202); what a new rule adds to the sum of requirements (#216).

### 5.6 Alternatives that change the work (24 Dec 2026)

- **The owner's words:** "It's better to show the facts of what will happen and frame it in clear language to drive changes." And: "We need smarter, transformative ideas once the challenge is clear."
- **Moving money between budgets may be proposed.** On 24 December this was ruled out, and the build refused such a text. The owner took that back on 25 December: "I am not saying you cant propose moving money between budgets when that is logically and makes sense. Please remove my “no” to that." It is one alternative among several, with what speaks for and against, and people decide.
- **The AI summaries** of the six kommuner state the challenge and propose ways to give the same service to more people.
- **`Andre måter å gjøre det på`** stands under the alternatives in every kommune's case, also where there is no AI summary. An idea is digital help, AI in the service, a small tool the kommune makes itself, a simpler way to work, other tasks and skills, doing it with others, or prevention. Each has for and against, who has done it with the page that says so, whether it was measured, and what the law says.
- **None is in the text beforehand.** There can be many, and the reader takes in those they want to look at. One that is taken in can also be recommended.
- **Before a service is chosen** the page shows the ideas for the services the case's own figures are about, and says which. Those for the service stand before those every service can use.
- **The decision sheets:** Ålesund's sheet now asks how the people who give care can reach more, with four ways to do it.

### 5.7 The stortingsrådgiver's workbench, as built (24 Dec 2026)

- **Addresses.** `#arbeidsbenk/stortinget` finds a section by its citation, lists the drafts in the browser, and offers the sections with the newest changes. `#arbeidsbenk/stortinget/<section>` is one section. The role's start on the front page, the section's own page and a law decision's page lead here. The code is `site/portal/src/workbench_storting.js`; what it gathers about the section, and the cards, are those of 5.2.
- **It starts from a section, not from a law decision.** A decision often changes many laws, and the data does not say what it did to each. The votes and the case behind a change are shown with the section.
- **2. Analysen** opens with what has changed the section, newest first, each with the proposal, the recommendation and Stortinget's decision, as Lovdata gives them. An act the note names only as a reference or as setting a date is not told as a change. Then come the case and the votes with Stortinget's own counts, for the sessions that are read, and the lists of 5.2.
- **Length.** The note has the three newest changes and the counts. The page tells how many words it has, about 460 to 640 in the sections we tried, which is a little over one page. `Ta med alt` takes a list in whole.
- **3. Alternativene** are to ask the minister, ask for an assessment, propose a change, keep the rule, and the reader's own. No party is named.
- **Spørsmål til statsråden** stand each beside what the data does not say of the section (`Dette sier ikke dataene`). A question about differences between kommuner, duties, regulations or guidance comes only where the section gives ground for it. AI has written the questions; none is picked beforehand, and one that is picked stands in the note with the reason for asking.
- **4. Teksten** is a `BAKGRUNNSNOTAT (UTKAST)`. It ends with what is not in the data: the whole text of the propositions, votes per party, and whether a proposal lies in Stortinget now.

**Open:** questions and reasons written for the section at hand, or reviewed; what each change did (#151).

### 5.8 The næringsrådgiver's workbench, as built (24 Dec 2026)

- **Addresses.** `#arbeidsbenk/naering` lists the changed sections a reporting form rests on, and finds any other section by its citation. `#arbeidsbenk/naering/<section>` is one of them. The role's start on the front page and the list of changed sections lead here. The code is `site/portal/src/workbench_notice.js`.
- **The day is the section's own.** The head of a law gives one day for its last change, but parts of an act often take effect on other days. On 24 Dec 2026 the head of finansforetaksloven gave 1 August 2026, while the note under § 3-1 gave 1 January 2027. The page therefore reads the day from the note under the section, quotes the note's words beside it, and keeps apart a day to come, no day set, and a change that applies already. Where the note has no day, the page says so and gives the law's as the law's.
- **2. Analysen** has the act, and the forms with whom the register says they are for, how often they are sent and what the agency says they take. A long description in the register is not cut; the text says that it stands at the source. The page asks for no client's name.
- **3. Alternativene** are to warn now, wait, ask the agency first, propose that a form is simplified, and the reader's own. The choice decides the text and which fields are shown. Why the reader chose stays on the page and is not copied, since the text goes to a client.
- **4. Teksten** is a `KUNDEVARSEL (UTKAST)` of about 200 words for a section with one form. Nothing in it is written by AI. It has the source's facts and the reader's own words on what is changed and what to do, and says that it does not tell what the client's duty is. A reader who chooses to ask or to propose gets a letter to the agency instead, where a question from AI is marked as that.

**Open:** what each change was (#151); regulations, which are often what a form rests on in practice, and proposals that are not decided (#120).

### 5.9 The folkevalgt's check of a case paper, as built (26 Dec 2026)

A member of a kommunestyre has two ways (#753). Where the kommune has a finished matter, `#formotet/<matter>` has the matter, the choices, the questions and the rights. In every kommune, `#arbeidsbenk/motet/<kommune>` helps the member check the paper they have got (#468). The code is `site/portal/src/workbench_case.js`.

- **1. Saken** says whether there is a finished matter, and that nobody here has seen the paper. No text is made up where there is none.
- **2. Sjekk saken** has the six questions of utredningsinstruksen punkt 2-1 in everyday words, each with `Svart på`, `Delvis svart på` or `Mangler` and none chosen. The page says that the instruction binds the state, and that using it here is our proposal. This step stands before the figures, since it is the task.
- **3. Tallene og loven** has the kommune's own cost and residents, the possible duties, and what a member can do before, in and after the meeting (`/v1/meeting-steps`, in AI's frame).
- **4. Teksten** is `SPØRSMÅL TIL MØTET (UTKAST)`: what is missing with the member's own words, what is answered, what is not looked at, the figures, the rights and the sources. There is no score and no verdict on the paper.

- **The way in** is the choice of kommune, topic or both, `#folkevalgt/<kommune>/<topic>` (`site/portal/src/topics.js`), which links to the check for that kommune.

**The status of a kommune (26 Dec 2026).** The owner opened `#folkevalgt/1103` and wrote: "As a politician I dont get the status of my kommune.. what I should care about and what my opportunities are." The page now has, in this order (`site/portal/src/status.js`):

- **Status nå:** seven rows of facts, each with what has changed and its source: the economy, with ROBEK only for a kommune that is on the list, residents now and in 2040, money from the state, work and business, preparedness, climate, and how many figures stand out.
- **Dette bør du se på:** at most five things, picked by a fixed rule that stands on the page (ROBEK, answers on preparedness where the law asks for more, a large change in the number of old people or children by 2040 beside the topic's own figure, then figures that stand out), and the questions AI has written for them. The rule is no ranking, and the page says that it does not know what matters most in the kommune.
- **Muligheter:** for three of those topics one way to do the work anew, with what speaks for and against, and what other kommuner have done.
- **Tema for tema**, now 18 topics. New are population and living conditions, integration, business and work, climate and nature, and the kommune as employer. Left out for want of open figures per kommune: sick leave among the kommune's own staff, and planned business areas.
- **Beredskap og brann** brings together the hazard map, the climate figures, the kommune's own answers to DSB and DSB's crisis scenarios.

**Open:** a trial with elected members (#585), and a finished matter for more kommuner.

### 5.10 The kommunejurist's workbench, as built (26 Dec 2026)

- **Addresses.** `#arbeidsbenk/jurist` lists the laws and central regulations with possible duties, those behind the services with accounts first. `#arbeidsbenk/jurist/<document>` is one of them. The role's start on the front page and the law's list of possible duties lead here. The code is `site/portal/src/workbench_duties.js`.
- **1. Saken** says how many sections a program and AI have found, and what share the program finds in a test, with who made the key. The figures are those of `/v1/more-duties`, and a test holds them equal. It also gives the share all the lists had when they were checked against the notes of KF Delegeringsreglement, and says that sections were added after that. A section that never names the kommune says so on its card and in the text.
- **What has changed comes first.** The first fact names the last act that changed the law. It and `Når` say which sections of the list the act changed (`/v1/documents/{id}/changed-sections`), and from which day. The day is each section's own (`applies_from`), with one sentence for each day, since parts of one act can apply from different days: «trer i kraft» for a day to come, and «dagen er ikke kjent» where none is given (issue #1089). The group with such a section stands open. For a regulation the text says that this is not in the data. `Når` never says that the law sets no deadline: no source shows that.
- **2. Analysen** has one card for each section, under its chapter: the words that made it a possible duty, the whole section when asked for, and four answers with none chosen. What AI found stands in AI's frame, one frame for each model and day.
- **A verdict remembers the words it was given on.** Where the quoted words have changed when the reader comes back, the page and the text say so and keep the verdict. A judged section that is no longer on the list is counted and not dropped without a word.
- **3. Alternativene** are, for each duty the reader has marked, a routine, a role, a control, or nothing more than today, with which one in the reader's own words. AI has written nothing here, and the page says so.
- **4. Teksten** is a `PLIKTOVERSIKT (UTKAST)` of tables: confirmed, to be looked at more, set aside, not judged. The rich version has table elements, and the plain one a tab between the cells, so that a spreadsheet takes both. Each row says who found it and `ikke validert`, also after the reader has judged it, since the text leaves the page (AGENTS.md, rule 4). A section stands under the kommune's duties only when the reader has said so, with the day. The text ends with what the list does not show: it is not complete, and it does not say whether the law is followed.

**Open:** a file to download (#409), a notice when a duty changes (#120), and what neither the program nor AI has found (#327).

### 5.11 The departementsleder's workbench, as built (25 Dec 2026)

- **Addresses.** `#arbeidsbenk/departement` asks for the ministry. `#arbeidsbenk/departement/<name>` lists its matters: each of Riksrevisjonen's reports, and the demands on kommuner. `…/<report>` is one report and `…/kommunekrav` the demands. The role's start on the front page, `#for/departement`, and each report and the laws on the ministry's own page lead here. The code is `site/portal/src/workbench_ministry.js`.
- **From a finding to an assignment.** The report's criticism, conclusions and advice stand word for word as the committee of Stortinget renders them, each with its source, and the reader takes out those that do not fit. The page never says what the ministry has done since, and both the page and the text say that we do not know.
- **What the text can be.** `TIL TILDELINGSBREVET (UTKAST)` is what the agency gets: background, findings, aim, measure, task and report back. The weighing and the reasons stay out of it. `NOTAT TIL LEDELSEN (UTKAST)` has the alternatives with for and against, and the reasons.
- **Alternativene** are going on as today, asking the agency to show whether it gets better, ordering an evaluation, asking for simpler rules, and the reader's own. For and against is written by AI (`/v1/ministry-texts`), the same for every report, and the page says so. Under them stand the ideas from the ministry's own AI summary that rest on this report. None is chosen or taken in beforehand.
- **Aim, measure and task are the reader's.** AI has not written them, and the page says so. Where the reader goes on as today, the fields go away.
- **Demands on kommuner.** The ministry's laws and regulations, each with how many sections a program and AI have found that may bind a kommune, may ask for a report, or may give the state supervision. The reader picks the rules and what is to be looked at: less reporting, aims instead of methods, supervision seen together, or the reader's own. The text is `OPPDRAG OM KRAV TIL KOMMUNENE (UTKAST)`. It says that the demands are possible and not validated, that the list is not complete, and that no demand is called unnecessary.
- **From an issue on the ministry's list** (issue #913, 27 Dec 2026). `…/sak-<issue>` starts from one of the issues AI has chosen for the ministry (`ministry_issue`), also where no audit is behind it. Every issue on the list leads here, except the one on demands on kommuner, which has its own matter; an issue with an audit leads on to the report's own task. The page shows why the issue matters (AI's), what each source says of it (word for word, or as its own figure, and the reader can take a piece out), and the ways to solve it, each AI's with for and against. The reader weighs them against going on as today and their own way. The text is `NOTAT OM EN SAK, TIL LEDELSEN (UTKAST)`, or `OM EN SAK, TIL TILDELINGSBREVET (UTKAST)` without the weighing and the reasons. No way is chosen or taken in beforehand. The title is marked as AI's until the reader writes one. The page and the text say that AI tied the sources to the issue, that a source behind a way does not show that the way works, that we do not know what has been done, and that there is no figure for what a way costs or gives. The code is `site/portal/src/workbench_issue.js`.
- **Rules the page quotes** (when the letter is sent, how far the state should bind kommuner) are looked up in the law data. A quote that is not in the text any more is left out.

**Open:** which agency a finding is about and what has been done after it (neither is in the data), the agency's own budget in the text, and for and against written for the report or the law at hand (#647).

### 5.12 Areas of work instead of people in posts (26 Dec 2026)

The owner asked for names after "the function of management per area", and for citizens and business management (#851). A page is now named after the work and not after one person's post, and the areas stand in four groups. The notes above keep the older words, since they tell what was built when.

| Group | Area (key in the address) | Before |
|---|---|---|
| Kommune | Kommunalledelse (`kommuneleder`), Kommunalpolitikk (`folkevalgt`), Juss og internkontroll (`jurist`) | Kommuneleder, Folkevalgt, Kommunejurist |
| Stat | Stortingspolitikk (`storting`), Statlig styring (`departement`), Regelutvikling (`utreder`), Skjemaforvaltning (`skjemaeier`) | Stortingsrådgiver, Departementsleder, Utreder, Skjemaeier |
| Næringsliv | Bedriftsledelse (`bedrift`), Næringsrådgivning (`naering`) | new, Næringsrådgiver |
| Innbyggere | Rettigheter og tjenester (`innbygger`), Demokrati og medbestemmelse (`horingsinstans`) | new, Høringsinstans |

- **What it changes in the design.** The group is the first choice and the area the second, on the start page, in the menu and in `workbenches.json` (`area`). Each area has one icon, the same in the menu, on its card and at the head of its page. A page speaks of the work, so two people who share it can use the same one.
- **What stays.** The keys, so that links, drafts in readers' browsers and the weekly check of the test cases go on working.
- **Citizens have two areas.** "What do I have a right to, and what if the answer is wrong?" and "How can I influence a decision?" are different needs. The second was the høringsinstans' page and now also tells of a proposal from the inhabitants and of access to documents.
- **Bedriftsledelse and Rettigheter og tjenester** have a page and a workbench each, with two test cases in `workbenches.json`.

**The workbench for a business** (`#arbeidsbenk/bedrift`). Three fields come first: the kind of business, whether it has employees, and the industry. The forms then stand in two lists that are never mixed: those where the register names a business like this one, and those where the register does not say whom they are for. A hit is not a duty, and the page and the text say so. For each form the reader picks, the reader writes who sends it and when. The ways to go on are to continue as today, do it yourselves, leave it to the accountant, let the system send it, ask the agencies, or something else. The text is a plan with a table, or a letter with questions to the agencies. AI's for and against stand on the page only, and no word of AI's goes into the text.

**The workbench for a citizen** (`#arbeidsbenk/innbygger`, then a service or `annet`). The reader says where the matter stands: about to apply, waiting, got no, or got an answer that is hard to understand. With the day of the decision the page works out the last day for a complaint from the time limit in the law, moves it to the next working day where it ends on a Saturday, a Sunday or a holiday (forvaltningsloven § 30, domstolloven § 149; 24 and 31 December are working days), marks it as a calculation, and says to follow the earliest day where the letter gives another. Health and care services have four weeks, a benefit under folketrygdloven (§ 21-12) or barnetrygdloven (§ 15) six, and the others three; kontantstøtte and økonomisk sosialhjelp are among the three, so the page never says that all of Nav has six (#1084). A complaint on a benefit with six weeks may be spoken, and goes where the letter says. Where the page cannot know which it is (`annet`, and an individual plan, which rests on two kinds of law), it asks, and shows every possible day until the reader has answered; three weeks alone never make it say that the time has run out (#994). For helsestasjon the law does not say whether it is three or four weeks: the page says so and counts three. Pasient- og brukerrettighetsloven § 2-7 sets the rules on reasons, access and the letter aside for many health services: those rules are not quoted there, and where the page cannot know, the exception stands beside them (#1034). The text is a letter: a complaint, or a question about the service, the time, the reasons or access to the documents. It asks for nothing private, never says that the reader has the right or that the kommune is wrong, and ends with a part for the reader to delete before sending. The label for the reader's own words is `Min tekst`, since the reader is one person. A service with its own rules on complaints is not in the list, and the page says where to turn. For a place in a barnehage and for the public dental service the law sets forvaltningsloven aside, so their address shows their own rules in the law's words and offers no letter (`CITIZEN_OWN_RULES`, #995). The finder is the one of the main search, so "hjemmehjelp" finds its service.

## 6. Testing the design

**A battery can check** (at 1440×900 and 375×812, day and night):

1. The decision, `Når:` and the first line of why are inside the first screen. With real data.
2. On first opening no radio is checked, every `Ta med i teksten` is checked, no duty is ticked.
3. The clipboard's plain text equals the text of `.wb-preview`, spaces aside. The rich version, with markup removed, has the same words.
4. Each `[n]` has one row under KILDER and each row is used; numbers run from 1 without gaps; every address starts with `https://`.
5. Every line under the headings starts with one of the labels, or is one of the fixed sentences in section 4.
6. A word typed in each field stands in the text after `Vår tekst`, also when it holds `<b>` or `[1]`.
7. With no duty ticked, the reservation is still in the text. With three ticked, the count is right.
8. No brief: no "KI" label in the text, one full text, and the sentence that says so.
9. Clipboard refused (stubbed): the box is visible, focused and selected, and the status says so. Storage refused: the warning stands.
10. Delete, then reload: no key is left in storage. Delete, then `Angre`: the words are back.
11. No request to another host from opening to copying.
12. Tab through everything: each focused control is at least partly visible (2.4.11), each has a name, targets are at least 24×24 px (2.5.8); 44 px is our own aim.
13. No sideways scroll at 320 and 375 px; at 200 % zoom on 1440 px the page is one column.
14. With all colour removed (greyscale), a screenshot still shows which block is AI's.

**A reviewer checks by reading:** can they say what must be decided after the first screen? Does any order or wording lean towards one proposal? Paste into Word and into a plain text field: can facts, AI and own words still be told apart? Copy one paragraph alone: does it still say it came from AI? Does the duty part read as incomplete?

**Only real users can answer** (issue #166):

- whether a kommuneleder makes the case themselves or hands it to a case worker, which would change the first persona's workbench most of all;
- which fields the case system has, and if one text or one part at a time fits better;
- whether the labels stay in the case after pasting or are deleted first, and what then remains of W-07;
- whether own words before AI's proposals changes anything, or the field is just skipped, and whether seven labels are too many;
- whether readers believe the duty list is complete in spite of the count.

**The battery that runs:** `scripts/workbench_tasks.mjs` covers 1 (1440 px and a phone, by day), 2 (that no recommendation is made), 3, 4, 6, 7 (none and one ticked), 8, 9 (the clipboard), 10, 11 and 13 (375 px). The accessibility battery covers most of 12. Not run by any program: 5 for the fixed sentences, storage refused, 200 % zoom, 320 px and 14.

**Settled in the requirements after this design:** W-02 has a label for facts AI has retold. W-03 asks for two proposals only where AI text is written, and leaves for and against for going on as today to the reader. W-04 says *recommended*. W-06 leaves out the reader's own words and allows "not in the data" for a date.

**Still open:**

- The kommune's AI summary has no stable id and no service area per decision (3.4 and 3.2). A decision whose title is rewritten gets a new address, and the reader's draft is then shown as text to copy.
- The facts AI has retold from other pages are not checked against those pages. The page and the copied text say so.
- The summary could hold what speaks for and against going on as today.

## 7. Sources

Pages were read on 22 Dec 2026 through a tool that returns a page's content in summary, some from a stored copy. None was read word for word in full. What is said above keeps to what the tool returned.

| | Source | Read |
|---|---|---|
| S1 | NN/g, [Progressive Disclosure](https://www.nngroup.com/alertbox/progressive-disclosure.html) | page |
| S2 | GOV.UK Design System, [Question pages](https://design-system.service.gov.uk/patterns/question-pages) | page |
| S3 | GOV.UK Design System, [Complete multiple tasks](https://design-system.service.gov.uk/patterns/complete-multiple-tasks) | page |
| S4 | W3C, [Understanding 2.4.11 Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) and [What's New in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/) | pages |
| S5 | Buçinca and others, [To Trust or to Think](https://arxiv.org/abs/2102.09692v1), an experiment with 199 people | abstract only |
| S6 | [When and why defaults influence decisions](https://collaborate.princeton.edu/en/publications/when-and-why-defaults-influence-decisions-a-meta-analysis-of-defa/), a meta-analysis of 58 studies | abstract only |
| S7 | KS, [Klart språk i politiske saksdokumenter](https://www.ks.no/fagomrader/forskning-og-utvikling-fou/fou-rapporter/klart-sprak-i-politiske-saksdokumenter/) | KS's page on the report, not the report |
| S8 | Microsoft Research, [Guidelines for human-AI interaction design](https://www.microsoft.com/en-us/research/blog/guidelines-for-human-ai-interaction-design) | page |
| S9 | Microsoft Learn, [Overreliance on AI](https://learn.microsoft.com/en-us/ai/playbook/technology-guidance/overreliance-on-ai/overreliance-on-ai) | page |
| S10 | GitHub Primer, [Copy](https://primer.style/product/scenario-patterns/copy) | page |
| S11 | Aure kommune, [Veileder politisk saksbehandling](https://www.aure.kommune.no/organisasjon/for-ansatte/for-saksbehandlere/veileder-politisk-saksbehandling/) | page; one kommune's guide |
| S12 | DFØ, [Veileder i utredningsinstruksen](https://styringskonferansen.dfo.no/filer/Fagomr%C3%A5der/Utredninger/Veileder-i-utredningsinstruksen.pdf) | most of the PDF |

Searched for without a usable find: a pattern in Designsystemet or from Digdir for marking AI text on a page. The labels here therefore build on the project's own KI block and on rule 4 in AGENTS.md.
