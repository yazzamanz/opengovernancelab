---
title: "Earlier wordings of laws, taken straight from Norsk Lovtidend"
type: lab
date: 2026-12-28
status: proposed
source: "Lovdata's open packs (Norsk Lovtidend avd. I 2001-2025 and 2026, laws in force), fetched 26 December 2026"
related:
  issues: [578]
---

# Earlier wordings of laws, taken straight from Norsk Lovtidend

Lexifina has a history of 29 laws ([the note on them](2026-12-28-lexifina-whole-corpus.md)). For the others, a program (`printed.py` in the connector `lexifina`) now takes each wording that an announcement since 2001 prints whole. **1,884 sections in 243 more laws can say what they said before**, with 2,087 earlier wordings. With the 29 laws that is about 6,000 sections.

No AI has read these texts, and no lawyer has checked them.

## How sure is it?

The program was run on the 29 laws that were already checked, and the two results were compared.

| Earlier wordings it gave | Count |
| --- | ---: |
| The same words and the same period as in the checked history | 498 |
| The same words, but the period is divided in another way | 3 |
| Other words | 0 |
| The section is held back in the checked history, so there is nothing to compare with | 2 |

The three are in markedsføringsloven §§ 48, 48 a and 48 b. In two of them an act printed the section again without changing a word. In the third, an act changed nothing in the words, and the program shows a gap because it cannot tell.

This says how good the program is on 29 laws. It is no proof for the other 243.

## What it shows, and what it leaves open

- It takes only wordings that are printed whole. It does not work out a text from «første ledd skal lyde». The time after such a change is shown as a gap with the act's own words. 676 of the sections have one or more, 1,110 in all. For 162 of them the program did not find the words in the act, and the page says so.
- The page never says what a section said before the oldest wording we have, only that we do not have it.
- The newest wording must be today's text, or today's text must follow from the wording before and the act.
- Every act that changes the law is read, not only those in Lovdata's note. The note begins anew when a section is rewritten, and leaves out what was before.

## Why the other sections have none

8,459 sections have been changed since 2001 without an earlier wording here:

| Reason | Sections |
| --- | ---: |
| No earlier wording is printed whole since 2001 | 3,975 |
| We do not know the day a change took effect | 2,276 |
| An act in the note is not in the packs, as a rule because it is from before 2001 | 790 |
| The section had another number before | 502 |
| Another act may have changed it, and the note does not name it | 352 |
| The law took effect in parts | 193 |
| Today's text does not follow from the wording before and the act | 177 |
| Two changes took effect on the same day | 146 |
| The newest announced wording is not today's text | 48 |

[The earlier note](2026-12-28-lexifina-whole-corpus.md) counted 3,803 sections for which an announcement prints an earlier wording whole (3,660 in its first count). That is before the days are checked. The unknown days are the largest group that can still be helped: many of them stand in the decrees that set an act in force, which are in the same packs.
