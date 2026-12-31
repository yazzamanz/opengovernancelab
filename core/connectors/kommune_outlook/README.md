# kommune_outlook

Open data per kommune on what it should see coming (issue #636). One module per publisher, all written in one shape (`common.py`).

```bash
python -m kommune_outlook all --out data/derived/outlook   # every source
python -m kommune_outlook dsb --out data/derived/outlook   # one source
```

| Source | What | Requests |
|---|---|---|
| `dsb` | 14 questions from DSB's Kommuneundersøkelsen 2026: risk analysis, emergency plan, exercises, preparedness council, and how to reach people without power and phones. The kommune's own answers | 1 |
| `climate` | Norsk klimaservicesenter's climate profile of each kommune: 12 figures computed for high emissions, such as how much to add for heavy rain and floods, and the sea level on the coast. The interface behind the pages has no documentation, so an answer in another shape stops the source | 358, four at a time, at most once in seven days |
| `hazard` | Days in the last five whole years with a flood or slide warning from NVE (warnings, not events), and Statistics Norway's count of buildings, and of new building permits, on ground mapped as exposed to flood, slides, quick clay and storm surge. "Not mapped" is a mark and never a 0 | 14, at most once in seven days |
| `damage` | What was registered as having happened: slides in NVE's national database over ten years, and what the fire service turned out to for storm, flood, slides and wildfire over five years, from DSB's brannstatistikk.no. A 0 means that nobody registered it. A kommune that was split has a mark at DSB | 8, at most once in seven days |
| `supply` | How drinking water, mobile networks and broadband reach the residents: three figures from Helsedirektoratet's table on drinking water, through FHI's open interface, for five years, and four from the two workbooks of Nkom's dekningsundersøkelse, for one year. Too little data from the waterworks is a mark and never a 0. Nothing here says whether the networks work when the power is out | 5, at most once in seven days |
| `folkehelse` | Eight figures on public health from Helsedirektoratet's statistics bank, run by FHI: up to five periods per kommune, and the country's figure beside | 16 |
| `meetings` | Coming political meetings, and titles from the newest agenda of the kommunestyre or formannskap, from 59 kommuner's own sites (issue #822). Written in a shape of its own (`type` `kommune_meetings`). A strict filter leaves out every title that could point to a person or a property | robots.txt, the page and two to four lists per kommune, 8 sites at a time and one question at a time to each, at most once a day |
| `grants` | Schemes a kommune can apply to for money against floods and slides (NVE) and for climate and nature (Miljødirektoratet), in the pages' own words. Written in a shape of its own (`type` `kommune_grants`). A scheme is given out only when its title, terms and deadline still stand word for word on its page | 5, 20 seconds apart at NVE as its robots.txt asks, at most once in seven days |
| `ahead` | Changes on their way that are not decided: shelters, reserve power in the mobile networks, a fee for stormwater and EU's rules on wastewater, in the words of DSB, Nkom, Stortinget and the ministry. Written in a shape of its own (`type` `kommune_ahead`). An item is given out only when its sentences still stand word for word on the page, and has a day after which it is left out until somebody has read what became of it | 4, 5 seconds apart at Stortinget as its robots.txt asks, at most once in seven days |

Every source keeps its answer in the folder `OGL_KEPT_DIR` names. When the source cannot be read, the kept answer is used with its own date, unless the code that reads it has changed. A source with `KEPT_DAYS` is not asked again before the kept answer is older than that. Without the folder it is asked every time.

A source that cannot be read and has no kept answer, or whose answer is not in the shape it had, leaves no file. Exit code 1 says that at least one is missing; the others are written, also when an answer broke off half way.

To add a source: a module with `read() -> common.Found`, its name in `SOURCES`, a test with a small cut of the real answer, and a line here and in the contract.
