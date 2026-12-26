# kommune_outlook

Open data per kommune on what it should see coming (issue #636). One module per publisher, all written in one shape (`common.py`).

```bash
python -m kommune_outlook all --out data/derived/outlook   # every source
python -m kommune_outlook dsb --out data/derived/outlook   # one source
```

| Source | What | Requests |
|---|---|---|
| `dsb` | 14 questions from DSB's Kommuneundersøkelsen 2026: risk analysis, emergency plan, exercises, preparedness council, and how to reach people without power and phones. The kommune's own answers | 1 |
| `climate` | Norsk klimaservicesenter's climate profile of each kommune: 11 figures computed for high emissions, such as how much to add for heavy rain and floods, and the sea level on the coast. The interface behind the pages has no documentation, so an answer in another shape stops the source | 358, four at a time, at most once in seven days |
| `folkehelse` | Eight figures on public health from Helsedirektoratet's statistics bank, run by FHI: up to five periods per kommune, and the country's figure beside | 16 |
| `meetings` | Coming political meetings, and titles from the newest agenda of the kommunestyre or formannskap, from 59 kommuner's own sites (issue #822). Written in a shape of its own (`type` `kommune_meetings`). A strict filter leaves out every title that could point to a person or a property | robots.txt, the page and two to four lists per kommune, 16 sites at a time and one question at a time to each, at most once a day |

A source with `KEPT_DAYS` keeps its answer in the folder `OGL_KEPT_DIR` names (Netlify's build cache in the nightly build) and is asked again only when that answer is older, or when the code that reads it has changed. If it then cannot be read, the kept answer is used with its own date. Without the folder it is asked every time.

A source that cannot be read and has no kept answer, or whose answer is not in the shape it had, leaves no file. Exit code 1 says that at least one is missing; the others are written.

To add a source: a module with `read() -> common.Found`, its name in `SOURCES`, a test with a small cut of the real answer, and a line here and in the contract.
