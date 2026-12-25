---
title: "Who can change a rule: how often a program finds the body the law names"
type: research
date: 2026-12-24
status: proposed
source: "Read by two AI sessions on the law text of the Lovdata's open packs, 24 and 25 Dec 2026. No person has checked it."
related:
  issues: [593]
  prs: [661]
---

# Who can change a rule: how often the program is right

A regulation's header names the sections it is made under. `ogl_publish/rulepower.py` finds the sentences in such a section that let a body make regulations ("Departementet kan gi forskrift om ...") and the bodies they name. The section page shows the sentence and the body, and this note says how far it can be trusted.

## Two versions

**The first version was wrong in a way its own measurement did not show.** It took any "forskrift" later in a sentence as the act of making one. On 100 drawn sections it named no body that a second reader did not, but QA went through all the sections and found bodies named that the law gives no such power: "Dokumentet kan sendes elektronisk … bestemt av departementet i forskrift" gave "Dokumentet", and a sentence on a fine gave the body that gives the fine. At least 21 regulations were affected. A sample of 100 is too small to find a fault that is that rare.

**The second version** asks that the body is the one that makes the rules: "X kan gi forskrift", "X kan i forskrift …", "X fastsetter … i forskrift", "nærmere regler gis av X". Only words from a closed list may stand between. QA's sentences are tests that must give no body.

## What was done

1. The second version was run on all 5,946 sections that regulations rest on. It finds a sentence in 4,275 of them. The AI session that wrote it read the sentences that name another body than "Kongen" or "departementet", those found by the less usual forms, and most of those that the first version found and the second does not, and corrected the program until it saw no wrong one. Plain sentences such as "Departementet kan gi forskrift om …" were not read one by one.
2. Then 200 sections were drawn at random from those not used for the first version.
3. **Second reader:** two AI sessions of their own read 100 each and wrote down which bodies the section lets make regulations or general rules. They did not see the program or its answers and used no program to find theirs.
4. The two were compared once. The program was not changed after that.

The sample is kept in `core/publish/checks/rule_power_reading.jsonl`: the section, the reader's bodies and note, the program's bodies, who read and when. A test counts the figures below from it.

## What it showed

| | of 200 sections |
| --- | --- |
| Same bodies, or both found none | 182 |
| of these, both found none | 37 |
| The program found fewer than the reader | 18 |
| The program named a body the reader did not | 0 |

The program named a body in 145 of the 200.

**What it missed:** power given in other words ("etter de regler som departementet bestemmer", "forskrift gitt av Kongen" where nothing else gives the power, "bestemmer i forskrift eller i det enkelte tilfelle"), a body named earlier in the sentence ("Kongen kan gi … rett til å være vigsler, og gir forskrift om …"), spelling mistakes in the law ("Forurensingsmyndigheten", "fyresegner"), and lists. In eight of the 18 the reader was in doubt too, mostly because the text does not say "forskrift".

## What it does not show

- Both readers are AI. A lawyer may read some of these in another way.
- **None wrong in 145 does not mean none wrong in all.** With that sample, up to about 2 of 100 could be wrong without one being drawn. The sample was also not fully held out: the unusual sentences of all sections were read while the program was corrected (step 1), and some of these 200 can be among them. QA later read all the sentences that name another body than Kongen or departementet, and the unusual ones about those two, and found none wrong.
- It was measured section by section. A regulation often rests on several, and the program cannot say which sentence it was made under.
- **Passing on of power is shown, not read.** Where the header names an act whose title says that it passes power on ("Delegering av myndighet til Luftfartstilsynet …"), the page links to it. 1,966 of the references to a basis go to another regulation, and about 1,500 of those are to such acts. Whether the act covers this regulation, the reader must see there. For every body the page says that the power can have been passed on.
