---
title: "The places axe-core leaves for a person, by rule and view, and a verdict on the contrast group"
type: lab
date: 2026-12-31
status: proposed
source: "scripts/accessibility_check.mjs on main at 337e11db, run on 31 December 2026 against https://forvaltningstvilling.no with axe-core 4.14.1; twelve places opened in Chromium the same day; written by an AI model (Claude Fable 5.2)"
related:
  issues: [390, 257, 705]
---

# The places axe-core leaves for a person, by rule and view, and a verdict on the contrast group

Issue #390 asks for a first slice: group the places axe-core leaves for a person, settle the largest group, and name the real faults.
This note is that slice.
An AI model wrote it, and no person has checked it.
It does not say that the portal meets a standard.
No screen reader, Firefox or Safari was used: every figure here comes from Chromium.

## What was read, and how to run it again

- The live portal at `https://forvaltningstvilling.no`, as it was served on 31 December 2026. The run ended at 16:45 UTC.
- The battery writes no build id for a page "as served", so the build is named by the day and hour. The page's ETag at 16:50 UTC was `b3500e93dc2ac66bf5ee0916303984fe-ssl`.
- The battery is `scripts/accessibility_check.mjs` on `main` at `337e11db`, with axe-core 4.14.1.
- 118 routes, each at 1920, 2560 and 375 px, by day and by night: 708 views. All 708 were measured.

To run it again, fetch axe-core's own file (`package/axe.min.js` in the package at `https://registry.npmjs.org/axe-core`; it is no dependency of this project) and run:

```bash
node scripts/accessibility_check.mjs https://forvaltningstvilling.no/ --axe axe.min.js --json run.json --log run.log
```

Its last line was: "708 views measured on 118 routes, 26 with faults or not measured; axe-core 4.14.1 left 21356 places open, 285 of them to look at".
The counts below are sums over `axe.toLookAt` and `axe.measured` in `run.json`.

## The new number

The issue names 2,320 places in 234 views.
On 31 December 2026 the number is **21,356 places in 708 views**.
The battery has since learnt to measure contrast from the picture the browser draws, so only **285** of them are still left for a person.

## By rule

| Rule (axe-core) | Places | Routes |
|---|---:|---|
| `color-contrast` | 21,278 | all 118 |
| `label-content-name-mismatch` | 72 | `farekart`, `farekart-kommune` (6 in each view) |
| `th-has-data-cells` | 6 | `landet` (1 in each view) |
| All | 21,356 | |

## By rule, width and theme

| Rule | 1920 light | 1920 dark | 2560 light | 2560 dark | 375 light | 375 dark |
|---|---:|---:|---:|---:|---:|---:|
| `color-contrast` | 3,881 | 3,769 | 3,853 | 3,741 | 3,073 | 2,961 |
| `label-content-name-mismatch` | 12 | 12 | 12 | 12 | 12 | 12 |
| `th-has-data-cells` | 1 | 1 | 1 | 1 | 1 | 1 |

## By route

All three rules together. The route names are the battery's own.
`simnorge-ressurser` alone has 14,905 of the places (70 %): its tables have one cell for each year and resource.

| Route | 1920 light | 1920 dark | 2560 light | 2560 dark | 375 light | 375 dark | All six |
|---|---:|---:|---:|---:|---:|---:|---:|
| `simnorge-ressurser` | 2416 | 2415 | 2422 | 2421 | 2616 | 2615 | 14905 |
| `arbeidsbenk-plikter` | 160 | 159 | 150 | 149 | 91 | 90 | 799 |
| `arbeidsbenk-sak` | 157 | 156 | 147 | 146 | 1 | 0 | 607 |
| `arbeidsbenk-utredning` | 125 | 124 | 143 | 142 | 1 | 0 | 535 |
| `kommune-chosen` | 61 | 60 | 62 | 61 | 88 | 87 | 419 |
| `arbeidsbenk-bakgrunn` | 82 | 81 | 102 | 101 | 1 | 0 | 367 |
| `arbeidsbenk-melding` | 91 | 90 | 80 | 79 | 1 | 0 | 341 |
| `farekart-kommune` | 57 | 56 | 53 | 52 | 39 | 38 | 295 |
| `arbeidsbenk-departementssak` | 63 | 62 | 56 | 55 | 1 | 0 | 237 |
| `document` | 54 | 53 | 54 | 53 | 1 | 0 | 215 |
| `arbeidsbenk-varsel` | 52 | 51 | 40 | 39 | 1 | 0 | 183 |
| `arbeidsbenk-sjekk` | 47 | 46 | 35 | 34 | 1 | 0 | 163 |
| `arbeidsbenk-oppdrag` | 38 | 37 | 34 | 33 | 1 | 0 | 143 |
| `farekart` | 16 | 15 | 15 | 14 | 31 | 30 | 121 |
| `service-area-kommune` | 15 | 14 | 14 | 13 | 26 | 25 | 107 |
| `utforsk-verdier` | 13 | 13 | 25 | 25 | 7 | 7 | 90 |
| `utforsk-helse` | 16 | 16 | 21 | 21 | 7 | 7 | 88 |
| `service-types` | 15 | 14 | 15 | 14 | 13 | 12 | 83 |
| `service-types-stat` | 15 | 14 | 15 | 14 | 13 | 12 | 83 |
| `utforsk-ressurser` | 14 | 14 | 20 | 20 | 7 | 7 | 82 |
| `eu-act` | 21 | 20 | 20 | 19 | 1 | 0 | 81 |
| `landet` | 3 | 2 | 6 | 5 | 29 | 28 | 73 |
| `section` | 18 | 17 | 18 | 17 | 1 | 0 | 71 |
| `simnorge` | 13 | 12 | 13 | 12 | 8 | 7 | 65 |
| `arbeidsbenk-kommunekrav` | 17 | 16 | 12 | 11 | 1 | 0 | 57 |
| `folkevalgt-kommune` | 3 | 2 | 19 | 18 | 1 | 0 | 43 |
| `form` | 11 | 10 | 10 | 9 | 2 | 1 | 43 |
| `mulige-feil` | 7 | 6 | 6 | 5 | 5 | 4 | 33 |
| `lab-chosen` | 7 | 6 | 6 | 5 | 5 | 4 | 33 |
| `utforsk` | 7 | 7 | 7 | 7 | 0 | 0 | 28 |
| `utforsk-tabell` | 7 | 7 | 7 | 7 | 0 | 0 | 28 |
| `utforsk-budsjett` | 7 | 7 | 7 | 7 | 0 | 0 | 28 |
| `build-basis` | 4 | 3 | 5 | 4 | 1 | 0 | 17 |
| `folkevalgt-landet` | 5 | 4 | 3 | 2 | 1 | 0 | 15 |
| `folkevalgt-tema` | 5 | 4 | 3 | 2 | 1 | 0 | 15 |
| `arbeidsbenk` | 4 | 3 | 4 | 3 | 1 | 0 | 15 |
| `arbeidsbenk-brev` | 6 | 5 | 2 | 1 | 1 | 0 | 15 |
| `changed-sections` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `changed-doc` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `losninger` | 3 | 2 | 4 | 3 | 1 | 0 | 13 |
| `catalogue` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `kommune-lokalt` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `arbeidsbenk-svar` | 3 | 2 | 4 | 3 | 1 | 0 | 13 |
| `arbeidsbenk-skjemaer` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `arbeidsbenk-stortinget` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `arbeidsbenk-motet` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `arbeidsbenk-departement` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `arbeidsbenk-saker` | 2 | 1 | 5 | 4 | 1 | 0 | 13 |
| `outdated-references` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `departementer` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `departement` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `forms` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `forms-outside` | 4 | 3 | 3 | 2 | 1 | 0 | 13 |
| `lover` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `search` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `service-type` | 4 | 3 | 2 | 1 | 1 | 0 | 11 |
| `service-type-stat` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `kostra-functions` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `service-areas` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `service-area` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `kommune` | 4 | 3 | 2 | 1 | 1 | 0 | 11 |
| `krav` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `decision` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `folkevalgt` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `formotet` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `formotet-sak` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `arbeidsbenk-paragrafer` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `for` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `for-skjemaeier` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `for-departement` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `for-innbygger` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `arbeidsbenk-naering` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `arbeidsbenk-jurist` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `arbeidsbenk-bedrift` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `duties` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `simnorge-gulvet` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `supervision` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `lovendringer` | 4 | 3 | 2 | 1 | 1 | 0 | 11 |
| `lovendringer-kommune` | 4 | 3 | 2 | 1 | 1 | 0 | 11 |
| `horinger` | 2 | 1 | 4 | 3 | 1 | 0 | 11 |
| `horinger-kommune` | 2 | 1 | 4 | 3 | 1 | 0 | 11 |
| `konsekvens` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `konsekvens-paragraf` | 2 | 1 | 4 | 3 | 1 | 0 | 11 |
| `lab` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `assistant` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `om-prosjektet` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `slik-er-det-bygget` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `bidra` | 3 | 2 | 3 | 2 | 1 | 0 | 11 |
| `front` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `screening-forskrift` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `regelide` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `produksjon` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `produksjon-kommune` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `for-bedrift` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `duties-forskrift` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `more-duties` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `duty-services` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `mulige-feil-hos` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `reporting` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `kor-duty` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `tilgjengelighet` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `personvern` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `lesertall` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `feedback` | 3 | 2 | 2 | 1 | 1 | 0 | 9 |
| `changes` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `kommende-endringer` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `kommende-endringer-alle` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `screening` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `screening-law` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `screening-doc` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `kostra-function` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `arbeidsbenk-innbygger` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `duties-doc` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `law-decisions` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `law-decision` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `om-dataene` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `accuracy` | 2 | 1 | 2 | 1 | 1 | 0 | 7 |
| `lab-scenario` | 2 | 1 | 1 | 0 | 1 | 0 | 5 |

## The largest group: `color-contrast`, 21,278 places

axe-core gives a reason each time it cannot say what a text stands on.
The battery then measures the text from the picture, with and without the text, and compares with what WCAG 2.1 asks (4.5:1, or 3:1 for large text).
The table gives the verdict per kind of place.

| axe-core's reason | What kind of place it is | Measured, enough | Measured, too little | Not measured | Verdict |
|---|---|---:|---:|---:|---|
| `elmPartiallyObscured` | text with something partly over it: table cells under a header that stays, cards | 16,344 | 0 | 4 | no fault where measured (lowest 5.56:1) |
| `bgOverlap` | text with another element behind it: links in the footer, the fields in the form | 1,710 | 0 | 46 | no fault where measured (lowest 5.56:1) |
| `imgNode` | text in a drawing or on a picture: names on the map, large headings | 1,670 | 0 | 0 | no fault (lowest 4.96:1, in large text that needs 3:1) |
| `shortTextContent` | text of one or two signs | 812 | 0 | 0 | no fault (lowest 7.47:1) |
| `nonBmp` | a sign outside the usual set, such as the moon on the theme button | 439 | 0 | 5 | no fault where measured (lowest 6.56:1) |
| `bgGradient` | text on a gradient | 64 | 0 | 0 | no fault (lowest 5.02:1) |
| `elmPartiallyObscuring` | text that partly covers something else | 8 | 0 | 0 | no fault (lowest 11.55:1) |
| `pseudoContent` | text on a bar that a pseudo-element draws | 0 | 24 | 0 | no fault on the page; the battery measures it wrongly (see below) |
| `emptyValue` | an empty field in a form | 0 | 0 | 152 | cannot be settled by a program |
| All | | 21,047 | 24 | 207 | |

So in the largest group: 21,047 places are no fault, 24 are reported as faults but are not, and 207 cannot be settled by a program.
"No fault" here means only that the measured contrast is at or above what the rule asks, in Chromium, in the six views.

### The 24 places the battery calls faults

They are four labels on `mulige-feil`, in all six views: `.fault-harms > button:nth-child(1|2|3|5) > span`, with the texts «En sak kan bli behandlet feil», «Uklart hva som gir straff eller gebyr», «Feil beløp» and «Uklart hvilken regel som gjelder».
The battery reports 1:1, with the same colour for the text and for what is under it (`#dfa3a0` on `#dfa3a0` by day, `#704c52` on `#704c52` by night).
Neither colour is drawn on the page.
The picture of the element shows this:

| Theme | Text | Bar under the text | Contrast | Page behind the bar | Contrast |
|---|---|---|---:|---|---:|
| light | `#1e2b3c` | `#edcbc9` | 9.54:1 | `#ffffff` | 14.32:1 |
| dark | `#e8edf5` | `#44343f` | about 9.7:1 | `#0a1526` | 15.56:1 |

The bar is the label's own `::before`, in the colour `--error` at 24 % opacity, behind the text (`z-index: -1`).
The verdict is no fault on the page.
The fault is in the measuring: when the text is taken away or made fat, the bar seems to change too, so the two pictures no longer differ only by the text.
Why that happens has not been found.
The fifth label has no such report: its bar is 100 % wide.

### The 207 places that were not measured

| Element | axe-core's reason | Places | What it is |
|---|---|---:|---|
| `#feedback-link`, `#feedback-message`, `#feedback-says` | `emptyValue` | 150 | empty fields in the form; there is no text to measure before someone writes |
| `#xp-pq` | `emptyValue` | 2 | the empty search field in Utforsk |
| `#feedback-area`, `#feedback-says-help`, `#feedback-why` | `bgOverlap` | 30 | the form's choice list and help texts |
| `#xp-ttype` and seven more choice lists in Utforsk (`utforsk-verdier`) | `bgOverlap` | 16 | choice lists |
| `#tema > span` | `nonBmp` | 5 | the moon on the theme button |
| `.wb-kind`, `h3[data-at="saken"]` (`arbeidsbenk-kommunekrav`) | `elmPartiallyObscured` | 4 | a label and a heading on the workbench |

The form's fields were opened on `#feedback`: the text colour is `#1e2b3c` and the field's own background is `#ffffff`, which would give 14.32:1.
That is read from the style, not measured from a picture with text in it, so the verdict stays "cannot be settled by a program".
The form was not sent.

## Places looked at in a browser

Twelve places in the largest group were opened in Chromium at 1920 px, by day, on the live portal on 31 December 2026.
For each one a picture of the element was taken and its styles were read.
An AI model looked at them; no person did.

| # | Route | Element | Text | What was seen | Contrast |
|---|---|---|---|---|---:|
| 1 | `#mulige-feil` | `.fault-harms > button:nth-child(1) > span` | «En sak kan bli behandlet feil» | dark text on a pale red bar | 9.54:1 |
| 2 | `#mulige-feil` | `.fault-harms > button:nth-child(2) > span` | «Uklart hva som gir straff eller gebyr» | the same | 9.54:1 on the bar, 14.32:1 beside it |
| 3 | `#mulige-feil` | `.fault-harms > button:nth-child(3) > span` | «Feil beløp» | the same | 9.54:1 |
| 4 | `#mulige-feil` | `.fault-harms > button:nth-child(5) > span` | «Uklart hvilken regel som gjelder» | the same | 9.54:1 |
| 5 | `#simnorge/ressurser` | a row heading in the table (the year 2015) | «2015» | dark text on white | 14.32:1 |
| 6 | `#simnorge/ressurser` | a cell in the same row | «90,8» | dark text on white | 14.32:1 |
| 7 | `#arbeidsbenk/jurist/law%3A2005-06-17-64` | `.wb-kind` | «Pliktoversikt (utkast)» | grey text `#4f5562` on `#f4f5f6` | 6.85:1 |
| 8 | `#kommune/0301` | `.o-words > h2` | the large heading | 52.8 px text, needs 3:1 | 11.18:1 |
| 9 | `#farekart/4601` | `text.fk-name` | «Florvåg» | a place name in the map drawing | 14.37:1 |
| 10 | `#utforsk/helse` | `#xp-reset` | «Vis alt» | white text on `#005aab` | 6.88:1 |
| 11 | `#search/section/barnehage*` | `#tema > span` | the moon sign | dark sign on a light button | 13.12:1 |
| 12 | `#arbeidsbenk/0301/sykehjem-2040-0301` | a link in the footer | a link | `#0062ba` on `#f4f5f6` | 5.56:1 |

Rows 5 to 12 give the battery's measured figure, and the styles read in the browser agree with it.
Rows 1 to 4 give the figure from the picture, because the battery's figure is wrong there.

## The two small groups

They are not the largest group, so they were only opened once each. The first has no verdict here.

- `label-content-name-mismatch`, 72 places: the six buttons on the map (`farekart`, `farekart-kommune`), such as `button[aria-label="Zoom inn"]` with the visible sign «+». axe-core cannot tell whether a sign is part of the name. A person has to settle it.
- `th-has-data-cells`, 6 places: one table on `landet`, under «Alle år: ensomhet, alle». Its header row has five header cells, and the fourth is empty; each row under it has four cells. This is a real fault in the table, see below.

## Real faults

| # | Route | Element | What is wrong | Measured contrast |
|---|---|---|---|---|
| 1 | `#landet` | `.q-years:nth-child(16) .q-table`, the header row | an empty fourth header cell with no cells under it, so «Antall svar» stands over nothing and the figures for it stand under the empty one. The same is likely for every "Alle år" table of a question without a mean; `qYears` in `site/portal/src/quality.js` passes `null` as a heading there. | not a contrast fault |
| 2 | the battery, not the portal | `contrast` in `scripts/accessibility_check.mjs`, for text on a bar drawn by the element's own `::before` | reports 1:1 and a fault in 24 places on `mulige-feil` where the picture shows about 9.5:1 | reported 1:1; drawn 9.54:1 (light), about 9.7:1 (dark) |

No real contrast fault was found in the largest group.

The same run also reported 20 faults of the kind `width`: at 320 px, eight routes were 20 or 23 px wider than the window (`front`, `lover`, `for`, `for-skjemaeier`, `for-departement`, `for-bedrift`, `for-innbygger`, `decision`), by day and by night.
That is issue #705, and pull request #718 is open for it; it is not counted again here.

## What this note does not cover

- No screen reader was used, and no person looked at anything.
- Only Chromium was used, not Firefox or Safari.
- The 207 places that were not measured are not settled.
- The accessibility statement on the portal is not changed: the issue says this is a note with no change to the portal.
- The counts are from one run on one day; the portal's data changes them.
