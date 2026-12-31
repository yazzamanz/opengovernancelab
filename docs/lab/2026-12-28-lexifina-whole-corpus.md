---
title: "Lexifina's law texts held against Norsk Lovtidend and against our own, for the whole corpus"
type: lab
date: 2026-12-28
status: proposed
source: "Lovdata's open packs (Norsk Lovtidend avd. I 2001-2025 and 2026, laws and central regulations in force), fetched 26 December 2026, and lexifina/norway-law at commit 3abe2340, which read Lovdata on 29 October to 2 November 2026"
related:
  issues: [578, 556, 466, 501]
---

# Lexifina's law texts held against Norsk Lovtidend and against our own

The owner asked on 28 December 2026 why the portal used Lexifina for three laws only, and not to check the whole corpus. This note has three answers.

1. **Earlier wordings:** 29 laws instead of three. 4,114 sections can say what they said before, against 629. Eleven sections fail the check against the announcements and are held back, and eleven more because Lexifina's newest text is not today's.
2. **Today's text:** 4,066 laws and regulations were compared section by section. No difference is a fault in our text.
3. **The other laws:** their history can be built in part from the announcements since 2001. For 3,803 more sections an announcement prints an earlier wording whole, before the days are checked (counted again on 31 December 2026).

Programs made the comparisons. An AI (Claude Opus 5.6) read what they could not settle. No lawyer has checked it.

## 1. Earlier wordings of 29 laws

| Of 6,082 changes of a section | Changes |
| --- | ---: |
| The act prints the section whole, and the text is the same | 4,470 |
| Worked out from the wording before and what the act says | 1,510 |
| Not settled by the program, read by AI and found right | 89 |
| Not found in the act | 13 |

**The first check was too weak.** Before it was used on more laws, faults were put into the texts on purpose. With the first check, 252 of 266 changes that had not been made at all still passed. The new one works the wording out from the act. The same test on it:

| Fault put in | Passed | Tried |
| --- | ---: | ---: |
| The change was not made | 0 | 1,117 |
| One word is another word | 0 | 1,946 |
| One word is left out | 3 | 1,922 |
| One line is left out | 34 | 1,672 |
| Two lines have changed places | 126 | 1,672 |

So a wrong order of lines inside a section is what the check is weakest on. The 629 sections that were on the portal already pass the new check.

**Held back, because Lexifina's text has a fault or a version is missing:**

| Section | Why |
| --- | --- |
| Straffeloven §§ 5, 8 and 81 | Words run together where a list ends |
| Arbeidsmiljøloven § 1-6, ehandelsloven § 6 | A point in a list has a letter and no words |
| Arbeidsmiljøloven §§ 2 A-6 and 2 A-7 | The act of 2017 that gave the rules under other numbers has no version |
| Eierseksjonsloven § 49 | A slip in the announcement that Lovdata has corrected |
| Finansforetaksloven § 23-3, dyrevelferdsloven § 39 | The text is not complete, or belongs to another act |
| Naturmangfoldloven § 29 | The day is another than in Lovdata's note |

Two sections are shown with a gap, with the act's own words: plan- og bygningsloven § 26-1 and tvisteloven § 34-7 (twice).

Grunnloven is in Lexifina's history and is not used. Its amendments are not announced as acts, so the check cannot follow them.

## 2. Today's text, section by section

**The figures in this part cannot yet be remade.** The scripts that made them were not kept. The `lexifina` connector fetches 29 laws, not the whole corpus, and the rules that sorted the differences into the rows below are not in the repository. The figures are as measured on 28 December 2026.

How they were made: a program held the sections with the same number in Lexifina's text (commit 3abe2340) against the text in Lovdata's packs fetched 26 December 2026. A second reader, sharing no code with the parser, held our text against Lovdata's file.

Both texts come from Lovdata, so that they agree is no independent proof. A difference is still worth reading: it can be a fault in how one of us read the file. So each differing section was also held against Lovdata's own file.

79,467 sections have the same words in both. 932 sections with the same number differ:

| Why they differ | Laws | Regulations | All |
| --- | ---: | ---: | ---: |
| Lexifina leaves words out, mostly tables and lists | 38 | 381 | 419 |
| Lexifina has the words in another order, or run together | 17 | 151 | 168 |
| Ours is newer: Lovdata's note under the section has a change since 20 October 2026 | 45 | 226 | 271 |
| Only signs and formulas are written in another way | 3 | 66 | 69 |
| Other wording, and no such note | 3 | 2 | 5 |

In 32 of the 587 in the first two rows, another part of the same regulation has changed since October, so a few of them can be newer text too. Some of the newer ones also have words left out or run together.

Examples: in the regulation on who sjømannsloven covers ([1986 no. 222, § 7](https://lovdata.no/dokument/SF/forskrift/1986-01-31-222/§7)) a list of points stands after the text that follows it. In [krigsskadeerstatningsloven § 16](https://lovdata.no/dokument/NL/lov/1953-07-17-2/§16) the points a and onwards are gone, and "interesser" and "Kongen" are one word. Helseforskningsloven § 2 is newer with us: the change took effect on 1 November 2026.

The five last ones: in markedsføringsloven § 39 and skatteforvaltningsloven § 15-4 Lexifina has a paragraph Lovdata does not have (below). In straffeloven § 107 they have a slip from the announcement. Two regulations differ in a formula and in the sign ∆.

**Our own text against Lovdata's file.** A second reader, which shares no code with the parser, compared 87,364 sections. No word of the law is missing. What our text leaves out is what [the contract](../contract/CONTRACT.md) says it leaves out: Lovdata's footnotes, and the notes under some tables, which are marked as footnotes too. 13,098 sections, nearly all articles in annexes and treaties, were not compared this way, since the reader did not find them by number.

**What only one of us has.** 24 regulations are in Lexifina's text and not in ours. 6,573 articles of treaties and EU acts are sections with us and have no counterpart by number there. The texts outside sections, such as annexes, were compared by runs of three words. What is missing with us belongs to 22 laws and regulations. 21 of them have changed since Lexifina read Lovdata, by the source's own date. The last is dyrevelferdsloven § 39, where Lexifina's text belongs to another act.

**Two loose ends in the acts themselves.** In both, an act gave a section new paragraphs and did not say what happens to the last one. Lovdata has left the old paragraph out, and Lexifina has kept it. They are on the list of possible faults, not validated:

- [Act 20 May 2020 no. 42](https://lovdata.no/dokument/LTI/lov/2020-05-20-42) on markedsføringsloven § 39
- [Act 22 December 2021 no. 158](https://lovdata.no/dokument/LTI/lov/2021-12-22-158) on skatteforvaltningsloven § 15-4

## 3. Can the other laws get a history from the announcements?

In part. The open packs start in 2001. A section can get an earlier wording only when an announcement since then printed the whole of it, either in the law's first text or in a later change.

These figures are made by [`scripts/count_printed_wordings.py`](../../scripts/count_printed_wordings.py), which says what each of them counts. It was run on 31 December 2026 on Lovdata's open packs: laws in force and Norsk Lovtidend 2001-2025 as last changed 24 December 2026, and Norsk Lovtidend 2026 as last changed 31 December 2026.

| Sections in force in the other laws | |
| --- | ---: |
| All that have words today, without tables or pictures | 22,722 |
| Changed by an act from 2001 or later, by Lovdata's note | 10,292 |
| At least one earlier wording is printed whole | 3,803 |
| Laws with at least one such section | 304 |

The count is made before the days are checked, so it is not what a page can show: with the days checked, 1,884 sections had an earlier wording ([the note on that](2026-12-28-earlier-wordings-from-lovtidend.md), 28 December 2026). The program found no order it could read for 3,938 of the 21,702 changes. Another 251 changes are by acts that are not in the packs read.

The first count, on 28 December 2026, gave 22,316, 10,244, 3,660 and 346, and no order read for 6,985 of 21,948 changes. Its script was not kept, so why the two differ cannot be said.

| Way | For | Against |
| --- | --- | --- |
| **First only the wordings an act prints whole (recommended)** | No text is made up of parts. 4,361 earlier wordings printed whole, before the days are checked. The day comes from Lovdata's note. | Gaps in time, which the page must name |
| Also work out the wordings between them | 6,449 in the first count, which cannot be remade | Applying a change is harder than checking one, and nobody has a key to hold it against outside the 29 laws |
| Ask Lexifina to do more laws | They know the work | We would depend on a small project, and nobody has asked them |

The 29 laws are the test for the first way: what the program builds for them must be the same as Lexifina's checked versions. The sections of laws in force before 2001 that have changed once, in parts, cannot get their old wording from these packs at all.

Regulations were not counted. This is the next step in issue #578.

## Limits

- The check says that a wording follows from the act. It does not say that the act's day is right where Lovdata's note gives no day (664 changes).
- The 89 changes an AI read are marked on the page and in the data.
- The scripts for the comparison in part 2 are not in the repository, and its figures cannot yet be remade. The count in part 3 can, but for the 6,449 in the table of ways.
