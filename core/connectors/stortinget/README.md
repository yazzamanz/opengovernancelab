# Stortinget connector

Package `stortinget` (issue #53). It reads the cases and decisions of one session from Stortinget's open data service and writes one record for each.

```bash
python -m stortinget session 2026-2027 --out data/derived/stortinget
```

It writes `stortinget_cases_{session}.jsonl`, `stortinget_decisions_{session}.jsonl` and `stortinget_{session}.manifest.json` (counts per type, status and kind, checksums of the two answers, `ok`). Session 2025-2026 is about 3 MB. Nothing is committed.

| Source | What |
| --- | --- |
| `https://data.stortinget.no/eksport/saker?sesjonid=…&format=json` | Every case of the session: title, type, status, documents, committee, topics, proposers. |
| `https://data.stortinget.no/eksport/stortingsvedtak?sesjonid=…&format=json` | Every decision of the session, with its text as markup. |

Two calls per session. The service allows 100 calls a minute.

What the connector does to the answers:

- **Builds ids from Stortinget's own numbers**: `storting:case:{id}` and `storting:decision:{id}`.
- **Gives the numeric codes their names.** The JSON answer has case type, status and document group as numbers. The names are the ones the XML answer gives for the same cases.
- **Turns the decision text into plain text**, one line per paragraph or table row.
- **Reads chapter, post and amount out of budget decisions.** Only tables that follow "bevilges under" and have `Kap.`, `Post` and `Kroner` in the heading. The amount is the first `Kroner` column; the second is the chapter's sum. Other tables (authorisations, changes during the year) are counted and not read.

The run fails (`ok: false`, exit code 1) when there are no cases, when an id occurs twice, or when a code is not in the code lists. Exit code 2 means an answer could not be read and nothing was written.

What the source does not hold:

- **Whether the government has followed up a request** (anmodningsvedtak). `follow_up` is always null. The government reports this once a year in a white paper.
- **Laws passed.** The decision list has requests, budget decisions, general decisions and constitutional decisions. A law case is followed through its case record and status.

Not read yet: votes per party and representative, questions, hearings.

It links nothing. The laws a request names, and the check of budget amounts against DFØ, are in [`ogl_ontology.storting`](../../ontology/README.md).

Licence: Stortinget's terms say NLOD, without a version number. Attribution: "Kilde: Stortinget, data.stortinget.no".
