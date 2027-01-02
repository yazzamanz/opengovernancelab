---
title: "Possible faults in the rules: how one is added, read again and closed"
type: design
date: 2026-12-25
status: proposed
source: "the owner's instructions in chat on 25 Dec 2026: a page with every inconsistency in the rules, easy for the responsible body to amend, kept as a standing routine with a weekly check; written by an AI session (Claude Opus 5.6)"
related:
  issues: [697, 554, 559]
---

# Possible faults in the rules

The owner on 25 December 2026: "Let's make a dedicated report page on our portal that highlight all inconsistencies across laws, regulations, policies, rundskriv, and a long list. [...] And make them so that it's easy for the responsible parties to amend."

The list is one file, `core/publish/drafts/rule_faults.jsonl`, with one finding to a line. The portal shows it at `#mulige-feil`, with one list for each responsible body at `#mulige-feil/hos/<name>` and an address for each finding. The fields are in [the contract](../contract/CONTRACT.md).

The owner on 26 December 2026 named the page "Feil i lovverket", and asked that the page itself says that the faults are possible ones. So every place that uses the name says right there: "Dette er mulige feil, ikke bekreftede feil." The addresses are as before.

## How the first 938 were found

| Step | What was done |
| --- | --- |
| Programs picked places | references to provisions that are gone, names of public bodies that no longer exist, footnotes where Lovdata itself writes "inkurie", numbers and words that do not agree with each other |
| One model read them | Claude Opus 5.6 read each place with the text around it and the text it refers to, and kept those that seem wrong |
| Another model tried to prove it wrong | Claude Fable 5.2 read every finding again. What it did not agree with was left out |
| A program checked the words | every quote, and every quote it is held against, stands word for word in the source |

For 70 the source or its publisher says so itself, 579 can be seen by whoever reads the two texts, and 289 rest on the two models agreeing. **None is proven, and no lawyer has read them.** Nobody has measured how many are right, or how many faults the search did not find. The search covers laws and central regulations in Lovdata's packs, 22 circulars that had already been read for another purpose, the building authority's checklists, the register of reporting duties and the 2027 state grants. Local regulations are not searched.

## Checked against another open list, 26 December 2026

Lexifina publishes 66 faults in Norwegian rules in [an open list](https://global-law.lexifina.com/errors/v1/downloads/errors.xlsx) (their own lists are CC0). Each was held against Lovdata's packs.

| Result | Faults |
| --- | --- |
| On our list already, all repeated words | 22 |
| New, and added: dates that do not exist, two list points with the same number, wrong name on an EU act | 14 |
| True but only tidying, or a slip in a translated EU annex: left out | 10 |
| Local regulations (17) and one text in English: outside what this list searches | 18 |
| Two paragraphs numbered 3 in finansforetaksloven § 12-29, which takes effect on 1 January 2027: added that day | 1 |
| Not a fault as we read it: Grunnloven § 59 and valgloven § 11-8 say the same | 1 |

The 14 name Lexifina in the note under the finding. A fifteenth was found while checking: two EU acts that stand twice in one list.

## Found while mapping state services, 27 December 2026

A thread that read laws and agency pages for the service overview handed over a list of possible faults, none of them checked. Each was read again in Lovdata's packs of the same day, or on the page itself. A second model then tried to prove the ones left wrong.

| Result | Findings |
| --- | --- |
| Added. Some were found while checking: when a section gets new subsections, other rules go on citing the old numbers | 26 |
| On our list already | 4 |
| In the list of outdated references already, so not added here one by one | references to the old acts on education, registers and vehicles |
| Not a fault as we read it: "bidragsfogden" (still a legal term), references to a benefit granted under a repealed act, a tax group still in use until the end of 2026, a page that says "as a rule" | 4 |
| Right today, wrong from 1 January 2027 if left as it is: Kartverket's page on document duty. To be read again after New Year | 1 |

## A second reading of 249 findings, 27 December 2026

Other AI readers took 249 of the 982 findings and tried to prove them wrong. It is one more AI reading, not a validation. Every finding they doubted was then read again at its source before the list was changed.

| Result | Findings |
| --- | --- |
| Held | 192 |
| Inaccurate. 43 were corrected; one, on circular T-3/07, was closed and written anew with the right quote | 44 |
| Wrong, and closed as "Ikke en feil likevel" with the reason | 13 |

One more was closed because it was the twin of one of the 13, and one that held was softened for the same reason as its neighbours. Five new findings came out of the reading.

In a random sample of 118 findings outside the most serious class, 2.5 % were wrong (95 % interval 0.9 to 7.2).

The same evening the thread that finds the legal basis for state services handed over 75 more possible faults, found by one model and checked by another. Each was read again in the text and at the place it should point to. 61 were added. 11 were on the list already, two are corrected on 1 January 2027 by acts already adopted, and one could not be shown from an open source. One of the 61 was turned around: the checkers had taken the right reference for the wrong one.

Most of the errors in the first 249 had two causes:

- **One reference in DiBK's checklists was judged alone.** The right reference often stood in the same point, or the explanation said why the odd one was there.
- **A correction was already adopted, but not in force.** Such a finding now says so in `coming_nb`, with the date and the act.

## References in laws that a program found, 27 December 2026

The build finds references to provisions that are gone (issue #554, [how](../lab/2026-12-23-outdated-references.md)), but such a row does not say why it matters or how to correct it. The 192 rows in laws that their own words do not explain were set against this list. One model (Claude Opus 5.6) read the 121 that a first, rougher match had not tied to a finding, and another (Claude Sonnet 5.6) tried to prove its finds wrong.

| Result | |
| --- | --- |
| Added | 12 findings |
| Changed after the second reading, before they were added | 9 of the 12. A new § 30 of oreigningslova is adopted and not in force, and corrects four of them; it still lists the border act of 1950 |
| Not added | the rest: old law cited on purpose, a wrong link where the law is right, a name that fits today's act, acts whose work is done, or a finding on the list already |

The rows in the central regulations are not read in this round. `notes.rule_fault.outdated_references` in each build counts the rows with and without a finding, so a new one is seen. No lawyer has read any of it.

## All the other findings read again, 29 December 2026

The 815 open findings that nobody had read a second time were read by other AI readers, with Lovdata's packs and Norsk Lovtidend of the same day. They got the finding and the sources, not the first reader's reasons, and were asked to prove it wrong. A third reader (Claude Fable 5.2) then tried to prove each criticism wrong. It is one more AI reading, not a validation, and no lawyer has taken part.

| Result | Findings |
| --- | --- |
| Held, with nothing to change | 743 |
| A real fault, but a reason, a correction or a coming change had to be put right | 69 |
| Closed: one corrected by the ministry on 17 December 2026, one in a regulation that was repealed before the finding was written | 2 |
| Could not be read again: a circular at regjeringen.no, which refuses programs | 1 |

20 findings with a small error put in on purpose, such as the neighbouring section or subsection in the correction, were hidden among them. All 20 were caught.

The same day every open finding in a law or a regulation, also those read before, was held against the acts that are adopted and not yet in force. Where such an act takes the fault away, changes the correction or repeals the whole text, `coming_nb` now says so. 23 new findings came out of the reading, most of them the same dead reference in a sister regulation.

Three things to know for the next reading:

- **A regulation can be repealed and still lie in Lovdata's file.** Look at the final sections of newer regulations from the same body.
- **The target can move too.** From 1 January 2027 skatteloven's chapter 21 is chapter 22, so a correct correction becomes wrong. Look for acts that change the target, not only the place.
- **A regulation can run out by itself.** The yearly fishing regulations hold to 31 December.

## What changed on 1 January 2027

Lovdata's packs of 1 January 2027 were read the same morning. Nobody but an AI has read the texts.

| Result | Findings |
| --- | --- |
| Closed as fixed: the words were corrected or taken out | 11 |
| Closed as fixed: the whole text was repealed or ran out on 31 December. In one of them the slip followed into the new regulation, which has a finding of its own | 12 |
| Still open, moved to a new section number. The `id` is made from the place, so these three have a new one: `c91ba30f60` is `cc97cfd37f`, `49fe78dc7e` is `ff9fb8e6c9` and `c868450c96` is `5466c9d998` | 3 |
| Still open, with new words or a new place in the text they are held against | 5 |
| Repealed, but still in Lovdata's pack that morning, so it stays open until the pack drops it: `bca9d8d23f` | 1 |
| Added: two paragraphs numbered 3 in finansforetaksloven § 12-29 | 1 |

Notes that said what would happen on 1 January now say what did happen. One thing waits for the next weekly check: Kartverket's pages on document duty still named the act and the regulation of 1975 that morning, a public holiday.

**References to what was repealed.** The same day every act and regulation that left the packs since 29 December was searched for in the rest, by date and number and by short name. That gave 36 findings: 17 in the admission rules of universities and colleges, which still name the admission regulation of 2017, and 19 that name the old acts on excise duties, petroleum tax, CO2 tax and others, or the wrong section of the new ones. Left out: transition rules, schemes that are over, and references that only tell history. Another 14 findings on older dead references and old names come from the leads in the third reading of the kommune duties (`docs/lab/2026-12-31-kommune-duties-rows-1801-1839.md`). A second AI reader went through all 50: four were corrected after it, and none was dropped.

## Add a finding

1. `python scripts/rule_faults.py template > finding.json`, and fill it in: the source's own words, the exact place, what it does not fit with, what is wrong, why it matters, and the correction.
2. `python scripts/rule_faults.py add finding.json --packs FOLDER`. It refuses a finding whose words do not stand in the text, one that lacks its proof, and one that is there already.
3. Open a pull request with the one new line.

Before you write it, look at three things:

- **The whole point, not one reference.** Read every reference in the point, its explanation and where its links go. A reference that is odd alone can be right beside the others.
- **What is adopted but not in force.** Lovdata's note under the section says "Endres ved" or "Oppheves ved". If the fault goes away or moves, say when and by which act in `coming_nb`.
- **The footnotes, also those at the top of the document.** They can say that an old text still holds for old cases.

`fix` is given only when the right words are known. When the body has to choose, leave it null and say in `fix_nb` what the choice is. Never write that a law is repealed because it is not in the packs. Do not name a private person, and do not single out kommuner that repeat a fault made elsewhere: the finding belongs to the text where it began.

## The picture at the top, 27 December 2026

The owner asked for a picture of the kinds of errors, how serious they are and what they can lead to, saw three drafts and chose a triangle: one dot for each open finding, those that can give a wrong answer at the top (issue #941). It is drawn from the list, so it needs no upkeep.

What can go wrong is a field of its own, `harm`, on the findings that can give a wrong answer. One model sorted the first 42 from what each line says in `why_nb`, and nobody has gone through it. When you add a finding with `weight` 1, fill in `harm`, or leave it out if you do not know: the page then says how many are not sorted.

## The weekly check

Once a week a scheduled AI session does this:

1. Fetch Lovdata's two open packs and run `python scripts/rule_faults.py check --packs FOLDER`. A program compares; the session reads only what has changed.
2. For each finding whose words have changed: read the new text. If it is put right, `close ID --how fixed` with the new words and their address. If the whole text is repealed or has run out, and is gone from the packs, add `--now-in` with the act that says so, and give the words that repeal it. Put Norsk Lovtidend's packs (`lovtidend-avd1-*.tar.bz2`) in the same folder when that act only repeals. If the text only moved or changed in another way, correct the line or leave it.
   A finding about two points with the same number or letter is not noticed when it is put right, because list marks are left out when words are compared. Open those by hand.
3. For a source outside the packs: open it where it can be opened, and run `read-again ID` when the words still stand. If it cannot be opened, change nothing. The page shows the day it was last read. The building checklists are read from the directorate's own open service, `https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/{category}`, and each finding links to the point itself on the directorate's page.
4. Open a pull request only when something has changed.

A finding that has been put right stays on the page, with the date and the new words. Until somebody has read a changed text the page says "Teksten er endret", and that we do not know whether it is right now. `close ID --how not_a_fault` is for a finding that was wrong, and the page then says why.

## What is left to people

The body that owns the text decides whether it is a fault and how to correct it. Nothing is sent to anyone from here: the owner decides that. A reader who sees that a finding is wrong can say so with the button on it.
