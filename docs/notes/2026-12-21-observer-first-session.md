---
title: "Observer, first session: the learning loop, the owner's queue and the state of the infrastructure"
type: notes
date: 2026-12-21
status: draft
source: "the owner's request in the project chat on 21 Dec 2026 to set up a third-loop observer after a double-loop learning instruction; written by the observer session (AI) from a fresh clone of main at 40b97b4, the GitHub API and public reports; nothing in the repository was changed before this note"
related:
  issues: [122, 151, 152, 153, 161, 165, 166, 171, 176, 198, 199, 200]
  prs: []
---

# Observer, first session

The observer is a third loop over the two that build and test. It changes nothing on its own; it counts, reads and proposes. This note follows the instruction's first-session order: fill in the roles, run what exists, write down what was found, and hand the two most blocking findings on as needs with their tests written first.

## 1. The system, filled in

| Item | In this system |
|---|---|
| The doer (first loop) | The builder session: issues, branches, pull requests. |
| The reflector and tool builder (second loop) | The QA session: reads, tests, merges; its tools live outside the repository (`~/DayZero/ogl-qa-battery`), see #176. |
| The observer (third loop) | This session, started from the owner's project. |
| The owner | The repository owner. Decides direction, sources, policy, priorities. |
| Where learnings are recorded, and the verifier | **No register.** Learnings are prose: section 7 of the handover note, AGENTS.md section 4, PR reviews. No verifier. *First finding.* |
| Where a run is stored | A pull request and its QA review comment. There is no run folder and no learning report per run. |
| Where changes are proposed, decided and measured | Proposed in issues and design notes; decided by the owner in chat; **measured nowhere** (#198 and #200 are open, nothing counted yet). *Second finding.* |
| Where asks between roles are listed | Session messages between builder and QA, which do not travel. Asks to the owner are spread over issues (#151–#153, #165, #166, #171, #199) and chat. **No single page.** |
| Where your notes go | `docs/notes/` in the repository (this file); the project's memory for the owner's chat. |
| What must never leave the machine | Tokens and credentials (Netlify's `GITHUB_FEEDBACK_TOKEN` is the owner's); QA's hold-out samples, on purpose, so code is not fitted to them. |
| What needs the owner's yes | Handover note section 1: licences and new sources, anything that publishes about people, `accepted` status on a document, settings and tokens, self-publishing workflows, running strangers' code. |

## 2. What I ran (exit codes; nothing changed)

On a container that had never seen the project, Python 3.13, `pip install -e ".[dev]"`:

- `pytest -q`: **951 passed, 47 skipped**, exit 0, 18 s. The skips are the pack tests (no Lovdata packs here), as AGENTS.md says.
- `scripts/docs_lint.py`: ok, exit 0. Its own tests: 64 passed.
- GitHub Actions, last 100 runs: tests 42/42, docs-lint 34/34, connector-tests 24/24 without a failure.
- `check_graph.py`, `check_export.py`, `check_against_live.py` need a build or the live site and were **not run**.

So the code starts clean from a fresh copy. What does not start clean is everything the roles have learned (section 3).

## 3. Findings

The figures below are as of main at 40b97b4 on 21 Dec 2026 and will drift; any page built from them should compute them, not copy them.

What works, first: main is protected, every merge has a green check, QA's median time from pull request to merge is about half an hour (99 merged, longest 10.6 h), the docs linter holds the front matter, and the hard rules in AGENTS.md are written as checks where they can be.

1. **Most learning is prose, and it lives outside what travels** (patterns 1 and 3). QA's warnings ("do not let a string test stand in for looking", the 901 px page, "Ikke validert" where the claim stands) are text in a handover note. QA's suite runner, merge guard, browser scripts and a `LESSONS.md` are in `scripts/qa/` on QA's working branch `claude/great-shannon-6a6b37`, not on main (#176). A session that starts from main starts with none of them running.
2. **The loop is open** (pattern 2). The proposal to Digdir promises measured results (missed references for UC1, reference precision for UC2, alert quality for UC5). None exists. No change so far named its count before it was made.
3. **The owner is the queue** (pattern 7). Two producers ask; one person answers, in chat, with no list. Questions waiting on the owner are scattered across at least eight issues. Nothing counts asks against answers.
4. **Infrastructure debt.** 111 branches on GitHub: 67 already merged and not deleted, 44 not merged, many from the first days (`claude/4-id-normalisation`); `claude/great-shannon-6a6b37` is QA's working branch and is not stale. Seven pull requests open at once, against the handover note's own advice of two or three. Issues #8–#23 from the first epics still carry `needs-qa` and `start-now` labels that no longer mean anything; `track:claude` and `track:builder` predate the two-session model. No issue is labelled `agent-ready`, so AGENTS.md section 1 leads an outside agent to nothing.
5. **The seed pack does not exist.** A new entity gets AGENTS.md, CONTRACT.md and a long handover note. It starts with zero learnings running beyond the test suite.

## 4. The two needs handed on

### Need A: a learning register with a verifier

A file `docs/learning/register.yaml` where each learning is one entry: `id`, `rule` (one sentence), `origin` (issue, PR or review), `mechanism` (`prose`, or the path of a test, check or script that enforces it), `status` (`prose`, `running`, `retired`), and `measure` (what count shows it holds). A script `scripts/learning_check.py` that CI runs, and that prints the counts.

Test cases, written first:
1. An entry with `status: running` whose `mechanism` path does not exist fails the check.
2. An entry with `status: running` and `mechanism: prose` fails.
3. A missing `origin` or an `origin` that is not an issue, PR or file fails.
4. Two entries with the same `id` fail.
5. The script prints three counts: running, prose, retired; and exits 0 on a register of only prose entries (prose is honest, not an error).
6. The first fill carries at least QA's warnings from the handover note, section 7, each marked honestly.

### Need B: one ranked queue for the owner

A label `owner-decision` on every issue that waits on the owner, and a generated page (`docs/notes/owner-queue.md` or a section on the quarterly report #200) that lists them ranked by what they block, with the date asked.

Test cases, written first:
1. An issue with the label and no "what it blocks" line in its body is flagged.
2. The page lists every open issue with the label, oldest first within each rank; none is missing.
3. The page shows two counts from the first day: asked and answered, per week.
4. An answered issue leaves the queue when the label is removed, and is counted as answered.

## 5. What the research says for the backlog

- **KS and Menon, Dec 2026** ("Godt begrunnet, hver for seg", Menon report 143-2026; counts by Zynk): about 450 statutory tasks in law and at least 550 in regulations; over 700 laws and 5,000 regulations govern the sector; nobody in the state owns their combined burden. *Suggestion:* use these as the outside reference for #122 (duty overview) and as a named measure: how many of Zynk's tasks the graph finds.
- **Kommunekommisjonen** (NOU 2026: 1; the second report is due in January 2027) will treat staffing norms, rights, documentation and reporting duties. *Suggestion:* aim UC3/#122 at being useful the week that report is published.
- **Menon's checklist** after utredningsinstruksen (what problem, lighter alternatives, interaction with other requirements) fits the Utreder workspace (#161).
- **Denmark's evaluation of digital-ready legislation**: drafting improved, but almost no existing law was reviewed, and the outcome measure was the secretariat's own judgement. *Lesson:* our precision figures (#198) must be counted against a sample the builder has not seen, which QA already keeps outside the repository.
- **OECD's 2026 consultation** on a shared reference framework for Law as Code, and the Dutch *Wetsanalyse* method, are the closest international peers for the law graph.

## 6. What I did not do

I did not run the build or the three build checks, did not open the portal, did not read QA's battery (it is not in the repository), did not change labels, close branches or touch issues. The branch and label clean-up in finding 4 needs the owner's yes before anything is deleted.
