# Hazard map connector

Package `hazard_map`. It holds every school and nursing home in Norway, and the critical infrastructure whose owner publishes where it is, against the zones for flood, landslide in steep terrain, quick clay and storm surge, and writes one file the portal draws its map from (`#farekart`).

```bash
python -m hazard_map make --out data/derived/hazard-map            # asks every source; an hour or more the first time
python -m hazard_map make --out … --before …/hazard_map.jsonl.gz   # later: answers from the coarse maps less than 60 days old are used again
python -m hazard_map read --out …                                  # what a build does: fetch the file that was made last
```

Give `hazard_map.jsonl.gz` (not committed) to `python -m ogl_publish export … --hazard-map`. The shape of the file is in [the contract](../../../docs/contract/CONTRACT.md).

| Source | What |
| --- | --- |
| NVE, `kart.nve.no` (`Flomsoner2`, `Skredfaresoner3`, `SkredKvikkleire2`) | The zones somebody has worked out, and which areas have been mapped. Read whole. |
| NVE, `kart.nve.no` (five `aktsomhet` maps) | Coarse maps made by a computer for the whole country. Asked for one place at a time. |
| Kartverket, `Stormflo og havnivå` from Geonorge | Storm surge for the whole coast, one file for each county (4 GB, some 40 GB unpacked). Read as it comes; only the areas that hold a building are kept. The map service `wfs.stormflo_havniva` has the same areas, but stops answering when it is asked for every place. A county that cannot be read after a second try is left out and named in `surge_missing`, and its places get `unknown` for storm surge. |
| Kartverket, `wfs.matrikkelen-bygningspunkt` | The buildings the cadastre has as a school, nursing home, hospital, police station, fire station or terminal. |
| Kartverket, N250 | The map behind: sea, lakes, built-up areas, roads, names and the kommune borders. |
| Kartverket, `ws.geonorge.no/adresser` | Where an address is. |
| Udir, `data-nsr.udir.no` | The schools in use (primary, lower and upper secondary), with the number of pupils. |
| Enhetsregisteret, `data.brreg.no` | The nursing homes (industry code 87.102), without the kitchens, laundries and offices filed under the same code, which are told by their name. Hospitals (86.101) and police stations (84.240) with such a word in their name, and the address of each kommune. |
| DSB, `wfs.brannstasjoner` | The fire stations. |
| Avinor, `wfs.lufthavnpunkt_avinor` | Avinor's airports. Airports with another owner are not in it. |
| Bane NOR, `wfs.banenettverk` | The railway in use. |
| Statens vegvesen, NVDB's open interface | E roads and riksveier. It asks for the name of the program in `X-Client`. |
| NVE, `wfs.nettanlegg` | How many transformer stations stand in a zone, for the whole country. |

None of them needs a key. A source that does not answer is asked again after one minute and after five more; if it is still silent the run stops and the file from before stands.

## What is said of a place

For each hazard a place is in one state. The first that fits is used.

| State | Meaning |
| --- | --- |
| `in` | A building is in a zone for an event as frequent as a **new** building of that kind must stand. |
| `beyond` | Only in the zone of a rarer event. |
| `near` | Not in a zone, and at most 50 m from one. A building is one point here, so a wall can be closer. |
| `coarse` | Not mapped in full, and a coarse map says there can be danger. |
| `open` | Not mapped in full, and in no coarse map. **This is not the same as safe.** |
| `unknown` | Not mapped in full, and the coarse map did not answer. |
| `clear` | Mapped for as rare an event as asked, and outside. For quick clay only where NVE has looked and found it safe. |

## Critical infrastructure

DSB's 14 critical functions ("Samfunnets kritiske funksjoner", 2016) are the list; the page shows all of them and says what is missing. `infrastructure.py` reads what is open.

- **The electricity supply is one number for the country.** Energiloven § 9-3 asks everyone to keep information that lays bare weak points in it from others. `power_stations` gives back counts and nothing about a station. Do not add places or a number per kommune.
- **Railway and roads are cut into pieces of 10 m**, and each piece is held against the zones. Tunnels are left out. A bridge counts as in the flood zone it crosses, also when it is high enough. The yardstick for them (a 200 year flood, a landslide of 1/1000 each year, any quick clay zone) is our own choice, since the building rules do not cover them.
- **Most of the railway and the roads is not mapped.** `flood_mapped` and `slide_mapped` say how much is.
- People who work alone are registered under their own name in the same codes. Only names with a word such as "sykehus" are taken, so that no person is named.

## The yardstick

The yardstick is TEK17 §§ 7-2 and 7-3 with DiBK's guidance: a school is to stand a 200 year flood, a nursing home, a hospital, a fire station and a police station a 1000 year flood (used for airports too, and the school's for a town hall, as an office building), both a landslide with a yearly chance of 1/5000. The rules are for new buildings. They do not say that an old building breaks the law.

## Limits

- **A point in a zone is not proof of danger**, and the zones do not always show protection that has been built.
- **A question with many points spread over the country gets "none" from NVE's coarse maps, also when that is wrong** (seen 26 December 2026). Points that stand close together get the right answer, so each place is asked for alone.
- Storm surge zones are drawn only where they hold a school or nursing home, so the map does not show the others, and "near" is not said for storm surge.
- Zones are drawn with lines that can be off by up to 8 m. The test of whether a building is inside uses NVE's own lines, thinned by at most 1 m.
- Kindergartens, care homes that are not nursing homes, and planned buildings are not in it.
- **When a source fails, nothing is written** and the file from before stands. `read` leaves out a file that is more than 35 days old.
