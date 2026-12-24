---
title: "Issue drafts from the study of the decision space"
type: research
date: 2026-12-24
status: proposed
source: "docs/research/2026-12-24-decision-space-kommune-and-storting.md, by the UI session (AI). Drafts for the operator to pick from and order. Filed on 24 Dec 2026: 1 as #582, 2 as #583, 3 as #584, 4 with 5 as #585."
related:
  issues: [582, 583, 584, 585, 465, 466, 468, 470, 163, 166]
  prs: [475, 552, 566, 567]
---

# Issue drafts, in the order we would take them

For all of them: rules 1 to 5 in AGENTS.md hold. Members of Stortinget are never given a field or a count per person, and local politicians are not named. AI text goes through the gate and stands in the KI block. Nothing is sent anywhere by the portal. Words on the page are everyday Norwegian.

## 1. Link to the exact figure, page and passage (S) · #582

**Why.** Of 219 source links in the AI text on three pages, at least 152 lead to the front of a table, a page or a PDF.
**What.** A figure from SSB links to exactly its rows. SSB's open API answers in HTML and Excel, for example table 12367 with the kommune, the functions and the year. A PDF opens at its page (`#page=`). Keep a link to the whole table beside it.
**Done when.** Every fact with a `figure` key has an exact address made in the build, and a test compares the answer with our figure for a sample (at build time only, never while someone reads). Sums we have made ourselves link to each part.
**Limits.** The reader clicks the link; the page never fetches it.

## 2. "Kilden sier": the proof beside the claim (M) · #583

**Why.** 189 of 308 people never opened a source, and links raise trust even when they are wrong. The source's own words beside the claim was the best tested pattern.
**What.**
- Four marks in words: "Står i kilden", "Står i loven", "Regnet ut av oss", "Gjengitt av KI".
- Under each key claim, open from the start: the law's sentence, SSB's figure with its year, or the steps of the sum. A key claim is a duty, a sum, a deadline, or something an alternative rests on. Other claims open with one press.
- A fact from another page gets its passage stored with the draft: one to three sentences and the date. Without it the page says "Vi mangler avsnittet fra kilden her".
**Done when.** The decision page and the kommune's summary use it. A hard check fails the build when a stored passage is not found word for word in the stored source. The page says that this proves the quote, not our reading of it.
**Learned from.** The corrections to the kommune summaries this week: each fault was a claim nobody could see the ground for. In the six decision sheets 130 of 151 facts can have this now; 21 need a passage.
**Not.** Green ticks, "85 % sikker", or AI that explains why its claim is right.

## 3. One way in per kommune: join the workbench and the decision page (M) · #584

**Why.** A kommune has two places to decide that do not know of each other. In Ålesund they treat the same money with different alternatives.
**What.** The kommune's page has one list, "Saker dere må avgjøre". A matter opens on the decision page: compare, then "Lag saken", which opens the workbench with the same question, facts and alternatives filled in. The workbench links back. Both read one matter with one id.
**Done when.** The same alternative has the same words in both. A kommune without a decision sheet still has the workbench, as today. A test follows the way from the kommune's page to a finished text.
**Decide with** the workbench's builder: which alternatives win where the two differ. Proposal: the decision sheet's, since they are assessed on the same points.

## 4. "Før møtet": a page for the elected member (M, replaces #468) · #585

**Why.** 60 % of members say that cases are decided before they reach the council. They have no page of their own.
**What**, for one matter:
1. What is decided, in two sentences.
2. "Hva er egentlig åpent for dere?": bound by law (with the sentence), bound by something you have said or decided, open.
3. Three to five questions to ask, made from what the sheet says is missing.
4. "Dette kan du gjøre, og når": from kommuneloven §§ 11-2, 11-3, 11-13 and 27-1. Say that the kommune can have its own rules in addition.
5. Two pages to print, with the sources written out.
"Folkevalgt" becomes a role in "Vis som".
**Done when.** On a phone of 375 px, a person who has not seen the matter can say after two minutes what is decided and name one open question. The same facts, words and order as the kommunedirektør sees.
**Not.** A demand that the member writes reasons before voting: in one experiment that made politicians rely more on what they already thought.

## 5. A closed test with planted errors (S, and people) · in #585

**Why.** Every pattern above is an idea until someone finds errors with it.
**What.** Twelve claims, four of them wrong: a wrong figure, a wrong section, a right quote with a wrong conclusion, an old version. Eight to twelve people per role, ten minutes each. Half get links, half get the proof beside the claim. Measure errors found, minutes and false alarms. Ask what they liked last.
**Rules.** Never on the portal: planted errors are invented content. No names are kept. Tell people before they start that there are errors.
**Needs.** Three kommune leaders, some elected members and advisers. Only the owner can open that door.

## 6. "Er dette et krav?": law, regulation and circular side by side (M, part of #465)

**Why.** Kommuner in Norway and Denmark have asked for exemptions they did not need.
**What.** For one requirement: what the law says, what the regulation adds, what the circular adds, each with its own words and date. Then four lines: must, may, how, and "står ikke i teksten". A circular that asks for more than the law gets its own line.
**Done when.** It works for R-35, whose requirements we have read, from both a section and a service.
**Limits.** Never "fritt" and never "ulovlig". "Ikke funnet i teksten" is as far as we go. A jurist decides.

## 7. "Meld videre": from a rule in a kommune to those who made it (S, then L)

**Why.** We found no country where one kommune can follow its own report to an answer.
**Step 1 (S).** From 6: a one-page note with the rule in its own words, what it does here (the kommune's own words and figures, marked as that), whom it protects, and what could be done instead. To copy. We send nothing.
**Step 2 (L): venter på eierens ja.** A public list of proposals already in the open, with what became of them: followed, changed, no because, "vi har ikke funnet noe svar". Never "staten har ikke svart".
**Limits.** Show also those who want to keep the rule. When a duty goes away, the grant can go too: say so, and never call it a saving.

## 8. "Før dere foreslår det": a page for Stortinget (M)

**Why.** A member's proposal has no assessment behind it, and the draft guide for such proposals does not ask about kommuner.
**What.** The adviser picks a section or a service and sees: what hangs on it down to circulars, which kommuner and services it touches, what is known about cost, what nobody has assessed, and whether it has been proposed before. At the end: three draft questions to the minister, each with its source, marked as AI's.
**Builds on** the country page (#567) and the utreder's workbench (#566); it should be a way into them and not a third workbench.
**Done when.** An adviser gets from an idea to three questions with sources in 15 minutes. Advisers from different parties mark every sentence they find slanted.
**Not.** Which party said what, or any count per member.

## 9. What Stortinget asked for, and what became of it, for kommuner (M)

**Why.** Stortinget passed 486 requests to the government in 2025–2026 (our count in its open data). 55 name kommuner in the text.
**What.** The requests that touch kommuner, with their text, date and case, and later what the government reports and what the committee thinks of it. Link from the service or section they concern.
**Limits.** "Vi fant ikke noe om kostnad i vedtaksteksten", never "ikke kostnadsberegnet".
**First step.** Find out whether the status is in Stortinget's open data, or only in a report to Stortinget.

## 10. Keep the decision, and look at it again (M, reworks #470)

**What is new since #470.** The reasons are written after the vote, not before: the minutes need not hold them, so they are easily lost. Each decision gets an outcome card: what we expected, the figure now, the first year a change can be seen, and what else could explain it.
**Words.** "Endret seg etter", never "på grunn av".
**Limits.** Kept in the reader's browser, as in #470. Small figures are left out where a person could be recognised.

## 11. Corrections in the open (S)

**Why.** The project corrects faults quickly, but a reader who used the old text is never told.
**What.** "Meld feil" on one claim, with the claim filled in. One public page: what was wrong, on which page, how serious, and when it was fixed. SSB's own rules for errors are a good model.
**Done when.** The faults corrected in the kommune summaries this week stand there as the first entries.

## Afterwards, by date

A calendar (#467) and staff beside money (#469) stay as they are. Staff matters most: it is the point nobody has assessed in most cells of the decision sheets. Before August 2027: a short way in for newly elected members, as a layer on 4.
