---
title: "DiBK's building-permit checklists as an outside answer key: what the graph, the citation reader and the duty reader find"
type: lab
date: 2026-12-21
status: proposed
source: "Direktoratet for byggkvalitet, Nasjonale sjekklister for byggesak, read 21 Dec 2026; Lovdata's packs of current laws and central regulations of 19 Dec 2026"
related:
  issues: [116, 122, 198, 215, 253, 254, 319, 339]
  prs: [288, 315, 324, 328, 351]
sources:
  - id: dibk-checklists
    url: https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/ES
    kind: government
  - id: lovdata-packs
    url: https://api.lovdata.no/v1/publicData/list
    kind: government
---

# DiBK's building-permit checklists as an outside answer key

**The graph has 101 of the 102 sections the checklists cite. Our citation reader read none of the 95 wordings that cite only a regulation at first, and reads 89 after PRs #324 and #351. The duty reader marks 13 of the 19 cited law sections that both control readers say put a duty on a kommune.**

People at DiBK, two kommuner and KOSTRA set the legal basis on each point. An AI session copied the points and read the bases, and two AI readers controlled a part of it. **No lawyer has checked anything here** (`review_status: unreviewed`).

## Sources

| Source | Publisher | Address | Licence |
| --- | --- | --- | --- |
| National checklists, eight process categories | DiBK | `https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/{category}`, open without login | **None found.** We keep id, name, theme and legal basis, with the source. The owner decided on 21 Dec 2026 that the lists can be reused and published |
| Current laws (sha256 `6ac0e724…64c3`) and central regulations (sha256 `5d554d7c…471a`) | Lovdata | api.lovdata.no, open packs | NLOD 2.0 |

## The key

| | |
| --- | --- |
| Rows in the eight lists | 1,436 |
| Different points | 441: DiBK 409, Lillestrøm 15, Nesodden 10, KOSTRA 7 |
| Points with a legal basis | 252 |
| Points with a section | 228, above the goal of 200 |
| Different sections cited | 102, of which 52 in plan- og bygningsloven, 21 in TEK17 and 17 in SAK10 |

The ten points from Nesodden are their local additions to the national list. They are not the list of about 300 points that Altinget wrote about; we have not found that list published.

## What was counted

| Question | k of n | 95 % interval |
| --- | --- | --- |
| Cited sections the graph has, in force | 101 of 102 | 95 to 100 % |
| Law wordings the citation reader reads in full | 127 of 139 (109 on 21 Dec, before PRs #324 and #351) | – |
| Regulation wordings it reads in full | 89 of 95 (0 on 21 Dec, before PRs #324 and #351) | – |
| Cited sections outside pbl whose document has a link to or from pbl | 47 of 49 | 86 to 99 % |
| Cited sections outside pbl with a link of their own to or from pbl | 17 of 49 | 23 to 49 % |
| Cited law sections with a duty on a kommune (both control readers) that the duty reader marks | 13 of 19 | 46 to 85 % |

- **The one section not found** is "TEK17 § 7-2-1", an unusual way to write a place in § 7-2.
- **Regulations.** TEK17 and SAK10 are most of what the lists cite outside plan- og bygningsloven. On 21 December the reader knew neither. The gap went to #319 and #339, and PRs #324 and #351 closed most of it. The reader has since been changed with these wordings in view, so 89 of 95 says the gap is closed here and is **not** a figure for wordings it has not met.
- **The duty reader** gives the same answer in version 1 and version 2 (PR #288). It misses pbl §§ 6-4 ("plikter å gi"), 12-14, 19-2, 21-6 ("skal bygningsmyndighetene ikke"), 28-7 and 32-8. It marks one section both control readers say has no duty on a kommune: § 21-2.
- 13 of 19 (68 %) is a small sample from one field of law, and the interval is wide. It cannot settle whether the share found is the 66 to 73 % of PR #288 or the 59 to 78 % of the separate legal check in PR #328.

## What the control found

| Control | Result |
| --- | --- |
| Reader 1 read the bases of 60 drawn points without our answer | 94 of 95 as we did. The one is § 7-2-1 |
| Both readers judged 63 law sections for a duty on a kommune | the same in 61 of 63: 19 yes, 31 no, 11 unsure |
| Reader 2 judged whether the cited text fits the point, 95 bases | 63 fit, 8 name the right section and the wrong part, 11 do not fit, 13 cannot be told |

The two readers are the same model, so agreement is weaker evidence than between two people.

## Likely slips in the source

These are for DiBK and a lawyer to judge. The key keeps the words as they stand. We looked the first four up in the text of the law ourselves.

| Points | As written | What the current text has |
| --- | --- | --- |
| 17.6, 17.8, 17.9, 17.10, 17.34 | pbl § 21-4 andre ledd, on areas of responsibility | That is now third ledd. Second ledd is on postponing a case when expropriation is notified |
| 12.12, 12.13, 18.5, 18.6 | pbl § 21-4 femte ledd, on conditions | That is now sixth ledd |
| 18.13 | SAK10 § 15-3, on supervision | The section is empty: "(ikke gitt)" |
| 12.4 | TEK17 § 8-4 første og fjerde ledd | § 8-4 has two ledd and is about access for walking |
| 1.12, 1.82, 2.1, 6.3 and others | pbl § 6-4 første ledd with a letter | pbl § 6-4 is on state land-use plans. Most of the links go to SAK10 § 6-4, which is on the application for a general permit |

Section 21-4 was last amended with effect from 1 July 2025. We have not checked that this is what moved the ledd. If it is, this is value case 7 (#120) in practice: a law changed, and nobody was told which checklist points rest on it.

## Limits

- The key covers points someone chose to give a legal basis. 189 of 441 have none.
- "In the graph" does not mean that the basis is right.
- A checklist mostly checks what the applicant must do. It cannot measure how many of a kommune's duties we find, only what we make of the sections it cites.
- The figures were made again on main on 22 December, up to PR #359, with the graph built anew from the same packs. Only the citation reader's figures changed.
- The lists change: the newest point was updated on 16 December 2026. The figures are for the files read on 21 December, with their checksums in `core/ontology/ogl_ontology/checklists/data/building_permits.json`.

## Run it again

```
python core/ontology/lab/run_building_checklists.py check GRAPH.json --model-drafts core/publish/drafts/model_drafts.jsonl --out DIR
```

`GRAPH.json` is made by `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py`. `tests/test_building_checklists.py` checks the key and the rules without the packs.
