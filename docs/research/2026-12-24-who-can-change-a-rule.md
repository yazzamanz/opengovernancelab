---
title: "Who can change a rule: how often a program finds the body the law names"
type: research
date: 2026-12-24
status: proposed
source: "Read by two AI sessions on the law text of the live build of 24 Dec 2026 (Lovdata's open packs). No person has checked it."
related:
  issues: [593]
  prs: []
---

# Who can change a rule: how often the program is right

A regulation's header names the sections it is made under. `ogl_publish/rulepower.py` finds the sentences in such a section that let a body make regulations ("Departementet kan gi forskrift om ...") and the bodies they name. The section page shows the sentence and the body, and this note says how far it can be trusted.

## What was done

1. **To make the rule:** 60 of the 5,367 regulations in the build were drawn at random, and the sections they rest on were read. These are not used below, since they shaped the program.
2. **To measure it:** 150 other regulations were drawn, and one section at random from each of the first 100 that had one we had not seen. 28 of the regulations had no section as basis in the build.
3. **Second reader:** an AI session of its own read the 100 sections one by one and wrote down which bodies each lets make regulations or general rules. It did not see the program's answers and used no program to find its own.
4. The two were compared once. The program was not changed after that.

## What it showed

| | of 100 sections |
| --- | --- |
| Same bodies, or both found none | 91 |
| The program found fewer than the reader | 9 |
| The program named a body the reader did not | 0 |

24 of the 91 are sections where both found none; four of these have no text. The reader found a body in 76.

**What it missed:** names it does not know (NOKUT, Norges vassdrags- og energidirektorat), "Styret selv", a value "fastsatt av departementet i forskrift", "overgangsregler", "produktforskrift", "særregler", and two places where the reader too was unsure whether a regulation is meant.

## What it does not show

- Both readers are AI. A lawyer may read some of these in another way.
- 100 is a small sample. No fault among the 69 sections where the program named a body does not mean that there are none in the rest.
- It was measured section by section. A regulation often rests on several, and the program cannot say which sentence it was made under.
- **Passing on of power is not measured and not read.** "Kongen" or a ministry can have let another body make the rules. The page says so for "Kongen".
