# public_services

Connector for issue [#6](https://github.com/yazzamanz/opengovernancelab/issues/6)
(E2-01, Lag 3 – Tjenester): public service catalogues as normalised records.

The core is country-neutral. Norway is the first source; Finland and a generic
file source are included to prove that the same core works elsewhere.

## Design

```
source (catalogue, API or file)  ->  rows (CPSV-AP triples)  ->  records + checks + export
        sources/*.py                                              model.py
```

- **Rows** are CPSV-AP triples, the EU vocabulary for public services. Each
  source module only has to produce rows.
- **`model.py`** turns rows into records, runs the hard checks and writes the
  files. It contains no country knowledge.
- **A `SourceProfile`** carries what differs per source: its key, country code,
  how to read an authority ID, and how to read a legal reference.

| Source | Module | Kind | What it reads |
| --- | --- | --- | --- |
| Norway, Felles datakatalog | `sources/fdk.py` | pass-through | SPARQL endpoint; triples copied unchanged |
| Finland, Suomi.fi PTV | `sources/ptv.py` | mapped | Open JSON API; mapped to CPSV-AP by this module |
| Any CPSV-AP file | `sources/rdf_file.py` | pass-through | Turtle, N-Triples, RDF/XML, JSON-LD |

Adding a country means adding one module under `sources/`. If the country
publishes CPSV-AP, that module is a profile and a fetch function.

## Run

From the repository root, Python 3.11+. The Norwegian and Finnish sources use
the standard library only.

```bash
export PYTHONPATH=core/connectors/public_services
python -m public_services fdk --out data/derived/services
python -m public_services ptv --limit 500 --out /tmp/ptv
python -m public_services rdf catalogue.ttl --key demo --jurisdiction SE --out /tmp/demo
python -m pytest core/connectors/public_services/tests -q
```

The file source and the conformance check need `rdflib` and `pyshacl`
(`pip install rdflib pyshacl`). The command exits with code 1 when a hard check fails.

## Outputs

| File | Content |
| --- | --- |
| `{key}_services.jsonl` | One record per service |
| `{key}_legal_links.jsonl` | One record per legal link stated by the source |
| `{key}_services.ttl` | The triples, sorted (N-Triples, which is valid Turtle) |
| `{key}_services.manifest.json` | Counts, checks, timestamp and query checksum |

Outputs are deterministic: the same source data gives byte-identical files,
apart from the `retrieved_at` timestamp (fix it with `--retrieved-at`).

A service record holds: `id`, `jurisdiction`, `uri`, `identifier`, `title`,
`description`, `keywords`, `competent_authority`, `contact_points`, `audiences`,
`events`, `thematic_areas`, `classifications`, `spatial`, `legal_link_count`,
`other_predicates` and `provenance`.

A legal link records the **pattern** the source used:

| Pattern | Meaning | CPSV-AP |
| --- | --- | --- |
| `rule_chain` | service → rule → legal resource | conformant |
| `legal_resource` | service → legal resource | conformant |
| `direct_url` | `cpsv:follows` points straight at a web page | not conformant |
| `rule_without_legal_resource` | rule with no legal resource | incomplete |

## Hard checks

The run fails unless all of these hold:

- The record count equals the source's own count (for FDK taken before and after the fetch).
- Every service has an id, a title and a competent authority or owner.
- Where the profile requires it, every authority has an ID (Norway: 9-digit orgnr).
- Record ids are unique.
- Every record carries `source`, `source_url`, `source_uri`, `retrieved_at` and `query_sha256`.

## What the connector does not do

- **No inference.** It copies what the source states. Suggesting legal links for
  services that have none is issue #8.
- **No resolution of legal references.** For Norway a Lovdata URL is split into
  `lovdata_doc`, `section_raw` and `granularity`, but not mapped to a law graph
  node or an ELI. That is issue #4.
- **No choice between conflicting source values.** When a source gives two
  different titles or descriptions in one language, `title` / `description`
  hold the alphabetically first and `title_variants` / `description_variants`
  list all of them.

## Lab runs

`lab/run_lab.py` tests the connector against outside references: the official
Norwegian and EU SHACL rules, Digdir's test sets (up to 1.5 million triples) and
the live Finnish catalogue. Results and limits are in
[`docs/lab/public-services-lab-2026-12-18.md`](../../../docs/lab/public-services-lab-2026-12-18.md).

## Open points for review

1. **Record ID form is provisional.** `service:{source}:{identifier}` was chosen
   because the shared data contract (issue #3) is not in the repository yet.
   The service URI is kept in every record as the stable key.
2. **Provenance fields are inferred.** Issue #6 refers to CONTRACT §5, which is
   not in the repository. The fields follow what issue #19 names.
3. **The Finnish mapping is a first draft** made for the lab run. It has not
   been reviewed by anyone who maintains PTV. Its placeholder names
   (`urn:ogl:fi:...`) for municipalities, regions and laws are not official identifiers.
4. **Folder name differs from issue #6**, which says `core/connectors/fdk_services/`.
   The connector is no longer specific to FDK; the Norwegian part is `sources/fdk.py`.
5. **`core` was a placeholder file on `main`.** This branch replaces it with the
   `core/` directory, as PR #2 also does.
6. **No CI job and no packaging change**, to avoid conflicts with PR #2
   (issue #20 adds connector CI after PR #2 is merged).
