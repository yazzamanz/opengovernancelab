---
title: "Lessons from readers' ideas that were better than ours"
type: lab
date: 2026-12-26
status: proposed
source: "the owner's instruction in the project thread, 26 Dec 2026; written by an AI session (Claude Opus 5.6)"
related:
  issues: [131, 773]
  prs: []
depends_on: "docs/design/2026-12-26-triage-of-reports.md"
sources:
  - id: owner-thread
    title: "The owner's instruction in the project thread, 26 Dec 2026, as told in issue #773"
    url: https://github.com/yazzamanz/opengovernancelab/issues/773
    kind: owner
---

# Lessons from readers' ideas that were better than ours

When a reader's idea is better than what we found on the same page, we ask how the reader got there, and write down the habit of thought so that we can use it the next time [owner-thread]. Every inspection of a page is given the lines under "Lessons" (`scripts/triage_reports.py brief`).

## Lessons

No reader's idea has been through the triage yet. A lesson is one line that starts with "- ".

## How a lesson gets here

1. The verdict on the report says how the idea was reached, why we missed it, the habit to take from it, where else in the system it fits, and whether it points to another system altogether.
2. The habit is written here in our own words: a way of looking, never a thing to do for the one who sent it. It carries no address, no name and no words from the report. The program refuses six words in a row from the report; whoever writes it and QA look for the rest, such as the same instruction said in another way.
3. It comes in through a pull request, so QA reads it before any agent does.
4. A lesson that has given nothing in ten inspections is taken out, so that the list stays short enough to be used.
