# SSB population connector

Package `ssb_pxweb` (issue #41). It reads three things from Statistisk sentralbyrå and writes them down unchanged:

| Source | What |
| --- | --- |
| Klass classification 131 | The kommuner valid on one date. `9999` (Uoppgitt) is left out. |
| Statistikkbanken table 07459 | Registered population on 1 January, by kommune and one-year age. |
| Statistikkbanken table 14746 | Projected population 2026–2050, by kommune and one-year age, for the alternatives asked for (default `MMMM`, `LLML`, `HHMH`). |

```bash
python -m ssb_pxweb population --out data/derived/ssb --date 2026-01-01
```

`python -m ssb_pxweb service-users --out data/derived/ssb` reads the users of municipal services from four KOSTRA tables for the latest year (14522 barnehage, 11980 grunnskole, 12275 barnevern, 12003 omsorgstjenester) and writes `ssb_service_users.jsonl` and `ssb_service_users.manifest.json`. A cell SSB gives no figure for keeps SSB's mark and has no value. The manifest also records SSB's national figure for each cell.

`python -m ssb_pxweb accounts --out data/derived/ssb` reads kommune accounts for the latest year: spending and income per service function from table 12367 (kommunekonsern), and how the kommune is financed from table 12364. From table 12143 it reads five key figures (net operating result, free reserve, net loan debt, overspending not yet covered, net interest) for the last five years, beside the figure for the whole country. From tables 12051, 11906 and 12905 it reads, also for five years, what was spent on maintenance per square metre of the buildings the kommune owns, beside the figure for the country without Oslo, how many square metres it owns, and what the maintenance cost in all. SSB keeps the years before a kommune got a new number under the old one: Klass's list of changes says which number that was, and those years are read there when only the number changed (`read_under` on the record, and for each figure in the record with the topics' figures, `kommune_topic_figures`). The topics' figures are by year, except sick leave from table 12451, which SSB gives by quarter: the last twenty quarters are read, one question for the table, and kept by quarter; the build makes the average of four of them. It writes `ssb_kommune_accounts.jsonl` (about 45 MB, not committed) and `ssb_kommune_accounts.manifest.json`. These are accounts, not budgets; amounts are in 1000 kroner. The same file has one record of type `kommune_production` per kommune: own production, purchases, transfers, wages, gross running expenditure (AGD10) and refunds from other public bodies (AG9) for the functions of 22 services, and how many cases, applications, children or users KOSTRA counts for them (`production.py` names the tables).

`python -m ssb_pxweb duty-indicators --out data/derived/ssb` reads the KOSTRA cells that speak to a duty of the kommuner (issue #233) from tables 11787, 12594, 13026, 13124 and 13533 for the latest year, and writes `ssb_duty_indicators.jsonl` (about 3 MB, not committed) and `ssb_duty_indicators.manifest.json`. Which section a cell speaks to is a draft: `core/ontology/ogl_ontology/duties/data/kostra_indicators.json` for the build, `core/ontology/lab/report_requirements/menon2022_kostra.json` for the lab record.

`python -m ssb_pxweb state-services --out data/derived/ssb` reads what a ministry's page needs for the whole country, and electricity since 1950 and farmed fish to 2019 for the reference series (issues #634 and #1120): whom the state's own services reach (the tables stand in `state_services.py`, ten years, by age group where SSB has it), the state's employees and full-time equivalents in every ministry with everything under it (table 12623), and the residents of every age, registered (07459) and projected (14740). It also reads one figure for the whole country on each of the lines in `country_figures.py`: people, money, energy, food, homes, learning, nature, health, safety and what the country lives by (records of type `country_figure`; `added_over` names the variable whose codes were added, where SSB gives no total). It writes `ssb_state_services.jsonl` and `ssb_state_services.manifest.json`. Which ministry a line belongs to, and what the ages bring, is worked out in the build and not here. The run fails when a line has no figure at all or a ministry is missing from the staff table.

`python -m ssb_pxweb regions --out data/derived/regions` reads region codes with the dates they were valid (issue #5): kommune, fylke, fylkeskommune and bydel, over the whole history Klass has. It writes `regions.jsonl` (one record per period with one code and one name, id `region:{klass}:{code}@{valid_from}`), `region_changes.jsonl` (Klass's own list of changes: code and name before and after, and the date) and `ssb_regions.manifest.json`. Kommune and fylke codes changed in 2020 and 2024, and KOSTRA tables keep the old codes, so a join over years needs this table. A merger is several rows with one new code. Nothing is worked out from names. On 19 December 2026: 1,702 periods and 2,226 changes; 838 of the 839 four-digit region codes in KOSTRA table 12367 are a kommune code in Klass (2111 is not). Klass has no table of changes for fylkeskommuner between 1972 and 2003, and none for the Bergen bydeler when the kommune got a new number in 2020; the manifest says both.

`python -m ssb_pxweb tables --out data/derived/ssb` reads SSB's own list of tables (issue #15) and writes `tables.jsonl`, one record per table with its title, period, variable names and the subject paths SSB files it under. For the tables named with `--variables` (default 14746, 07459, 12367, 11642, 12209 and 11805) it also writes `variables.jsonl`, one record per variable with its value codes. The run fails when the number of tables differs from the number SSB states. On 19 December 2026 there were 3,795 tables. Value codes are not read for every table: that is thousands of requests, and nothing here needs it.

`population` writes `ssb_population_by_age.jsonl` (one record per kommune and series, about 14 MB, not committed) and `ssb_population.manifest.json` (counts, table dates, checksum, licence, `ok`).

The run fails (`ok: false`, exit code 1) when a kommune from Klass is missing in either table, when a cell has no value, or when an id occurs twice. Exit code 2 means a source could not be read and nothing was written.

SSB lets one address ask 30 questions a minute, and wants large ones asked one after another ([its guide](https://www.ssb.no/en/api/pxwebapiv2)). The commands `population`, `service-users`, `accounts`, `function-totals`, `duty-indicators` and `state-services` keep to that, and ask once for a table where they have several questions to it (`together.py`, issue #951): about 140 questions in place of 250. A reader that asks for something new lists it in its `questions()`. `--shared DIR` lets the commands of one build use each other's answers; start each build with an empty folder.

The connector does not group ages or link anything. That is done in [`ogl_ontology.groups`](../../ontology/README.md).

Sex is summed over. The projection table is fetched five years at a time to stay under SSB's limit of 800,000 cells per request.

Licence: SSB states `https://www.ssb.no/en/diverse/lisens` at its API. The manifest records CC BY 4.0 as claimed, not verified.
