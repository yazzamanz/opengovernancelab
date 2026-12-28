# reference_series

Oil and gas, and electricity, year by year: what was, what is, and what the publisher itself expects (issue #1120). This project makes no forecast.

```bash
python -m reference_series read --out data/derived/reference
```

| Source | What | Forecast | Requests |
|---|---|---|---|
| `norskpetroleum` | Production by product since 1970 and by maturity, the state's net cash flow since 1971, investments, operations and exploration since 2013 | Sokkeldirektoratet to 2030 and 2035; Finansdepartementet for two years | robots.txt and 4 pages |
| `nve` | None taken. The workbook has 2023 as statistics, and production that year also as it would be with normal weather; SSB is the source for what was measured | NVE's base case for 2030, 2035, 2040 and 2050, from its newest long-term analysis | robots.txt, 2 pages and 1 workbook, 20 seconds apart as robots.txt asks |
| `statnett` | None | Statnett's middle course to 2060, and three others for how much is used | robots.txt, 1 page and 1 workbook |

SSB's measured figures for electricity (tables 08307 and 14489) are read by `python -m ssb_pxweb state-services`, so that SSB is asked by one job.

- **History or forecast is what the source says it is.** The heading of the figure, or the line called "Historisk", decides. Where neither says so, the source is not read.
- **A source in another shape than before is not read.** It is named in the file with why, and the others are written. Exit code 1, and no file, only when none could be read.
- **One sum is this project's own:** the forecast for all oil and gas adds the four parts Sokkeldirektoratet shows. The series says so in `summed`.
- **Not asked:** www.sodir.no closes its pages to AI agents by name in robots.txt. Sokkeldirektoratet's figures are read at norskpetroleum.no, which it runs with Energidepartementet.
- **Licence:** `licence_verified` is true for norskpetroleum.no only when its own words on NLOD were read in the same run. No licence was found for NVE's and Statnett's workbooks.

To add a source: a module with `read(get) -> common.Found`, its name in `SOURCES`, a test with a small cut of the real answer, and a line here and in the contract.
