# How the data files of the new surfaces were made

These are the programs that made the JSON files `site/tvilling/` reads (issue #1153). They are kept here as they were used while
the page was a draft, so that the figures can be traced and made again. **They are not part of the build**, and none of them is
tested. Each is to be replaced by a step of `python -m ogl_publish export` or by a connector; then it goes from here.

`TVILLING_WORK` names the working folder. It holds `exne/data/` (and `exoh/data/`, an earlier one): the `data/` folder of a portal
export; `ws/`: where the files are written, and where the programs are run from; and the downloads named below. The programs read
each other's files, and several add to `data.json`, so the order matters. That order is not written down as a script.

## Made from the portal's own export

| Program | Writes | Needs besides |
|---|---|---|
| `data.py`, `places.py`, `old.py`, `words.py`, `words2.py`, `pay.py`, `euin.py` | `data.json`, `wc2.json` | |
| `six.py`, `win.py` | `six.json`, `win.json` and the details in `t-*.json`, `lok-*.json`, `skj-*.json`, `demo-*.json` | |
| `kom.py` | `kom.json`, `kom-lenker.json`, `budsjett.json` | table API of Statistics Norway |
| `org.py`, `euf.py` | `org.json` | tax figures |
| `km.py` | `km.json`, `km-*.json` | |
| `roles.py`, `folk.py`, `adm.py` | parts of the files above, `lag-folk.json` | Statistics Norway |
| `sol.py` | the digital services of the kommuner | KS Digital, data.norge.no |

## Made from outside sources

| Program | Writes | Source |
|---|---|---|
| `geo.py`, `base.py`, `near.py` | `map.json`, `base.json` | Kartverket N1000 and grunnkretser, Natural Earth (world-atlas), Statistics Norway |
| `krets.py`, `krets2.py` | `krets-*.json` | Kartverket grunnkretser 2026, Statistics Norway |
| `pts.py` | `lag-*.json` with points | Geonorge downloads (GML): schools, barnehager, fire stations, shelters |
| `over.py` | `lag-*.json` | NVE, Fiskeridirektoratet, NGU, Direktoratet for mineralforvaltning |
| `oil.py` | `oil.json` | Sokkeldirektoratet |
| `kabel.py` | `lag-kabel.json` | energy-charts.info (Fraunhofer ISE), NVE-RME |

`fare-*.json` (hazard zones for ten kommuner) were made in the draft before the hazard map pack was used, and no program for them is kept here.
They should be made again from the connector `hazard_map`.
`sim.js` in the page folder is a copy of `site/portal/src/sim_model.js`; the live page should read the one file.
