# QA kit (issue #176)

The scripts the QA session uses to test a pull request before it merges. They hold no hold-out samples or baselines; those stay outside the repository on purpose, so code cannot be fitted to them. Every path comes from `env.sh` and can be overridden; nothing here writes into the checkout.

## Set up once

```bash
export QA_HOME=$HOME/ogl-qa                       # anywhere outside the checkout
python3 -m venv $QA_HOME/venv && $QA_HOME/venv/bin/pip install ".[dev,conformance]"
mkdir -p $QA_HOME/packs && for f in gjeldende-lover gjeldende-sentrale-forskrifter; do
  curl -fsSL -o $QA_HOME/packs/$f.tar.bz2 https://api.lovdata.no/v1/publicData/get/$f.tar.bz2; done
```

Node 18+ and Playwright with Chromium (`require('playwright')`) for the browser scripts. Only Lovdata's open packs are fetched; never lovdata.no pages.

## The scripts

| Script | What it does |
| --- | --- |
| `preflight.sh` | Before a run: the local packs against the pins in `tests.yml` (says DRIFT), main's CI checks, the live site up. |
| `chain.sh REF…` | The three suites on each ref (`qa-prN` or a test-merge commit), one at a time, in the worktree `$WT`: full `pytest` with the packs (no skips), connectors with `OGL_REQUIRE_CONFORMANCE=1`, `docs_lint`. One `DONE` line per ref in `$QA_LOGS/chain.log`. |
| `merge_one.sh PR HEAD REVIEW.md` | Posts the review as a comment and merges with a merge commit through GitHub's REST API, only if the suites were clean on that head and the head has not moved. Known pack-drift failures make it refuse: decide by hand and say so in the review. |
| `serve_page.py PORT DIR` | For a page-only change: serves the PR's `site/portal` files and passes every other path to the live site. Answers HEAD too. |
| `fn.mjs feedback.mjs` | Presses the report function with hostile input: values outside the lists, non-text fields, `@`, `#`, addresses, `~` runs, control signs, the handler's refusals. Nothing reaches GitHub. |
| `bidra.cjs PORT` | The Bidra page and the suggestion form at 375 px, the function answered by a stand-in; checks the report carries the build id. |
| `wide.cjs PORT hash…` | Which elements reach past a 375 px screen, per view. |
| `clip.cjs`, `roles.cjs`, `vurdering.cjs`, `service.cjs`, `service2.cjs`, `p177.cjs` | Copy-as-note and the brief via the clipboard; "Vis som" roles, tiles, keyboard, blocked storage; the link from a draft to the form; service pages against the export's files; the "hjemmel i" split (issue #174). `clip.cjs` and `roles.cjs` use fixed ports 8807 and 8808. |

## How a pull request is tested

1. `git fetch -f origin pull/N/head:qa-prN`; check it is not from a fork. A fork's code runs only after the whole diff is read, and the owner is told first.
2. Read the whole diff.
3. If the head does not contain main, test the merge: `git merge-tree --write-tree origin/main qa-prN`, then `git commit-tree` with both parents. After the merge, main's tree must equal the tested tree.
4. `preflight.sh`, then `chain.sh`. Compare failures with main's own run on the same packs.
5. The page in a browser at 375 px and at desktop width: the views the PR touches and the ones the builder did not test. Look at screenshots, not only at numbers.
6. Figures and texts against the export's own files with a script of your own, and against the source where it matters.
7. **A persona's page, read as the persona** (AGENTS.md, "What we build", the owner's principle of 22 Dec 2026). After the first screen, can you say what is going on, what has changed, and what you must decide? Follow the links from the claims and check that the source says so. A claim without a source, or AI text that can be read as a fact, is a FAIL. A summary that is only general words ("det blir tyngre") is a finding. Fact, AI analysis and AI proposal must be told apart at a glance, and not by colour alone.
8. **AI text** (rule 4): marked where it stands, with model and date; `generated_by` and `review_status: unreviewed` on every row, under a hard check; every claim tied to its section, document or figure. A file of model drafts is committed only if it comes in through `--model-drafts`, its rows are marked, and it holds no copied figure.
9. **Words** (the owner, 22 Dec 2026): practical, everyday Norwegian. Flag jargon ("i hodet sitt", "lest ut av", "datagrunnlaget") and words used in a sense they do not have in daily language.
10. **A failed fetch is never shown as missing data** (#449): "ikke i datagrunnlaget" or "ingen" only when the data says so.
11. Verdict as a review comment, PASS or FAIL, with what was not tested. On PASS with GitHub's `pytest` green: merge commit.
12. After the merge: a marker of the change on the live site, then 40 requests over the page, `reader.js`, data files and feed, all 200. The build id changes only when the data does.

`LESSONS.md` is the log of what went wrong and the check that now catches it. Every miss becomes an entry and a check.

## After a production deploy: `live_check.py`

One command in place of hand-made curls (standard library only; requests only `--base`):

```bash
python3 scripts/qa/live_check.py --base https://forvaltningstvilling.netlify.app --export DIST \
    [--expect-flag has_x ...] [--sample 60] [--seed N] [--wait-for-flag has_x --wait-minutes 80]
```

`DIST` is a local static export of the same code (it holds `data/build.json`). The script prints the live build id, every `has_*` flag and every table's row count beside the export's, and marks tables present on one side only; a count difference is reported, not failed. It then requests a seeded random sample of the export's own file paths (never guessed ones) plus the feeds that live `build.json` names, at most 4 at a time, and checks 200, a content type that fits the extension, and that JSON parses. `--expect-flag` fails if a flag is not true live; `--wait-for-flag` polls `build.json` every 30 s first, since a production deploy can take 50–80 minutes. The last line is `LIVE <build id> ok` or `LIVE <build id> FAIL <reasons>`; the exit code is 0 or 1.
