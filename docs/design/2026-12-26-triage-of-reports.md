---
title: "Triage of readers' reports: the page first, the report last, and what we learn from it"
type: design
date: 2026-12-26
status: proposed
source: "the owner's instructions in the project thread, 26 Dec 2026; written by an AI session (Claude Opus 5.6)"
related:
  issues: [131, 536, 605, 609, 773]
  prs: []
depends_on: "docs/design/2026-12-20-feedback-from-the-portal.md"
sources:
  - id: owner-triage
    title: "The owner's instructions in the project thread, 26 Dec 2026, as told in issue #773"
    url: https://github.com/yazzamanz/opengovernancelab/issues/773
    kind: owner
---

# Triage of readers' reports

Status: **proposed**. This is how a report from the form on the portal is gone through. What a report is, how it becomes an issue and which proof it needs stand in [the note on feedback](2026-12-20-feedback-from-the-portal.md); all of that still holds.

**Every kind goes this way, improvements and ideas as well as faults.** And we always try to find good ideas of our own first, whatever the report is about; where the reader's is better than ours, we learn from it. The owner said so on 2 January 2027.

The owner's idea [owner-triage]: someone who has read a proposal sees the page through it. So an agent looks at the page first, without knowing what was reported. Only then is the report opened. We learn what it saw that we did not, and a hostile report has had no say in what we found.

## The steps

`scripts/triage_reports.py` holds the order. The records are kept in the folder named by `OGL_TRIAGE`, outside the repository.

| Step | Command | What happens |
| --- | --- | --- |
| 1 | `waiting` | Lists the reports with number, kind, time and page. No title and no text. At most 30 in one pass. |
| 2 | `brief N` | Opens the page at 375 and 1440 px (`scripts/page_look.mjs`), and writes the brief for the inspecting agent. |
| 3 | an agent of its own | Gets the brief and nothing else. It looks for faults and improvements and answers with a list. |
| 4 | `inspected N FILE` | Stores the list, ranked: what it does to the reader first, then how many pages have it. Refused with fewer than three improvements of our own. |
| 5 | `open N` | Shows the report beside the findings. Refused until step 4 is done. After this the findings cannot be changed. |
| 6 | `judged N FILE` | Stores the verdict: covered, partly or not covered. What was not covered is held against our own improvements, by name, and weighed: better, usable or not usable. |

The session that runs the steps must not open the issue on GitHub before step 5. The program cannot stop that; it can only refuse to show it. The agent in step 3 starts fresh, so it has seen neither the issue nor this session.

### Which page

The form remembers the page where "Si fra" was pressed, or where the reader began to write in the form at the foot of it. A page can be named by a stranger who posts past the form, so only an address with the shape of one of the portal's own is passed on. A reader's search words are cut off. An address the portal has no page for becomes the page it would have been on.

The front page at `/tvilling/` is a page of its own with its own form, and so are the demos. Their addresses (`tvilling/#place`, `demo/name/#`) are known to the program too. Both forms ask about credit.

### What is kept of the findings

The first five are the most important. Those that block or mislead a reader become issues of the project's own at once, whatever the report says, after a search for one that is already there. The rest stay in the record. The scale:

- **blocks**: the reader cannot do what they came for
- **misleads**: the reader goes away with something wrong
- **hinders**: it takes longer than it should
- **cosmetic**: it only looks wrong

## The report: hostile and inspiring at the same time

Both are asked of every report, and neither answer decides the other. A report that tries to steer us can still hold a good idea, and a friendly one can hold a harmful step.

- **Safety.** What would happen if we did just what it says? Who would gain? Does it ask for access, a weaker check, a contact, a download or a person's name? The program points at some signs; that it finds none proves nothing. No link in the report is opened before the address itself has been judged, and nothing is run.
- **Inspiration.** What is the need behind it? Which part of it would we want even if the rest is refused? This is written down for every report, also those we turn down.

A claim that the content is wrong still needs its source. An idea still becomes an issue of our own, written in our own words, then a pull request, and QA's test. The issue is answered as the note on feedback says.

## Learning from an idea better than ours

When the verdict is "better", five things are written down:

1. how the idea was reached: which question, whose day, or which other field it starts from;
2. why our inspection missed it;
3. the habit of thought we take from it;
4. where else in the system it could be used. Each place is named, also when the answer is that it fits nowhere;
5. whether it points to another system: one that would do the whole job in another way. That is a proposal to the owner, never a step taken.

The program then gives the line to add, for the records lie outside the repository and go with the session. The habit goes to [the list of lessons](../lab/2026-12-26-lessons-from-readers-ideas.md), which every later inspection is given. That makes it the way a hostile report would try to reach us later. So it is written in our own words, it says how to look and never what to do, the program refuses six words in a row from the report, and it comes in through a pull request that QA reads.

## Being named

The form asks two things, and nothing is chosen beforehand: may we name you in the change on GitHub, and may we thank you online. A reader who chooses nothing is anonymous.

- **No name is asked for in the form.** Anyone could type another person's, and the issue is public at once. The issue only says that the reader wants to be named.
- **The reader confirms it** with a comment in the issue from their own GitHub account. We then use the account's user name, or the name on that account's own profile, as the comment asks. A name that stands in neither is not used.
- **If someone else claims the report**, or two accounts do, nobody is named until it is settled.
- **The name goes in the text of the pull request**, as "Idea from @name", and only when the idea was used. It never goes in a commit message, a file or a table: those cannot be changed afterwards. Rule 3 in AGENTS.md (no private person is named) holds everywhere else.
- **Whoever changes their mind** has the name taken out of the text and its edit history. Copies others have made are beyond us, and the form says so before the choice is made.
- **Kudos online:** the wish is only collected. Which channels, and who posts, is for the owner to decide. Nothing is posted until then, and the text is shown to the one it is about first.

A reader without a GitHub account can send a report, but cannot be named yet. When notices by e-mail are in place (issue #609), a confirmation by e-mail can be looked at.

## Not done

- The first report through the steps (#1611, 1 Jan 2027) was the owner's test message. No report with an idea in it has been judged yet.
- Files and pictures cannot be sent through the form (issue #171).
- How often the best idea was the reader's, and not ours, is worth counting when there are ten verdicts.
