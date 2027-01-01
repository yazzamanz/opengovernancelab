---
title: "Readers' proposals: a daily job looks into them, and a person says yes before they are shown"
type: design
date: 2026-12-29
status: proposed
source: "the owner's words to the UI session, 29 Dec 2026, as told in issue #1290; written by an AI session (Claude Opus 5.6)"
related:
  issues: [969, 1290]
  prs: []
depends_on: "docs/design/2026-12-26-triage-of-reports.md"
sources:
  - id: owner-proposals
    title: "The owner's request of 29 Dec 2026, as told in issue #1290"
    url: https://github.com/yazzamanz/opengovernancelab/issues/1290
    kind: owner
---

# Readers' proposals

Status: **proposed**. The owner wants people to be able to hand in their own proposal for an improvement, and a small job that picks the proposals up, looks into them and fills the portal [owner-proposals].

## The way of a proposal

1. A reader sends a proposal with the form on the portal. It becomes an issue with the labels `feedback` and `feedback:forslag`, as [the note on feedback](2026-12-20-feedback-from-the-portal.md) says.
2. Once a day a scheduled task starts a new AI session. It runs `scripts/reader_proposals.py waiting`. When nothing waits, it stops there.
   Until that task has the repository, the operator's session looks every hour, for proposals as for faults, and starts a session when something waits.
3. It takes at most three. Each goes through [the triage](2026-12-26-triage-of-reports.md) first: the page is inspected, at least three improvements of our own are found, and only then is the proposal opened and held against them. It is the same way as for faults (the owner, 2 January 2027).
4. The session finds the sections and services the proposal touches, whom it is for, and at least two ways to go with what speaks for and against. It writes a draft in its own words, and `add` checks it.
5. The new lines come as one pull request with the label `owner-decision`. **It is not merged before the owner has said yes to it.**

The task is a scheduled Claude session, as for the weekly check of faults in the rules. So there is no new workflow and no new key.

## The list

`core/publish/proposals/reader_proposals.jsonl`, one proposal to a line. `python scripts/reader_proposals.py template` says what each field is. Every line has `generated_by` and `review_status: unreviewed`. A proposal that is not taken further is on the list too, with why, so that it is not looked into again.

The build does not read the list yet. The page with the improvements is a prototype; when it comes to the portal, it shows the lines there, with "Forslag fra en leser" apart from what AI has added.

## What is held by the program

- The triage is done before a line is let in.
- The draft does not have six words in a row from the report. It has no name that the project's own search for names finds, no e-mail address, phone number or birth number, and no address on the web in its text.
- The words from each section stand in Lovdata's open packs, and each service is in the project's list.

What it cannot hold: that a name it does not know is left out, that a source says what the draft claims, and that the session does not follow a stranger's words. The person who says yes reads the draft with that in mind.

## Not done

- The form can send since 1 January 2027 (issue #969). No proposal has gone this way yet.
- Nobody tells the reader what became of the proposal, beyond the notice by e-mail that the note on feedback describes.
