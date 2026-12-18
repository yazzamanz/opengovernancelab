# fdk_services

Connector for issue [#6](https://github.com/yazzamanz/opengovernancelab/issues/6)
(E2-01, Lag 3 – Tjenester). It reads every `cpsv:PublicService` from Digdir's
Felles datakatalog (FDK) and writes normalised records.

Source: `https://sparql.fellesdatakatalog.digdir.no` (root path).

## Run

From the repository root. No installation is needed; the connector uses the
Python standard library only (Python 3.11+).

```bash
PYTHONPATH=core/connectors/fdk_services python -m fdk_services --out data/derived/services
python -m pytest core/connectors/fdk_services/tests -q
```

The command exits with code 1 when a hard check fails (see below).

## Outputs (`data/derived/services/`)

| File | Content |
| --- | --- |
| `fdk_services.jsonl` | One record per public service |
| `fdk_legal_links.jsonl` | One record per `cpsv:follows` link stated by the source |
| `fdk_services.ttl` | The source triples, sorted (N-Triples, which is valid Turtle) |
| `fdk_services.manifest.json` | Counts, checks, timestamp and query checksum for the run |

Outputs are deterministic: the same source data gives byte-identical files,
apart from the `retrieved_at` timestamp (fix it with `--retrieved-at`).

## Snapshot of 18 December 2026

| Measure | Value |
| --- | ---: |
| Public services (equals the endpoint's own count) | 1,610 |
| From `platform.altinn.no` / `data.brreg.no` | 1,602 / 8 |
| Distinct competent authorities (orgnr) | 77 |
| Services with a contact point | 1,350 |
| Services with keywords | 364 |
| Services with legal links | 8 |
| Legal links (`cpsv:follows`) / distinct targets | 37 / 23 |
| Legal links at section level / law level | 33 / 4 |
| Services with conflicting titles or descriptions | 145 |

## Hard checks

The run fails unless all of these hold:

- The record count equals the endpoint's count, taken before and after the fetch.
- Every service has an id, a title and a competent authority with a 9-digit orgnr.
- Record ids are unique.
- Every record carries `source`, `source_url`, `source_uri`, `retrieved_at` and `query_sha256`.

## What the connector does not do

- **No inference.** It copies what the source states. Only 8 of 1,610 services
  have a legal link in the source; suggesting links for the rest is issue #8.
- **No resolution of legal references.** A Lovdata URL is split into
  `lovdata_doc`, `section_raw` and `granularity`, but not mapped to a law graph
  node or an ELI. That is issue #4.
- **No choice between conflicting source values.** When the source gives two
  different titles or descriptions in one language, `title` / `description`
  hold the alphabetically first and `title_variants` / `description_variants`
  list all of them. Example: `app_brg_konkursbehandling` has the English
  titles "Bankruptcy proceedings" and "Konkursbehandling".

## Open points for review

1. **Record ID form is provisional.** `service:{source}:{identifier}` (for
   example `service:altinn:ssb-correspondence-vedtak-prod`, `service:brreg:103`)
   was chosen because the shared data contract (issue #3) is not in the
   repository yet. The service URI is kept in every record as the stable key.
2. **Provenance fields are inferred.** Issue #6 refers to CONTRACT §5, which is
   not in the repository. The fields follow what issue #19 names
   (`source_url`, `retrieved_at`) plus `source`, `source_uri` and `query_sha256`.
3. **`core` was a placeholder file on `main`.** This branch replaces it with the
   `core/` directory, as PR #2 also does.
4. **No CI job and no packaging change**, to avoid conflicts with PR #2
   (issue #20 adds connector CI after PR #2 is merged).
