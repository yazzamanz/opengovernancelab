# kommune_outlook

Open data per kommune on what it should see coming (issue #636). One module per publisher, all written in one shape (`common.py`).

```bash
python -m kommune_outlook all --out data/derived/outlook   # every source
python -m kommune_outlook dsb --out data/derived/outlook   # one source
```

| Source | What | Requests |
|---|---|---|
| `dsb` | 14 questions from DSB's Kommuneundersøkelsen 2026: risk analysis, emergency plan, exercises, preparedness council, and how to reach people without power and phones. The kommune's own answers | 1 |
| `folkehelse` | Eight figures on public health from Helsedirektoratet's statistics bank, run by FHI: up to five periods per kommune, and the country's figure beside | 16 |

A source that cannot be read, or whose answer is not in the shape it had, leaves no file. Exit code 1 says that at least one is missing; the others are written.

To add a source: a module with `read() -> common.Found`, its name in `SOURCES`, a test with a small cut of the real answer, and a line here and in the contract.
