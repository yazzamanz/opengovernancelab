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
  licence, how to read an authority ID, and how to read a legal reference.
- **`http.py`** does every network call, with retries.

| Source | Module | Kind | What it reads |
| --- | --- | --- | --- |
| Norway, Felles datakatalog | `sources/fdk.py` | pass-through | SPARQL endpoint; triples copied unchanged |
| Finland, Suomi.fi PTV | `sources/ptv.py` | mapped | Open JSON API v11; mapped to CPSV-AP by this module |
| Any CPSV-AP file | `sources/rdf_file.py` | pass-through | Turtle, N-Triples, RDF/XML, JSON-LD |
| Norway, Regel-IDE's open service catalogue | `sources/regelide.py` | pass-through | One JSON-LD file at a pinned commit of the Regel-IDE repository (issue #209), read by the RDF file source |

Adding a country means adding one module under `sources/`.

## Install and run

Python 3.11+. The Norwegian and Finnish sources use the standard library only.

```bash
pip install .                    # the connector
pip install ".[conformance]"     # plus rdflib and pyshacl: file source and SHACL check

ogl-public-services fdk --out data/derived/services
ogl-public-services ptv --limit 500 --out /tmp/ptv
ogl-public-services rdf catalogue.ttl --key demo --jurisdiction SE --out /tmp/demo
ogl-public-services regelide --commit 1837e82729f4bf8b62116a049c8453366ac08971 --out /tmp/regelide
python -m pytest core/connectors/public_services/tests -q
```

Options: `--timeout` (seconds per attempt), `--retries`, `--max-triples`, `--retrieved-at`.

| Exit code | Meaning |
| --- | --- |
| 0 | All hard checks pass |
| 1 | A hard check failed. Files are written; the manifest has `ok: false` and names the check in `failures` |
| 2 | The source could not be read, or is larger than `--max-triples`. Nothing is written |

## Outputs

| File | Content | In git |
| --- | --- | --- |
| `{key}_services.jsonl` | One record per service | no |
| `{key}_legal_links.jsonl` | One record per legal link stated by the source | no |
| `{key}_services.ttl` | The triples, sorted (N-Triples, which is valid Turtle) | no |
| `{key}_services.manifest.json` | Counts, checks, licence, and a sha256 for each file above | yes |

Generated data is not committed (`.gitignore`). One command rebuilds it, and the
manifest's checksums say whether a rebuilt file equals the one that was measured.
Outputs are deterministic: the same source data gives byte-identical files,
apart from the `retrieved_at` timestamp (fix it with `--retrieved-at`).

A service record holds: `id`, `jurisdiction`, `uri`, `catalogue_page`, `identifier`, `title`,
`description`, `keywords`, `competent_authority`, `contact_points`, `audiences`,
`events`, `thematic_areas`, `classifications`, `spatial`, `legal_link_count`,
`other_predicates` and `provenance`.

Each `competent_authority` has `organisation_form`: the code the source states for the body (`rov:orgType`; `KOMM` is a kommune, `ORGL` a state
body), or null when it states none or more than one. It is never read from the body's name.

### Legal links

Only links the source already states are recorded. Each has:

- `predicate` – the property the source used (`cpsv:follows` or `cv:hasLegalResource`).
- `pattern` – how the source built the link:

  | Pattern | Meaning | CPSV-AP |
  | --- | --- | --- |
  | `rule_chain` | service → rule → legal resource | conformant |
  | `legal_resource` | service → legal resource | conformant |
  | `direct_url` | `cpsv:follows` points straight at a web page | not conformant |
  | `rule_without_legal_resource` | rule with no legal resource | incomplete |

- `id` – a hash of the service and the target, so it does not change when other links are added.
- For Norway, from the Lovdata URL: `parsed.lov_id`, `parsed.section_raw`,
  `parsed.law_graph_id` (the id form `law_graph_agent` uses), and:
  - `target_in_current_law` – whether the law is in Lovdata's current-laws pack.
    `false` means the law is not in force according to that pack.
  - `target_eli` – the ELI Lovdata itself publishes for the law, looked up in the
    pack. It is not computed from the date: 141 of the 766 ELIs in the pack use a
    zero-padded number (`.../1884/06/14/03`), so a computed ELI would be wrong
    for those. A law that is not in the pack gets `null`.

The law reference (`reference/no_current_laws.json`, 766 laws: ids, ELIs and titles, no law text)
is built from the pack that `tests.yml` pins by checksum. Rebuild it with
`lab/build_law_reference.py`.

## Hard checks

The run fails (`ok: false`) unless all of these hold:

- The record count equals the source's own count.
- Norway: the catalogue did not change during the download (count before = count after).
- Norway: the number of linked records downloaded equals the number the endpoint says it describes.
- Every service has an id, a title and a competent authority or owner.
- Where the profile requires it, every authority has an ID (Norway: 9-digit orgnr).
- Service ids and link ids are unique.
- Every record carries `source`, `source_url`, `source_uri`, `retrieved_at` and `query_sha256`.
- `uri` is the identifier the source published. It is not a link: most Norwegian ones are Altinn resource URIs that answer 404 in a browser. `catalogue_page` is the page about the service on data.norge.no, from the id of the catalogue's own record of it; null when the catalogue gives no single id. The manifest counts them in `services_with_catalogue_page`.
- `source_url` for Norway is the SPARQL endpoint, which answers a query only. `source_page` is the dataset page a reader can open.

Finland: the listing is pinned (`dateBefore` = start of the run). An id the API
lists but does not serve, and a service modified after the pin, are left out and
named in the manifest, so the count check stays exact.

## Network behaviour

Every call retries on HTTP 429 and 5xx, connection errors, timeouts and answers
that are not JSON, waiting 2, 4, 8, 16 seconds (capped at 60, `Retry-After`
honoured), then stops with a clear error. Other 4xx answers are not retried.
Answers are checked for shape before use; a malformed one stops the run.

## SHACL: who caused each rule break

`conformance.py` validates an export and gives every group of results a cause:

- `source_data` – the source breaks the rule; we copied it faithfully.
- `connector` – our export breaks it. These are ours to fix.

`conformance.gate()` returns the `connector` groups; the test suite and CI fail
if there are any for the Norwegian slice. The Norwegian rules file ships with
the package and is pinned by sha256
(`4ea9b040…fa9172`, CPSV-AP-NO SHACL 1.2.000, CC BY 4.0, Digitaliseringsdirektoratet).

## Licences of the sources

| Source | Licence recorded | Verified |
| --- | --- | --- |
| Felles datakatalog services | CC0-1.0 (claimed) | No. [Tjenestebeskrivelser på data.norge.no](https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013) says Creative Commons CC0 1.0 Universal (`dct:license` `http://publications.europa.eu/resource/authority/licence/CC0`). The parent [Felles datakatalog](https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787) dataset says Lisens: Ikke oppgitt |
| Suomi.fi PTV | CC0-1.0 (claimed) | No. [avoindata.fi](https://avoindata.fi/data/en/dataset/palvelutietovaranto) is a CC0 waiver. PTV terms of use dated 3.9.2026, section 7, say the published data is given for reuse under CC0 |
| Lovdata current-laws pack | NLOD 2.0 | As stated in this repository's architecture document |
| Regel-IDE's open service catalogue | NLOD-2.0 | Yes. The catalogue states `dct:license` NLOD 2.0 for itself and each service in the file; a run fails without it |

`licence_verified` stays false. Written confirmation is requested from Digdir and DVV. The SHACL shapes file remains CC BY 4.0; that is the rules file, not the catalogue.

## What the connector does not do

- **No inference.** It copies what the source states. Suggesting legal links for
  services that have none is issue #8.
- **No resolution beyond what the source asserts.** Section-level mapping to law
  graph nodes is issue #4.
- **No choice between conflicting source values.** When a source gives two
  different titles or descriptions in one language, both are kept in
  `title_variants` / `description_variants`.

## Limits

- **Everything is held in memory**, about 2 kB per triple. `--max-triples`
  (default 5 million) stops a run that would not fit, before anything is written.
- **The Finnish mapping is a first draft**, not reviewed by anyone who maintains
  PTV. Its placeholder names (`urn:ogl:fi:...`) are not official identifiers.
- **PTV v11.** PTV has published v12 as a beta that needs an API key; moving to
  it is future work.
- **Record ID form is provisional** (`service:{source}:{identifier}`): the shared
  data contract (issue #3) is not in the repository.

## Lab runs

`lab/run_lab.py` tests the connector against outside references. Results:
[`docs/lab/public-services-lab-2026-12-18.md`](../../../docs/lab/public-services-lab-2026-12-18.md).
