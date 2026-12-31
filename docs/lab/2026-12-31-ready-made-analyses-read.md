---
title: "The 96 ready-made analyses under «Analyser», read once each"
type: lab
date: 2026-12-31
status: proposed
source: "The live site https://forvaltningstvilling.no/tvilling/ on 31 December 2026, build b7fa1fc64e999fe9c (/data/build.json: laws as of 24 December 2026, regulations as of 29 December 2026); figures checked against Lovdata's open packs, Oppgaveregisteret, Brønnøysund's Kommunalt rapporteringsregister, Altinn's resource register and SSB tables 14740 and 11418; read by an AI session in Claude Code"
related:
  issues: [1538, 1521, 1556]
---

# The 96 ready-made analyses under «Analyser», read once each

**69 of the 96 analyses have nothing wrong that this reading found. 27 have a fault, and #1556 lists them together.** The worst are three figures that draw a missing value as 0, one figure whose rise over the years the source does not bear out, and titles that say more than the data: «uklart», «henter ikke», «klart til å rettes», «lengst siden noen så på». Every figure checked against its own source matched it, except the yearly counts on `#lovendringer` (fault 4).

This is not a user test. No person has tried these analyses. An AI session in Claude Code read them on 31 December 2026, for #1538, and no person has checked this note. It changes nothing on the portal.

## What was read

- **The build.** `/data/build.json` on the live site said build `b7fa1fc64e999fe9c`, with laws as of 24 December 2026 and regulations as of 29 December 2026. #1521 was live. The page's own timeline stood at 29 December 2026.
- **The 96.** Every ready-made question under «Hva lurer du på?» (Nå, Framover, Problemer, Først) on the twelve surfaces that have them, Kommune's own Analyser excepted, since #1521 left it out: `#lover` 12, `#lovendringer` 11, `#feil` 7, `#tjenester` 9, `#skjemaer` 8, `#losninger` 5, `#departement` 9, `#krav` 8, `#forenkling` 7, `#borgerreisen` 8, `#administrasjon` 6, `#forbedring` 6. The surface column below is the address after `/tvilling/`.
- **How.** One Chromium browser driven by Playwright, one page at a time, at 1280 × 1800 px. For each analysis it pressed the question, waited for the figure and kept the text of the panel, the text inside the figure, the links and a picture of the panel. I read the text and looked at the pictures of the figures that raised a question. Ten analyses were opened again at 375 px wide (marked ¹ in the table). «Mer om tallene» was opened for six analyses where a fault could have been explained there. No page error was thrown.
- **`#krav`** does not open Analyser from its own button: that leads to Kommune's Analyser. Its eight were reached from the row under the tab («Statens krav»).

## The four questions

1. **Answers the question?** Does the figure, and the line over it, answer the question in its title? «Partly: n of m, said» means only some rows could be placed, and the line over the figure says how many.
2. **Axes and colours explained?** Both axes named, with the unit; every colour in a legend; the year where the figure is not of today.
3. **Missing said to be missing?** A value the data does not have is left out and counted, never drawn as 0.
4. **Read as cause, blame or ranking the source does not give?** «No» is the good answer here.

## Fact, AI analysis and AI proposal

They cannot be mistaken for each other in the figures, with the exceptions in faults 10 and 12. What a program worked out ends in «Regnet ut av siden.» Every figure that rests on something AI found or sorted carries, under the figure, «Laget av KI (model, date). Ikke validert» with the KI mark, and a line saying what AI did («KI har pekt på mulige feil», «KI har sortert yrkene»). Surfaces whose figures are only counts from a register (most of `#lovendringer` and `#skjemaer`) carry no AI mark, which is right. Where AI found or sorted part of a figure only (a colour, one axis), the mark still stands under it.

Two things are weaker. The mark stands under the figure, not in the answer line or the legend, so a claim made there by AI can be read without it (fault 12). And «Spør videre», the question under each figure, is not marked as written by AI. It is a question, not a claim, and most are neutral; one takes a cause for given (fault 11).

## Claims checked against their source

One figure or more on every surface, read in the source itself. No request went to lovdata.no's pages; Lovdata's open packs were fetched from `api.lovdata.no`.

| Surface | Figure on the page | Source | Matches? |
|---|---|---|---|
| `#lover` | Finansdepartementet 831, Nærings- og fiskeridepartementet 807, Justis- og beredskapsdepartementet 803 rules | Lovdata's open packs `gjeldende-lover` and `gjeldende-sentrale-forskrifter`, first ministry named in each document | Yes: 831, 807, 804. The packs hold 6 163 documents and the page 6 162. |
| `#lovendringer` | 499 changes in 2017, 800 in 2025, 1 387 in 2026 | File names in `lovtidend-avd1-2001-2025` and `lovtidend-avd1-2026` | Not borne out: 1 567, 1 790 and 1 706 documents. Other units, but not the same rise (fault 4). |
| `#feil` | A possible error in luftfartsloven § 7-27 («Peker til feil regel») | `gjeldende-lover`, LOV-1993-06-11-101 § 7-27 | Yes: it refers to §§ 13-2 and 13-7, § 13-7 is repealed, and Lovdata's own note says «Inkurie: Bestemmelsen er opphevet». |
| `#tjenester` | «Bil og førerkort»: 24 of 28 services get new rules 1 January | `gjeldende-sentrale-forskrifter`, førerkortforskriften (FOR-2004-01-19-298) | Yes, for the regulation looked at: 20 changes in force 1 January 2027, by forskrift 16 September 2026 nr. 1833. |
| `#skjemaer` and `#forenkling` | «Næringsspesifikasjon» 2 522 250 hours a year; 908 forms; Skatteetaten 4 740 923 hours; 9 203 464 in all; Medietilsynet 21 of 21 approved more than five years ago | Oppgaveregisteret, `data.brreg.no/oppgaveregisteret/api/skjema` | Yes: 796 500 a year × 190 minutes; 908; the hours match when time on paper is counted for the paper share; all 21 approved in 2020. |
| `#losninger` | «Arbeids- og Velferdsetaten» 23 | Oppgaveregisteret; Altinn's resource register | Yes: 23 forms there. Altinn names the body «Arbeids- og velferdsetaten (NAV)», which is why it stands twice (fault 13). |
| `#departement` | Possible errors per 100 rules: Forsvarsdepartementet 26.2, Kommunal- og distriktsdepartementet 25.1, Utenriksdepartementet 3.7 | Rules per ministry in Lovdata's open packs, and the counts on `#feil` | Yes: 84, 179 and 108 rules; 22, 45 and 4 possible errors. The budget figures were not checked. |
| `#krav` | «Planbehandling, miljø- og kulturminneforvaltning 2023» 2 648 minutes, «Barkbilleovervåkingen» 2 250, «Kolletivtransport fylke» 675; 79 reports | Brønnøysund's Kommunalt rapporteringsregister, `data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter` | Yes, all four. But the page names Lovdata, regjeringen.no and Oppgaveregisteret, not this register (fault 17), and reports on paper only get 0 (fault 2). |
| `#borgerreisen` | «Fyller 18 år»: −3.7 % in 30 years | SSB table 14740, main alternative, 18-year-olds | Yes: 68 294 in 2026, 65 797 in 2056. |
| `#administrasjon` | «Høyere saksbehandlere i offentlig og privat virksomhet» 78 038 full-time equivalents | SSB table 11418, full-time equivalents, 2025, state and kommune sectors | Yes: 27 623 + 50 415. |
| `#forbedring` | «18-årsbrevet»: 68 294 a year | SSB table 14740 | Yes, the same 68 294. |

## One row per analysis

The numbers in brackets are the faults in #1556. ¹ also opened at 375 px.

| Surface | Analysis | 1. Answers the question? | 2. Axes and colours explained? | 3. Missing said to be missing? | 4. Cause, blame or ranking not in the source? | What is wrong |
|---|---|---|---|---|---|---|
| `#lover` | Hvilke departementer har flest regler?¹ | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvem gjelder reglene for? | Partly: 220 of 6 162 can be placed, and the line says so | Yes | Yes | No | Nothing found. |
| `#lover` | Når ble reglene laget?¹ | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvilke regler er på vei til å endres? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvem treffer endringene som kommer? | Partly: 220 of 6 162, said | Yes | Yes | No | Nothing found. |
| `#lover` | Hvor er det mest som er vedtatt, men ikke gjelder? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvilke regler er lengst siden noen så på? | No | Yes | Partly | Partly | The 708 it counts leave out the rules with no change in the data, many of them made before 1987, and «noen så på» is not what is measured (5, 6). |
| `#lover` | Har lange regler flere mulige feil? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvem gir kommunene flest mulige plikter? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvor er det mest å rydde i? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvilke regler bør ses på før de endres likevel? | Yes | Yes | Yes | No | Nothing found. |
| `#lover` | Hvilke lover har mye å rydde og bærer mye? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Endres reglene oftere enn før? | No | Yes | Partly | Yes | The rise from 499 to 1 387 is not in Norsk Lovtidend's own volume, and the page does not say what keeps the early years low (4). |
| `#lovendringer` | Hvem endrer mest? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Når på året begynner endringene å gjelde? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Hva kommer framover? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Hvem får nye regler snart? | Partly: 94 of 562, said | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Treffer endringene kommunene? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Får folk tid til å forberede seg? | Yes | Yes | Yes: 4 673 of 6 968, said | No | Nothing found. |
| `#lovendringer` | Blir varselet kortere?¹ | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Hvem gir kortest varsel? | Yes | Yes | Yes | No: the ranking is the question, and the follow-up gives both readings | Nothing found. |
| `#lovendringer` | Hvilke endringer bør kommunene se på først? | Yes | Yes | Yes | No | Nothing found. |
| `#lovendringer` | Hvilke endringer berører mest? | Yes | Yes | Yes | No | Nothing found. |
| `#feil` | Hva slags feil er det? | Yes | Yes | Yes | No | Nothing found. |
| `#feil` | Hvor er det flest mulige feil? | Yes | Yes | Yes | No: the follow-up asks whether it is many errors or many rules | Nothing found. |
| `#feil` | Hvilke feil kan rettes i en endring som kommer? | Yes | Yes | Partly | No | The percentages are of 987, not of the 1 081 the line names (16). |
| `#feil` | Kommer feilene i gamle eller nye regler? | Yes | Yes | Partly | No | The same: percentages of 987, line says 1 081 (16). |
| `#feil` | Hvem kan feilene gå ut over? | Partly: 98 of 1 081, said | Yes | Yes | No | Nothing found. |
| `#feil` | Hvilke mulige feil kan ramme mest?¹ | No | Yes | Yes | Partly | Every error gets the size of its whole law, so it ranks laws, not errors; at 375 px the line under the bars is cut (9, 21). |
| `#feil` | Hva er klart til å rettes? | Partly | Yes | Yes | Partly | «Klart til å rettes» counts AI's proposed texts, which no one has checked (10). |
| `#tjenester` | Hvem er tjenestene for? | Partly: 507 of 722, said | Yes | Yes | No | Nothing found. |
| `#tjenester` | Hvilke områder har flest tjenester? | Partly | Yes | Yes | No | Areas with nearly the same name split one field, so the largest area depends on the split (14). |
| `#tjenester` | Hvilke tjenester får nye regler 1. januar? | Yes | Yes | Yes | No | Nothing found. |
| `#tjenester` | Hvem merker at reglene endres? | Partly: 477 of 722, said | Yes | Yes | No | Nothing found. |
| `#tjenester` | Hvor mangler det skjema på nett? | Partly | Yes | Yes | Partly | Says «mangler» where the data says «Ingen funnet», and names Lovdata as the source of a count from the kommuner's web pages (18). |
| `#tjenester` | Hvor er det uklart hvem man klager til? | No | Yes | Yes | Yes | Counts «not found in the rules behind the service» as unclear (7). |
| `#tjenester` | Endres reglene bak noen tjenester ofte?¹ | Yes | Yes | Yes | No | Nothing found. |
| `#tjenester` | Hvilke tjenester har flest kommuner skjema for? | Yes | Yes | Yes | No | The source line names Lovdata for a count from the kommuner's web pages (18). |
| `#tjenester` | Hvor kan enklere regler hjelpe mest? | Yes | Yes | Yes | No | The same source line (18). |
| `#skjemaer` | Hvem bruker mest av bedriftenes tid? | Yes | Yes | Yes | No | Nothing found. |
| `#skjemaer` | Er det tiden per skjema eller antallet som teller? | Yes | Yes | Yes | No | Nothing found. |
| `#skjemaer` | Hvilke skjemaer er det lenge siden noen så på? | Partly | Yes | Yes | Partly | It measures the day the form was approved, not whether anyone has looked at it (6). |
| `#skjemaer` | Når ble skjemaene godkjent? | Yes | Yes | Yes | No | Nothing found. |
| `#skjemaer` | Hvor går det fortsatt på papir? | Yes | Yes | Yes | No | Nothing found. |
| `#skjemaer` | Hvem henter ikke det staten vet fra før? | No | Yes | Yes | Yes | Counts «the register states nothing» as «does not reuse» (8). |
| `#skjemaer` | Hvilke skjemaer tar mest tid? | Yes | Yes | Yes | No | Nothing found. |
| `#skjemaer` | Hvilke skjemaer er både lange og vanlige?¹ | Yes | Yes | No | No | Paper-only forms are drawn at 0 on the axis for time on the net (3). |
| `#losninger` | Hva slags løsninger finnes? | Yes | Yes | Yes | No | Nothing found. |
| `#losninger` | Hvem har laget flest? | Partly | Yes | Yes | Partly | NAV stands twice, as «Nav» and «Arbeids- og Velferdsetaten», so the order is wrong (13). |
| `#losninger` | Hva er i bruk, og hva er bare prøvd ut? | Yes | Yes | Yes | No | Nothing found. |
| `#losninger` | Hvilke områder har få løsninger? | No | Yes | Yes | No | The answer names the largest group, and the smallest areas are folded into «Andre (5)» (15). |
| `#losninger` | Hvilke systemer brukes av flest? | Partly: 11 of 1 777, said | Yes | Yes | No | Nothing found. |
| `#departement` | Hvem styrer mest penger? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Hvem endrer reglene mest? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Hvilke budsjetter vokser mest? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Hvem har flest endringer på vei? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Hvem har flest EU-regler som venter? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Får kommunene penger der de får plikter? | Yes | Yes | Yes | No | Nothing found. |
| `#departement` | Hvem har flest mulige feil for hver regel? | Yes | Yes | Yes | Partly | The follow-up puts the difference down to the ministry's work, on AI counts no one has checked (11). |
| `#departement` | Hvem kan spare bedriftene for mest tid?¹ | No | Yes | No | No | Every ministry is drawn at 0 hours, Finansdepartementet too (1). |
| `#departement` | Hvem har mest å forenkle? | Yes | Yes | Yes | No | Nothing found. |
| `#krav` | Hvor står kravene? | Partly: 3 470 of 4 783, said | Yes | Yes | No | Areas with nearly the same name split one field (14). |
| `#krav` | Hvem er kravene til for? | Partly: 3 206 of 4 783, said | Yes | Yes | No | Nothing found. |
| `#krav` | Når gjelder de nye kravene fra? | Yes | Yes | Yes | No | Nothing found. |
| `#krav` | Hvilke områder får flest nye krav? | Yes | Yes | Yes | No | Nothing found. |
| `#krav` | Følger det penger med de nye kravene? | Yes | Yes | Yes | No | Nothing found. |
| `#krav` | Går rundskrivene lenger enn loven?¹ | Yes | Yes | Yes | Partly | The line and the legend state an AI legal reading about named bodies without the AI mark where they say it (12). |
| `#krav` | Hva slags arbeid gir de nye kravene? | Yes | Yes | Yes | No | Nothing found. |
| `#krav` | Hvilke rapporter tar mest tid? | Partly | Yes | No | No | Paper-only reports get 0 minutes, and the source is not the register the minutes come from (2, 17). |
| `#forenkling` | Hvor er det mest å forenkle? | Yes | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hvilke tegn går igjen? | Yes | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hva kan tas med i en endring som kommer? | Yes | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hvem ville merke det? | Partly: 198 of 1 528, said | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hva må vi være forsiktige med? | Yes | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hvilke skjemaer tar mest tid? | Yes: the 182 forms with a possible simplification, said | Yes | Yes | No | Nothing found. |
| `#forenkling` | Hvor kan vi begynne uten stor risiko? | Yes | Yes | Yes | No: the follow-up asks whether anyone still uses the rule | Nothing found. |
| `#borgerreisen` | Hva krever mest av den enkelte?¹ | Yes | Yes | Yes | No | At 375 px the line under the bars is cut (21). |
| `#borgerreisen` | Når i livet er det tyngst? | Yes | Yes | Yes | No | Nothing found. |
| `#borgerreisen` | Hva blir det mer og mindre av? | Partly: 19 of 40, said | Yes | Yes | No | Nothing found. |
| `#borgerreisen` | Blir det flere av de tunge hendelsene? | Partly: 19 of 40, said | Yes | Yes | No | Nothing found. |
| `#borgerreisen` | Har de som strever mest, det tyngste løpet? | Partly: 12 of 40, said | Yes | Yes | No: the line says the figure does not show the cause | Nothing found. |
| `#borgerreisen` | Hvor må du fortelle det samme mange ganger? | Yes | Yes | Yes | No | Nothing found. |
| `#borgerreisen` | Hva tar mest tid til sammen? | Partly: 24 of 40, said | Yes | Yes | No | Nothing found. |
| `#borgerreisen` | Er det mange som må gjennom det tyngste? | Partly: 24 of 40, said | Yes | Yes | No | Nothing found. |
| `#administrasjon` | Hva slags arbeid koster mest? | Yes | Partly | Yes | No | No year on the figure, and the kroner are the project's reckoning, said only under «Mer om tallene» (19). |
| `#administrasjon` | Hvilke yrker er størst? | Yes | Partly | Yes | No | No year on the figure (19). |
| `#administrasjon` | Hva vokser mest? | Yes | Yes | Yes | No | Nothing found. |
| `#administrasjon` | Vokser de store eller de små yrkene? | Yes | Partly | Yes | No | No year for the full-time equivalents on the figure (19). |
| `#administrasjon` | Hvor er lønnen høyest? | Yes | Partly | Yes | No | No year on the figure (19). |
| `#administrasjon` | Har staten og kommunene de samme yrkene?¹ | Yes | Partly | Yes | No | No year on the figure, and the kroner are the project's reckoning (19). |
| `#forbedring` | Hvem angår forbedringene? | Yes | Yes | Yes | No | Nothing found. |
| `#forbedring` | Hvilke departementer har flest? | Yes | Yes | Yes | No | Nothing found. |
| `#forbedring` | Hvor langt er forslagene kommet? | Yes | Yes | Yes | No | Nothing found. |
| `#forbedring` | Hvor er det flest steg i dag? | Partly: 24 of 711, said | Yes | Yes | No | Nothing found. |
| `#forbedring` | Hvilke gjelder flest folk? | Partly: 24 of 711, said | Yes | Yes | No | Nothing found. |
| `#forbedring` | Hvilke retter opp mest på én gang? | Yes | Yes | Yes | No | Nothing found. |

## At 375 px

The ten marked ¹ were opened at 375 × 800 px. None scrolls sideways (the page is 375 px wide), and every figure is 347 px wide and readable. In the two ranked figures the line under the bars, «De 20 høyeste av … Alle er i tabellen under.», runs past the right edge (fault 21). The legends wrap to several lines, with wide gaps between the items, but stay readable.

## What this reading did not do

- It did not open the other 86 analyses at 375 px, or any in Safari, Firefox or the English page.
- It did not judge whether AI's own categories are right (possible duties, errors and simplifications, whom a rule is for, the areas), beyond the one possible error it read in the law. They are marked as AI's and unreviewed; this reading took them as such.
- It did not check the budget figures on `#departement` against Stortinget, or the solutions per kommune on `#losninger` against KS Digital.
- It pressed each question once, with the colours and the size the question sets. It did not try the other choices in the left bar.
- It did not look for why the early years on `#lovendringer` are low. Fault 4 says only that Norsk Lovtidend's volume does not rise the same way.
