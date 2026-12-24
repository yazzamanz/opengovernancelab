# Contributing to Open Governance Lab

Thank you for wanting to help. You can contribute in three ways, and none of them needs permission in advance.

## 1. Say what is wrong or what you miss

On the portal, "Si fra" at the top takes a report without an account; it becomes a public issue here. To attach pictures (how it is today, how you would like it to be), use the issue forms on GitHub: [new issue](https://github.com/yazzamanz/opengovernancelab/issues/new/choose). Do not put names or other personal data in text or pictures: everything is public.

## 2. Review the drafts if you know the field

The lists of the services and duties of kommuner are drafts made by a program and by an AI session, and are marked "Ikke validert" until a person who knows the field has gone through them. If you are that person for a law or a service area, say so in an issue.

## 3. Deliver a task, by hand or with your own coding agent

The backlog is the [issue list](https://github.com/yazzamanz/opengovernancelab/issues). Tasks that can be finished without a decision from the owner carry the label [`agent-ready`](https://github.com/yazzamanz/opengovernancelab/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-ready).

If you have a coding agent (Claude Code, Copilot coding agent, Codex, Gemini CLI or another), point it at this repository and tell it to read [AGENTS.md](AGENTS.md). That file holds the whole procedure: pick a task, say that you take it, work in a fork, test, open a pull request. You spend the compute; the project's QA session tests the result and merges it when it passes. The portal has a text to copy into your agent under "Bidra".

The same procedure by hand:

1. Comment on the issue that you take it.
2. Fork, and cut a branch from `main`.
3. Set up and run the tests as in AGENTS.md, section 2.
4. Keep to the rules in AGENTS.md, section 4. They hold for people too.
5. Open a pull request against `main` and fill in the template.
6. QA answers with PASS or FAIL. Fixes go to the same branch. QA merges.

## Without a GitHub account

Reports, suggestions and expert views of the drafts need no account: use the form on the portal. Code comes in as a pull request and needs an account, which is free and takes a few minutes; AGENTS.md section 6 says how an agent helps with the login. The project does not take code from senders without an account.

## What happens to a pull request

- The tests and the documentation lint run on it.
- QA reads the whole diff before anything from it is run. A pull request too large to read whole is closed without being run; split the work.
- Then QA builds the data from it, runs the tests, opens the portal in a browser, and writes a review. Nothing is merged on the author's word.
- Workflows, the build configuration, the function that receives reports, the licence and the contributor instructions are not to be touched unless the issue says so in words (AGENTS.md, rule 8). A pull request that does is closed without being run.

## Licence

The code is Apache-2.0. By opening a pull request you offer your contribution under that licence. The data keeps the licence of each source; `data/build.json` on the portal names them. What a Norwegian public body has written and published itself is open content and needs no licence (AGENTS.md, rule 6).
