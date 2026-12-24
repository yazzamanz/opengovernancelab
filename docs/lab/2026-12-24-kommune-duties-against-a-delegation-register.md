---
title: "Our list of kommune duties against a delegation register written by people"
type: lab
date: 2026-12-24
status: proposed
source: "KF Delegeringsreglement, the public page of one kommune (Kongsvinger), opened 24 December 2026, used to check and not copied; Lovdata's open packs, fetched 22 December 2026, NLOD 2.0"
related:
  issues: [122, 327, 374, 375, 594, 606]
  prs: [481]
---

# Our list of kommune duties against a delegation register

**About 8 in 10 of the duties in laws were on our two lists, not 97 per cent. Of the 304 sections of laws that the register's notes call a duty and we lack, 134 are real misses, 169 are not duties on a kommune by our definition, and 1 is not in our data.** Nearly all the clear misses never name a kommune, so we never read them. The sorting is by AI models. No lawyer has read a section.

## What was done

1. **Matched section by section.** KF Delegeringsreglement is a register kommuner use to decide who may act under each section. Its editors write a note on most sections. We sorted the notes by their words ("plikt", "myndighet") and looked each section up on our lists (the first list, and the further list from PR #481).
2. **Read blind.** Fable 5.2 read 479 sections: every one that the notes call a duty and we lack, and 100 of ours that the notes do not call a duty, drawn with seed 594. The issue asked for 50 each way; reading all the misses avoids a sample there. The reader got the text of the law and our question (`model_reading_test/question_duty.md`), and not the notes, which side a section came from, or that a register was involved.
3. **Read again.** Opus 5.6 read 80 of the 479, drawn with another seed, and fixed its answers before it opened Fable's. It had seen Fable's short summary of its hard cases. They agree on 68 (kappa 0.69). All 12 differences are ones Fable calls borderline; in 10 of them only Fable says duty.

## Result

| Sections the notes call a duty | Laws | Regulations |
| --- | --- | --- |
| In all | 800 | 168 |
| On one of our lists | 496 (62 %) | 91 (54 %) |
| Missing, a clear duty | 44 | 31 |
| Missing, a borderline duty | 90 | 18 |
| Missing, not a duty on a kommune by our definition | 169 | 27 |
| Not in our data | 1 | 1 |

The register has only six regulations, so the figures for regulations say little about the rest.

| Share found | Laws | Regulations |
| --- | --- | --- |
| Raw, all the notes call a duty | 62 % | 54 % |
| **Real misses counted, clear and borderline** | **79 %** (496 of 630) | **65 %** (91 of 140) |
| Only clear misses counted | 92 % (496 of 540) | 75 % (91 of 122) |
| Said on 22 December for all sections | roughly 90 % | roughly 70 % |
| Said on 22 December for sections that name a kommune | 97 % | 99 % |

The third row flatters us: it leaves borderline cases out of the misses and not out of what was found. Use the second.

**Where the misses come from, in laws:**

- **Never read, 224 sections, because they do not name a kommune.** 42 are clear duties and 71 borderline. The clear ones are mostly in valgloven (14), barnevernsloven (9), opplæringslova (9) and helse- og omsorgstjenesteloven (4). The duty is on a body the kommune runs ("skolen", "barnevernstjenesten"), follows from someone's right, or is in the passive. This is the real gap.
- **Read and left out, 79 sections.** 21 are duties, of which 2 are clear. So leaving them out was mostly right, and within the sections that name a kommune, this check does not contradict the 97 per cent.
- **Errors in the matching** are few: 2 sections that are not in our data.

**The other way:** of the 100 of ours that the notes do not call a duty, 96 are duties by the blind reading (48 clear, 48 borderline) and 4 are not. That the register is silent does not show that a find of ours is wrong. The 4 are two rows on the first list and two on the further list; they are left where they are until a person has looked.

## What counts as a duty on a kommune

- **A body the kommune runs counts,** such as a school, a kindergarten, the child welfare service or the election board. For schools and kindergartens the duty is also on private ones, so these are marked borderline.
- **A role anyone can have does not count,** such as "arbeidsgiver", "den dataansvarlige" or "enhver virksomhet", unless the law ties it to a kommune. The register does count them, which is right for its purpose: 69 of the 169 are of this kind. A kommune still has to follow these rules, and our lists do not show them.
- Of the rest, 50 put the duty on somebody else and 50 put no duty on anyone.

The owner or a lawyer can choose a wider definition. It would lower the share found.

## What limits it

- One register, for one kommune. It covers 139 laws and is made for delegation, not as a list of duties. A duty that neither the register nor we have is not seen, so the true share may be lower.
- The 496 and 91 that both have were not read again. The 4 of 100 above suggests that a few are not duties.
- The sorting of the notes is by words. A note on authority to delegate a duty is sorted as a duty.
- Fable is also one of the two models behind the further list, and leans towards duty where it is in doubt.

## The register's terms

We found no terms of use, no robots.txt and no ban on reading on the register's site or the publisher's. It is still a commercial product. The page was opened once. Its notes and its list are not in this repository or on the portal, only counts, and **no section was added to our lists because the register has it**.

## The first batch of sections that name no kommune

*Added 24 December 2026 (issue #606).* Opus 5.6 and Fable 5.2 each read, apart, all 273 unread sections in valgloven, barnevernsloven, opplæringslova and barnehageloven. The laws were chosen because the clear misses are mostly there; within them nothing was chosen, and nobody was told what the register says. Both call 112 a duty, 74 of them clear, and they agree on 266 of the 273. The 112 are now on the further list, marked as found by AI. Where a section names no kommune, the page says that it is AI that takes the duty to be the kommune's.

- They hold 65 of the 134 real misses in laws, so the share found goes from 79 to about 89 per cent (561 of 630). That is probably too good: Fable judged both the misses and the finds.
- 11 of the 112 do name an election board that the first round did not know as a body of a kommune. **Seven of those fall only on distriktsvalgstyret, which is not a kommune's body, and are not on the list** (issue #632), so 105 are: 73 clear and 32 borderline. The share stays at about 89 per cent, also if all seven were among the 65, since they then leave both sides of the count.

## The rest of the documents with duties

*Added 24 December 2026 (issue #606).* The two models then read the same kind of section in the 56 other laws and the 142 regulations that already had at least three sections on our lists.

| | Laws | Regulations |
| --- | --- | --- |
| Sections read | 3,301 | 3,268 |
| Opus 5.6 says duty | 166 | 507 |
| Fable 5.2 says duty | 115 | 480 |
| They agree on | 3,234 (kappa 0.75) | 3,217 (kappa 0.94) |
| **Both say duty** | **107** | **468** |
| Of them clear / borderline | 34 / 73 | 230 / 238 |
| Left out by the rules below | 0 | 8 |
| **On the further list** | **107** | **460** |
| Of them clear / borderline | 34 / 73 | 217 / 243 |

**The code decides over the models in two cases** (QA's review of pull request #653):

- **Another election board.** Five sections of the regulation on elections to Sametinget fall only on opptellingsvalgstyret, which serves a whole constituency. They are left out, as with distriktsvalgstyret above. A section that also names a body of the kommune or the fylkeskommune stays, is always borderline, and the page names the other board.
- **The same words twice.** Three chapters of the framework plan for SFO were found both as a chapter and as a chapter inside it. Only the inner one is on the list. The same rule takes four such chapters out of the finds of 22 December.

- **Laws give little.** Most of the unread sections are in long laws on courts, criminal procedure and tax, with next to no duties on a kommune.
- **Regulations give much.** The most are in opplæringsforskrifta (75), the regulation on fire services and emergency call centres (36), bevaringsforskrifta (31) and the regulation on budgets and accounts of kommuner (29).
- **More than half are borderline.** Typical cases: "forurensningsmyndigheten" or "eit organ", which is the kommune and others, a limit on an optional power, or a passive where only the other sections show who acts.
- An AI session of the same model as the first reader looked at 34 of the 575, drawn with seed 6062. None was plainly wrong. The weakest were duties on private and public alike, and accounting rules that say how something is valued. No person has read them.
- The share found against the register was not counted again: the copy of the register's page had been deleted.

What is left is the sections that name no kommune in documents with one or two duties on the lists, some 5,100 in laws and 4,100 in regulations, and documents with none.

## Files

`core/ontology/lab/run_delegation_register_check.py` makes the matching counts from a saved copy of the page, and stores nothing. `core/ontology/lab/delegation_register_test/result.json` has the counts of the readings. The answers for each section are not kept here, since they would show the register's list. `core/ontology/lab/duty_unnamed_test/` has the reading of the sections that name no kommune, which is of whole laws and regulations and not of the register.
