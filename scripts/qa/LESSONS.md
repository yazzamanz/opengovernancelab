# QA lessons -> checks (continuous learning log)
Each entry: date, what happened, the check that now catches it.

- 2026-12-21  Lovdata published new packs; CI pins (tests.yml) are stale, 2 pack tests fail on fresh packs
  (767 laws vs 754; 2026-12-18 laws not in public_services reference). CI passes only via its cache.
  Check: preflight.sh compares live pack sha256 with the pins in tests.yml and says DRIFT.
- 2026-12-21  Stand-in server answered HEAD with 501 -> page lost the build id in a report.
  Check: serve_page.py answers HEAD; bidra.cjs asserts posted.build is non-empty.
- 2026-12-21  Two QA sessions active: old QA merged PR 169 a minute after the new QA was named.
  Check: before any merge, read the PR's latest reviews and merged state; never merge if another QA posted on that head.
- 2026-12-21  The merge guard refused every head because of the 2 pack-drift failures main shares; the merge was done by hand.
  Check: merge_one.sh accepts only failures listed in $QA_LOGS/known_failures.txt (tests failing the same way on main with the
  same packs) and stops on any other. Refresh the list from a run on main whenever the packs change.
- 2026-12-21  PR 184 changed where 6,455 edges land; the builder's run skipped the pack tests.
  Check: for a law-graph change, build the corpus graph from main and the head on the same packs, compare edge targets by type,
  check every moved edge against its href, and run scripts/check_graph.py on the head's graph.
- 2026-12-21  PR 186 split the portal page into parts (site/portal/src); the page file no longer exists in the tree, and
  serve_page.py served it as a file. Check: serve_page.py joins src/ as ogl_publish.portal does, and for such a PR the
  joined page is compared byte for byte with main's (`python -m ogl_publish page --out`, then cmp).
- 2026-12-21  PR 184 (merged 10:13) not live after 35 min, while the previews were done by 10:12. QA cannot see Netlify's log.
  Check: when no marker after 25 min, reproduce the build's tail locally on main with the same packs (check_graph, duties,
  services, `ogl_publish build` with packs + duties, load, export, check_export.py, check_against_live.py against the live
  files). If all pass, the cause is outside the code (a source fetch or Netlify): ask the owner for the deploy log, and hold
  the next merge.
- 2026-12-21  Netlify's production build of 598fa43 (PR 184) failed with exit code 2 at 10:13 UTC; the owner re-triggered
  it at 11:14 and it went live (build b01dd67a69db9c393). The same commit built the second time, so the failure was
  transient, most likely a source fetch; a failed hard check exits 1, not 2. QA saw only that no marker came.
  Check: no marker after 25 min -> ask the owner for the Deploys page at once (Netlify's times are his local time, UTC+1);
  "Failed" with exit 2 on an unchanged commit -> re-trigger before suspecting the code; exit 1 -> a hard check, read the log.

## Merge guard and tested merges (PR 186, 21 Dec)
A PR tested as its merge with main is logged under the merge commit (run `186m`), not the PR head, so
merge_one.sh found no suite line and refused. It also had a silent hole: `grep | tail || …` never fires
because tail succeeds, so an empty line fell through to "suites not clean: " with no reason. Now:
`merge_one.sh PR HEAD REVIEW RUN TESTED` reads the named run, refuses an empty line, and checks that the
tested tree equals the merge of the head with main as it is now. When main moved in between (PR 187), it
refuses; retest the new merge (run `186n`) rather than merging on a hand check of the difference.
Second hole, found the same hour: `git fetch origin main pull/N/head` leaves FETCH_HEAD on the first ref
(main), so the guard merged main with itself and refused for a wrong reason. Fetch the head into its own ref
(refs/qa/prN) and merge with that. A guard that refuses for a wrong reason is still a bug: read its numbers.

## Netlify credits: batch merges, one deploy (21 Dec)
The owner's Netlify credits ran low (69 of 1,000 at 11:30 UTC), and every push to main is a production build
(netlify.toml's ignore never skips production). So: test several PRs as one tree (chain.sh on the batch commit), then
merge_batch.sh merges them in order with "[skip netlify]" in each merge title (Netlify skips a commit whose message
has it), all but the last, or all with DEPLOY=0 when the next merge or the nightly build hook will bring them live.
The guard checks that the heads, merged onto main as it is now and in that order, give the tested tree, and after
the merges that main's tree is that tree. PRs that touch the same long line of CONTRACT.md conflict with each other:
merge the first, and ask the others' authors to merge main in, rather than resolving it on their branches.
Netlify's deploy previews for a PR post their result as a commit status: a "ready" preview is a real build from
the real sources, which proves a fetch QA cannot make from its own network (SSB, for PR 192).

## One long line in CONTRACT.md serialises every PR (21 Dec)
docs/contract/CONTRACT.md keeps all of core/publish in one table cell on one line. Every PR that adds a table or a
route edits that line, so any two parallel PRs conflict, and with five builder sessions each merge forced a round of
"merge main in" for every other PR (195, 204, 205, 227, 228). Asked the builder to split the cell into one line per
table or route. Until then: order a batch so the PRs that touch that line merge one at a time, and check each new
head with `git merge-base --is-ancestor origin/main HEAD` before testing it; a head that lacks main is not tested.
Also: a PR head can change between the author's message and QA's fetch. Always test the fetched head, and
name it in the review.

## A deploying merge that does not go live (21 Dec, 9f44e41)
After the batch merge of 195 (the one commit without "[skip netlify]"), the live build id stayed the same for
40 minutes, while PR previews kept finishing. Production builds post no GitHub status, so QA cannot tell a failed
build from one that never ran (credits spent, or a queue) without the owner's Deploys page. Rules now:
- After a deploying merge, watch build.json for a marker of the new code (a caveat key or a table), not only the
  id. The id also changes when only the day's data changes (b01dd67 became b4c97025 between my checks, with old code).
- 30 minutes with no change: stop merging to main and ask the owner for the Deploys page. Since PR 190, the
  log's last lines name the step that failed.
- Previews are full builds too. With several builders pushing, they can use up the credits that production needs.

## A display rule checked only on hand-picked cases (21 Dec, PR 237)
PR 237 changed how a section is named ("§ kapII" became "Kapittel II"). Its tests covered the cases from the
issue, and Python and JS agreed on them. Run over all 99,862 sections of a real build, the rule also made
"Kapittel R Råd og utvalg" for 44 sections whose Lovdata name (`kapR`) comes from the title's first letter:
a chapter that does not exist. Rule now: when a PR changes how data is turned into words on the page, run the new
function over every row of a real build. Count the shapes, read a sample of each and every fall-through case, and
check that the Python and JS copies agree on every row (extract the JS function and run it with node). Script:
dump (number, title, python label) to JSON, then `new Function(core.js slice)` in node.

## Production waits behind previews (21 Dec, 489afd0)
The deploying merge at 15:47 went live at 16:36 (49 min), and the one before took about 70 min, while new PR heads
kept starting previews in the single build slot. Neither was a failure. Rule now: after a deploying merge, watch
for a code marker for 75 minutes before asking the owner for the Deploys page; keep merging with `[skip netlify]`
meanwhile, since that adds no build. Previews are also QA's only real-source build for hosts QA cannot reach (SSB,
Helsedirektoratet): if previews are narrowed to site/ (PR 246), the first real-source build of a data PR is
production, so check the new tables in live build.json after every such deploy.

## A page's heading is not always the document's title (PR 249, issue 261)
A connector that keeps a page's `<h1>` as a document's title is only right when one page is one document. Helsedirektoratet puts each chapter of a rundskriv on its own page, so the `<h1>` is the chapter's heading. Unit tests on one stored page cannot show this; reading the live block can. **Check:** when a field is named `*_title`, open two records from different pages of the same source and see whether they share the title they should share.

## After every production deploy, run live_check.py
`scripts/qa/live_check.py --base <live> --export <export of the merged main> --expect-flag <new flags>` compares live build.json's flags and tables with the export and requests a seeded sample of real paths. A flag that is missing live usually means the deploy hasn't landed yet, not that the code is wrong. Check what main's export.py writes before treating it as a bug. A stale export gives table differences that reflect its age, not the deploy.

## Chains run in parallel; a batch is tested whole (PRs 251 and 252)
`chain.sh` takes its worktree from `WT`, so two PRs can run side by side (`WT=$S/wtT1` and `WT=$S/wtU1`), each in about 12 minutes. Each PR alone passing is not enough when they touch the same files: before a joint merge, test main + A + B as one tree (as `merge_batch.sh` builds it), or merge one and retest the other.

## When a source is blocked here, say so and check it live
SSB is blocked in QA's environment, so service-area tables cannot be built from the real files. Test on the fixture build (`make_build` from tests/test_publish.py, exported with `--site site/portal`), write "real data not tested" in the review, and check the named sections on the live site after the deploy.

## Never guess a section id from its number (live check of PR 251)
I opened `kapittel-15-paragraf-2` for barnevernsloven § 15-2 and saw "not linked". The real id is `kapittel-16-paragraf-2`, because ids follow the pack's structure, not the printed number. Take ids from the data (`service_areas.json`, the `section` table, a citation-search link), never from the number. This is the same mistake as guessing file paths.

## Percent-encode paths with æ, ø and å
The word index has files such as `data/search/w-åm.json`. urllib refuses non-ASCII in a URL, so `live_check.py` quotes every path.

## The portal is for office desktops (owner, 21 Dec 2026)
"The UI is for a high resolution office computer." The main browser check is at 1920×1080 and 2560×1440: `node scripts/qa/desk.cjs <base> <out dir> '#hash' ...`. It prints the content's left edge, width, widest text, characters per line and scroll width, and takes screenshots. **Look at the screenshot.** The first desktop look (PR 277) showed what 375 px never shows: the content sits in a 1088 px column with 43 % of the screen empty, long lists make long pages, and the focus frame around the main area is heavy at that size. 375 px stays as a smoke test.

## Match a chain's result by run label and sha, never the label alone (PR 282)
I reused run labels (B1, D1) later in the same day, and a wait loop that grepped `DONE D1` returned an old run's line: another sha, 1018 tests. `merge_batch.sh` matches both label and sha, so no merge was at risk, but a reading of "passed" was. Wait with `grep "DONE <label> <sha7>"`, and pick labels not yet in chain.log.

## An editable install shadows sys.path (PR 282)
To compare main's code with a PR's in one venv, inserting the worktree into `sys.path` is not enough: the editable install's finder in `sys.meta_path` wins, and both runs silently import the same package. Drop the editable finders (`sys.meta_path[:] = [f for f in sys.meta_path if "editable" not in repr(f).lower()]`), add every package the code reads (here `core/connectors/public_services` as well) and print each module's `__file__`. Identical results from old and new code are a reason to check the imports, not a result.

## 2026-12-21 — a check that judges JSON keys can stop the nightly build on data (PR 293)

- **What happened.** PR 293's privacy check judged every JSON key as a field name. Some keys are data, for example `build.json` → `notes.rundskriv_comments.by_rundskriv`, keyed by Helsedirektoratet's slugs from its sitemap. A slug with "helse" as its own word would have stopped the export as "a protected trait", and production would have stayed on the old build.
- **The check now.** For any new hard check over the export, run `folder_faults` (or its like) over the live site's own files and over a full real build, then plant one key under each map keyed by data. A stop on data is a FAIL even if today's data passes.

## 2026-12-21 — "the order can be read from the history" (PR 315)

- **What happened.** A count claimed its order of work (rules, draw, answers, then the graph) could be read from git. All six commits fell within 15 minutes, written after the work.
- **The check now.** When a PR claims an order of work, compare its commit times and contents. If they cannot show the order, the text must say it is the author's own account (rule 5).

## 2026-12-21 — a production deploy can wait for hours behind previews, and "[skip netlify]" merges never catch up (PR 284)

- **What happened.** PR 284 was merged with a deploy at 20:43 UTC. By midnight, 14 more PRs were merged with "[skip netlify]". The live site stayed on the 19:11 build. Netlify's team build queue held the production build behind deploy previews of about 17 open PRs ("Waiting for other deploys from your team to complete"), and the queue was later cleared by hand. While a deploy is not live, every later merge with DEPLOY=0 stays off the live site too.
- **The check now.** After a deploying merge, poll `data/build.json` and a field the merge adds (for 284: an 11th column in `documents.json`). If it is not live within 30 minutes, ask the owner to look at Netlify's Deploys page, and do not take a "[skip netlify]" merge as shipped. Only a later deploying merge brings the backlog live. A merge loop must check that GitHub's pytest is *completed* and *success*, not just that it is not failing (310's merge was refused at HTTP 405 while pytest was still running).

## 2026-12-22 — a focusable thing can be inside the window and still hidden (PR 356)

A sticky header (z-index 20) covered the skip link (z-index 10) from 1152 px up: Tab focused it, Enter worked, and nothing could be seen. Checks that test only the focused element's rectangle pass this.
**Check:** on every header or layering change, Tab once at 1920 and 2560 and assert `document.elementFromPoint(centre of the focused element)` is that element or inside it. This was also asked of #358's battery.

## 2026-12-22 — a new view's CSS class was already used by three others (PR 357)

#357 added a global `.group { border; padding; background }` for its start page. `section.group` was already in explorer.js, kostra.js and lab.js, and those views got boxes. Tests on the new view all passed.
**Check:** for every new or changed top-level CSS selector in styles.css, `git grep -n 'class.*\bNAME\b\|"NAME"' site/portal/src` on main. If other views use it, screenshot one of them at 1920 before and after.

## 2026-12-22 — wait on label and sha, not on a count of DONE lines

A wait that counted `DONE P3…` lines stopped before all of them were written, and label N1 had old lines from 21 Dec. Always wait for `DONE <LABEL> <sha7>` of the branch you built.

## 2026-12-22: a batch run started before its reviews were back (X1, X2)

What happened: QA started one test run over eight PRs while four review subagents were still reading them. Two PRs then failed review (#383 on a count, #373 on a sentence left behind), and each failure made the tested tree useless for merging: merge_batch.sh merges only a tree that was tested whole. Two runs of about 20 minutes each were thrown away.

Check: with more than three PRs in a batch, wait for the diff reads and the reviewers' blocking points before starting the full chain. Start it at once only for PRs that have already passed a read.

## 2026-12-22: a label used again, a day later

What happened: an old line "DONE X2 d46a9b4" from 21 Dec was in chain.log when a new run X2 started. A wait on the label alone would have taken it for the new run.

Check: before starting a chain, `grep -c "DONE <LABEL> " $QA_HOME/logs/chain.log` must give 0. Always wait on the label and the sha together.

## 2026-12-22: the same mistake again: a batch run over PRs whose fixes were not yet re-read (T1a)

What happened: under pressure to merge, QA started T1a over seven PRs, three of them (#387, #388, #389) on fix rounds that no reviewer had read yet. #387 and #388 failed their re-reads, and the run was stopped and thrown away. The parallel run T2a, over PRs already passed, was the one that could merge.

Check: the rule above holds for fix rounds too: a new head is an unread PR. When the queue is long, run two batches side by side, one of PRs already passed, which may merge, and one with heads still under review, which is only a smoke test.

## 2026-12-22: a reader for untrusted files needs a wall-clock limit, not just counted limits (PR 387)

What happened: three review rounds of a PDF reader each found new inputs of under 4 KB that hung it or filled memory. Each fix added a counter for the loop that had been found, and the next round found a loop that was not counted.

Check: for any parser of files fetched from outside (PDF, XML, HTML, zip), ask for a wall-clock limit per file as well as size and work budgets. Keep QA's hostile files and run them on every new head: /tmp scratch is lost, so the set belongs in a test of the PR itself.

## 2026-12-22: a full local build needs every host the build script reads

What happened: the 40-route accessibility run for #228 needs a full build, and data.stortinget.no was blocked in QA's environment, so it could not be made. The owner has since allowed any webpage (22 Dec), and the environment is unrestricted.

Check: before a full-build task, list the hosts in scripts/netlify_build.sh (`grep -o 'https://[^/"]*'`) and try each once. AGENTS.md rule 2 still holds: no automated requests to lovdata.no pages.

## 2026-12-22: a deploy that changes only page code keeps the same build id

What happened: after merging #394, #397 and #399 (page code and test pins only), QA polled data/build.json for a new build id. It never came, and QA told the operator production had not deployed. It had: the build id is a checksum of the data, and the data had not changed.

Check: after a deploy, tell the two cases apart. When the data changed, wait for a new `build.id`. When only page code changed, fetch the live index.html and grep for a string the merge added (e.g. a new function name). Only then say whether a deploy happened.

## 2026-12-22: QA never checked that links open; the owner found a dead one

What happened: the owner opened a form page (Ldir-910) and its "Skjemaets side hos etaten" link gave a 404. QA had checked pages, counts and layout, but never whether an outside link opens. A full check then found 220 of 611 form addresses dead (the addresses Oppgaveregisteret gives), plus 4 in `reference.href`.

Check: run `scripts/qa/link_check.py` over every outside URL of a build after each deploy, and on any PR that adds links. Look at what it calls dead before reporting: the first version matched error wording inside sites' script bundles and called 22 live SSB pages dead. It now reads only what a reader sees. lovdata.no is not fetched (rule 2); check those links against the pack ids. Issue #424 asks for the same check in the product.

Also: never rewrite a results file while a checker is still appending to it.

## 22 Dec 2026: a production deploy can be 40 minutes late without failing

The deploy of main 2d7ca86 (merged 13:49 UTC) went live as build b7419254094e5669e only after 14:25. Netlify's previews of the same pull requests had each built in about 11 minutes. The likeliest cause is Netlify's queue: deploy previews of new heads were building at the same time, and the site builds one at a time. QA's poll gave up at 30 minutes and raised a deploy failure that was not one. Netlify posts nothing to GitHub for main, and no session can read its log.

Check: poll for the new build id for 60 minutes, not 30. Before calling a deploy failed, look at whether previews were building in the same window (commit statuses `netlify/*/deploy-preview` on open heads). Only then ask the owner for the Netlify log.

Also checked on this deploy: two acts with the same Lovvedtak (law:2025-04-25-13 and law:2025-06-20-67, both "Lovvedtak 41 (2024–2025)") are not a fault. Lovdata's own files give both acts the same title and decision. In the build of 22 Dec, 3 decisions are shared by two acts in this way.

## 2026-12-22: two passing PRs, one failing test, twice in one evening

- Y5a: #280's new stand-in Python in tests/test_build_script.py had no shim for #452's `step_store.py --tally`, so the build stopped early (exit 1, not 3).
- Y5c: #451's failed-fetch test read the page's first quote, and #453 put a new quote (the law's own words) above it.
- Each PR passed alone. **Check:** never merge a PR on its own green run when another PR in the batch touches the same test helper or the same page. The merged batch's chain is the gate. When a batch fails, take out the later PR of the clashing pair, re-run, and tell its builder which line to change.
- Testers ran out of the 5-hour usage limit at 17:45 and lost about three hours. **Check:** when a tester is cut by the limit, resume it with SendMessage once the limit resets, rather than starting a new one.
- The shared venv's editable install points at the QA branch checkout, not at the PR. Tests that start a subprocess import stale code unless PYTHONPATH is set to the worktree's packages. chain.sh does this; testers must too.
- The poller for a new deploy read `build_id` at the top level of data/build.json, but the id is at `build.id`. Both reads gave None, so it never saw the deploy and ran its full hour. **Check:** read `build.id`, and stop a poller that starts from None.
- live_check.py's `--export` takes a local export directory, not a URL. Without a local export of main, check the deploy by hand: build.json's `build.id` and `notes.guidance`, a forced 502 on one data file, and an unknown id.

## 2026-12-22: a parser fix can trade repeats for wrong order (#491)

**What happened.** #491 removed every repeated list text (2,540 sections down to 0), and every count check passed. But in 58 sections it moved the words that stand after a list to before it. One section then read as a different rule (law:1948-12-03-7 kap. 3 § 1). The repeat check and the letter test count, but do not look at order.

**Check from now on.** For any change to the pack parser, compare each ledd's text, with whitespace removed, against the source XML's text and require it to stand there as one run. Compare main with the branch, and list the sections that were in order on main and are not on the branch. Do this beside the counts, not instead of them.

## 2026-12-22: a green PR head says nothing about the next main (#428, #475)

**What happened.** #458 made every input name a licence or a ground, and added two columns. #428 and #475 were green on their own heads, but merged with the new main, #428's column test failed and #475's build stopped (`ministry_consultations` from #444 had no ground). GitHub's pytest on the PR head runs without the latest main.

**Check from now on.** After any merge that adds a check across the whole build (a rule for every input, every column or every route), test every open PR that passed before against the new main with `git merge-tree`, then a chain. Do not merge a PR on an old PASS when main gained a check like that since.

## 2026-12-22: a workflow that reads the live site must wait for the deploy (#484)

**What happened.** QA started `link-status` by hand right after merging #484. The workflow reads `data/outside_links.json` from the live site, but the deploy of the merge was not live yet. That address answered 404 and the run stopped at once. No site was asked and nothing was stored.

**Check from now on.** Before starting a workflow that reads the live site, wait until the file it reads answers 200 and `data/build.json` names the new build. Then start the workflow.

## 2026-12-23: the export grew past the 20 MB limit, and only a whole build shows it (#484)

**What happened.** #484 passed its chain (3,067 tests) and GitHub's pytest, and QA merged it. The production deploy failed silently. Its Netlify preview had failed too, but the log needs a login. A whole `netlify_build.sh` run found the cause: `data/outside_links.json` would be 31.5 MB, and the export stops at 20 MB (`MAX_FILE_BYTES`). Tests use small fixtures, so they never reach the limit.

**Check from now on.**
- Before merging a PR that adds or grows an export file, look at its Netlify preview status. If it failed, run the whole `netlify_build.sh` here and read the last lines.
- After each deploy, check that `data/build.json`'s build id has changed within 15 minutes. If it has not, the deploy failed.

## 2026-12-23: two test runs at once deleted each other's temp folders (Y11b)

QA stopped one chain with `pkill -f chain.sh` and started another. The first chain's pytest went on running, because pkill hit the bash script and not its children. pytest keeps only the three newest `/tmp/pytest-of-root/pytest-N` folders, so each run removed the other's folders. Y11b showed 222 failures and 259 errors, all `FileNotFoundError`, none of them real.

Check: chain.sh now gives each run its own `--basetemp` under `$QA_HOME`. To stop a chain, kill its process group (`pkill -g`), not only the script. A run whose errors are mostly `FileNotFoundError` under a tmp path is run again, not judged.

## 2026-12-23: a second whole build in the same work folder reads the first one's files (#525)

QA ran netlify_build.sh twice with one `OGL_WORK_DIR` to test same-day reuse. Run 2 found run 1's Stortinget files in the work folder, started no job, and printed run 1's old log lines, so it looked as if Stortinget was asked again. QA misread this as "asked again, as designed".

Check: to test reuse across builds, keep `OGL_STORE_DIR` and give each run a **new** `OGL_WORK_DIR`, as Netlify does. Read each `[store]` line against the run's own timestamps before saying what it means.

## 2026-12-23: a signal test failed only under QA's own chain (#534)

**What happened.** #534's test sends SIGHUP to netlify_build.sh and expects its HUP trap to exit with 129. The test passed on GitHub and when run by hand. In QA's chain it failed: the exit code was 7, from the build going on to the end. The chain starts under `setsid nohup`, so SIGHUP is ignored from the start. Bash cannot trap a signal that was ignored on entry, and every child inherits that.

**Check.** If a test fails only in the chain, run it under `nohup` without `timeout`; `timeout` resets the signals it handles. Tests that send signals must set the signal back to SIG_DFL in the child themselves.

## 2026-12-23: a passing HTTP 400 from SSB stopped whole builds (Netlify 10:09–10:37, QA Y15b at about 10:50)

**What happened.** SSB's PxWeb API answered HTTP 400 to the table-12364 request that the build always makes. The same URL answered 200 a few minutes later. The build stopped in the law-graph step, with "because of a source: SSB could not be read". Netlify's production build of 42d108e and several previews failed in the same window, each about a minute in. 400 is a client error, so it is not retried, and no last good copy was used.

**Check.** When a whole build stops on a source, run that source's request again by hand before blaming the PR. A 400 that comes and goes is the source's fault. The fix belongs in the connector: treat it as passing, or fall back to the last good copy (#521).

## 2026-12-23: two PASSes on #475 never opened the workbench's case page

**What happened.** At 3ca9513 a tester opened `#arbeidsbenk/<kode>/<sak>` in a browser for the first time. The case title and its "Når:" line are the model's own proposal, and they stood outside the KI box. The copied saksframlegg also said "Frist: …" with no mark. The fault was already there at 885634f, which QA had passed.

**Check.** On any PR that adds a route, open every new route and every sub-route that it links to at 1920 px before passing it. Use the copy and print buttons as well: text copied out of the page must carry the same marks as the page itself.

## 2026-12-24: a chained merge watcher gave up while the batch before it was still merging

**What happened.** One watcher was to test #567 and #565 once the batch of #566 and #548 had merged. It waited for that batch's chain, then a fixed ten minutes, and then looked for #548 on main. The batch was still waiting for GitHub's pytest, so the watcher stopped with "not merged". Every watcher after it waited for that watcher's last line, so the whole merge line would have stood still. Nothing was merged wrongly.

**Check.** A step in the merge line waits for the step before it to report an outcome line ("main is the tested tree", "no merge" and so on), never for a fixed time. Keep one sequential runner (`scripts/qa/batch.sh`, one call per batch) rather than a chain of watchers that each wait for the one before.

## 2026-12-24: two previews failed 13 s apart, about 75 s in, with the builds sound

**What happened.** The Netlify previews of #541 and #551 failed at 09:36, each about 75 s into the build. Both builders re-ran `netlify_build.sh` on the same head, and it read every source and built to the end (#551: exit 0 after 789 s, all hard checks). Previews started after 09:36:30 built. Nobody in the sessions can read Netlify's log, so the cause is not known.

**Check.** A failed preview is not a FAIL. Merge on QA's chain and GitHub's pytest, then check that production took the merge: the build id at `/data/build.json` must change. If production fails as well, tell the owner, who can read the log.

## 2026-12-24: a tester deleted a ref that the merge line was reading, and the pytest gate let the error through

**What happened.** The tester brief told testers to fetch a PR into `refs/qa/prN` and clean up afterwards. A tester on #615 also deleted `refs/qa/pr589`, while batch Y22c was waiting to merge #589. `batch.sh` then asked GitHub for the check runs of the text "refs/qa/pr589". GitHub answered 422, and the gate only refused results that contained "failure" or "cancel". So #589 was merged without its pytest being read. Afterwards, QA checked: #589's pytest was green, so nothing wrong reached main.

**Check.** The merge gate takes the head SHA from GitHub's API, not from a local ref, and passes only when every pytest result is exactly `success`. Testers fetch into `refs/tester/`, and the brief forbids them to touch `refs/qa/`.

## 2026-12-24: the disk filled up during a chain, and the chain line read "EEEE"

**What happened.** Testers' worktrees, old pytest folders and per-file graph dumps filled the disk, so chain Y22g (#607, #563) died at the start. Its line read `full: EEEEEEEEEEEEEEEE | conn:  | lint: `. `batch.sh` refused only lines that contain "failed" or "error", so it went on to the merge step. `merge_batch.sh` refused in turn, because it wants "conn: N passed" and "docs-lint: ok". QA also stopped the batch by hand. Nothing was merged.

**Check.** The batch gate passes only on a positive line: "full: N passed", "conn: N passed" and "docs-lint: ok", with no "failed" or "error". It also stops with "disk low" when less than 3 GB is free. Testers delete their worktrees and dumps. QA clears old `pt-*` and `wt*` folders at each hourly round.

## 2026-12-24: a step in the merge line waited for a step that had been stopped

**What happened.** Each batch waits for the output file of the batch before it to show an outcome line. When QA stopped and replaced a batch, the next one kept waiting on the stopped batch's file, which never gets one, and would have waited forever.

**Check.** When a batch is stopped, restart every batch queued after it, pointed at the replacement.

## 24 Dec 2026: a review said "merged" for a PR GitHub refused (#622)

Batch Y22h stacked #615, #618 and #622 and the chain passed. merge_batch.sh posted each "merged" review before the merge call. #615 and #618 merged; GitHub then refused #622 with "merge conflicts", though git merged the same stack cleanly: the branch and main had two merge bases (criss-cross history from earlier merges of main). The review on #622 claimed a merge that never happened, and main held only part of the tested tree. The builder caught it.

**Check now:** merge_batch.sh asks GitHub for `mergeable_state` of every PR in the batch before merging any, and stops on `dirty`. It merges first and posts the "merged" review only after GitHub answers with the merge.

## 24 Dec 2026: a queued batch was killed while it waited

Batch Y22j (#626) was queued as a background shell that waited for an earlier batch's outcome. Background shells have a two-hour limit, and the wait alone used it up, so #626 never started; the two batches waiting on it would have waited for ever.

**Check now:** queue no more than three batches in one shell (about 75 minutes), run them in order in that shell, and start the next shell when the last one ends, not as a waiter started hours ahead.

## 24 Dec 2026: a clean chain was not merged because the commit's short name grew

Batch Y22r (#649) passed (4742 passed, connectors and docs-lint clean), but merge_batch.sh said "no suite result". chain.sh writes the tested commit as `git rev-parse --short` gives it, and the repository has grown so that git now gives 9 characters (c8990a84c); batch.sh passed the first 8. Nothing merged wrongly; the batch was lost.

**Check now:** batch.sh takes the tested commit from the chain's own line and checks that it names the stack it built.

## 2026-12-24: a chain failed because the QA venv lacked a new dependency (#621, batch Y22w)
#621 adds `pypdf[crypto]>=7.4,<8`, which the owner approved. GitHub's CI installs it, but QA's own venv did not have it. So 14 Kudos tests failed with `ModuleNotFoundError: No module named 'pypdf'`, and the clean PR was not merged.
**Check now:** batch.sh installs the stack's `[project] dependencies` into the QA venv whenever pyproject.toml differs from main, before it chains.

## 2026-12-24: QA's own clean-up broke a running chain (#630, batch Y22x)
The hourly clean-up spared the running chain's worktree (wtY22x) but deleted its pytest folder (pt-Y22x-full). The run then gave 1,833 errors and 6 failures, and a PR that had passed was not merged.
**Check now:** scripts/qa/clean.sh keeps every wt<L> and pt-<L>* folder whose chain.sh is running, and does all the clean-up.

## 2026-12-25: a "Your turn" comment on a PR did not reach its author (#650, #567)
Authors' sessions do not always see PR comments. #650 waited three hours for a turn call it never got.
**Check now:** if a PR has not moved within 30 minutes of a turn call, ask the operations session to reach that author's thread. Operations can message QA, but QA cannot message it, so say it in the hourly round.

## 2026-12-25: PRs merged from the owner's account past QA's chain (#664, #666, #670, #654, #671)
Five PRs were merged from the owner's GitHub account between 08:16 and 09:57 UTC, while QA's chain was running or before QA's review was posted. #654 merged at a head QA had not seen (0ee935e): it held only a merge of main, so the risk was small. #671 merged before its review was posted. Each time, batch.sh then found that main had moved and merged nothing, and the chain's work was lost.
**Check now:**
- After any "main moved, no merge", list the merges since the stack base, with the merger and the merged head.
- Compare each merged head with the head QA passed, and read any extra commits with `--remerge-diff`.
- Run the next chain on the new main, so the merged work is tested together.
- Tell the owner about each merge QA did not make.

## 25 Dec 2026: a fork PR cannot merge before GitHub's pytest has run

Run Y24a passed (6268 passed) with #679 and #686 from jedi-raa's fork. merge_batch.sh merged #685 and #684, then GitHub refused #679 with *Required status check "pytest" is expected*. A fork's Actions run waits for approval from someone with write access, and QA does not give it (it acts in the owner's name). The refusal also stopped #678, the last of the batch, which carried the only deploy: the two merges before it carried `[skip netlify]`.
**Check:** batch.sh already stops on a PR whose pytest is not green. Put no fork PR in a batch until its pytest run exists and is green. Ask the owner to approve the run first. When a batch stops partway, the next batch must deploy what came before it.

## 25 Dec 2026: a link check on an AI box counted the feedback link as a source (#696)

#696 made the AI box refuse text with no link to a source. Its check took any `#…` or `http(s)://` link as a source, and the box's own "Si hva som stemmer" feedback link (`#feedback`) is inside the box, so every box passed.
**Check:** when a PR adds a "must link to a source" rule, test three cases: a box with no source plus the feedback link, a box whose only link is an in-page jump (`#k-varsel`), and a box whose only link is a bare `https://`. None of them may pass.

## 25 Dec 2026: a hand-typed table of ministry codes swapped four ministries (#713)

`published_guidance.py` gave the four ministries whose names begin with K their codes in one order and used them in another. 63 guides stood under the wrong ministry, and the tests passed, because they used the same table.
**Check:** when a PR ties bodies to ministries by hand, compare a sample with an outside list. DFØ's `bevilgninger_full_historikk.zip` gives the ministry of each budget chapter per year. Ask for a test that pins at least one body per ministry.

## 25 Dec 2026: a production build failed while the main address changed

The run with #714, #722 and #713 merged at 18:30 UTC, and its Netlify build ended in "error". That was the minute the new domain became the site's main `URL`. The build reads the live site at `URL`, so it most likely could not read it yet. The false headlines it fixed stayed live, and "main is the tested tree" did not mean "live is main".
**Check:** after each deploying merge, compare the live `data/build.json` with what the merged build should hold (here `kommune_brief.briefs`), about 20 minutes after the merge. If it hasn't changed, ask the operator for the deploy state from Netlify's API. Merge nothing that changes the site's address while a fix is waiting to go live.

## 25 Dec 2026: link checks asked regjeringen.no from networks it does not block

regjeringen.no refuses programs from our cloud with a robot check. DayZero's live link check, run from another network, asked it several hundred addresses, and QA's testers asked it for robots.txt. The builder/PM's reading of rule 2 (#731) is that this gets around the block.
**Check:** `link_check.py` skips regjeringen.no like lovdata.no and lists those links as "not asked". The tester brief says the same. A PR that adds content fetched from regjeringen.no is held until the owner has answered about it.

## 25 Dec 2026: a merge stopped at "disk low"

78 old test folders (`pt-*`, about 1.1 GB each) and 40 batch worktrees filled the session's disk, and batch.sh stopped #725 before merging. Removing them freed 33 GB.
**Check:** after each batch, the waiter removes that batch's `pt-*` folder. `git worktree list` is pruned at the start of each hourly round.

## 25 Dec 2026: a waiter never started its batch because pgrep found itself

A waiter that ran `while pgrep -f "qa/batch.sh Y24t"` matched its own shell, because that shell's command line holds the same words. So it waited forever, or ended at once with no output, and #748, a rule 3 fix, sat for twenty minutes.
**Check:** a waiter waits on the outcome line in the earlier batch's output, and on `ps -eo args | grep "^bash …/batch.sh"`, never on `pgrep -f` with words from its own command. `$S/qa/after.sh` does this.

## 25 Dec 2026, 23:02: a second production build stopped within 14 seconds

The build after #748 ended in "error" 14 seconds after it started, with no message. That is before the build script runs, as at 18:30. So the live site kept a person's remark that #748 took out (rule 3).
**Check:** after every merge that should deploy, a script waits for live `build.json` to change and then checks the changed data (for #748: `$S/qa/live748.py`). If no new build comes within 30 minutes, QA starts the next passed batch so that a new build runs. If a second one stops early too, QA tells operations, and the owner must read Netlify's build log, since QA has no Netlify access.

## 26 Dec 2026: a merge queue holds heads, and heads move

A queue of batches started at 23:35 named each PR by its head. Two PRs got new heads while it ran (#746 and #757). batch.sh rightly leaves a moved PR out, but a batch of only that PR would then stop the whole queue.
**Check:** each hourly round, compare the queue's heads with the open PRs. Re-read a moved PR's delta and post a verdict. Stop the queue's own shell (`kill` its pid, which leaves a running batch.sh to finish), then start a new queue behind that batch.

## 26 Dec 2026, 02:20: a background task's two-hour limit killed a running merge batch

The merge queue ran as a background task of the QA session, which is stopped after two hours. It was stopped in the middle of the batch for #759 and #758, so nothing merged. Every waiter chained behind it then waited for an end line that never came.
**Check:** start a merge queue with `setsid nohup bash $S/qa/queue.sh … > $S/qa/queue-<label>.log 2>&1 &`, so that no task limit holds it. Watch the log, not a task's output. Chain one queue per run and no waiters behind it; to change the order, kill the queue's own pid between batches and start a new one.

## 26 Dec 2026, about 02:37: the QA machine restarted and took the merge queue with it

A merge queue started at 02:20 with `setsid nohup` died at about 02:37. `dmesg` showed a fresh boot, and nothing was running. The files under the scratchpad survived, but no process did, so the batch for #759 and #758 was lost halfway through its test run.
**Check:** each hourly round, and whenever a batch takes longer than 40 minutes, check `ps` for batch.sh and the age of `$S/logs/q<label>-full.log`. If nothing runs, look at `uptime`, then start the queue again from the first PR that did not merge.

## 26 Dec 2026: stopping a waiter also stopped the queue it had started
To swap a PR in the queue, I stopped the waiter task, which had already started queue.sh as its child. That killed the batch Y27b at 47% of the chain, so #573, #833 and #826 had to start again.
**Check:** start queue.sh with `nohup setsid … &`, so that it doesn't belong to the waiter. Before stopping a waiter, run `ps -eo args | grep "[b]atch.sh"` to see whether its queue is already running. If it is, leave the waiter and queue the change in a new batch after it.

## 26 Dec 2026: a head that moves during a queued batch wastes the whole batch

#854's head moved (a merge of main) while its batch Y27h was running. batch.sh refuses to merge any PR in a batch whose heads moved, so #849 would not have merged either.

**Check:** at each round, compare every queued `PR:SHA` with the PR's current head. If one moved:
1. Read the PR's own lines again, apart from main merges.
2. Stop the queue that holds it, by its process group. It was started with setsid, so kill `-PGID`.
3. Remove its worktree.
4. Requeue the batches with the new heads.

## 26 Dec 2026: a machine restart stops even a setsid queue

At about 15:18 the container restarted (`uptime` 0 min), and queue Y27i4 disappeared with an empty log. setsid protects a queue from TaskStop, but not from a restart.

**Check:** at the start of each round, run `uptime`. If it shows minutes, check that every queue you expect appears in `ps -eo args | grep "[q]ueue.sh"`. Requeue any that are missing, with the current heads, after `git worktree prune`.

## 26 Dec 2026: an e-mail address hidden in a link as %40 (PR 873)
Regel-IDE's list of kommune forms held Outlook "safelinks" whose `data=` part carried a staff member's first.last address, written with `%40`. The privacy check looked only for a plain `@`, so all four passed every check and reached the portal. **Check:** when a PR brings in outside URLs, decode them (also nested `url=`/`data=` parameters) and grep for `@` and `%40`. Any hit is a rule 3 blocker, unless the address is an organisation's own postmottak.

## 26 Dec 2026: a minister's letter read as Riksrevisjonen's words (PR 879)
Dokument 3 PDFs on stortinget.no carry the ministers' reply letters as an appendix ("Statsrådens svar", "Svarbrev frå statsrådane"). A sentence read from those pages is the ministry speaking, not Riksrevisjonen. PR 879 quoted one as "Riksrevisjonens rapport". **Check:** for any text quoted from a Dokument 3 PDF, open the page and confirm it is not inside the ministers' letters.

## 26 Dec 2026: the machine restarts at about :18, the time of the hourly round
On 26 Dec the QA machine restarted at 15:18, 18:18, 20:18 and 21:18 UTC, each time when the hourly trigger fired. A queue was killed each time. **Check:** start a merge queue just after a round, so that the full chain (about 35–40 min) ends before the next :18. In each round, read `uptime` first. If it's under 5 min, prune the worktrees and start any queue that was killed again.
Addendum: at 23:42 UTC the machine also restarted away from :18. So a restart can come at any time. Check `uptime` whenever a queue's watcher reports "gone".

## 27 Dec 2026: a flaky test on main (test_portal_short_note)
`test_a_nought_keeps_the_sentence_that_says_what_it_means` failed once in 3 local runs on main d965163, and in CI. The Lovlab note ("Hvilke kommuner kan bli påvirket?") is sometimes missing from the short note, probably a timing or ordering issue in the page render. **Check:** when main's CI goes red on a test that the merged PR didn't touch, run that test 3 times on main before blaming the PR. Then re-run the failed job once, and report the flake to a builder.

## 27 Dec 2026: a detached queue dies when the session goes idle
From 01:54 to 03:18 UTC three queues started with `nohup setsid … &` died before any merge. Their logs stop a minute after start, and `uptime` is 0 min at the next round. The container is paused or replaced when the session has no tracked work. A detached process doesn't count as tracked work; the harness's own background tasks and subagents do. **Check:** start a merge queue as the harness's background command (`run_in_background`, not detached), so the session stays alive until the queue ends.

## 27 Dec 2026: the morning publish failed with no message
The production deploy of f49c75a (the #873 merge) ran from 06:12 to 06:30 UTC and ended in "error". The public API gave no `error_message`, and QA has no log access. It was the first live build with four new fetches merged overnight under [skip netlify]: Lovtidend avd. II, Regel-IDE's kommune list, Lexifina's earlier versions and the hazard map. **Check:** when several new build-time fetches are merged with [skip netlify], run `scripts/netlify_build.sh`'s new fetch steps once on QA's machine before the publishing merge. Then a source that fails is found before the publish budget is spent.

## 27 Dec 2026: the retry, and a merge body that would have skipped it
#902's title held "[skip netlify]". GitHub puts the PR title in a merge commit's body, and Netlify reads the whole message, so a merge meant to build would have been skipped without a word. `merge_batch.sh` now drops the mark from the body of a merge meant to build. **Check:** after a merge meant to build, read the commit's whole message, and confirm that Netlify shows a deploy "building" within 2 minutes. The retry built in 786 s (it took 18 min 10 s before #901 and #902).
Also: one desk run on the live site saw "api is not defined" twice at 1920 px; a second run of the same seven pages saw none. Watch for it: if it comes again, find the route and the load order.

## 27 Dec 2026: two PRs on netlify_build.sh merged cleanly but broke the slices tests run
#904 merged with main after #902 without a conflict, and test_build_script and test_portal_data passed. But test_kartverket and test_earlier_law cut a slice of the script and run it, and the slice now ended in an `else` with no `fi`. QA's chain caught it before the merge. **Check:** for any change to `scripts/netlify_build.sh`, run every test that reads that file (`grep -l netlify_build.sh tests/*.py`), not just test_build_script.

## 27 Dec 2026: a quote missing from a build's section text can still be in the law
For #924, the quote from ekteskapsloven § 7 (letter e, fourth paragraph) was not in the 22 Dec build's `section.text`, but it is in Lovdata's consolidated text. **Check:** when a quote is missing from the build, read the section at the source before calling it invented. If the build drops the text after a lettered list, that is a reader fault for its own issue.

## 27 Dec 2026: the first publish that took the data from portal-data
Deploy of 20aa437 was ready in 141 s, against 13 min for the morning retry. `/data/portal_data.json` said `taken: true`. Two lessons:
- **A data-side change also changes the data key.** #915 changed `scripts/portal_data.py`, which is not on the page side, so its merge needed a new portal-data run before the publish. **Check:** before a publishing merge, confirm that the newest portal-data run is green on the main the publish builds from. A run that isn't there means a full build, which is slower but still safe.
- **A pop-up that sets `location.href` right after a close that calls `history.back()` races.** #911's demo link landed on the wrong page in 14 of 16 tries. **Check:** in any pop-up that navigates away, follow the link 10 times in a browser and assert the final hash.

## 27 Dec 2026: main passed QA's chain but failed the build's hard checks
#926 gave role briefs an `edited_on`. But `steps/rolebrief.py` builds the AI mark it checks from `written_on` alone, while `kommunebrief.py` passes `edited_on` too. Unit tests and QA's chain were green, yet the portal-data run on main 7b25dcf stopped at "role brief: every row carries … the AI mark: horingsinstans". Every build from that main would have failed, so the evening publish would too. **Check:** for a PR that touches `core/publish/drafts/*.jsonl` or a step's hard check, run the build's hard checks over the real committed drafts before the merge. After each merge batch, look at the portal-data run on main and treat a red one as a broken main.

## 27 Dec 2026: a waiting queue job hit the two-hour background limit
A queue job that waited for the jobs before it, and then ran its own chain, was stopped at the session's two-hour limit for a background command, in the middle of #931's chain. Nothing was merged, and the job after it waited for a "queue done" that never came. **Check:** start a queue job only when the one before it has ended, with no long wait inside it. Better still, put everything that is ready into one batch.

## 27 Dec 2026: a background test ended a turn with no one waiting for it
Twice today (11:50–12:17 and 17:41–18:08), QA left the last test before a merge running in the background and ended its turn, and nothing woke QA when the test ended. The publish waited 27 minutes. **Check:** run the last test before a publish in the foreground. When something must run in the background, set a send_later reminder for when it should be done.

## 27 Dec 2026: an issue opened from an old build
QA opened #927 (the reader drops paragraphs after a lettered item) from its own build of 22 Dec. Two PRs merged on 23 Dec had already mended the reader, so the fault was not on main. **Check:** before opening an issue about data, read the same section in a build from current main or in the live data. Name the build's day in the issue.

## 27 Dec 2026: comparing two readers without a graph build
For #960 (a change to the citation reader), the tester ran the reader steps over the rows of an existing real `portal.sqlite`, once with main's reader and once with the PR's. Main's run gave the build's own counts exactly, so the diff between the two runs is the PR's effect alone (139 added, 0 lost). **Check:** for a change to a reading rule, run old and new over a current real build's rows and diff, before trusting a sample.

## 27 Dec 2026: a PR title can carry the skip mark into the publishing merge
#958's title ends in "[skip netlify]". GitHub's merge API puts the PR title in the merge commit's message when no `commit_message` is given, and Netlify skips a build when the mark stands anywhere in the head commit's message. So a publishing merge of #958 with only `commit_title` set would not publish. **Check:** for the publishing merge, pass `-f commit_message=` with text that has no mark, and after the merge read `git log -1 --format=%B origin/main` before waiting for Netlify.

## 27 Dec 2026: the feedback form had never posted a report
No issue had ever carried the `feedback` label. QA's hourly round looked for new feedback and took "none" for quiet readers. In fact the live function refused every report (503 or 502, issue #969), and the page offered GitHub's own form instead. The unit tests passed against a stand-in for GitHub. **Check:** after each publish, probe `/api/feedback` with broken JSON (expect 400 "kunne ikke leses"). Once a week, and after any change to the function or its settings, send one real report and close it. When a count stays at 0 for days, ask whether the pipe works before reading it as "nothing happened".

## 27 Dec 2026: a head moved while its batch was in the chain
#964's builder pushed a new commit (3924234) while batch Y29u tested 2c7f133. merge_batch.sh would have stopped at the head check, after a 35-minute chain, with nothing merged. QA stopped the batch, re-ran the others without #964, and sent the new commit to a tester. **Check:** when a PR enters the chain, tell its builder not to push until QA reports the merge. Put a PR whose head may still move last in a batch, or leave it out.

## 27 Dec 2026: a harness's own refusals, mistaken for the build's (kommune summaries 1517, 1837, 3334, 5605)

Two testers ran the kommune and country summary steps over rows read back out of `portal.sqlite`, and each saw four summaries refused for `figures_changed`. QA took this to mean the 07:00 publish would drop them, and a builder was asked to rewrite them. It was the harness. `kommune_key_figure.value` is a `real` column, so SQLite gives back 7.0 where the build holds 7, and the fingerprint is taken with `repr()`. CI's real build on the same data key showed 21 of 21.

**Check:** when a harness feeds a step with rows from the database, turn whole floats in figure columns back into int first, as `as_built` in `scripts/kommune_briefs/brief.py` does. Before calling a refusal real, compare with the `briefs/shown/refused` notes of a real build's `build.json` on the same data key. Never pass a PR that writes fingerprints made by such a harness into the drafts.

## 27 Dec 2026: testers share one checkout's refs

A tester's fetched `refs/tester/pr982` was overwritten by another tester while it was still working. **Check:** each tester names its refs with its own suffix (`refs/tester/pr982-<tag>`), and deletes only those. `ss` is not installed here, so a "port is free" check must use `curl -s 127.0.0.1:PORT` or a Python socket.

## 27 Dec 2026: a disk clean-up removed a running tester's worktree

To free disk, QA removed `wt*` folders by pattern (`wtY28*`, `wtY29[a-u]`, `wtlive27`) and pruned. `wtlive27` was still in use by the live sweep, which had to fall back to `git show`. **Check:** before removing a worktree folder, check that no running process has it as its working directory (`ls -l /proc/*/cwd 2>/dev/null | grep <dir>`) and that no running agent was given that path. Remove only folders named in a finished run's report.

## 27 Dec 2026: a slow view can draw over a newer one (#1045)

The live sweep found that when `/data/*` is slow, a view the reader has already left replaces the one they moved to. **Check:** in the desk check, delay `/data/*` by 2 s, open one view and then another within a second, and assert that the address, the menu and the content agree.

## 28 Dec 2026: a batch lost to a moved head
Batch Y29z (1044, 1038, 968) ran its whole chain, then merged nothing: #968's builder had pushed a merge of main after the batch was cut, and queue.sh refuses any head that moved ("head 968 moved, no merge"). Waiters chained behind it then started on the wrong main.
- When a builder reports a new head for a PR that is in a running batch, stop that batch at once and requeue with the new SHA. Don't let it run to the end.
- A waiter that starts the next batch must check that the one before it ended with "queue done", not only that its process has ended.
- Tell builders "no push while in a batch" when the batch starts, not only after a PASS.

## 28 Dec 2026: outside_links.json near its limit
#1048 would push `data/outside_links.json` to 16.24 MB, over the 15 MiB limit in export.py:116, so a real build would stop. Only a whole export shows it. Main was at 14.69 MB on 27 Dec.
- For every data PR that adds URLs, run the PR's export over a copy of a real build with the PR's rows patched in, and print the size of outside_links.json.
- Flag the builder when the margin is under 1 MB.

## 28 Dec 2026: a quote from the minister's letter, shown as Riksrevisjonen's
In #1058, two quotes from Dokument 3 PDFs stood only in the minister's reply letter at the back (p.112 of 3:8, p.177 of 3:5), yet the page showed them as Riksrevisjonen's words. The builder had fallen back to the letter because Riksrevisjonen's own wording differs slightly between p.3 and p.30, so the reader found nothing.
- For every quote from a Dokument 3 PDF, find the page it stands on.
- Compare that page with the first page of the letter: the first page with "Deres ref" or "Vår ref".
- A quote that stands only in the letter is the ministry's, not Riksrevisjonen's.

## 28 Dec 2026: a SIGHUP race in test_build_script (main 33259db)
test_a_build_that_is_ended_from_outside_still_writes_its_last_line[1-129] failed once on GitHub. The test takes stderr's last line, but bash printed its own job note ("Hangup … step_store.py …") after the trap's "build stopped:" line. Y30d touched neither the script nor the test, and the same test passed on the 14 main runs before it and in QA's chain.
- The check is that a red `tests` on main is retried once with rerun-failed-jobs, and that a second red stops the publish.
- The test should look for the "build stopped:" line among the last lines, not take the last line alone. That is a fix for the builder.

## 28 Dec 2026: a finding whose own words deny the quote beside it (#1080)
The new rule-fault finding for TD4 said the reader "ser ikke av adressen at den går til Altinn", but the quote shown right above it held `www.altinn.no` in readable form. The quote check passed: the quote stood word for word in the register. Only the claim around it was wrong.
- For a new finding, read its `why_nb` against the quote shown beside it, not only the quote against the source.
- For a URL fix, try one malformed address (a bracket in the host) through the new code: `urlsplit` raises ValueError, and a step that does not catch it stops the build.

## 28 Dec 2026: one act named twice in a note, once in force and once waiting (#1104, after #1062)
A note under a section can name the same amending act twice: once for the part already in force ("med virkning fra inntektsåret 2024", or "Endret ved lov … ." with no bracket), and once for the part still waiting ("Endres ved … (i kraft fra den tid Kongen bestemmer)"). In #1104, `waits` returned true when any one bracket waited, so skatteloven (lov 2024-01-12-2) and verdipapirhandelloven § 6-10 dropped out of the Twin and the stack, and the page said they had no day.
- When a rule reads an act's state from a note, check every mention of the act, not just the first or any one.
- Mentions inside another act's bracket ("i kraft når tilføyelsen ved lov … ") are not mentions of the act.
- Use barnevernsloven § 5-1 ("En del i kraft, dag ikke kjent", #1062) and the two notes above as fixed cases.

## 28 Dec 2026: rh28 no longer exports with main, and the disk ran full mid-batch
- Main's export code now reads `legal_basis`, which rh28's portal.sqlite lacks. A tester for the export or the page should download the newest portal-data release from main's Releases, check its sha256, and export that, not rh28. rh28 stays fine for rule replays over its tables.
- The disk reached 99% (1.4 GB free) while Y31e ran. Each pt-<batch>-full folder is about 3 GB. Delete a batch's folder once its queue says "queue done" and main has moved on, and keep at most the last two.

## 28 Dec 2026: a page that fetches files of its own breaks the check scripts' --page swap (#1105)
#1105 moved parts of the page to `parts/<name>-<hash>.js`. The check scripts that take `--page` (workbench_tasks, persona_tasks, accessibility_check, source_links) swap in only `/` and `/reader.js` from the folder, so the new page asked a published site for parts it doesn't have, and the checks timed out as "not judged".
- When a PR changes which files the page fetches, run each `--page` script with the PR's page over main's export, as well as with matching page and data.
- When disk is short, an export can run in /dev/shm. Don't run test_step_store with a basetemp there, because it fails on tmpfs.

## 28 Dec 2026: testers share one scratch folder
- A tester deleted pw1113 while another used the axe.min.js in it. Each tester copies axe into its own folder, from $S/axe4141/package/.
- `python -I` ignores PYTHONPATH: rule-replay scripts that need the repo's packages must run without -I, or put the paths into sys.path themselves.
- An export copies tables such as twin_time.json straight from the release database. A PR that changes a build step shows only in a step replay, not in an export.

## 28 Dec 2026: the citizens' list broke on live data that no test build had (#1117)
After the 10:00 publish, #arbeidsbenk/innbygger showed "Det gikk ikke. Cannot read properties of null (reading 'charAt')" for every reader. Services read from the kommuners' own pages have no `recipients`, and two pages called `lowerFirst(t.recipients)`. Test builds have no such service, so every test passed. The fix went out on its own as a broken-site publish, about 25 minutes after it was found.
- After every publish, run `node scripts/qa/live_page_over.cjs <live index.html> "#arbeidsbenk/innbygger" "#for/innbygger" "#arbeidsbenk/innbygger/annet"` and the other list routes. The same script with a PR's page (`ogl_publish page --site site/portal --out X`) tests a page-only PR over the live data before the merge.
- A PR that reads a field from a row should be tried over real data where the field may be null, not only the test build.

## 28 Dec 2026: a page that needs a new data key fails over the live data (#1118)
#1118's page asks for an assumption, `v_places`, that only its own data rows add. Over the live data, live_page_over shows «SIM Norge mangler antakelsen». That is expected, and it means two things:
- such a PR is data, and its page must never be published before the data is built;
- to try it over live data, patch the PR's rows into /data/simulator.json with a second Playwright route.

## 28 Dec 2026: two PRs, each green alone, red together (#1105 with #1117)
#1117 (merged) added a test that builds its script from find.js and workbench.js. #1105 moves workbench helpers into workbench_ways.js. Each was green on its own; the stack failed with "workbenchWays is not defined", and the 13:00 batch lost 35 minutes.
- A PR that moves code between files must bring main in again just before its batch, and run every test that assembles page files by name (grep tests/ for `(SRC / "`).
- When a stack fails on a test new to main, drop the PR that moves files and rerun at once, rather than hunting in the stack.

## 28 Dec 2026: a fast-lane publish carried data (#1135)
QA merged a docs-only PR without the mark at 13:12 UTC as an "extra" publish, but main held five data PRs merged with [skip netlify] that morning. A publish always takes everything on main, so this was a data publish outside 07/13/19, which the owner's fast lane (page-only) does not cover. The 13:00 count had already been used.
- Before any merge without the mark, list what main holds since the last live build: `git log --format='%h %s' <live commit>..origin/main`. If any of it changes data (core/, a source file, an export), it is a data publish: only at 07, 13 or 19, or under an ADR 0004 exception.
- Merge data with [skip netlify] only after the day's last page-only publish, or keep page-only publishes before the data batch lands.

## 28 Dec 2026: since #1105, the live page is split into parts
`/` holds the main bundle only. The twin, sim, lab and workbench code and css live in `/parts/<name>-<hash>.js|css`, which are named in `/`. A live check that greps `/` for a change in those files finds nothing (#1137's turbines looked missing). Grep the part instead: `curl -s https://forvaltningstvilling.no/ | grep -o '"parts/[^"]*"'`. `ogl_publish page` still writes one joined page with everything inline, so live_page_over over that page tests the PR's own code.

## 28 Dec 2026: a reader of legal sentences took an exception as the rule (#1144)
- **What happened:** atonce.py read «Alle endringane med unnatak av endringa i straffeprosesslova § 102 tek til å gjelde straks» as «§ 102 straks».
  - The law-name group swallowed the exception.
  - The guard words were checked only after «straks».
  - The guard list had «unntak» but not nynorsk «unnatak».
- **Check:** for any rule that reads Norwegian legal sentences:
  - feed it bokmål and nynorsk forms («unntak»/«unnatak», «trer i kraft»/«tek til å gjelde»);
  - feed it exception sentences, and lists of two laws;
  - check every free-text group it captures, not only the words after the keyword;
  - run its mutants over the real packs.

## 28 Dec 2026: the slot publisher must be page-side (#1145, caught by operations)
- **What happened:** QA planned to publish the 29 Dec batch by merging #1145 last, without the mark. #1145 changes `core/publish/drafts/model_drafts.jsonl`, which is not page-side in `scripts/portal_data.py`. The merge would change the data key, the ready portal-data would not fit, and Netlify would build everything itself (it hit the 18-minute limit on 27 Dec).
- **Check:** before merging a publisher, check that every file it changes is page-side:
  `bash scripts/qa/page_side.sh PR_REF` (prints "page-side" or the files that are not).
- A docs/ or tests/ PR can publish. A PR that changes data never can.

## 28 Dec 2026: a stack crossed Linux's 128 KiB argument limit (Z29a)
- **What happened:** tests/test_persona_workbenches.py pastes whole portal parts into one `node -e` argument. Each PR passed alone. Stacked, the argument passed MAX_ARG_STRLEN (131,072 bytes), and node failed with «Argument list too long». The pasted blocks were 126,691 bytes; #1129's +1.7 KB tipped it over.
- **Check:** in a review, flag any test that passes source code as a command-line argument; it must use stdin (`[NODE, "-"], input=…`).
  - Find them: `grep -rn '"-e"' tests/`.
  - When a stack fails with E2BIG, bisect by leaving out the PR that grows the pasted files, and send the test fix to that PR.

## 28 Dec 2026: a step that packs rows into arrays can drop their AI marks (#1157)
The /tvilling/ export copied AI-written figure claims into compact arrays and left generated_by, written_on and review_status behind; 78 of 93 figures lost the mark. Check: for every source file a new export step reads, list where rows carry generated_by or review_status, and see that each lands either with its mark or in the step's own list of AI parts (om.json). The same tester also found a form_preview file on live carrying a named case worker: grep new and copied form metadata for person fields (saksbehandler, kontaktperson, behandlet av), never only for e-mail addresses.

## 28 Dec 2026: what a push does to portal-data (corrected by the #1194 tester)
- **What QA believed:** a push to main cancels a running portal-data run.
- **What is true:** portal-data.yml has `cancel-in-progress: false`, so a running run goes on. A newer push cancels the run that is *waiting*: 17 of the last 30 runs were cancelled, all while waiting.
- **Check:** before a publishing merge, the newest commit on main must have its own green portal-data run. Hold data merges until it has one. A merge that lands while a run waits only moves the wait to the newer commit.
- **Queue:** test runs for every merge share GitHub's runners with portal-data. On 28 Dec, 13 test runs for older main commits held the data run for a rule 3 fix in the queue. Cancelling them was safe, since the newest commit holds them all and has its own run; they can be re-run.

## 28 Dec 2026: removing a published private name (#1160, #1161)
- **What happened:** a form preview on live named a case worker.
- **Sequence:**
  1. The fix (#1161) was merged.
  2. QA waited for portal-data on that commit and downloaded the release (sha256 checked).
  3. QA ran main's own `people.without_people` over every string in `form_preview`: 0 hits, and the «[navn utelatt]» marker stood in the NVE row.
  4. QA published with a page-side merge.
  5. QA checked live: the same count over `data/form_preview/*.json` and `data/form_previews.json`, plus `open_every_page.mjs`.
  6. Operations was told which old release assets still held the name: every key built before the fix, including the one from the commit just before it.
- **Check:** never print the name. Count hits only, and show only the shape of the text around a role word (capitals masked).

## 28 Dec 2026: a batch started with `nohup … &` from the shell tool died at once (P29b–P29d)
- **What happened:** QA started three page batches with `nohup … &` inside a shell tool call. Each wrote 5 bytes of log and stopped when the call returned. Nobody noticed for 20 minutes.
- **Check:**
  - Start a long batch only through the tool's own background mode (`run_in_background`), which tells QA when it ends.
  - A minute after starting one, check that `pytest` is running (`pgrep -af pytest`) and that its log grows.
- **Later the same night:** P29e, started with `run_in_background`, was stopped after 30 minutes. That is the tool's default time limit for a background command, and a full batch takes about 45 minutes. Give every batch `timeout: 7200000`.

## 29 Dec 2026: a sole owner's name in the barnehage register (#1209)
- **What happened:** the tvilling pack's filter caught only «v/», «ENK» and «familieb». Utdanningsdirektoratet's register also writes a sole owner's full name straight after the barnehage's name («<sted> barnehage <Fornavn Etternavn>»). A partial make put 7 such names, with child counts and exact places, into `lag-bhg.json`. One shelter record held a person's name and street address.
- **Check:**
  - For every new place layer from an outside register, run `people.without_people` over every string field of a real make, and count the hits.
  - The privacy scan must cover every new export folder.
- **Also:** a tester's report quoted the names. Before posting any review, grep it for the hits and mask them. Leave the names out entirely, not only the person's part: a barnehage's own name identifies its sole owner.

## 29 Dec 2026: a stacked PR merged into its parent branch, not main (P29h)
- **What happened:** batch P29h tested main + #1202 + #1203 + #1204 as one tree. #1203 and #1204 still had their parent branches (claude/1153-parts-5 and parts-6) as base, so GitHub merged them there. Only #1202 reached main, and the script's last check caught it: "main's tree is not the tested tree".
- **Check:** merge_batch.sh now refuses any PR whose base is not main.
- **For stacks:** merge one part, have its builder point the next part at main, then merge that.
- **To recover:** a PR from the top parent branch into main, whose merge tree equals the tested tree.

## 29 Dec: the release-gate build passed on old packs while portal-data failed on new ones
- QA's real build of 3448fa4 passed: 654 checks, 64 pages. It read the packs in the scratchpad, which were 19 Dec laws and a 20 Oct forskrift pack.
- portal-data on acbc0fb read Lovdata's newest forskrift pack (be4db981…) and failed "is the graph sound". FOR-2022-04-07-636 Art. 58 nr. 1 has an empty `<li data-name="e.">`, and `_source_signs` counts its label as a missing word.
- No PR caused it: the old file gave 0 on all three commits, and the new file gave 1.
- **Check:** before a release-gate real build, fetch Lovdata's current open packs (api.lovdata.no) and note their sha256 in the build log. A gate build on old packs proves the code, not the release. portal-data green on main stays the last gate.

## 29 Dec: notes from the release-gate pages build on 9ad4720
- A tester who runs netlify_build.sh needs a venv of their own: its install step runs `pip install -e`, which points a shared venv at the tester's worktree.
- /tvilling/ is exported only once `site/tvilling/src/page.html` is on main. A tvilling-pack release alone is not enough, and the route answers 404 until then.
- A gate build of the pages takes the data with OGL_TAKE_DATA=1 under CONTEXT=production. `--no-newer-law` takes it when the data's start time is after Lovdata's newest pack.

## 29 Dec: a PR that turns on a check must be run over the newest live data
- #1213 puts site/tvilling/src/page.html on main, and that turns on check_export's marks check for /tvilling/.
- The builder's runs passed on the older release e3e0d05c. Over the live build b91180969, two AI-marked fields added since then had no place in tvilling/marks.py: ministry facts[].retold (#1103) and form_links repeal (#1014). Merged as it was, #1213 would have stopped every publish at check_export.
- **Check:** when a PR first adds a page or step that turns on a check, run check_export over the newest live portal-data release, not over the data the builder used.

## 29 Dec: the live data release can be behind main's code
- `ogl_publish export` from main failed over portal-data-0da5af… and 19a693c4…: `no such column: x.at_once_names_effect` (#1182 merged 05:41). A tester must export over the release made from the same main, or add the column as NULL in a scratch copy and say so.
- **Check:** before a tester exports, compare `portal_data.py key` on the tree with the release's key, and name the release used in the review.
- A build without Regel-IDE input always fails «every service is in one field»: rusmiddelproblemer gets its field only via `part_of` from Regel-IDE's `covers` (servicesources.py:125). portal-data has Regel-IDE, so it passes there. Testers' partial builds must say when they leave Regel-IDE out.

## 29 Dec: don't rerun the full suite locally when GitHub already ran it on the merged tree
- #1213 waited about 25 minutes. QA's local full suite crawled at 2% while ten testers shared the machine.
- When a PR's head already contains main, the merge commit's tree is the head's tree. GitHub's full suites on that head (packaged and editable) are then the gate on the exact merged tree.
- **Check:** `git merge-base --is-ancestor origin/main HEAD` and green suites on the head are enough to merge one PR. Keep the local stacked run for batches, where the tree is new.

## 29 Dec 2026: a batch with a fork PR waits silently for its approval
- What happened: P29k (#1233, #1228, #1247, #1154, #1248) sat in queue.sh's `green()` for 15 minutes. The two fork PRs, #1228 and #1154, had no pytest run, because their runs were `action_required`.
- Check: before starting a batch, list `actions/runs?status=action_required` and approve the runs of every fork PR in it (owner's standing yes, after reading the diff).
- Also: a pipe through `grep -v warn` drops pytest's summary line, because it contains "warnings". Use `tail -1` instead.

## 29 Dec 2026: the first live check of /tvilling/
- What we learned: when Playwright caches with route.fulfill, the key must be the method plus the URL, because the portal sends a HEAD of build.json before its GET. A shared entry broke two open_every_page runs.
- What we learned: NVE's vannkraftdatabase page has moved and answers 404. Check: the outside-link check on /tvilling/ must include the links built for each plant (kart-lag.js), not only the fixed source links.
- What we learned: Altinn app URLs answer 400 to programs, so only a browser can check them. List them as "not verified", not as broken.
- What we learned: a batch can merge one PR alone (#1237) once the gate built exactly main + that head. A running stacked batch then stops at "main moved, no merge". Stop it and restart it on the new main.

## 29 Dec 2026: a PR title with "[skip netlify]" stopped a publish
- What happened: P29m's publishing merge d09d75e (#1254) had a clean commit title, but GitHub puts the PR title in the merge commit's body. #1254's title ended in "[skip netlify]", so Netlify built nothing, and the eight page changes did not go live. The operator found it: there was no Netlify status on the commit.
- Check: merge_batch.sh now always gives the commit body itself, as the PR title with the mark taken out. For a direct publishing merge, pass `-f commit_message=` with no mark. After a publish, confirm live by a file name that changes, for example a `parts/<name>-<hash>.js` from `ogl_publish.portal.served(Path("site/portal"))`. build.json does not change for a page-side publish.

## 29 Dec 2026, 11:08: a part's file name is no sign of a publish

After #1268 (933e390), the live index.html named parts/sim-2e20aa9dc1.js, the name QA expected, by 11:08. But that part had the same name in the morning build, so it proved nothing. The new deploy went live at about 11:11, and /data/build.json went from b5cecab to b448c268 at 11:12.
**Check:** judge a publish by `/data/build.json?t=<now>` showing the build id of the release for the tree's key, plus one string that only the merged code has (for example, a new address or label). Do not judge it by a parts/ file name unless that part changed in the round.
The `build: "b…"` strings in index.html are not the build's id. A finder replay needs the Lovtidend repeals file, because the release has none; say which file was used.

## 29 Dec 2026: a tvilling pack is tied to the code that reads it

A build from before #1286 refuses a pack that holds losninger.json, because the pack then holds something the page does not read, and the export stops.
**Check:** before rolling code back past a pack change, roll the pack back too, or take the pack release made before it. A gate names the pack release it used. A pack run that adds a file starts only after the code that reads that file is on main.

## 29 Dec 2026: a fix can be undone by code that moved on main (#1284 and #1262)

#1284 changed the download's choice of rows to `tabRows()` in pyramide.js. Meanwhile #1262 had moved the download code to a new file,
nedlasting.js, on main, still with `vis`. Git merged the two without a conflict, and the merged page said «8 676 rader» while the
table showed 800. Only the gate's browser pass saw it.

**Check:** when a PR changes a pattern, grep the merged tree (not the branch) for the old pattern in every file, above all in files
that main added after the branch left it. A test that runs the page's own function, as #1284's new one does, holds it from then on.

## 29 Dec 2026: a page-side publish keeps the same build id

A page-side tree has the same release key, so /data/build.json keeps its build id (bb7d18f84aed9b6cd for #1283 and #1284 alike).
For such a publish, live is shown by a string that only the merge has, found in the served page or its parts, not by the build id.

## 29 Dec 2026: a fork's new head waits for approval, and the queue waits with it in silence

#1154 and #1281 come from forks. When they merged main, GitHub held their new runs as `action_required`. The queue's
`green()` waits up to an hour for a `pytest` check that never starts, and it prints nothing while it waits. That cost 50 minutes.

**Check:** before a batch, list the runs for each fork head (`actions/runs?head_sha=`), approve any that are `action_required`
once the diff is read, and have the queue name the PR it is waiting on.

## 2026-12-29: a hand merge without the skip mark published an ungated data tree

#1294 and #1329 were merged with `[skip netlify]` and were waiting for QA's release gate. At 21:36 UTC, #1340 (tests only) was merged by hand without the mark. Netlify then published all of main at 21:51, before the gate. Netlify built the data itself instead of taking the release (`portal_data.json` said `taken: false`). Earlier the same day, #1277 and #1245 were also merged by hand while QA was stopped by the usage limit. Those merges carried the mark, and their texts looked like QA's.

**Check:** at the start of each round, compare `git log origin/main` with QA's own merge log. For any merge QA did not make:
- post a re-check review;
- if the merge had no skip mark, check live at once (`/data/portal_data.json` `taken`, build id, the changed pages);
- finish the gate against the published tree.

Tell the owner, through the operator, that a merge without `[skip netlify]` publishes at once.

## 2026-12-29: a "page-side" PR that adds a new exported page broke every build after it

#1352 (/tvilling/en.html) was page-side by the release key, so it went out in the fast lane with tests only and no full build. The new page copies the Norwegian page's contact window, with the owner's address. The export's privacy check allows that address only in `tvilling/index.html`, so `netlify_build.sh` stopped. From 23:25 UTC, no publish went live: #1352, #1355 and #1357. Netlify posts no status on GitHub, so nothing showed it, and the live site kept serving 22:37's build.

**Check:**
- A PR that adds a new exported file (a new path under `site/`, or a new `files.put(...)`) is not fast-lane, even when page-side. Run `netlify_build.sh` on the tree, or at least the export and its privacy check, before merging.
- After every publishing merge, wait for a string unique to that merge to show live. If it is not live within 25 minutes, run the build on main at once; don't merge more on top.

## 2026-12-30: each push to main cancels portal-data, and a data round needs main frozen

portal-data on c897f17 was cancelled at 03:48, after seven minutes, when #1369 merged. The workflow cancels on a new push, so the data round waited another forty minutes for a fresh run.

**Check:**
- During a data round, merge every PR for the round first, with [skip netlify]. Then tell the sessions that main is frozen.
- Wait for portal-data to be `success` on that exact SHA, run the gate, and publish through one page-side PR without the skip mark.
- Say when main is open again.

**Also:** the tvilling pack must be made from a main that already holds every PR whose view reads a new pack part. Tonight's pack was made before #1353, so its occupations part is missing. The page says so openly, and #1353's view stays hidden until the next pack run.

## 2026-12-30: a gated data round sat frozen for 40 minutes, with no page-side PR to publish it

**What happened:** the gate on frozen main ca74513 passed at 07:45. Every open PR was data-side, and the docs-only PR that was asked for never came. Main stayed frozen until a small test-only fix (#1385) turned up at 08:05.

**Check:**
- When main is frozen, ask at the same time for the carrier: one small, real, page-side change, cut from the frozen SHA.
- Never an empty change.
- A test-only fix of a real flaky test counts, if `scripts/qa/page_side.sh` calls it page-side.
- Before merging the carrier, check that main has not moved.
- After merging, poll `/data/build.json` until the gated build id is live (this time: 6 minutes).

## 2026-12-30: QA's own disk filled up while a gated build was waiting

QA's scratch folder held 26 GB of old builds and worktrees. A worktree for a PR review failed with "No space left on device" while the frozen round's gate build was waiting for portal-data. Had the gate build started first, it would have failed halfway, and main would have stayed frozen longer.

Check:
- Before each freeze, run `df -h /`, and remove old build copies and worktrees under the scratchpad (with `"${S:?}/${d:?}"`).
- Keep at least 15 GB free for a full `netlify_build.sh`.
- Keep only the gate worktree, the pack, the hazard folder and the review notes.

## 2026-12-30: a merged step read an AI- or program-marked file that marks.py did not know

#1359 made the tvilling step read `data/duties.json` into `krav.json p`. Every row of that file has `review_status: unreviewed`, but `tvilling/marks.py` had no entry for it. The PR's own tests passed and CI was green. Only `check_export`, which runs inside the full `netlify_build.sh`, stopped the gate on the frozen SHA. That cost the round a fix PR, a second portal-data run and a second gate.

Check:
- When a PR adds `source.read("<file>.json")` to `core/publish/ogl_publish/tvilling/`, grep that file's step for `review_status`, `generated_by` or `checked_by`.
- If the file has any of these, the PR must add the file to `MARKS` in `tvilling/marks.py`, with a test.
- Ask for a full gate build of such a PR before merging it into a data round, not only after the freeze.

## 30 Dec 2026: page_side.sh with two arguments checked nothing

QA had called `bash scripts/qa/page_side.sh origin/main <PR>` all day. The script reads only its first argument, so it compared origin/main with itself and printed «page-side» for every PR. A review agent caught it. A re-check from each merge commit (`git diff --name-only M^1 M`) showed that the page PRs really were page-side. #1278 and #1234 were not: they change core/publish and core/connectors. They were merged with skip into a round that is gated in full anyway, so nothing went out unchecked.

**Check:** page_side.sh now refuses anything but one argument (exit 2). Call it as `bash scripts/qa/page_side.sh <PR ref>`. Before naming a PR the carrier of a fast-lane publish, also list its files by hand (`git diff --name-only origin/main...<ref>`) and read the list.

## 30 Dec 2026: the workbench script, run over http, cried wolf

At the round-seven gate QA ran `scripts/workbench_tasks.mjs` against dist served at http://127.0.0.1:8974. WB-J1 and WB-J2 failed W-06: «3 sources, 4 used». QA took it for a regression from #1467 and held publish 12. It was not. Source [2] of the copied text, «Kommende endringer i …», has the portal's own address (location.origin). The checker's `judge` reads only `https://` rows, so over http it drops that row. The page built from 0ba8e0a + #1471, run with `--page DIR` over https://forvaltningstvilling.no, passed both cases with 4 sources and 4 used. The hold cost about 25 minutes.

**Check:**
- At the gate, run the workbench script on the new page over https: `python -m ogl_publish page --out DIR/index.html`, then `node scripts/workbench_tasks.mjs https://forvaltningstvilling.no --page DIR`.
- Before holding a round, run the failing cases on the live site, and the same page over https. Hold only for a failure that shows over https and is not on the live site.
- The checker itself is to accept the address it was given (the UI builder's follow-up PR after round seven).

## 30 Dec 2026: a page PR broke a test that QA did not run
#1478 at b332394 changed one line in krav.js. tests/test_krav_kommune.py quoted that line word for word, and GitHub's suite failed there. QA's targeted run had covered only the two test files the PR touched.
**Check:** for a page PR, grep tests/ for each changed line (and each removed string) and run every test file that names it, not only the files in the diff. Never merge before GitHub's whole suite is green on the head.

## 31 Dec 2026: live_check runs from the QA checkout, not the gate worktree
After the first publish on 31 Dec, the live check was started in $S/wtG10. That worktree is main, and main has no scripts/qa/. The check did not run, and the shell printed only "can't open file".
**Check:** run `scripts/qa/live_check.py` from /home/user/opengovernancelab (the QA branch), with `--export $S/wtG10/dist`, and read its last line ("LIVE <id> ok") before reopening main.

## 31 Dec 2026: a page-only publish keeps the build id (false alarm)
Publish 2 of 31 Dec (#1495, 42e881d, carrying #1493 and #1494) was live within minutes. QA watched only /data/build.json, and its id stays the same when a publish changes only page files, because the data build is reused. QA raised an alarm and held merges for about an hour for nothing.
**Check:** to see that a page-only publish is live, look for something the change adds to the live page, for example a button label or a file name in /tvilling/parts/, not for a new build id. Use the build id only for a data round. The watcher for #1497 waited on `pgrep -f <task id>`, which never matches a task id, so wait on the live page itself.

## 31 Dec 2026: live_check failed on connection resets, not on content
After publish 3 of 31 Dec (build b19b9da471a6b3b89), live_check gave «FAIL 4 of 62» and then «3 of 62». Every bad path was `Connection reset by peer`. The same paths, fetched again with `curl --retry 3`, gave 200 and the gate's bytes.
**Check:** a FAIL that is only connection resets is not a failed publish. Fetch each bad path again with retries, compare it with the gate's file, and reopen main only when each one is 200 and the same. A FAIL on content (a different hash, a 404, a wrong build id) still holds main.

## 31 Dec 2026: a «not judged» in the workbench was the test script, not the page
In the gate for publish 4, WB-K2 gave «not judged: Cannot read properties of null (reading 'sort')». QA ran the case on f22df18 and bcb8437, and the break was #1504. That PR put the AI-found duties in a folded group «Funnet av KI (26)». The case reads the last `.wb-duty`, which is now hidden, so its `innerText` is "". On the page every duty was there and marked.
**Check:** a «not judged» is never waved through, and never held as a page fault without a look. Find the commit with the same run on main before and after. Open the page at that step and see whether the element the script reads is visible. If the page is right and the script is wrong, publish, and give the script a fix with a test of its own.

## 31 Dec 2026: publish 4 went out with 20,668 of 25,666 kommune figures missing
The data in publish 4 (made 11:46 UTC) had lost climate, hazard warnings, public health and meetings for every kommune. One source's answer broke off, and that ended the whole reading. The gate passed: `check_export` judges each file on its own and does not compare with what is live. Operations found it from the data.
**Check:** before every data publish, run `scripts/qa/row_drop.py --dist <gate dist> --base https://forvaltningstvilling.no`. It holds every table and a sample of each folder of parts against the live site, counting every value. A table or folder that is more than a tenth smaller holds the publish until someone has looked. QA tried it on a copy with half of `documents.json` cut (−50 %) and on kommune files without their climate parts (−32 %), and both were caught. It takes about 3½ minutes.

## 2026-12-31 — the owner's demo: a kommune could not be found by search on the first page (#1540)

**What happened.** In a demo the owner searched for kommuner on forvaltningstvilling.no and found nothing. The site opens /tvilling/. There, «Bergen» in the table's search gives 13 regulations with Bergen in the name and no kommune. The table has no kind for kommuner, and Enter goes nowhere. The Kommune tab's own search works.

**Why QA missed it.** The gate opens every page and runs the ready-made analyses, but it never typed in a search box on the first page as a reader would. `open_every_page` and the looks checked that things draw, not that a first search finds what a reader asks for.

**The check.** `scripts/qa/search_check.cjs <base> [width]` searches six kommune names (with Kárášjohka and Ålesund) and two other terms on /tvilling/. It fails unless each kommune name leads to the kommune: the page goes to #kommune, or a row, link or choice in view is the kommune itself. A regulation that only names the kommune doesn't count; the first version of the check was fooled that way by Oslo and Ålesund. On live (31 Dec, 17:25 UTC) it fails 6 of 6. It runs in every gate from now on, and a fix for #1540 must make it pass.

**Later the same day (#1541).** The demo fault had a second cause. Every search on «Statens krav», which the menu's «Kommune» opens first, stopped with «Cannot read properties of undefined (reading '0')»: its rows kept their law under `base2`, which other surfaces use for services. `search_check.cjs` now also searches «Bergen» and «plan» on six surfaces, and fails on any page error. An offer such as «Åpne Bergen» counts only when pressing it lands on the kommune. Live before the fix: 8 problems (6 kommune names, and 2 searches on krav).

**Publish 9 (17:58 UTC), #1541.** `search_check.cjs` passes live: 6 of 6 kommune names open Kommune › «Min kommune» with the kommune locked (hash `#min`), and no search crashes on six surfaces. The check first knew only `#kommune` and failed the right answer. It now takes `#min` or `#kommune`, when the page names the kommune.

**Publish 10 (18:27 UTC), #1550.** The rest of the demo faults: the menu collapsed to «Meny» on a laptop with a kommune chosen, and a phone had no way to the search. The page-only publish was checked live by the phone's search button (`#topq`), not by build id. `scripts/qa/laptop_phone_check.cjs` holds both; the gate also runs `tests/search_every_surface.mjs`.

**#1551, 31 Dec 19:00 UTC: the targeted test run missed a rule over all tests.** QA ran only the test files that name the changed code, and they passed. CI failed on `tests/test_node_script.py`, which checks every test file (no test may give node its script as an argument). The merge loop held, because CI is part of it, but QA had already gated and written PASS. **Check:** a targeted run always adds the tests that read the tests themselves: `tests/test_node_script.py`, plus any other test that globs over `tests/`. Find them with `git grep -l 'glob("test_' tests/`. And wait for CI to be green before writing the verdict.

**Publish 12 (31 Dec), #1544 with #1542, #1543 and #1545.** Analyser on Kommune got 48 questions and two new SSB tables. `scripts/qa/kommune_analyse_check.cjs` presses them all, theme by theme and tab by tab. The first version clicked «Tjenester» in the top bar at 1920 px and left the page, so it reported two themes as missing. A check that looks for a word must keep out of the top bar. New figures are held against SSB's own API for one kommune (Bergen, 12282 and 11616) before a publish.

**#1561, 31 Dec 21:40 UTC: a false FAIL from a screenshot that was overwritten.** QA ran the same check script against the gate and then against live, and both runs wrote the same file name. The picture QA judged as «the gate» was the live page, and showed the old fault. The builder could not reproduce it, and was right. **Check:** a script run against more than one base writes files named by base (`gate`/`live`). Before a FAIL on what a page shows, read the values from the page itself (`page.evaluate` on the data the figure uses), not only from a picture.

**#1565, 31 Dec 22:30 UTC: a PASS before CI, again.** The targeted run for a build basis held its own tests, but not the repo-wide rule over every model text (`tests/test_kommune_brief_author.py`, no saving words). CI failed on R15 («sparing»). **Check:** a PR that adds to `core/publish/drafts/model_drafts.jsonl` runs `tests/test_kommune_brief_author.py` as well as `tests/test_node_script.py`, and QA posts no PASS before CI's suite is green.

**1 Jan 2027, 00:30 UTC: the build broke at midnight, with no change to main.** `ssb_pxweb population` asks SSB table 07459 for the registered population of «1 January this year» (`--date` default `date.today().year`). SSB publishes that in February, so from 1 January every build stopped with HTTP 400 on `Tid=2027`. **Check:** before the last publish of a year, and for any connector that takes «this year» from the clock, run it with the clock set to 1 January of next year (e.g. `faketime '2027-01-01'`, or a test that gives metadata whose last year is last year). A figure that is not out yet must fall back to the newest year the source has, and the page must say which year it is.

**1 Jan 2027, 04:05 UTC: an e-mail address in a quoted passage stopped the data build.** QA's scan of #1576 left out `passages`, since they quote a source, but the build's privacy check reads the whole row. A kommune's office address in a quoted plan sentence stopped portal-data. **Check:** `scripts/qa/draft_scan.py <base> <head>` scans whole rows for e-mail addresses (and exits 1), and the model's own text for saving/live words and names. Run it on every PR that adds model drafts.

**1 Jan 2027, 05:30 UTC: Lovdata's new-year edition tripped the guard against a big drop.** The 1 January edition took away 43 laws and 227 regulations (−4.4% documents, 2.6% section ids), so `check_against_live` stopped the production build. The drop was real. Only the owner can let it through, with `OGL_ACCEPT_LARGE_CHANGE=1` at Netlify for one deploy. **Check:** each year before 1 January, expect this. Ask the owner in advance to be ready to set the switch on the morning of 1 January. Before asking, compare the document drop with the change in Lovdata's pack counts (`[store] graph-laws: … of N files` in the portal-data log). They must match exactly, or the drop is a bug and not the edition.

**1 Jan 2027: a `json` column reached the export as a string (#1588).** `form.ministry_source` is a `json` column, and `tvilling/bodies.py` called `.get` on it as a dict. The PR's tests fed it hand-made dicts and passed; the full build stopped in the export with `AttributeError: 'str' object has no attribute 'get'`. **Check:** for a PR that adds a `json` column and reads it in `tvilling/` or another export step, run the full build, or ask for a test that reads the file the real export wrote. A hand-made dict in a test is not proof.

**1 Jan 2027, 12:15 UTC: search_check was unsteady just after a deploy.** Right after build b68a3b06 went live, one run gave 2 problems and the next timed out after 30 s on `/tvilling/#departement` (`networkidle`). A run in between was ok, and 20 minutes later every load took 1–2 s and both widths were ok. **Check:** after a deploy, a search_check failure counts only if it repeats on a run at least 10 minutes after the new `build.id` is seen. Time the page load (`scratchpad load.cjs` pattern: three loads, requests over 5 s) before calling it a fault.

**1 Jan 2027: a page-only publish keeps `build.id`.** After #1596 (the Beta flag), QA polled `/data/build.json` for a new `build.id` for 28 minutes. It never changed, because the id follows the data and the data was the same. The page had been live for a while. **Check:** for a publish that changes only `site/`, poll for the change itself (e.g. `curl -s …/tvilling/ | grep -c 'class="flag"'`) or the page's hashed part names, not `build.id`.

**1 Jan 2027: a gate rerun on a stopped build's work folder fails falsely.** The first run of #1598's gate stopped on a passing SSB 400 («Non-existent value», table 09660, answering 200 again within minutes). Rerun in the same worktree, it stopped again on a missing `.netlify-work/ssb/ssb_population_by_age.jsonl`, left half-made by the first run. **Check:** before rerunning a stopped gate, `rm -rf "${W:?}/.netlify-work" "${W:?}/dist"`. An SSB 400 on a table whose metadata still has the asked values is SSB's, not the PR's: try the URL again before blaming the code.

**1 Jan 2027: a publish goes live only once portal-data for its own commit is done.** #1599 was merged at about 16:50 UTC; portal-data for that commit did not start at once and finished at 17:16, and the site showed the gate at 17:20. Publish 7 (#1606, page-only) kept `build.id` b060172b, though its code was live. **Check:** after a publish, watch the portal-data run of the merge commit, not the clock. Poll for the change itself (a string from the PR in the served page), never for `build.id` alone. Nothing to tell the owner about unless the site is still old 15 minutes after that run is green.

**1 Jan 2027: a PASS posted before CI had finished had to be withdrawn (#1622).** My targeted tests passed, but the full suite in CI failed `test_portal_layout.py` (a view 55 px too wide at 320 px) on a file my targeted set did not cover (`site/portal/src/page.html`). **Check:** post PASS only once CI's `suite` jobs are green on the head. When a PR touches `site/portal/src/`, add `tests/test_portal_layout.py` to the targeted set.

**1 Jan 2027: a fixed button inside a stacked header can lie under the page (#1623).** `#fbb.big` was `position: fixed` with `z-index: auto` inside `#top` (z-index 5), so the table and the canvas painted over it at 375 px once scrolled. A screenshot at scroll 0 looked fine. **Check:** for anything fixed, scroll to the middle of the page at 375 px and assert `elementFromPoint` at its middle is the element itself.

**2 Jan 2027: pinned versions held on one Python and not on another (#1633).** The PR pinned every package and its test passed on 3.12, but on 3.11, which `requires-python` and AGENTS.md allow, pyshacl brought in `importlib_metadata`, `zipp` and `lazy-importer` unpinned, and the PR's own `test_packaging.py` failed. **Check:** for a change to `pyproject.toml`, make a new venv with each of `python3.11` and `python3.12`, run `pip install -e ".[dev]"`, `pip check` and `tests/test_packaging.py` in each.

**2 Jan 2027: a Content-Security-Policy is checked on a served build, not by reading (#1633).** **Check:** serve a full build's `dist` and run `scripts/qa/csp_check.cjs` with the policy from `_headers`. It puts the header on every response and listens for `securitypolicyviolation` on 33 addresses, the report form included. Also inject a script, a fetch and an image from another site once, to see that the harness refuses them.

**2 Jan 2027: a check of a dialog needs the way a reader opens it.** After publish 1 QA looked for the «Om» text at `/tvilling/#om` and found nothing, but the text was live: «Om» is a dialog opened by the header's button. **Check:** open a dialog the way a reader does (the button) before calling a text missing, and grep the served page for the words first.

**2 Jan 2027: the nightly build has failed every day since at least 28 Dec, unseen (`nightly-build.yml`).** Its one job, `build`, stops with «The secret NETLIFY_BUILD_HOOK is not set, or is not the address of a Netlify build hook. No build was started.» QA looked only at the suite checks on main, and this red `build` check stood beside them. Setting the secret is the owner's; QA neither reads nor asks for it. **Check:** each round, list every check on main's head, not only `suite` and `pytest`, and look at the last runs of each scheduled workflow (`actions/workflows/<id>/runs`). A red one that repeats goes to the owner once, in plain words.
