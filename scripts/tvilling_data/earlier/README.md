# The first steps, from the draft

Programs that were run once and never saved as files, taken back from the log of the session that made the draft (#1153), and the
small ones that fetched from outside. As they were run: some expect the folder they stood in (`over/`, `ks/`, `adm/`, `fab/hrs/`,
`flow/`), and `kom_first.py` was `ws/kom.py` when `base.py`, `near.py` and `over.py` read it. Not tested, and not part of the build.

| Makes | Program | Source |
|---|---|---|
| `kom` in `data.json`, `map.json`, `fare-*.json` | `kom_first.py`, after `geo.py` | the portal's export, Kartverket's kommune borders, population by age from Statistics Norway, and `data/farekart.json` and `data/farekart/<kommune>.json` of the live portal |
| `bydel2.json` | `bydel_income.py` | Statistics Norway 05854 |
| `lag-ref.json` | `over_power.py`, `ref_first.py`, `ref_power.py`, then the last lines of `over_over2.py`. After that one line of code turned the farmed fish row from 1,000 tonnes to tonnes (times 1,000) | Statistics Norway 08307, 07326, 14489; two workbooks from norskpetroleum.no, named in `ref_first.py` |
| `simk/hours.json` | `hours_get.py`, `hours.py` | Statistics Norway 09174, 09170, 05803 |
| `ks/ks.json`, `ks/o.xlsx` | `ks.py` | `https://ksdigital.no/tjenestene/` (saved as `t.html`) and `https://ksdigital.no/wp-content/uploads/2026/08/Offentlig-Oversikt-over-avtaler-og-pakobling.xlsx` |
| `std/kk.json`, `std/k20.json` | plain download | `https://data.ssb.no/api/klass/v1/correspondencetables/2840` and `.../versions/1450`, with `Accept: application/json` |
| `adm/state.jsonl` | `adm_state.py`, `adm_rule.py` | `ssb_pxweb.public_work` |
| `over/*.json` | `q.py` (the fetcher), `over_get.py`, `over_spawn.py`, `over_zones.py`, `over_ssb.py`, `over_gear.py`, `over_gear2.py`, `over_over2.py` | kart.nve.no, gis.fiskeridir.no, Statistics Norway 14091, 14092, 14093, 14489 |
| `over/min.json`, `dep.json`, `depinfo.json`, `sheets.json` | `ngu.py`, `over_min.py`, `over_deppoints.py`, `over_depinfo.py`, `over_sheets.py` | geo.ngu.no map services and the fact sheets they link to |
| `over/berg/` | plain download | `https://nedlasting.geonorge.no/geonorge/Geologi/Bergrettigheter/GeoJSON/Geologi_0000_Norge_25833_Bergrettigheter_GeoJSON.zip` |
| `flow/ec-*.json` | `kabel_get.py` | api.energy-charts.info |

`sodir/`: tables as CSV from
`https://factpages.sodir.no/public?/Factpages/external/tableview/<table>&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=nb-no&rs:Format=CSV&Top100=false`
for `field`, `field_reserves`, `field_production_yearly` and `field_production_totalt_NCS_year__DisplayAllRows`; shapes `l7100`, `l6100`, `l6000`, `l7000` from
`https://factmaps.sodir.no/api/rest/services/DataService/Data/MapServer/<number>/query?where=1%3D1&outFields=*&outSR=25833&f=geojson&geometryPrecision=0&maxAllowableOffset=150`.

`geo/` and `pts/`: from `https://nedlasting.geonorge.no/geonorge/Basisdata/` (`Grunnkretser/GeoJSON/`, `N1000Kartdata/GML/`, and the GML of the point sets by their ATOM feeds
under `ATOM-feeds/`). The neighbours are the package `world-atlas` 2.0.2 (Natural Earth).

Respect what the sites ask: kartkatalog.geonorge.no says no to AI in its robots.txt and is not used; nve.no asks for 20 seconds between requests to its pages.

## Typed in by hand

- `kabel.py`: the list `L` of the power links. Names, end points, years, capacity and availability were read from the NVE-RME reports and
  Store norske leksikon named beside them. The course of each cable is a few points, not a surveyed line.
- `roles.py`, `six.py`, `sol.py` and `win.py` hold words, groupings and couplings that AI wrote. They are AI's, unreviewed, and belong in the
  drafts file with `generated_by` and `review_status`, not in a program.
- Texts in `site/tvilling/src/` that name a number in a sentence have not all been traced to a file. The UI session goes through them.
