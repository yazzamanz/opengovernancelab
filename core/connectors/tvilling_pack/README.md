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
| SSB 10826, 05854 | The bydeler of the four largest cities: residents by age since 2016; median income, debt and wealth. |
| SSB 04362 and Kartverket, grunnkretser | The smallest areas SSB counts people in, with their borders. |
| SSB Klass 112, 131, 103 | The KOSTRA groups, earlier names of kommuner, and which bydel a grunnkrets is in. |
| SSB 08307, 14489, 14092, 14093, 07326 | Electricity made and used, by year and by price area; farmed salmon until the series stops in 2019. |
| Kartverket N1000; Natural Earth (`world-atlas` 2.0.2) | The background of the map; the neighbouring countries. |
| Geonorge: Utdanningsdirektoratet, DSB | Schools, barnehager, fire stations and public shelters. |
| Brønnøysundregistrene, Enhetsregisteret | Which private barnehager one person owns, so that the name can be left out. Nothing from it is shown. |
| NVE, `kart.nve.no` | Water and wind power stations, the large lines, and the price areas. |
| Fiskeridirektoratet, `gis.fiskeridir.no` | Fish farms, production areas, fishing places, spawning areas, and gear standing in the sea counted in squares of 50 km. |
| Direktoratet for mineralforvaltning, via Geonorge | Where somebody has the right to look for or take out minerals. |
| NGU, `nedlasting.ngu.no` | Deposits of metals, industrial minerals and natural stone, from the file for the whole country. |
| NGU, `geo.ngu.no` | Finds of critical minerals, as NGU chooses them for its own map. |
| Sokkeldirektoratet | Oil and gas fields, pipelines, installations, production and what is left. |
| Energy-Charts (Fraunhofer ISE) | Measured flow of electricity between Norway and six countries, for every quarter of an hour since 2015. |
| NVE-RME's reports, Store norske leksikon | What each link is and can carry (`LINKS` in `energy.py`). |
| KS Digital | Its services, and the case systems each kommune has told it that it uses. |

None of them needs a key.

## Rules it keeps

- **A source that fails is not filled in.** What it gave last time is used again for at most 95 days, with the day it was read. After that, and the first time, the file is not in the pack, `om.json` names it, and the page says so.
- **The robots.txt of NGU and of Brønnøysundregistrene is read first**, the pause it asks for is kept, and when it cannot be read the site is not asked for anything. A site without a robots.txt closes nothing. On 28 and 29 December 2026 `geo.ngu.no` answered 503 to everything, so the packs of those days have no critical minerals. NGU's OGC API is on the same server.
- **A source that is away is waited for.** An answer that did not come, or that is an error in the form of an answer (ArcGIS), is asked for again after one and after five minutes. Energy-Charts is asked for up to an hour, with growing waits. A refusal (403) is an answer, and is not asked for again.
- **Nobody's home is named.** A family barnehage has no name and no count, and stands within 100 metres. So does one that a single person owns, by Enhetsregisteret, one the register does not know, and one whose name ends in somebody's. The address of a shelter is left out when somebody's name can stand in it; a street called after somebody keeps its name only where a word for a street follows. `make` puts no layer in the pack that names somebody, since the pack is public too. The privacy check reads every finished layer with the same rule (`ogl_publish/tvilling/named.py`). Who holds a mineral right is left out.
- **What AI tied or wrote is marked in the pack** (`ai` in `pack.json`): `TIES` and the columns in `ks.py`, and `LINKS` in `energy.py`. Nobody has checked them.

## Limits

- The kommune of a deposit, and the tonnes that are left and taken out, are on NGU's fact sheets on `geo.ngu.no` and not in the file. They are null.
- Borders are thinned: neighbourhoods by 22 metres, the background by up to 350, the neighbouring countries by 1,500. The course of a sea cable is a few points, not surveyed.
- SSB's KOSTRA groups are those of 2020. SSB has published groups for 2026, and not yet which kommuner they hold; the program takes them when it does.
