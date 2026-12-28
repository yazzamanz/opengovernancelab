# How the draft's files from outside sources were made

The new surfaces at `/tvilling/` (issue #1153) began as a draft, and these are the programs that made its files. **They are not part of the build**, and none
of them is tested. What was made from the portal's own export is now a step of `python -m ogl_publish export`
(`core/publish/ogl_publish/tvilling/`), and those programs are gone from here. What is left read outside sources, and goes when the pack that
`export --tvilling-pack` takes is made by a connector.

`TVILLING_WORK` names the working folder. `earlier/README.md` has the address of every source and the first steps.

| Program | Writes | Source |
|---|---|---|
| `geo.py`, `base.py`, `near.py` | `base.json`, the bydeler | Kartverket N1000 and grunnkretser, Natural Earth (world-atlas), Statistics Norway |
| `krets.py`, `krets2.py` | `krets-*.json` | Kartverket grunnkretser 2026, Statistics Norway |
| `folk.py`, `adm.py` | residents by age (`lag-folk.json`), administration cost by year | Statistics Norway |
| `pts.py` | `lag-*.json` with points | Geonorge downloads (GML): schools, barnehager, fire stations, shelters |
| `over.py` | `lag-*.json` | NVE, Fiskeridirektoratet, NGU, Direktoratet for mineralforvaltning |
| `oil.py` | `oil.json` | Sokkeldirektoratet |
| `kabel.py` | `lag-kabel.json` | energy-charts.info (Fraunhofer ISE), NVE-RME |
| `sol.py` | the services and systems from KS | KS Digital |

What the draft's `lag-folk.json` says of tax and pension by age has no program here.
