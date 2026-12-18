---
title: "OGL ontology layer: mapping catalog services to the law graph (Lag 1)"
type: design
date: 2026-12-18
status: draft
source: voice discussion 18 Dec 2026
related:
  issues: [3, 4, 6, 8, 9, 19, 23]
  prs: [21, 22, 26]
depends_on: "PR #21 final field set; PR #26 regulations pack basedOn"
sources:
  - id: cpsv-ap-320
    title: CPSV-AP 3.2.0
    url: https://semiceu.github.io/CPSV-AP/releases/3.2.0/
    kind: government
    note: SEMIC / EU
  - id: cpsv-ap-no
    title: CPSV-AP-NO v1.2.0
    url: https://data.norge.no/specification/cpsv-ap-no
    kind: government
    note: Digdir
  - id: pr-21
    title: "PR #21 public service catalogue connector"
    url: https://github.com/yazzamanz/opengovernancelab/pull/21
    kind: owner
  - id: pr-2
    title: "PR #2 law_graph_agent as merged (408e2be)"
    url: https://github.com/yazzamanz/opengovernancelab/commit/408e2bef0ee4a784648f1f9742badcc54a441294
    kind: owner
  - id: pr-26
    title: "PR #26 Phase 1B regulations pack"
    url: https://github.com/yazzamanz/opengovernancelab/pull/26
    kind: owner
  - id: issue-3
    title: "Issue #3 data contract"
    url: https://github.com/yazzamanz/opengovernancelab/issues/3
    kind: owner
  - id: lovdata-forskrifter
    title: Lovdata gjeldende sentrale forskrifter
    url: https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2
    kind: government
    note: "sha256 22f345502a85624f18e8dabf0cbb93cbdabaf7747119fa8046623480967cae04"
---

# OGL ontology layer: mapping catalog services to the law graph (Lag 1)

Status: design draft, 18 Dec 2026. Design only. No field mappings are hard-coded until PR #21 passes QA.
Sources read: PR #21 (`core/connectors/public_services/`, `data/derived/services/*`), PR #2 as merged on main (408e2be, law_graph_agent schema 1.2.0), the draft CONTRACT.md tracked by issue #3, QA gold set `gold_services.json`, and the Lovdata packs. Phase 1B is PR #26. The regulations figures below are a recount of `gjeldende-sentrale-forskrifter.tar.bz2` at sha256 `22f345502a85624f18e8dabf0cbb93cbdabaf7747119fa8046623480967cae04`, the pack that PR pins. Labelled sources are listed at the end.

## 1. What this layer does

It connects Lag 3 (public services) to Lag 1 (laws and regulations). It answers "which law or regulation does this service rest on, and how do we know?" It is a separate layer in `core/ontology/`. It reads the law graph and never changes `law_graph_agent`, which stays structure-only. It is a map: every suggested link is visible, scored and open to challenge by a human reviewer.

## 2. Target model

- **Nodes.** Service: the source URI is the stable key (draft CONTRACT §2). PR #21's `service:{source}:{identifier}` is provisional. Law: `law:{lov_id}` plus canonical ELI `https://lovdata.no/eli/lov/YYYY/MM/DD/N`. Section: `section:{lov_id}:{source_anchor}`, looked up by `(lov_id, number)`, never invented. Regulation: `forskrift:{forskrift_id}` plus `https://lovdata.no/eli/forskrift/YYYY/MM/DD/N` (draft contract). Unresolved target: `legalref:{normalised citation}`.
- **Link type.** `HAR_LOVHJEMMEL` (service to law, section or regulation), the cross-layer type proposed in draft CONTRACT §4.
- **RDF projection.** CPSV-AP 3.2.0 and CPSV-AP-NO 1.2.0: `cpsv:follows` from a service to a rule, `cpsv:implements` from that rule to an `eli:LegalResource`, and `cv:hasLegalResource` from the service itself to a Legal Resource. ELI for legal resources. Inferred links go in a named graph with PROV-O (`prov:wasDerivedFrom`, `prov:wasGeneratedBy`), so they can never be mistaken for source triples.
- **Link record (abstract).** `id`, `from` (service), `to` (target node), `target_eli`, `target_granularity` (`law`/`section`/`forskrift`), `link_class` (`asserted`/`inferred`), `method`, `confidence`, `evidence` (chain steps, each with its source), `review_status` (`unreviewed`/`accepted`/`rejected`), `target_status` (`current`/`not_in_current_pack`/`repealed`/`unresolved`), and the CONTRACT §5 provenance fields including licence.

## 3. Asserted and inferred links stay separate

- **Asserted**: stated by the catalogue. For Norway that is the 37 FDK `cpsv:follows` links on 8 Brreg services, all `direct_url` pattern. `method: source_asserted`, no confidence score. The layer only resolves the target. It never edits or drops an asserted link, even when the target is repealed.
- **Inferred**: suggested by OGL. `method` is one of `rule` (chain through regulations), `text_match` or `model_suggested`, with `confidence` 0-1 and `review_status: unreviewed`.
- Separate files or named graphs, separate evaluation. An inferred link that repeats an asserted one is kept as corroboration and flagged, never merged into it.

## 4. Using basedOn and HJEMLER chains

Recounted on that pack (5,276 documents, 22,491 `basedOn` hrefs inside `dd.basedOn`). After stripping a section (`/§…`) and a `/ledd`, `/setning`, `/bokstav` or `/nummer` tail, 18,751 hrefs are `lov/…` and 3,740 are `forskrift/…`. Of the law hrefs, 18,342 carry a document number and 409 do not (for example `lov/1814-05-17/§75`, the Constitution, and `lov/1967-02-10/§28`). Of the regulation hrefs, 3,389 name a regulation in this pack, 350 name one that is not, and 1 has a date and no document number. 19,674 hrefs contain `§`.

A regulation reaches a law only through other regulations when it has no direct `lov/` href, it has at least one in-pack `forskrift/` href, and the shortest path along those in-pack links reaches a regulation that does have a direct `lov/` href. Depth is the number of regulation steps. That is 11 regulations, all at depth 1. Nine further regulations have only in-pack regulation links and never reach a law. The earlier figures 410 and 1,642 (depths 1,036 / 563 / 41 / 2) do not match this count and are withdrawn.

```bash
python3 - << 'PY'
# Pack sha256 22f345502a85624f18e8dabf0cbb93cbdabaf7747119fa8046623480967cae04
import tarfile, re
from collections import deque
DOC = re.compile(r"(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?", re.I)
REF = re.compile(r'<dd class="refid">\s*(forskrift/\d{4}-\d{2}-\d{2}-\d+)')
BASED = re.compile(r'<dd class="basedOn">(.*?)</dd>', re.S)
HREF = re.compile(r'href="([^"]+)"')
TAIL = re.compile(r"/(?:ledd|setning|bokstav|nummer)/[^/\s]*", re.I)
tf = tarfile.open("gjeldende-sentrale-forskrifter.tar.bz2", "r:bz2")
docs = {}
for name in tf.getnames():
    if not name.endswith(".xml"):
        continue
    text = tf.extractfile(name).read().decode("utf-8", "replace")
    ref = REF.search(text)
    if not ref:
        continue
    block = BASED.search(text)
    docs[ref.group(1)] = HREF.findall(block.group(1)) if block else []

def norm(href):
    href = TAIL.sub("", href.strip()).split("#", 1)[0]
    return re.sub(r"/§.*$", "", href).rstrip("/.")

pack, edges, direct = set(docs), {}, {}
for doc, hrefs in docs.items():
    edges[doc], direct[doc] = set(), False
    for href in hrefs:
        match = DOC.search(norm(href))
        if not match:
            continue
        kind, num = match.group(1).lower(), match.group(3)
        ident = f"{kind}/{match.group(2)}" + (f"-{num}" if num else "")
        if kind == "lov":
            direct[doc] = True
        elif num and ident in pack:
            edges[doc].add(ident)
reached = {}
for doc in docs:
    if direct[doc] or not edges[doc]:
        continue
    seen, queue = {doc}, deque((item, 1) for item in edges[doc])
    while queue:
        node, depth = queue.popleft()
        if node in seen:
            continue
        seen.add(node)
        if node in docs and direct.get(node):
            reached[doc] = depth
            break
        if node in docs:
            queue.extend((item, depth + 1) for item in edges[node])
print(len(reached), sorted(set(reached.values())))
PY
```

Proposed paths, in order of strength:

1. **Service states a regulation** (for example its text names a forskrift): service → regulation → `basedOn` → law or section. Where a regulation is based on another regulation, follow the chain to the law, with a depth cap and cycle guard.
2. **Service states a law section**: check whether regulations are based on that same section (`basedOn` target = section). This gives "which regulations implement this basis" as context, not as a new legal claim.
3. **Service states nothing legal** (1,602 of 1,610): candidate generation belongs to #8 (text and model suggestions). This layer only supplies the regulation chain and the resolver to #8. It does not duplicate #8's generator.

A rough text scan of the PR #21 service records: 26 services mention "forskrift", 35 mention a law name, and 57 unlinked services mention some legal term. So path 1 is real but small for the state catalogue. The bigger use is municipal services (#9), where statutory duties often sit in regulations.

`law_graph_agent` records 514 edges across 109 laws (P 0.95, R 0.87) for "hjemmel i" clauses inside statutes. Those in-law clauses are not the Vedlegg A `HJEMLER` edge, which runs from a regulation to the law it rests on. They are supporting evidence only, and they are not a substitute for a regulation's `basedOn` link.

## 5. Time and repealed targets

- 14 of the 37 asserted links point to laws missing from the current-laws pack (`lov/1970-01-16-1`, `lov/1985-06-21-78`, `lov/1994-06-03-15`), and QA's gold set marks them "repealed/superseded". Keep them, with `target_status: not_in_current_pack`. Only call a target `repealed` when a source says so (an OPPHEVER edge or Lovtidend).
- Every link carries `valid_from`/`valid_to` only from sources, otherwise null. Until Phase 1C (Lovtidend 2001-2026) lands, links are valid for the snapshot date only, and the snapshot date is recorded.
- The charter goal "flag services when a law changes" needs Phase 1C amendment history. Design the flag as a query over links plus ENDRER/OPPHEVER, and do not build it before 1C.

## 6. Evaluation plan

- **Gold set.** Start from QA's `gold_services.json` (130 services: 8 authoritative follows, 32 positive text citations, 14 uncertain, 76 hard negatives). Extend it with at least 30 services whose basis runs through a regulation, hand-checked with the evidence URL. Keep #8's planned `service_legal_gold.csv` (at least 100 services) as the same gold set, not a second one.
- **Report precision AND recall**, separately for asserted resolution and for inferred links, and per path (direct law, via regulation, via regulation chain). Report coverage: the share of 1,610 services with at least one link, asserted and inferred shown apart.
- **Checks.** All 37 asserted links resolve to a canonical ELI or are flagged. The 8 Brreg services are recovered. Hard negatives produce no high-confidence inferred links. Recall tests are never deleted or weakened to make a gate pass.
- **Human in the loop.** Nothing inferred is shown as fact. Review decisions are stored with reviewer and date, so they can be challenged.

## 7. What can be designed now, and what waits for #21

**Abstract now:** the link record above, the asserted/inferred split, the chain rules, the target-status vocabulary, the gold-set plan, the resolver interface (any Lovdata URL or ELI to law/section/regulation node, from #4).

**Waits for #21 to pass QA:** exact input field names. QA requires `predicate` = `http://purl.org/vocab/cpsv#follows` restored, `target_eli`, link ID = hash(service_id, target_url), a flag for non-current targets, per-source licence and per-output sha256. Also the final service ID form (#3) and whether `fdk_legal_links.jsonl` stays in git. No code reads PR #21 field names before then.

## 8. Dependencies on Phase 1B (exact artifacts needed)

1. A regulations node file: one node per forskrift with `id` (`forskrift:{id}`), `forskrift_id`/dokid (`sf-...`, `del-...`, `ins-...`, `stv-...`), canonical `eli`, `title`, `titleShort`, `valid_from`/`valid_to` (null if unknown).
2. A `basedOn` edge file: `from` (forskrift), `to` (resolved law, section or forskrift node, or `legalref:`), `target_eli`, `target_section_number`, raw `href`, and resolution status. All 22,491 links present, including the 409 law hrefs with no document number and the targets missing from the packs.
3. Target status for laws and regulations not in the current packs (absent vs repealed), or an explicit "unknown".
4. Stable ID conventions agreed with #3/#4, so regulation and law IDs match between tracks.
5. The pyshacl gate extended (or extensible, with #19) to cross-layer links: required provenance, canonical ELI, `link_class`, and `review_status`.
6. A manifest with pack version, sha256 and licence (NLOD 2.0) for reproducibility.

## 9. Open questions

- Should `HAR_LOVHJEMMEL` point to a regulation directly, or only to laws with the regulation kept as evidence? (Proposal: allow both, with `target_granularity`.)
- Should a chain through several regulations lower confidence, and by how much? Decide from gold-set measurements.
- Who reviews inferred links, and where are review decisions stored?
- Finland (PTV) uses placeholder law identifiers (`urn:ogl:fi:...`). Is the layer Norway-only for now?
- Final OGL-CORE namespace (draft contract uses a placeholder `https://w3id.org/ogl/core#`).

## Sources

- [CPSV-AP 3.2.0 (SEMIC)](https://semiceu.github.io/CPSV-AP/releases/3.2.0/) — government
- [CPSV-AP-NO v1.2.0 (Digdir)](https://data.norge.no/specification/cpsv-ap-no) — government
- [PR #21 public service catalogue connector](https://github.com/yazzamanz/opengovernancelab/pull/21) — owner
- [PR #2 law_graph_agent as merged](https://github.com/yazzamanz/opengovernancelab/commit/408e2bef0ee4a784648f1f9742badcc54a441294) — owner
- [PR #26 Phase 1B regulations pack](https://github.com/yazzamanz/opengovernancelab/pull/26) — owner
- [Issue #3 data contract](https://github.com/yazzamanz/opengovernancelab/issues/3) — owner
- [Lovdata gjeldende sentrale forskrifter](https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2) — government. sha256 `22f345502a85624f18e8dabf0cbb93cbdabaf7747119fa8046623480967cae04`
