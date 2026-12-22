---
title: "Kommune duties in central regulations: what the reader finds, what it misses, and how the draft compares with outside counts"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open packs gjeldende-lover and gjeldende-sentrale-forskrifter of 19 December 2026; outside counts as typed in core/ontology/lab/report_requirements/external_counts.json"
related:
  issues: [122, 214, 254, 255, 114, 267]
  prs: [140, 288, 353]
---

# Kommune duties in central regulations

**The reader marks 719 sections in 208 central regulations. About nine in ten of them put a duty on a kommune, and it finds fewer than half of the sections that do.** No lawyer has judged a section, and every row is unreviewed.

## The count

The words are those of the reader for laws, version 2. They were not tuned on regulations, and `reader_rules.json` holds them to that version. By the builder's own account the sections were judged after the draw was committed, and before the second reader's answers were seen; the history cannot show it. The second reader is a separate AI session that the builder started; it got the question and the texts, and was not told which sections were marked. It is not the project's QA session.

| | Builder | Second reader |
| --- | --- | --- |
| Marked sections that put a duty on a kommune | 72 of 80 (81 to 95 %) | 73 of 80 (83 to 96 %) |
| Unmarked sections that name a kommune and do so all the same | 21 of 80 (18 to 37 %) | 24 of 80 (21 to 41 %) |
| Share of all such sections that the reader marks | 47 % (39 to 57 %) | 44 % (37 to 53 %) |

They agree on duty in 156 of the 160 sections (kappa 0.95). For laws the last share was 73 and 66 per cent, so the reader is weaker on regulations.

**A third reading.** QA's AI reader later judged the same 160 sections without seeing these answers (review of PR 353): 72 of 80 marked, 18 of 80 unmarked, and about 51 per cent found. It agrees with each of the two on 151 sections. By QA's account the lower unmarked count comes mostly from the present tense, which it did not count as a duty.

**What it marks wrongly.** Three of the seven marks both readers reject are from one regulation, on which court district a kommune belongs to ("Følgjande kommunar skal sokne til …"). 19 of the 719 rows are from that regulation.

**What it misses**, from the sections both readers call a duty:

- The present tense for an assigned task: "Kommunen gir tillatelse", "Kommunen behandler søknader", "Fylkeskommunen avgjør klage".
- A rule for the kommune's own act in the passive: "Før eventuell tillatelse gis, skal transportbehovet vurderes".
- Other words for the one who must act: "kommunale institusjoner", or "virksomhetene" where the section defines that word to include kommuner.
- A word between: "Kommunar og fylkeskommunar har framleis ansvaret".
- "Kan ikke" as a ban.

These are left as they are. Changing the reader needs a new version and a new draw.

## Beside the outside counts

| | Laws | Regulations | Unit | What it leaves out |
| --- | --- | --- | --- | --- |
| This draft | 514 in 92 laws | 719 in 208 regulations | sections, candidates | what the reader misses; local regulations, delegations, instructions |
| This draft without kommuneloven and regulations under it | 473 | 715 | sections, candidates | the same |
| Students for KDD (Menon 46/2022 p. 18) | at least 420 | at least 564 | tasks | kommuneloven; duties every employer or public body has; "noen plikter de ikke har fått med seg" |
| NOU 2023: 9 (cited in NOU 2026: 1 p. 27) | at least 450 | at least 550 | tasks | not stated |

- **The numbers are not the same thing.** One section can hold several tasks, and one task can rest on several sections.
- **A close number does not show that the draft is complete.** By our own count it lacks about as many sections of regulations as it has.
- **Only one of the two cuts was made.** Duties every employer or public body has (*aktørplikter*) are not marked in the data, and the source names the laws only by example. They are still in our figures.
- **A section can stand in a document that is passed and not in force:** 9 of the 514 and 4 of the 719. `notes.duties` in the build names them.
- The lists behind the outside counts are not known to be published, so nothing could be matched one by one.

## Not done

- A page for the regulations. The API and the export have them; the portal's list still shows laws only.
- A kind for each duty (#271), and review by people with legal or service knowledge (#96).
