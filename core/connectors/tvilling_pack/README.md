# The pack for /tvilling/

Package `tvilling_pack` (issue #1153). The new surfaces at `/tvilling/` show some things that are not in the build: the background of the map, neighbourhoods, schools, power stations, fish farms, oil fields and more. This connector reads them from the open sources below and writes one pack.

```bash
python -m tvilling_pack make --out data/derived/tvilling-pack                 # asks every source; about ten minutes
python -m tvilling_pack make --out … --before …/unpacked                      # what a source gave last time is used again when it does not answer
python -m tvilling_pack make --out … --cache … --only fish oil                # for work on the program
python -m tvilling_pack read --out …                                          # what a build does: fetch the pack that was made last
```

Give the folder (not committed) to `python -m ogl_publish export … --tvilling-pack`. `ogl_publish/tvilling/pack.py` lists every file and part the page reads, and the contract has their place.

| Source | What |
| --- | --- |
| SSB 07459, 14746 | Residents by one-year age for every kommune, this year and projected to 2050 (main alternative). |
| SSB 10942 | Tax, and benefits from folketrygden, on average by age. |
| SSB 12362 | Administration for each resident since 2020. |
| SSB 11418, 09174 | Public work by occupation, 2023–2025: full-time equivalents, and the labour cost of the state and the kommuner shared out on them. |
| SSB 10826, 05854 | The bydeler of the four largest cities: residents by age since 2016; median income, debt and wealth. |
| SSB 04362 and Kartverket, grunnkretser | The smallest areas SSB counts people in, with their borders. |
| SSB Klass 112, 131, 103 | The KOSTRA groups, earlier names of kommuner, and which bydel a grunnkrets is in. |
| SSB 08307, 14489, 14091, 14092, 14093, 07326 | Electricity made and used, by year and by price area, and what is lost in the grid in the whole country; farmed salmon until the series stops in 2019. |
| SSB 14740, 06913, 07902, 10325, 06990, 09203, 05540, 03781, 08145, 11828, 13086, 11742, 11730, 14787, 14070, 13826, 06071, 05854, 10914, 11628, 14821, 05742, 13702, 06726, 14454, 09659, 09660, 05703, 06683, 13586 | A life by age, and how many each life event happens to in a year (`life.json`, `folk30.json`). |
| SSB, table 1 of «Negative livshendelser: hvem rammes mest?» | How many say that something hard happened to them in the last twelve months, in 2020 and 2021. |
| SSB 13762, 13790, 14597, 13765, 13793, 14616, 13768, 13796, 14619, 13767, 13795, 14618, 13766, 13794, 14617 | The quality of life since 2020, by side of life and group (`qol.json`). |
| Kartverket N1000; Natural Earth (`world-atlas` 2.0.2) | The background of the map; the neighbouring countries. |
| Geonorge: Utdanningsdirektoratet, DSB | Schools, barnehager, fire stations and public shelters. |
| Brønnøysundregistrene, Enhetsregisteret | Which private barnehager one person owns, so that the name can be left out. Nothing from it is shown. |
| NVE, `kart.nve.no` | Water and wind power stations, the large lines, and the price areas. |
| Fiskeridirektoratet, `gis.fiskeridir.no` | Fish farms, production areas, fishing places, spawning areas, and gear standing in the sea counted in squares of 50 km. |
| Direktoratet for mineralforvaltning, via Geonorge | Where somebody has the right to look for or take out minerals. |
| NGU, `nedlasting.ngu.no` | The dataset of mineral resources for the whole country: the deposits NGU has judged, and every find whose main raw material is in NGU's map of critical minerals. |
| Sokkeldirektoratet | Oil and gas fields, pipelines, installations, production and what is left. |
| Energy-Charts (Fraunhofer ISE) | Measured flow of electricity between Norway and six countries, for every quarter of an hour since 2015. |
| Statnett, `driftsdata.statnett.no` | The same for each of the nine borders since January 2024, when Energy-Charts does not answer. |
| NVE-RME's reports, Store norske leksikon | What each link is and can carry (`LINKS` in `energy.py`). |
| KS Digital | Its services, and the case systems each kommune has told it that it uses. |
| Digdir: Altinn's resource registry, and its list of common solutions; Enhetsregisteret | The solutions and data interfaces the state's agencies have in use, with the ministry above each agency (`losninger.json`). |

None of them needs a key.

## Rules it keeps

- **A source that fails is not filled in.** What it gave last time is used again for at most 95 days, with the day it was read. After that, and the first time, the file is not in the pack, `om.json` names it, and the page says so.
- **The flows are read every night, the rest once a month.** `make --refresh cables --before FOLDER` reads the flows alone and keeps every other source as it stands, with the day it was read. Without a pack from before it writes nothing. A quarter of an hour where every link shows zero is a source that is out: it is left out, and does not count as a figure.
- **Energy-Charts is waited for.** It is sometimes away for a long time, and only it has the months since 2015. It is asked again for up to an hour in all, with growing waits, and one answer may take five minutes, or nearly ten when it is slow to begin. A refusal (403) is an answer, and is not asked for again. After that Statnett is asked, which has the last week and the months since January 2024. `by` in `lag-kabel.json` says which of the two it was, and `since` from which day when it is less than a year. Statnett says of another question to the same table that it is temporary ([its description](https://driftsdata.statnett.no/restapi/swagger/docs/v1), `GetTranFlow`), so this one may go too. From January to September 2025 the nine borders added up are Statnett's own total for the country, within 5 GWh a month. After that Statnett measures the total in another way, and the two can differ by up to 200 GWh in a month.
- **A life is from the newest year SSB has whole.** SSB opens a new year before all its figures are there, so the last two are read, and the last is used only when it has as many figures as the one before (nine of ten). `src` in `life.json` has the year of each field. When a figure that a sum needs is missing, the three files are not made anew.
- **SSB is asked at most 30 questions a minute**, as [its guide](https://www.ssb.no/en/api/pxwebapiv2) says: every question to `data.ssb.no` and `www.ssb.no`, from any job and also one that is asked again, stands in one line with 2.1 seconds between two (`Pacer` in `web.py`). After a 429 nothing is asked before the time SSB's `Retry-After` names is over, or a minute when it names none. A question is given up after five answers of 429 or 15 minutes.
- **The robots.txt of NGU and of Brønnøysundregistrene is read first**, the pause it asks for is kept, and when it cannot be read the site is not asked for anything. A site that has none, as `nedlasting.ngu.no`, closes nothing.
- **An edition is said.** When a source says which day its own file is from, as NGU does, that day follows the file (`editions` in `pack.json`), and the page shows it beside the day the file was read.
- **Nobody's home is named.** A family barnehage has no name and no count, and stands within 100 metres. So does one that a single person owns, by Enhetsregisteret, one the register does not know, and one whose name ends in somebody's. The address of a shelter is left out when somebody's name can stand in it; a street called after somebody keeps its name only where a word for a street follows. `make` puts no layer in the pack that names somebody, since the pack is public too. The privacy check reads every finished layer with the same rule (`ogl_publish/tvilling/named.py`). Who holds a mineral right is left out.
- **What AI tied or wrote is marked in the pack** (`ai` in `pack.json`): `ASKED` in `life.py` (which life event SSB's words belong to), `TIES` and the columns in `ks.py`, and `LINKS` in `energy.py`. Nobody has checked them.

## Limits

- **Minerals.** Which raw materials count as critical is NGU's choice: those its own map "Kritiske mineraler" had a layer for on 28 December 2026 (`CRITICAL` in `nature.py`). Iron, copper and gold are among them, and lithium is not. NGU's map shows about half as many finds as the file, mostly those that have been analysed; the file does not say which. It has how many analyses each find has (`ANT_ANALYS`), and that alone does not give NGU's choice: 1,934 of the 4,661 finds have one or more, and many of those are not on NGU's map. NGU's layer for quartz is "Kvarts, kvartsitt til silisiummetall". The file does not say which quartz is good enough for silicon, so all 430 finds of quartz and quartzite are counted, and the page says so. When NGU's map was last read it had 416, at the place of every quartzite find in the file and of 99 of the 116 finds of quartz. The kommune of a deposit and the tonnes that are left stand on NGU's fact sheets on `geo.ngu.no`, which answered 503 to everything on 28 and 29 December 2026. That server is not asked any more.
- Borders are thinned: neighbourhoods by 22 metres, the background by up to 350, the neighbouring countries by 1,500. The course of a sea cable is a few points, not surveyed.
- SSB's KOSTRA groups are those of 2020. SSB has published groups for 2026, and not yet which kommuner they hold; the program takes them when it does.
