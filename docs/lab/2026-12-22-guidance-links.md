---
title: "Links from Udir's rundskriv and veiledere to sections of law: how often they are right"
type: lab
date: 2026-12-22
status: proposed
source: "The 231 pages of the documents on Udir's two lists, read 22 December 2026; Lovdata's open packs of current laws and central regulations of the same week (NLOD 2.0)"
related:
  issues: [152, 191]
---

# Links from Udir's rundskriv and veiledere to sections of law

Issue #152 asks for the measured share of right links before links read from running text are more than suggestions. A program (`ogl_publish.citedin`) ties a page to the sections it names. Two AI readers judged drawn places; neither is a lawyer. They agreed on every row.

## The answer

| Version | Ties that are right | Refusals that left out a true link |
|---|---|---|
| 1 | 60 of 60 | 9 of 20 |
| 2 | 37 of 40, and 17 of 17 that version 1 had refused | 1 of 20 |
| 3, in use | 38 of 40 (95 % range 83 to 99 %) | 0 of the 14 new refusals |

The rules and the draw of each version were committed and pushed before anything in that draw was labelled; the commits on the branch show the order.

## What changed between the versions

1. Version 1 distrusted every section changed on a day when any other section of its law was moved. That left out true links, such as barnehageloven § 26 in Udir's own guide on staffing.
2. Version 2 distrusts it only when another section says it had that number, or when ten or more sections were moved that day.
3. Version 3 stops reading "økonomiforskriften til barnehageloven § 7" as § 7 of the act, and leaves out repealed sections inside a range.

## Known faults

- **A page that cites an old rule as old.** The two wrong ties of version 3: a page of 2026 that tells what barnehageloven § 14 a used to say, and a page of November 2015 that cites straffelova § 121 of the act of 1902.
- **A changed number in a regulation is not seen**, since the build does not read the notes under regulations.
- **A bare "§ 8" is not tied**, also when a reader can see which law is meant: 287 places.
- **The date is the page's own.** Udir may change a page without updating its citations.

The question, the draws and both readers' answers are in `core/ontology/lab/guidance_links_test/`.
