---
title: "Checklists for building permits: which can be an answer key for the law graph"
type: research
date: 2026-12-21
status: proposed
source: "Web research by an AI session, 21 Dec 2026"
related:
  issues: [116, 198, 215]
  prs: [330]
sources:
  - id: dibk-api
    url: https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/MB
    kind: government
  - id: dibk-docs
    url: https://dibk.atlassian.net/wiki/spaces/FB/pages/52136666/Nasjonale+sjekklister+for+byggesak
    kind: government
  - id: dibk-suppliers
    url: https://www.dibk.no/saksbehandling-tilsyn-og-kontroll/ebyggesaksleverandorer
    kind: government
  - id: dibk-chimney
    url: https://dibk.atlassian.net/wiki/spaces/FB/pages/4198400003
    kind: government
  - id: sikri-stavanger
    url: https://www.sikri.no/innsikt/stavanger-med-norges-forste-automatiske-byggesaksvedtak
    kind: vendor
  - id: altinget-nesodden
    url: https://www.altinget.no/digital/artikkel/trosser-fallende-tillit-og-uteblitte-gevinster-her-lykkes-de-med-ki-i-saksbehandlingen
    kind: independent
---

# Checklists for building permits

An AI session wrote this. The counts of DiBK's lists were made by a program from the raw data of 21 December 2026. The other pages were read through a tool that passes the text through a small model.

## Answer

**DiBK's national checklists are the best key we found.** They are official, they were readable without login, and each check point has a field for its legal basis (`Lovhjemmel`). They can test whether the graph finds the sections the authority itself names. Nesodden's list of about 300 points was not found published, so it is no longer the only way forward.

**The key itself is in PR #330.** It holds the points with their legal basis, and what the graph finds of them. Its counts are the ones to use.

## What we know

- **Form.** JSON, one list for each of eight application types (ES, ET, FA, IG, MB, NV, RS, TA). Example: point 1.1 rests on "pbl. § 21-2 syvende ledd".
- **Standing.** DiBK requires case systems to be able to use the latest version (requirement 036).
- **Size.** 441 different points across the eight lists, 409 of them DiBK's own. The same point can stand in several lists.
- **Just over half have a legal basis:** 252 of 441, and 223 of DiBK's 409.
- **They cite 102 different sections, and the graph has 101 of them** (counted in PR #330).
- **Eight points seem to name the wrong act.** Points 1.12, 1.82, 2.1, 6.3, 6.8, 10.1, 11.8 and 15.2 say "pbl. § 6-4", which is "Statlig arealplan". SAK10 § 6-4, "Rammetillatelse", fits what they are about. Two points (6.33, 6.34) write "§ 28.10" for § 28-10. This is our reading, for DiBK or a lawyer to confirm.
- **Neighbour notice is covered better than deadlines.** pbl § 21-3 is the basis of five points. Deadlines (pbl § 21-7, SAK10 chapter 7) stand in two points, and pbl § 21-8 in none that we could read.
- **It changes often.** A key must be a dated copy.
- **Stavanger.** The supplier says the first automatic approval, on 18 September 2026, follows DiBK's list "punkt for punkt".
- **Nesodden.** "Rundt 300 punkter" is the journalist's wording, not a figure from the kommune. Nesodden's own points in DiBK's service are open: 10 for one-step applications, 7 with a basis, mostly the municipal plan.

## What we do not know

- What licence DiBK gives. We found none stated, so `verified` stays false (AGENTS.md rule 6). The owner decided on 21 December 2026 that the lists can be reused and published, with DiBK named as the source. PR #330 stores them on that basis.
- Whether an entry on deadlines will last. A bill, Prop. 35 L (2026–2027), changes pbl §§ 21-4, 21-7 and 21-8, so entries need a date.
- No kommune's or KS's list with a section on every point was found. The search was short.

## What came of the proposal

1. **Done in PR #330:** a key from the points with a stated basis, and a comparison of the sections they name with what the graph has. Empty points are kept apart there: they mean "not stated", not "no basis".
2. **Open:** a lawyer reads a sample. A stated basis is the authority's word. It is not proof that nothing else applies.
3. **Open:** the owner decides whether DiBK is told about the references that look wrong. PR #330 lists more of them.
