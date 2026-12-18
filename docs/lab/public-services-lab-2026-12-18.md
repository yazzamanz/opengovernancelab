# Public services connector: lab runs, 18 December 2026

Purpose: test that the public service connector (`core/connectors/public_services/`)
is **correct**, **scalable** and **not tied to Norway**, by running it against
references it did not write itself.

Raw measurements are in [`results/`](results/). The runner is
`core/connectors/public_services/lab/run_lab.py`.

## Summary

| Question | Answer | Evidence |
| --- | --- | --- |
| Does it read Norway's catalogue completely? | Yes | 1,610 of 1,610 services; an independent parser counts the same |
| Is the output repeatable? | Yes | Two live fetches gave byte-identical files |
| Does it work for another country? | Yes | All 29,550 services in Finland's catalogue, same core, same record shape |
| Does it scale? | Up to about 1.5 million triples on this machine | 8,000 services in 68 s; memory is the limit (3.1 GB) |
| Does the data follow the standards? | No, and neither does the reference test data | All remaining rule breaks are listed and assigned a cause below |

The lab runs found five defects in the connector. All five are fixed and covered by tests.

## 1. Norway: correctness and conformance

Source: Felles datakatalog SPARQL endpoint, fetched 13:17 UTC.

| Check | Result |
| --- | --- |
| Services read / services the endpoint reports | 1,610 / 1,610 |
| Triples, including linked records | 23,492 |
| Same counts from an independent parser (rdflib) | Yes: 23,492 triples, 1,610 services |
| Two live fetches byte-identical | Yes |
| Fetch and build time | 10.3 s |

Coverage of the fields that matter for matching services to people:

| Field | Services with a value (of 1,610) |
| --- | ---: |
| Competent authority with orgnr | 1,610 |
| Contact point | 1,350 |
| Keywords | 364 |
| Legal link | 8 |
| Target group (audience) | 0 |
| Life or business event | 0 |
| Area covered (spatial) | 0 |
| Thematic area | 0 |

**Norwegian rules** (CPSV-AP-NO v1 SHACL, commit `d2c8734`): 2,002 results.
Because the Norwegian source is copied unchanged, every one of these is a
property of the source data.

| Count | Rule broken | Cause |
| ---: | --- | --- |
| 1,610 | Competent authority must be typed `cv:PublicOrganisation` | The catalogue types organisations as `rov:RegisteredOrganization` or `foaf:Agent` |
| 260 | A service must have a contact point | Missing in the source |
| 57 | A contact point should have e-mail, page or telephone (warning) | Empty contact points in the source |
| 38 | An organisation must have `dct:title` | The catalogue uses `foaf:name` and `rov:legalName` |
| 37 | `cpsv:follows` must point at a `cpsv:Rule` | Brønnøysund links 8 services straight to Lovdata URLs |

**EU rules** (CPSV-AP 3.2.0 SHACL, commit `e5b6f06`): 2,426 results in four
groups. Three are the same as above; the fourth is 741 contact pages not typed
`foaf:Document`.

Before the linked records were fetched, the same check gave 3,278 results, of
which 2,981 were caused by the connector and not the source. That was defect 1.

## 2. Scale: Digdir's own test sets

Source: `Informasjonsforvaltning/fdk-testdata` (commit `95c5deb`), read through
the generic file source. Each run in its own process. Machine: 2 CPUs, 7 GB RAM.

| Test set | File | Services | Triples | Parse (rdflib) | Our pipeline | Per service | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 0.2 MB | 20 | 3,763 | 0.1 s | 0.02 s | 1.1 ms | 39 MB |
| 500 | 2.2 MB | 200 | 37,490 | 1.0 s | 0.24 s | 1.2 ms | 124 MB |
| 5000 | 20.8 MB | 2,000 | 368,288 | 11.6 s | 5.1 s | 2.6 ms | 881 MB |
| 20000 | 83.7 MB | 8,000 | 1,474,811 | 48.3 s | 20.2 s | 2.5 ms | 3,101 MB |

The number in a set's name is not its number of services.

Reading:

- **Time grows in step with size.** From the 5000 set to the 20000 set, triples
  grow 4.0 times and pipeline time 3.9 times.
- **All four sets pass the hard checks,** with no duplicate ids.
- **Memory is the limit,** at about 2.1 kB per triple, most of it the RDF parser.
  On this machine the ceiling is roughly 3 million triples.

Digdir's 500 test set also breaks the Norwegian rules: 6,585 results on 37,490
triples (for example 2,034 time values with the wrong datatype). A rule file
that its own reference data does not pass cannot be used as a pass/fail gate.
The connector therefore reports rule breaks by group and cause.

## 3. Finland: is the core universal?

Source: Suomi.fi Finnish Service Catalogue (PTV), open JSON API v11, the whole
catalogue, fetched 13:50 to 14:21 UTC. PTV is not RDF, so `sources/ptv.py` maps
each service to CPSV-AP triples and the unchanged core does the rest.

| Check | Result |
| --- | --- |
| Services listed by the API | 29,551 |
| Listed but not served (the API answers 404) | 1, reported by id in the manifest |
| Services read / expected | 29,550 / 29,550 |
| Triples | 543,136 |
| Same counts from an independent parser (rdflib) | Yes |
| Hard checks | Pass |
| Fetch time (300 API calls) / build and write | 31 min / 16 s |
| Peak memory | 2,778 MB |

| Field | Finland (of 29,550) | Norway (of 1,610) |
| --- | ---: | ---: |
| Target group | 29,550 (100%) | 0 |
| Area covered | 29,550 (100%) | 0 |
| Thematic area | 29,550 (100%) | 0 |
| Classification terms | 29,522 (99.9%) | 0 |
| Legal link | 3,731 (12.6%) | 8 (0.5%) |
| Life event | 2,843 (9.6%) | 0 |
| Built from a shared national template | 11,592 (39.2%) | not available |

Most used target groups: Citizens 27,178; Businesses and NGOs 9,039; Children
and families 6,786; Young people 5,220; Seniors 2,672. Most used life events:
Losing a job 668; Falling seriously ill 512; Having a child 438.

**EU rules** on a 1,000-service sample: one group remains, 1,000 results:
the competent authority is not typed `cv:PublicOrganisation`. This is our
mapping choice: PTV also lists companies and associations as responsible
organisations, so the connector does not call them public organisations.

What this shows for the Norwegian trial: the record shape already holds the
fields needed to match services to population groups. Finland fills them;
Norway's catalogue leaves them empty. The gap is in the Norwegian data, not in
the model. The Finnish shared templates are the same idea as issue #9
(canonical municipal service types).

## 4. Defects found by the lab runs

| # | Defect | Found by | Fix |
| --- | --- | --- | --- |
| 1 | Only service records were fetched, not the records they link to, causing 2,981 false rule breaks | Norwegian SHACL rules | Linked records are fetched; authority names and contact details are now in the records |
| 2 | Unusual line-break characters in a description split one triple over two lines | Snapshot self-check | All control and line-break characters are escaped |
| 3 | Services owned through `cv:ownedBy`, and events that point at their services, were not read | Digdir test set | Both are read; events are found from either side |
| 4 | One id listed by PTV but not served made the count check fail with no explanation; a batch of only such ids would have stopped the run | Full Finnish run | Each missing id is asked for again and reported; 404 on a batch is handled |
| 5 | Finnish life events and the country node lacked types and identifiers the EU rules require | EU SHACL rules | Mapping version 0.3 |

The first full Finnish run (13:17 to 13:46 UTC) is the run that exposed defect 4:
29,549 services read against 29,552 listed, hard check failed. It is not kept in
`results/`; `finland_full.json` is the rerun after the fix.

## 5. Limits

- **Memory.** Everything is held in memory. That is enough for national
  catalogues of the sizes tested, and not enough beyond about 3 million triples
  on a 7 GB machine. The Finnish run keeps all source JSON in memory (2.8 GB);
  converting each batch as it arrives would remove most of that. Not done here.
- **The Finnish mapping is a first draft.** Nobody who maintains PTV has
  reviewed it. Municipality, region and law nodes use placeholder names
  (`urn:ogl:fi:...`), not official identifiers.
- **SHACL is slow on large data.** The EU check for Finland ran on a
  1,000-service sample, not on all 29,550.
- **Two countries are not "universal".** Norway is a pass-through RDF source and
  Finland a mapped JSON source, so both kinds are covered once each. A third
  country that publishes CPSV-AP natively (for example Flanders) would be the
  next useful test.
- **Licences.** PTV content is published as CC0. `fdk-testdata` has no licence
  file, so its files are read at lab time and not copied into this repository.

## 6. International references

Repositories and catalogues found on 18 December 2026 that structure public
services and can be tested against or aligned to.

| Reference | What it offers | Use for OGL |
| --- | --- | --- |
| `SEMICeu/CPSV-AP` (EU) | The EU vocabulary for public services, with SHACL rules; release 3.2.0 | The common model. Used in these lab runs |
| `Informasjonsforvaltning/cpsv-ap-no` (Norway) | Norwegian profile, SHACL rules, 43 examples; Apache-2.0 | Norwegian conformance. Used in these lab runs |
| `Informasjonsforvaltning/fdk-testdata` (Norway) | Service and event test sets up to 1.5 million triples | Scale tests. Used in these lab runs |
| Suomi.fi Finnish Service Catalogue (Finland) | About 29,500 services with target groups, life events, areas and shared templates; open API, CC0 | Second country; model for target groups and templates. Used in these lab runs |
| `lblod/app-lpdc-digitaal-loket` and IPDC (Flanders) | Local and inter-government service catalogue as linked data, with shared "concept" templates that municipalities instantiate | Candidate third country; same template idea as issue #9 |
| `Informatievlaanderen/OSLO-shacl-validator-service` (Flanders) | Validator service for the Flemish OSLO profiles | Reference for running SHACL as a service |
| `SEMICeu/cpsv-ap_harvester` (EU) | Reference harvester for CPSV-AP descriptions | Comparison for our harvesting |
| `openreferral/specification` (US, UK) | Human Services Data Specification: JSON schema for health and social services, CC BY-SA | Candidate source format outside Europe |
| Local Government Services List, esd-standards (UK) | Numbered list of council services, linked to life events, needs, powers and duties; Open Government Licence | Model for issue #9 and for linking services to legal duties |
| `openfisca/openfisca-core`, `PolicyEngine/policyengine-us`, `govzeroaotearoa/openfisca-aotearoa` | Eligibility rules written as code; AGPL for OpenFisca | Later: eligibility rules per service, for matching to population groups |
| schema.org `GovernmentService` | Web vocabulary for government services | Export format for the open web, if wanted |

Not verified in the lab: everything in this table except the four rows marked
"Used in these lab runs". The others were checked to exist, not run.
