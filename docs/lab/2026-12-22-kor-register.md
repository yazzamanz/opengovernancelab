---
title: "Kommunalt rapporteringsregister (KOR) as a source: what it holds, and what it shows about the project's list of reporting duties"
type: lab
date: 2026-12-22
status: proposed
source: "Brønnøysundregistrene, Kommunalt rapporteringsregister, read 22 December 2026 (NLOD 2.0, by the publisher's own entry in Felles datakatalog); Lovdata's open packs of 19 December 2026 (sha256 6ac0e724…, 5d554d7c…)"
related:
  issues: [235, 122]
  prs: [371, 400]
---

# KOR as a source

Issue #235 asks whether KOR can be a source for the reporting duties on kommuner. `docs/lab/2026-12-22-reporting-duties.md` found that it is open, and could not read it. This note is about the register itself.

## The answer

**KOR can be used, and it answers another question than the law text does.** It lists forms and data deliveries, with who asks, why, and the time one submission takes. It says little about which section puts the duty there.

| | |
|---|---|
| Duties | 79, from 14 bodies |
| From Statistisk sentralbyrå | 51 |
| Last approved | Between 4 March 2022 and 9 March 2026 |
| Legal bases stated | 182, by 77 of the duties |
| That land on a section in the packs | 81, from 47 duties, on 32 different sections |
| That name a document that is not in the packs | 15, to 13 documents |

1. **Many duties state a law and no section.** 47 of 79 can be tied to a section.
2. **The sections most often named are general.** § 10 of statistikkloven ("Enhver skal … gi opplysninger") is named by 13 duties, and kommuneloven § 16-1 (KOSTRA) by 10. Others are powers for a ministry to make rules.
3. **Some bases are out of date.** Seven of the 15 name laws no longer in the pack, such as the statistics act of 1989 and the archives act of 1992, and eight name regulations not in the central pack. Not in the pack is not the same as repealed; for these the register's text looks old, and that is for the register's owner to say.

## Beside the project's own lists

| The 32 sections KOR names | |
|---|---|
| Marked by a duty reader | 13 |
| Also on the list of reporting duties (`reporting_duty`) | 7 |

**This is not a measure of what the reading of the law text misses.** Most of the sections KOR names and the list lacks do not themselves put a reporting duty on a kommune: they bind everyone, or give a ministry a power. A few do and are missed, such as opplæringsforskrifta § 19-2 and § 16 of the regulation on forest seed. The other way, the list has 113 sections, and most are not in KOR: they are notices in single cases, registers a kommune keeps, or duties no body has reported to the register. This note has not sorted them.

## What the figures cannot be used for

`submissions_per_year` is written in two ways. For the municipal balance sheet Statistisk sentralbyrå gives 357, the sum for the country; for the school statistics (GSI) Utdanningsdirektoratet gives 1, what one kommune sends. Multiplying it by the minutes gives a sum that is wrong by a factor of some hundred for some rows, and nothing in the data says which. So no total time is worked out here, and the answers say that it must not be.

## KOSTRA

The issue asks for a page that says "this duty asks for data KOSTRA already has". KOR does not say it plainly. The word KOSTRA stands in the text or the addresses of 25 of the 79 duties, and is missing on others that are KOSTRA forms, such as the ones for eiendomsforvaltning and tannhelsetjenesten. The register's field for reused data (`datakilde`) could help and is filled in for 23 of the 79 and is not read by the connector yet.

## Not done

- The link to the KOSTRA tables.
- Sorting the duties the two lists do not share. That is a person's work, or a labelled sample.
- A view on the portal. The rows are in the API and in `data/kor_duties.json`.
