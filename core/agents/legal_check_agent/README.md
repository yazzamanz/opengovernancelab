# legal_check_agent ("jus-agenten")

An AI agent that checks our figures and claims against the text of the law. It is an AI check. It never counts as a lawyer's review.

- [agent_spec.md](agent_spec.md): the goal, the requirements with their pass marks, and how it is kept from inventing.
- [instructions.md](instructions.md): what a reader is told. This is the agent's prompt.
- `legal_check.py`: the program around it. It makes the sheets, checks every quote and does the counting. It calls no model.
- `runs/<date>/`: one run. `key.json` (items, earlier answers, controls), `claims.json`, `answers_a.json`, `answers_b.json`, `answers_arbiter.json`, `result.json`, `for_a_lawyer.json`.

`python core/agents/legal_check_agent/legal_check.py report core/agents/legal_check_agent/runs/2026-12-21` counts a run again from its files.

To make a new run: `pool`, `sheets`, then give each reader `instructions.md` and the sheets and nothing else, then `gate`, `disputes`, the arbiter, `gate`, `claims` and `report`. The commands are at the top of `legal_check.py`. A reader is any language-model session that can read and write a file. Use two different models for `a` and `b`.
