# Failure-mode batteries

How systems like ours have failed, turned into checks. The note that explains it, with the shards QA can run in parallel, is `docs/lab/2026-12-21-failure-mode-test-batteries.md`.

| File | What it holds |
|---|---|
| `catalogue.json` | F-01 to F-20: case, source, where it could hit us, test, oracle, issues; grouped into batteries B-1 to B-8 |
| `citation_cases.json` | Written citations with the law and sections they name; `passes_today` is held by pytest |
| `duty_constructions.json` | Constructed sentence forms with the answer an outside gold set would give; `right_today` is held by pytest |

`../run_failure_batteries.py` runs the parts a program can run: `citations` and `constructions` need nothing; `not-in-force`, `duty-misses` and `eea-refs` read a full law graph. `tests/test_failure_batteries.py` checks the files and the runner. Battery B-5 (text a model wrote) has its own runner, `../run_model_text_gate.py`: `questions` tests the gate on a full law graph, `score` scores a file of drafts.

All three files were written by an AI session and carry `generated_by` and `review_status: unreviewed`. When a fix makes a failing case pass, add its id to `passes_today` or `right_today` in the same pull request.
