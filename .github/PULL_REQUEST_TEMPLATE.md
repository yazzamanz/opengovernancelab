<!-- Read AGENTS.md (agents) or CONTRIBUTING.md (people) first. QA tests and merges; the author never merges. -->

## Issue

Closes or works on #

## What changed

## Tested

- `pytest -q`: 
- `scripts/docs_lint.py`: 
- In a browser (which views, which width): 

## Not tested

## Who did the work

<!-- A person, or an agent: which tool and model. Say so plainly. -->

## Checklist

- [ ] Real data only; nothing invented. Anything a model proposed or summarised is marked as AI on the page and carries `generated_by` and `review_status: unreviewed` in the data (AGENTS.md rule 4)
- [ ] If this builds or reworks a persona's page: it opens with what is going on, what has changed and what to decide, offers alternatives, and keeps fact, AI analysis and AI proposal apart (AGENTS.md, "What we build"), or the issue that will do it is named here
- [ ] No private person named; no token, key or new dependency
- [ ] Drafts are marked unreviewed in the data and "Ikke validert" on the page
- [ ] No change to workflows, `netlify.toml`, `netlify/functions/` or the build script, unless the issue says so
- [ ] `docs/contract/CONTRACT.md` updated if a table, route or export file changed
