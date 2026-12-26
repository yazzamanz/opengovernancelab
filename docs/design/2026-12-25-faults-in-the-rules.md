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

## Add a finding

1. `python scripts/rule_faults.py template > finding.json`, and fill it in: the source's own words, the exact place, what it does not fit with, what is wrong, why it matters, and the correction.
2. `python scripts/rule_faults.py add finding.json --packs FOLDER`. It refuses a finding whose words do not stand in the text, one that lacks its proof, and one that is there already.
3. Open a pull request with the one new line.

`fix` is given only when the right words are known. When the body has to choose, leave it null and say in `fix_nb` what the choice is. Never write that a law is repealed because it is not in the packs. Do not name a private person, and do not single out kommuner that repeat a fault made elsewhere: the finding belongs to the text where it began.

## The weekly check

Once a week a scheduled AI session does this:

1. Fetch Lovdata's two open packs and run `python scripts/rule_faults.py check --packs FOLDER`. A program compares; the session reads only what has changed.
2. For each finding whose words have changed: read the new text. If it is put right, `close ID --how fixed` with the new words and their address. If the text only moved or changed in another way, correct the line or leave it.
3. For a source outside the packs: open it where it can be opened, and run `read-again ID` when the words still stand. If it cannot be opened, change nothing. The page shows the day it was last read. The building checklists are read from the directorate's own open service, `https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/{category}`, and each finding links to the point itself on the directorate's page.
4. Open a pull request only when something has changed.

A finding that has been put right stays on the page, with the date and the new words. Until somebody has read a changed text the page says "Teksten er endret", and that we do not know whether it is right now. `close ID --how not_a_fault` is for a finding that was wrong, and the page then says why.

## What is left to people

The body that owns the text decides whether it is a fault and how to correct it. Nothing is sent to anyone from here: the owner decides that. A reader who sees that a finding is wrong can say so with the button on it.
