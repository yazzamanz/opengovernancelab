---
title: "Lovlab as a laboratory: write a change, see what it hits, judge it, and let your own AI look too"
type: design
date: 2026-12-26
status: proposed
source: "the owner's request in the project thread, 26 Dec 2026 (a better workflow for the interconnections, what a change hits, and a way to connect one's own AI); worked out by an AI session (Claude Opus 5.6) on the live portal's data"
related:
  issues: [18, 161, 165, 306, 460]
  prs: []
sources:
  - id: leximpact
    title: "From Paris: Inside LexImpact's Digital Toolbox for Lawmakers"
    url: https://modparl.substack.com/p/leximpact
    kind: independent
  - id: leos-poc
    title: "Interoperable Europe: proof of concept on context-aware legal verification in LEOS, final report"
    url: https://interoperable-europe.ec.europa.eu/sites/default/files/document/2025-06/poc-context-aware-legal-verification-final-report_0.pdf
    kind: government
  - id: webmcp
    title: "WebMCP browser support, read 26 Dec 2026"
    url: https://webmcpinspector.com/webmcp-browser-support/
    kind: independent
---

# Lovlab as a laboratory

Status: **proposed**. What the page does and why, and what is left.

## What was wrong

The lab was a column of counts. It could not say which part of a section a link names, it had no place to write the change, and it gave the same answer whatever the change was. A laboratory has a loop: look, try, observe, judge, compare.

## The five steps

1. **See.** The section stands in the middle of tiers like those of the law pyramid: what it builds on is above, and laws, regulations, guidance, services and forms are below. Each place opens with its own words. "Følg trådene tre steg ut" goes on from place to place and names the way back.
2. **Try.** The text is edited ledd by ledd. The map answers while the reader writes.
3. **Judge.** Each link gets one of four states, and the reader writes a judgement beside it.
4. **Ask your own AI.** The reader copies a package (the change, the linked texts, the task, the format of the answer) to any AI and pastes the answer back.
5. **Compare.** Up to six tries side by side, and the change written the way an amending act writes it.

## What the program can say

| State | When |
| --- | --- |
| Må rettes | The link names a ledd, a point or the section, and that is gone or has another number; or the sentence a regulation is made under no longer stands |
| Må leses | The link names a ledd that is changed, or the linked text repeats words or a number that are taken out |
| Kan være berørt | It is linked to the section, and the program sees nothing more |
| Står likt | It names a ledd that is as it was |

It rests on three things already in the build: Lovdata's own link address names the ledd ("lov/2023-06-09-30/§4-5/ledd/2"), the sentence that gives the power is found by `ogl_publish.rulepower`, and the texts themselves. When the ledd cannot be counted as the source counts them, no reference to a ledd is judged, and the page says so. In six documents (five laws and one regulation), 1,096 of 1,101 sections with text could be counted.

**An example on real data.** Change "12 timar" to "15 timar" in opplæringslova § 4-5 second ledd. The lab points to opplæringsforskrifta § 2-2, which names that ledd and says "dei tolv timane" with the number as a word.

## The reader's own AI

- The portal still calls no model. The reader carries the text, or an AI in the reader's own browser fetches it.
- An answer passes one gate (`labModel.readAnswer`): each finding names a source in the package and quotes words that stand in it. What does not is held outside and named with the reason. A quote that is found shows that the words stand there, not that the AI is right, and the page says that.
- Everything from an AI is marked "Fra din KI" or "Forslag fra KI" with the model as it names itself, the day and "Ikke validert". It is shown as text only.
- **WebMCP** is a draft standard that lets a page offer tools to an AI in the browser. On 26 December 2026 it was in ChatGPT's desktop app and Opera, on trial in Chrome and Edge, and not in Firefox or Safari [webmcp]. The page registers two tools where the browser has it. This has been tried with a stand-in in the tests and not with a real assistant. In Chrome it also needs a trial token, which is the owner's to ask for.

## What others do

LexImpact, for the French parliament, lets members change figures in tax and benefit law and see the effect in money, and keeps the core free of AI [leximpact]. A trial in the Commission's drafting tool LEOS suggests references and definitions in a side panel, where the drafter confirms or discards them [leos-poc]. The lab takes from the first that the core is counted and can be repeated, and from the second that each suggestion is the reader's to keep or drop.

## What is left

- A link that carries a try to another person. Today it is copied as text.
- An MCP server, so that an assistant outside the browser can ask the lab. It needs a function on the host, and that is the owner's decision.
- Places that build on a section without naming it are not found, and local regulations are not in the data.

## The money (added 26 December 2026)

The owner asked for the lab to use the same money figures as the pyramid. Step 4, "Se budsjettet", shows this year, next year, the change and the share, at three levels with the closest first:

1. **The posts that pay for what the section is about.** 60 pairs of law and budget made by an AI model, unreviewed: 51 for spending ("Utgifter") and 9 for income ("Inntekter"), such as the tax laws. The owner on 26 December 2026: a budget consists of both. The reader can try a percent and see kroner and the new share.
2. **What the kommuner pay**, from their accounts, beside the state's general grant. The budget does not say how much of the grant goes to one service, and the page says so.
3. **The ministry's whole budget**, said to be the ministry's and not the section's.

None of the three is the cost of a section. The lab does not guess what a change of the text costs: the percent is the reader's own.

A trap found on the way: the older pairs in `core/ontology/ogl_ontology/budget/data/state_budget_links.csv` tie opplæringslova § 4-5 to chapter 225 post 62 as free half days in SFO. In the budgets for 2026 and 2027 that post is a grant to SFO in areas with poor living conditions, and the free hours are paid through the general grant. So each new pair names the titles it was made for, and the build drops it when the titles change.

## Scenarios

The owner on 26 December 2026: "integrate it with lovlab to make it possible to explore scenarios and what laws and regulations must change". The page `#lab/scenario/<code>` takes a set of choices from the simulator and shows, for each, the sections an AI model tied to it, in five groups, each headed as the model's reading: the law must change, it may have to change, an international agreement sets limits, the Storting decides it each year, and the law allows it today. Each section opens in the lab, where the reader writes a new wording. Without a code the page lists the choices, so it can be used before the simulator is on the portal.

Lovlab never turns a wording into a number, and the simulator never turns a number into a wording: the reader does both. The ties are unreviewed. Regulations are among them, and an adopted law that does not apply yet is marked so. The choices, their names and ranges are the simulator's. The link back to the simulator comes with the simulator's own page.

## Several laws at once (added 26 December 2026)

The owner asked on 26 December 2026 whether the lab could carry a study like the one Helsedirektoratet has made of the alcohol rules, and whether people could take a package to their own chatbot, develop ideas there and bring them back. A trial on the live portal showed what was missing: a change of the ten years in alkoholloven § 1-7b said nothing of § 1-7c (ten years) or serveringsloven § 6 (five years), because no link in the data joins them.

The page `#lab/felt/<document id>+<document id>` takes up to twelve laws and regulations. The address is the whole selection, so no file or route is added.

- **Alike, with different numbers.** Every sentence is set beside every other. Two are alike when they share at least half of their words, where a rare word weighs more than a common one. Numbers that name a place (a section, a ledd, a chapter) are left out. In the six alcohol documents this gives 9 places between two documents and 33 within one. It is a count of words: it finds no rules that say the same in other words, the limits (half, five words) are chosen by looking at these six documents and have not been measured, and it never says that a difference is a fault.
- **One try over all of them.** The effects are the links of each changed section, judged as in the lab for one section, and the sentences that are like a changed one and stand as they did.
- **One package, one paste.** The package has the chosen sections (at most 40) and a way to work step by step. The answer names its sources by number, and those numbers are kept, so the reader can take in more sections before the answer comes back. A finding needs a quote that stands in its source. A proposal comes in whole or not at all.

An AI model picked the six alcohol documents, and the page says so. The regulation on excise duties from 2001 is left out because the new one replaces it on 1 January 2027. The older money and scenario steps are not on this page yet, and neither is the reader's own judgement of each link.
