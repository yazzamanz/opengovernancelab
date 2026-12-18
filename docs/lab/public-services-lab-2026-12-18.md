---
title: "Public services connector: lab runs, 18 December 2026"
type: lab
date: 2026-12-18
status: draft
source: lab runs, 18 Dec 2026
related:
  issues: [6, 9]
  prs: [21]
---

# Public services connector: lab runs, 18 December 2026

Purpose: test that the public service connector (`core/connectors/public_services/`)
is **correct**, **scalable** and **not tied to Norway**, by running it against
references it did not write itself.

Raw measurements are in [`results/`](results/). The runner is
`core/connectors/public_services/lab/run_lab.py`. All runs below were made with
connector version 0.3.0, after the QA review of pull request #21.

## Summary

| Question | Answer | Evidence |
| --- | --- | --- |
| Does it read Norway's catalogue completely? | Yes | 1,610 of 1,610 services and 1,448 of 1,448 linked records; an independent parser counts the same |
| Is the output repeatable? | Yes | Two live fetches gave byte-identical files |
| Does it work for another country? | Yes | All 29,551 served services in Finland's catalogue, same core, same record shape |
| Does it scale? | Up to about 1.5 million triples on this machine | 8,000 services in 63 s; memory is the limit (3.1 GB) |
| Does the data follow the standards? | No, and neither does the reference test data | Every rule break is listed with its cause; none is caused by the connector |

## 1. Norway: correctness and conformance

Source: Felles datakatalog SPARQL endpoint, fetched 15:05 UTC.

| Check | Result |
| --- | --- |
| Services read / services the endpoint reports | 1,610 / 1,610 |
| Linked records read / linked records the endpoint says it describes | 1,448 / 1,448 |
| Catalogue unchanged during the download | Yes |
| Triples, including linked records | 23,492 |
| Same counts from an independent parser (rdflib) | Yes: 23,492 triples, 1,610 services |
| Two live fetches byte-identical | Yes |
| Fetch and build time | 10.8 s |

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

### Legal links

The catalogue states 37 legal links, on 8 Brønnøysund services, all as
`cpsv:follows` pointing straight at a Lovdata URL.

| Measure | Value |
| --- | ---: |
| Links / distinct target URLs / distinct laws | 37 / 23 / 7 |
| Links whose law is in Lovdata's current-laws pack, with Lovdata's ELI | 23 |
| Links whose law is not in the pack | 14 (4 target URLs, 3 laws) |

The three laws not in the pack are `1970-01-16-1`, `1985-06-21-78` and
`1994-06-03-15`. The pack (sha256 `433ebd31…27ab4b`, dated 16 December 2026, 753
laws) holds laws in force, so these three are not in force according to it. The
connector flags them and gives them no ELI.

### Norwegian rules

CPSV-AP-NO SHACL 1.2.000, pinned by sha256 `4ea9b040…fa9172`: 2,002 results
(1,945 violations and 57 warnings). Cause for all of them: **source data**.

| Count | Severity | Rule broken | Why it is the source's |
| ---: | --- | --- | --- |
| 1,610 | Violation | Competent authority must be typed `cv:PublicOrganisation` | The catalogue types organisations as `rov:RegisteredOrganization` or `foaf:Agent` |
| 260 | Violation | A service must have a contact point | Missing in the source |
| 57 | Warning | A contact point should have e-mail, page or telephone | Empty contact points in the source |
| 38 | Violation | An organisation must have `dct:title` | The catalogue uses `foaf:name` and `rov:legalName` |
| 37 | Violation | `cpsv:follows` must point at a `cpsv:Rule` | Brønnøysund links 8 services straight to Lovdata URLs |

How this changed: the first version of the connector fetched only the service
records and gave 3,278 results. Fetching the linked records as well gives 2,002,
a net change of −1,276:

| Change | Results |
| --- | ---: |
| Contact points are now in the export, so their class can be checked | −1,371 |
| Organisation records are now in the export and lack `dct:title` | +38 |
| Contact point records are now in the export and some are empty (warnings) | +57 |

The 1,610 competent-authority results did not change: the organisation records
are in the export, but the catalogue does not type them as the rule requires.
(An earlier version of this report said 2,981 results had been caused by the
connector. That was wrong; the figure was 1,371.)

### EU rules

CPSV-AP 3.2.0 SHACL (commit `e5b6f06`): 2,426 violations, all **source data**.
Three groups are the same as above (1,610, 38, 37). The fourth is 741 contact
pages not typed `foaf:Document`. For these the connector asked the endpoint
about all 158 distinct addresses: 156 are not described at all, and 2 are
described as something else (another publisher uses the same address for a
vCard organisation), so fetching them would not satisfy the rule.

## 2. Scale: Digdir's own test sets

Source: `Informasjonsforvaltning/fdk-testdata` (commit `95c5deb`), read through
the generic file source. Each run in its own process. Machine: 2 CPUs, 7 GB RAM.

| Test set | File | Services | Triples | Parse (rdflib) | Our pipeline | Per service | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 0.2 MB | 20 | 3,763 | 0.1 s | 0.02 s | 1.1 ms | 39 MB |
| 500 | 2.2 MB | 200 | 37,490 | 1.0 s | 0.24 s | 1.2 ms | 124 MB |
| 5000 | 20.8 MB | 2,000 | 368,288 | 10.6 s | 3.9 s | 1.9 ms | 870 MB |
| 20000 | 83.7 MB | 8,000 | 1,474,811 | 44.0 s | 19.0 s | 2.4 ms | 3,071 MB |

The number in a set's name is not its number of services.

Reading:

- **Time grows a little faster than size.** From the 5000 set to the 20000 set,
  triples grow 4.0 times and pipeline time 4.9 times (sorting is part of it).
- **All four sets pass the hard checks,** with no duplicate ids.
- **Memory is the limit,** at about 2.1 kB per triple, most of it the RDF parser.
  On this machine the ceiling is roughly 3 million triples. The connector now
  refuses a source above `--max-triples` (default 5 million) before writing anything.

Digdir's 500 test set also breaks the Norwegian rules: 6,585 results on 37,490
triples (6,085 violations and 500 warnings; for example 2,034 time values with
the wrong datatype). A rule file that its own reference data does not pass
cannot be used as a plain pass/fail gate. The connector therefore gates on
cause: it fails only on rule breaks that the connector itself causes.

## 3. Finland: is the core universal?

Source: Suomi.fi Finnish Service Catalogue (PTV), open JSON API v11, the whole
catalogue, fetched 14:57 to 15:27 UTC with the listing pinned to 14:57:03. PTV
is not RDF, so `sources/ptv.py` maps each service to CPSV-AP triples and the
unchanged core does the rest.

| Check | Result |
| --- | --- |
| Services listed by the API | 29,552 |
| Listed but not served (the API answers 404) | 1, named in the manifest |
| Modified after the pin, so left out | 0 |
| Services read / expected | 29,551 / 29,551 |
| Triples | 543,156 |
| Same counts from an independent parser (rdflib) | Yes |
| Hard checks | Pass |
| Fetch time (about 300 API calls) / build and write | 30 min / 19 s |
| Peak memory | 2,877 MB |

No call needed a retry in this run, so the retry path is proven by the tests
(HTTP 429 and 5xx, timeouts, connection errors, non-JSON answers), not by the run.

| Field | Finland (of 29,551) | Norway (of 1,610) |
| --- | ---: | ---: |
| Target group | 29,551 (100%) | 0 |
| Area covered | 29,551 (100%) | 0 |
| Thematic area | 29,551 (100%) | 0 |
| Classification terms | 29,523 (99.9%) | 0 |
| Legal link | 3,731 (12.6%) | 8 (0.5%) |
| Life event | 2,844 (9.6%) | 0 |
| Built from a shared national template | 11,592 (39.2%) | not available |

Most used target groups: Citizens 27,179; Businesses and NGOs 9,039; Children
and families 6,786; Young people 5,221. Most used life events: Losing a job
668; Falling seriously ill 512; Having a child 438.

**EU rules** on a 1,000-service sample: 1,000 results, one group. The competent
authority is not typed `cv:PublicOrganisation`. Because this export is our own
mapping, the cause is the connector. It is recorded as an accepted mapping
choice with its reason: PTV also lists companies and associations as
responsible organisations, so the connector does not call them public
organisations.

What this shows for the Norwegian trial: the record shape already holds the
fields needed to match services to population groups. Finland fills them;
Norway's catalogue leaves them empty. The gap is in the Norwegian data, not in
the model. The Finnish shared templates are the same idea as issue #9
(canonical municipal service types).

## 4. Defects found by lab runs and review

| # | Defect | Found by | Fix |
| --- | --- | --- | --- |
| 1 | Only service records were fetched, not the records they link to | Norwegian SHACL rules | Linked records are fetched, and the run fails if fewer arrive than the endpoint describes |
| 2 | Unusual line-break characters in a description split one triple over two lines | Snapshot self-check | All control and line-break characters are escaped |
| 3 | Services owned through `cv:ownedBy`, and events that point at their services, were not read | Digdir test set | Both are read; events are found from either side |
| 4 | An id listed by PTV but not served made the count check fail with no explanation | Full Finnish run | Each missing id is asked for again and reported |
| 5 | Finnish life events and the country node lacked types and identifiers the EU rules require | EU SHACL rules | Mapping fixed |
| 6 | No retries: one failed call stopped a 30-minute run | QA review | Retries with back-off on every call |
| 7 | A catalogue that changed during the download did not fail the run | QA review | It fails the run |
| 8 | PTV paging could drift during the download | QA review | Listing pinned with `dateBefore` |
| 9 | Link ids depended on list position; the source predicate had been dropped | QA review | Ids are hashes; `predicate` restored |
| 10 | Blank-node labels differing only in punctuation could merge | QA review | Labels are hashed |
| 11 | No size limit on an in-memory run | QA review | `--max-triples` guard |

## 5. Limits

- **Memory.** Everything is held in memory. That is enough for national
  catalogues of the sizes tested, and not enough beyond about 3 million triples
  on a 7 GB machine. The Finnish run keeps all source JSON in memory (2.9 GB);
  converting each batch as it arrives would remove most of that. Not done here.
- **Catalogue licences are recorded as CC0-1.0, still unverified.** Checked
  on 18 December 2026. Digdir's dataset
  [Tjenestebeskrivelser på data.norge.no](https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013)
  says Creative Commons CC0 1.0 Universal, with `dct:license`
  `http://publications.europa.eu/resource/authority/licence/CC0`. The parent
  dataset [Felles datakatalog](https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787)
  says Lisens: Ikke oppgitt. PTV's
  [avoindata.fi page](https://avoindata.fi/data/en/dataset/palvelutietovaranto)
  is a CC0 waiver, and the PTV terms of use dated 3.9.2026, section 7, say the
  published data is given for reuse under a CC0 licence. Records keep
  `licence_verified: false`. Written confirmation is requested from Digdir and
  DVV. The 18 December lab result files below were updated only in that licence
  field; their output checksums are still from the fetch that day.
- **The Finnish mapping is a first draft.** Nobody who maintains PTV has
  reviewed it. Municipality, region and law nodes use placeholder names
  (`urn:ogl:fi:...`), not official identifiers.
- **PTV v11.** PTV has published v12 as a beta that needs an API key.
- **SHACL is slow on large data.** The EU check for Finland ran on a
  1,000-service sample, not on all 29,551.
- **Two countries are not "universal".** Norway is a pass-through RDF source and
  Finland a mapped JSON source, so both kinds are covered once each. A third
  country that publishes CPSV-AP natively (for example Flanders) would be the
  next useful test.
- **`fdk-testdata` has no licence file,** so its files are read at lab time and
  not copied into this repository.

## 6. International references

Repositories and catalogues found on 18 December 2026 that structure public
services and can be tested against or aligned to.

| Reference | What it offers | Use for OGL |
| --- | --- | --- |
| `SEMICeu/CPSV-AP` (EU) | The EU vocabulary for public services, with SHACL rules; release 3.2.0 | The common model. Used in these lab runs |
| `Informasjonsforvaltning/cpsv-ap-no` (Norway) | Norwegian profile, SHACL rules, 43 examples | Norwegian conformance. Used in these lab runs |
| `Informasjonsforvaltning/fdk-testdata` (Norway) | Service and event test sets up to 1.5 million triples | Scale tests. Used in these lab runs |
| Suomi.fi Finnish Service Catalogue (Finland) | About 29,500 services with target groups, life events, areas and shared templates; open API | Second country; model for target groups and templates. Used in these lab runs |
| `lblod/app-lpdc-digitaal-loket` and IPDC (Flanders) | Local and inter-government service catalogue as linked data, with shared "concept" templates that municipalities instantiate | Candidate third country; same template idea as issue #9 |
| `Informatievlaanderen/OSLO-shacl-validator-service` (Flanders) | Validator service for the Flemish OSLO profiles | Reference for running SHACL as a service |
| `SEMICeu/cpsv-ap_harvester` (EU) | Reference harvester for CPSV-AP descriptions | Comparison for our harvesting |
| `openreferral/specification` (US, UK) | Human Services Data Specification: JSON schema for health and social services, CC BY-SA | Candidate source format outside Europe |
| Local Government Services List, esd-standards (UK) | Numbered list of council services, linked to life events, needs, powers and duties; Open Government Licence | Model for issue #9 and for linking services to legal duties |
| `openfisca/openfisca-core`, `PolicyEngine/policyengine-us`, `govzeroaotearoa/openfisca-aotearoa` | Eligibility rules written as code; AGPL for OpenFisca | Later: eligibility rules per service, for matching to population groups |
| schema.org `GovernmentService` | Web vocabulary for government services | Export format for the open web, if wanted |

Not verified in the lab: everything in this table except the four rows marked
"Used in these lab runs". The others were checked to exist, not run.
