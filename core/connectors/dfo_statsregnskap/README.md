# DFØ state budget connector

Package `dfo_statsregnskap` (issue #10, first part). It reads DFØ's open appropriations file and writes one record per year and post.

```bash
python -m dfo_statsregnskap appropriations --out data/derived/budget_state            # downloads the file
python -m dfo_statsregnskap appropriations --out data/derived/budget_state --zip bevilgninger_full_historikk.zip
```

It writes `state_budget_lines.jsonl` (about 28 MB for 2014–2026, not committed) and `state_budget.manifest.json` (row and line counts, sums per year, the checksum of DFØ's file, `ok`).

| Source | What |
| --- | --- |
| `https://statsregnskapet.dfo.no/nedlasting/bevilgninger_full_historikk.zip` | One CSV, ISO-8859-1, `;` separated, whole kroner written with three decimals. One row per decision for a post. |

What the connector does to the rows:

- **Sums the decisions per year and post.** `adopted` is the budget Stortinget adopted ("Saldert budsjett"), `changes` the decisions during the year, `appropriation` the two together. Amounts carried from and to other years are kept apart.
- **Reads the kind of spending off the post number**: operations 01–29, investment 30–49, transfers inside the state 50–59, transfers to kommuner 60–69, transfers to others 70–89, loans and capital 90–99. These are the state budget's own ranges, from DFØ's column description. They say how money is appropriated, not who produces the service: posts 70–89 also hold grants to bodies the state owns, such as the regional health enterprises.
- **Marks chapters from 3000 as income.**

The run fails (`ok: false`, exit code 1) when DFØ's post type disagrees with the post number, when a post id does not start with its chapter, or when an id occurs twice. Exit code 2 means the file could not be read and nothing was written.

It links nothing. Which budget lines belong to which service or benefit is decided in [`ogl_ontology.budget`](../../ontology/README.md).

Not read yet: the state accounts (what was actually spent, per agency).

Licence: not established. The manifest records it as unclaimed and unverified until DFØ's terms are checked.
