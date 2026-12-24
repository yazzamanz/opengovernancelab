---
title: "The ministries' remarks to each section, read from the government's bills in Kudos"
type: lab
date: 2026-12-24
status: proposed
source: "kudos.dfo.no, DFØ's open collection of public documents, read 24 December 2026; Lovdata's open packs (NLOD 2.0)"
related:
  issues: [151, 574]
---

# The ministries' remarks to each section, from Kudos

regjeringen.no does not let programs read the bills. DFØ's open service Kudos has them, with an open list and the files. This note says how many remarks were read, how they were tied to sections, and what is missing.

## Measured on 24 December 2026

| | |
|---|---|
| Bills with law text, sessions 1999-2000 to 2026-2027 | 2,067 |
| of them read (the files of the other 5 do not allow copying) | 2,062 |
| of them with remarks under a heading for each section | 1,718 |
| Remarks | 33,049 |
| Bills behind an act that made or changed a section of today's laws | 2,016, of them 2,007 read |
| Remarks tied to a section | 21,969, under 15,993 sections |
| of them followed to a new number | 169 |

Not tied, and why: the headings name a law the act did not change (5,241); no heading names the law (4,072); the act did not make or change the section that has the number today (3,590); the section's title is another (822); the heading speaks of a number that is gone (185). 43 paragraphs seemed to name a private person and were left out.

## Three traps

1. **Two columns.** Kudos' plain text mixes the columns where a heading breaks one. A remark can then stand under the wrong section. The connector reads the PDF line by line instead, with the place and the size of each line.
2. **Stortinget renumbers.** In about one of four new laws, sections have other numbers in the act than in the bill. The titles of the sections decide: a remark whose title does not fit is not tied, and it is followed to another number only when one title fits and the law was new. Laws whose sections have no titles cannot be checked this way.
3. **Many laws in one bill.** "Til § 4" says nothing by itself. The law is taken from the heading, from the headings above it, or from the act when it made or changed one law only.

## Checked against the text

Two samples of 50 tied remarks were drawn (seeds 574 and 575). An AI (Claude Opus 5.6) read each remark beside the section, and a second program (`pdftotext`) took the text out of the same page. 99 of the 100 stood under the right section. The wrong one, in the first sample, shared only the word "krav" with the title of its section; the rule for titles was made stricter, and the second sample was drawn after that. Both were drawn before 118 encrypted bills could be read; 20 more (seed 621), only from those, all stood right. No lawyer has read them.

The first version set words in italic together ("Førsteledd") in 2,829 remarks, because it dropped a space that is a piece of its own in the PDF. QA found it on #621. My first comparison with `pdftotext` had left out the spaces and could not see it. After the fix, the words of 160 bills (704,502 words and numbers, seed 1) were compared one by one with `pdftotext`: 38 differ, most often in where a word is cut at the end of a line.

A later reading of the code on #621 found three more faults, all put right:

- A heading of another chapter or law in the text's own typeface ("Til nr. 22 (endringer i ligningsloven)") did not end the remark above it. 120 remarks in 50 bills had such a heading, often with text about another law, at their end.
- A line that starts with a small figure, and headings in small letters in scanned bills, were taken for footnotes and dropped. 40 remarks in 27 bills got text back, and 20 remarks are new.
- A page with an error, or a file cut short, was stored as "not read" for good. It is now asked for again in the next run.

The three samples above were drawn before this. I read 25 of the 120 shortened remarks: what was cut off belonged to another chapter or law in all of them.

## What is missing

- Bills behind acts from before 2001, since Norsk Lovtidend's open packs start there.
- Footnotes, and tables in small type.
- Bills where the remarks have no heading for each section, and the general chapters of every bill.
- Five bills whose files do not allow copying.
- Laws proposed by members of Stortinget.
