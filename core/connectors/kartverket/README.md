# Kartverket connector

Package `kartverket` (issues #160 and #318). It reads the area of every kommune and writes one small file the portal can find a kommune with.

```bash
python -m kartverket boundaries --out data/derived/kartverket
```

It writes `kommunegrenser.json` (not committed) and `kommunegrenser.manifest.json`. Give the first to `python -m ogl_publish export … --kommune-borders`.

| Source | What |
| --- | --- |
| `https://api.kartverket.no/kommuneinfo/v1/kommuner` | The list of kommuner, one request. |
| `https://api.kartverket.no/kommuneinfo/v1/kommuner/{code}/omrade` | The area of one kommune, one request each, four at a time. No sign-in. |

## Limits

- **Simplified.** Each ring keeps the points needed for the line to be within 100 metres. Two neighbours are simplified apart, so their lines do not meet exactly. The page asks the reader when the place is within 300 metres of a line. Do not measure on it.
- **Licence:** CC BY 4.0, as Kartverket states in the dataset's metadata in [Geonorge](https://kartkatalog.geonorge.no/metadata/administrative-enheter-kommuner/041f1e6e-bdbc-4091-b48f-8a5990f3cc5b). The page names Kartverket and says the lines are simplified.
- **New kommune numbers.** Kartverket and SSB can change on different days. The page offers only kommuner the build has figures for.

## On 22 December 2026

357 kommuner, 371 rings, 37,314 points, 0.5 MB (0.15 MB compressed), read in 68 seconds.
