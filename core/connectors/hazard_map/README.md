# Hazard map connector

Package `hazard_map`. It holds every school and nursing home in Norway against the zones for flood, landslide in steep terrain, quick clay and storm surge, and writes one file the portal draws its map from (`#farekart`).

```bash
python -m hazard_map make --out data/derived/hazard-map            # asks every source; 40 to 60 minutes the first time
python -m hazard_map make --out … --before …/hazard_map.jsonl.gz   # later: answers from the coarse maps less than 60 days old are used again
python -m hazard_map read --out …                                  # what a build does: fetch the file that was made last
```

Give `hazard_map.jsonl.gz` (not committed) to `python -m ogl_publish export … --hazard-map`. The shape of the file is in [the contract](../../../docs/contract/CONTRACT.md).

| Source | What |
| --- | --- |
| NVE, `kart.nve.no` (`Flomsoner2`, `Skredfaresoner3`, `SkredKvikkleire2`) | The zones somebody has worked out, and which areas have been mapped. Read whole. |
| NVE, `kart.nve.no` (five `aktsomhet` maps) | Coarse maps made by a computer for the whole country. Asked for one school or nursing home at a time. |
| Kartverket, `wfs.stormflo_havniva` | Storm surge for the whole coast. Only the areas that hold a building are fetched; the whole is 4 GB. |
| Kartverket, `wfs.matrikkelen-bygningspunkt` | The buildings the cadastre has as a school or nursing home. |
| Kartverket, N250 | The map behind: sea, lakes, built-up areas, roads, names and the kommune borders. |
| Kartverket, `ws.geonorge.no/adresser` | Where an address is. |
| Udir, `data-nsr.udir.no` | The schools in use (primary, lower and upper secondary), with the number of pupils. |
| Enhetsregisteret, `data.brreg.no` | The nursing homes (industry code 87.102), without the kitchens, laundries and offices filed under the same code, which are told by their name. |

None of them needs a key.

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

The yardstick is TEK17 §§ 7-2 and 7-3 with DiBK's guidance: a school is to stand a 200 year flood, a nursing home a 1000 year flood, both a landslide with a yearly chance of 1/5000. The rules are for new buildings. They do not say that an old building breaks the law.

## Limits

- **A point in a zone is not proof of danger**, and the zones do not always show protection that has been built.
- **A question with many points spread over the country gets "none" from NVE's coarse maps, also when that is wrong** (seen 26 December 2026). Points that stand close together get the right answer, so each place is asked for alone.
- Storm surge zones are drawn only where they hold a school or nursing home, so the map does not show the others, and "near" is not said for storm surge.
- Zones are drawn with lines that can be off by up to 8 m. The test of whether a building is inside uses NVE's own lines, thinned by at most 1 m.
- Kindergartens, care homes that are not nursing homes, and planned buildings are not in it.
- **When a source fails, nothing is written** and the file from before stands. `read` leaves out a file that is more than 35 days old.
