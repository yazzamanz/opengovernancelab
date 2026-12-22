# Requirements from the reports

Fixtures that turn what outside reports ask for into things a test can check. The full note is
[docs/lab/2026-12-21-acceptance-tests-from-the-reports.md](../../../../docs/lab/2026-12-21-acceptance-tests-from-the-reports.md).

| File | What it holds |
| --- | --- |
| `requirements.json` | The needs R-01 to R-13: source and place, acceptance, how it is checked, tests and issues |
| `menon2022_indicators.json` | The 40 indicators of Menon 46/2022 table 7.1, each with its section of law, data source and page |
| `menon2022_kostra.json` | For nine of the 40 indicators: the KOSTRA table with the figure today and the rule for counting kommuner; for three more, a table and no count |
| `menon2026_candidates.json` | The 13 candidate changes to law and regulation in Menon 143/2026 table 3-2 and appendix C |
| `menon2026_requirements.json` | All 40 requirements of Menon 143/2026, each with its legal basis as the report writes it and the page |
| `external_counts.json` | Seven counts of kommune duties and related documents, each with what it left out |

`tests/test_report_requirements.py` checks these files in CI. `../run_report_requirements.py GRAPH.json --out DIR`
checks the full law graph against them. `../run_menon_requirements.py GRAPH.json --out DIR` looks up the 40 requirements; the count is in
[docs/lab/2026-12-21-ks-menon-40-requirements.md](../../../../docs/lab/2026-12-21-ks-menon-40-requirements.md).

`../run_duty_indicators.py GRAPH.json --figures ssb_duty_indicators.jsonl --out DIR` ties the 40 indicators to their sections and counts kommuner; see
[docs/lab/2026-12-22-duty-indicators-and-kostra.md](../../../../docs/lab/2026-12-22-duty-indicators-and-kostra.md).

The rows were typed from the reports by an AI session and have not yet been checked by a person. Each file says so in its
data: `generated_by` names the agent, model and date, and `review_status` is `unreviewed` until a person named in
`reviewed_by` has checked it (AGENTS.md rule 4). The runner copies these marks into its record. Each says where in
the report it stands. A row may be corrected, never made to fit the graph.
