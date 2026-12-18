# OGL-CORE

Shared cross-layer ontology named in [`docs/contract/CONTRACT.md`](../../docs/contract/CONTRACT.md).

Both tracks own this folder. A change needs a review comment from each track.

No SHACL shapes are here yet. The cross-layer link types in the contract (`HAR_LOVHJEMMEL` and the others) are proposed. Nothing in this folder emits them, and they do not change the law-graph schema.

## `ids/` (issue #4)

One place that builds and normalises the ids in section 2 of the contract, importable as `ogl_ontology.ids`.

| Function | Result | Status |
| --- | --- | --- |
| `canonical_eli(lov_id, kind="lov")` | `https://lovdata.no/eli/lov/2011/06/24/30` | Checked against the 752 ELIs Lovdata states in the current-laws pack. Not checked for `forskrift`: no regulation pack is on main. |
| `lov_id_from_any(ref)`, `lov_id_from_eli(eli)` | `2011-06-24-30` | Reads Lovdata URLs, ELIs, `LOV-…`/`FOR-…` document ids, `law:`/`forskrift:` node ids and written citations. |
| `law_graph_id(lov_id, kind="lov")` | `law:2011-06-24-30`, `forskrift:2011-12-16-1256`, `law:1814-05-17-0` | A law Lovdata writes without a number gets `-0`, because that is the node id the law graph emits. Checked against every law in the pack. `law:` is what main emits. `forskrift:` is what PR #26 emits; the contract on main still says `law:` for both until that PR merges. |
| `resolve_legal_ref(ref)` | `{eli, lov_id, section_number, granularity, status, …}` | Reads the reference only. It does not look the section up in the law graph. |
| `service_id(uri, identifier, source=…, host_sources=…)` | `service:altinn:ssb-vedtak` | Same result as the public-service connector; a test holds the two together. |
| `region_id(klass, code, valid_from)` | `region:131:0301@2024-01-01` | Proposed in issue #5. No emitter. |
| `budget_id(year, kapittel, post)` | `budget:state:2025:0571:60` | Proposed here. No emitter. |
| `kostra_id(kind, code)` | `kostra:funksjon:202` | Proposed here. No emitter. |

The ELI number is not a plain rewrite of the law id: it is padded to two digits (`1884-06-14-3` → `…/1884/06/14/03`), and a law with no number gets `0` (`1814-05-17` → `…/1814/05/17/0`).

```bash
python -m ogl_ontology.ids "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4" "lov 24. juni 2011 nr. 30 § 3-2 a"
python core/ontology/lab/check_fdk.py   # live check against Felles datakatalog, prints metrics JSON
```

The resolver reads the pinned current-laws file that ships with the public-service connector (`public_services/reference/no_current_laws.json`).

## `links/` (issue #23, first step)

`ontology.links` turns the legal links a catalogue states into `HAR_LOVHJEMMEL` records that point at law-graph nodes. Only asserted links so far: every input link gives one output link with `link_class: asserted` and `method: source_asserted`, and nothing is suggested or inferred.

- A section target is looked up in the law graph by law and section number. The id is never built from the number.
- A law that is not in the current-laws pack is kept with `target_status: not_in_current_pack`. It is not called repealed.
- A regulation target gets its `forskrift:` id and `target_status: unverified`; the regulation pack is not wired in yet.
- `resolution_notes` says why a link stopped short (bare `§`, section not found, ambiguous number, target not a Lovdata document).

```bash
ogl-public-services fdk --out OUT
python core/ontology/links/lab/run_asserted.py OUT/fdk_legal_links.jsonl gjeldende-lover.tar.bz2 OUT
```
