---
title: "Checklists for building permits: which can be an answer key for the law graph"
type: research
date: 2026-12-21
status: proposed
source: "Web research by an AI session, 21 Dec 2026"
related:
  issues: [116, 198, 215]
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

An AI session wrote this. Pages were read through a tool that passes the text through a small model, so counts must be taken again from the raw data before they are used.

## Answer

**DiBK's national checklists are the best key we found.** They are official, they were readable without login, and each check point has a field for its legal basis (`Lovhjemmel`). They can test whether the graph finds the sections the authority itself names. Nesodden's list of about 300 points was not found published, so it is no longer the only way forward.

## What we know

- **Form.** JSON, one list for each of eight application types (ES, ET, FA, IG, MB, NV, RS, TA). Example: point 1.1 rests on "pbl. § 21-2 syvende ledd".
- **Standing.** DiBK requires case systems to be able to use the latest version (requirement 036).
- **Not every point has a legal basis.** For temporary permits to use a building (MB), read whole, 26 of 39 points have one. DiBK's list for automatic approval of chimney renovation has 13 points, 9 with a basis.
- **Some references look wrong.** A few say "pbl. § 6-4" where SAK10 § 6-4 is probably meant. That is our reading, for a lawyer to confirm.
- **It changes often.** A key must be a dated copy.
- **Stavanger.** The supplier says the first automatic approval, on 18 September 2026, follows DiBK's list "punkt for punkt".
- **Nesodden.** "Rundt 300 punkter" is the journalist's wording, not a figure from the kommune. Nesodden's own points in DiBK's service are open: 10 for one-step applications, 7 with a basis, mostly the municipal plan.

## What we do not know

- The licence. None was found, so nothing from the lists is stored in this repository.
- The total number of points. Two lists were not read and others were cut off.
- Whether the lists cover neighbour notice (pbl § 21-3) and deadlines (pbl §§ 21-7 and 21-8, SAK10 chapter 7). A bill, Prop. 35 L (2026–2027), changes §§ 21-4, 21-7 and 21-8, so entries on deadlines need a date.
- No kommune's or KS's list with a section on every point was found. The search was short.

## Proposal

1. Ask DiBK for the licence and the total number of points.
2. Start with MB and the chimney list, and only the points with a stated basis.
3. Compare the sections named with what the graph has, and give a lawyer a sample. A stated basis is the authority's word. It is not proof that nothing else applies.
4. Keep empty points apart: they mean "not stated", not "no basis".
