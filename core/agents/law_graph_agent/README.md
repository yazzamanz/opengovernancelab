# law_graph_agent

Foundational Open Governance Lab agent (issue #1).

Reads Lovdata NLOD 2.0 XML-compatible HTML and emits a validated structural law graph. See `mission.md` and `law_graph_agent/schema.yaml`.

Supports real NLOD markup (`main.documentBody`, `article.legalArticle`, `article.legalP`) and the legacy synthetic fixture.

## Quick start

From the repository root (after `pip install -e ".[dev]"`):

```bash
python -m law_graph_agent core/agents/law_graph_agent/fixtures/nlod_hol_excerpt.xml --validate-only
python -m law_graph_agent core/agents/law_graph_agent/fixtures/hol_excerpt.html -o /tmp/hol_graph.json
python -m pytest core/agents/law_graph_agent/tests -q
```

For a Lovdata `.tar.bz2` pack, pass `--member` (required):

```bash
python -m law_graph_agent /path/to/gjeldende-lover.tar.bz2 --member nl/nl-20110624-030.xml --validate-only
python -m law_graph_agent /path/to/gjeldende-lover.tar.bz2 --pack-report
```

## Layout

| Path | Role |
| --- | --- |
| `mission.md` | Mission and hard guardrails |
| `law_graph_agent/schema.yaml` | Graph node/edge contract (packaged; single copy) |
| `law_graph_agent/` | Python package (parser, validator, CLI) |
| `fixtures/nlod_hol_excerpt.xml` | Real NLOD excerpt (*Helse- og omsorgstjenesteloven* kap. 1–3) |
| `fixtures/hol_excerpt.html` | Synthetic HTML fixture (legacy dual-path) |
| `tests/` | Deterministic unit + negative schema tests |

## How old the law data is

Lovdata rebuilds its public packs every night under the same file name. One day after the current pin, the
laws pack had 13 new and 38 changed files, and the regulations pack 33 new, 2 removed and 2 changed.

- **The pin is renewed by hand, not on a schedule.** It changes when someone updates the checksums below in a
  pull request. Until then every build reads the pinned packs, however old they are.
- **The date of a pack is read from the pack** (`law_graph_agent/packs.py`): the time of the newest file in
  it. For the pinned packs that is 16 December 2026 (laws) and 18 December 2026 (regulations). For the laws
  pack it agrees to the minute with `lastModified` in Lovdata's list at
  `https://api.lovdata.no/v1/publicData/list` on the day it was pinned.
- **Where the date goes:** `meta.pack_dates` in the combined graph, `laws_pack_date` and
  `regulations_pack_date` in the regulations export's manifest and in `site/data/impact.json`, and the
  footer of the page.

A change in the law after the pack date is not in any figure this project shows.

## CI — updating the NLOD pack pin

GitHub Actions (`.github/workflows/tests.yml`) pins the Lovdata packs with
exact SHA-256 digests (no cache `restore-keys`):

- Laws: `NLOD_PACK` / `NLOD_PACK_SHA256` (currently `433ebd31…`) for
  `gjeldende-lover.tar.bz2`.
- Regulations: `NLOD_FORSKRIFT_PACK` / `NLOD_FORSKRIFT_PACK_SHA256`
  (currently `22f34550…`) for `gjeldende-sentrale-forskrifter.tar.bz2`.

When Lovdata publishes a new pack and CI fails the checksum check:

1. Download the new pack and compute `sha256sum` of the archive.
2. Set the matching `*_SHA256` value in `.github/workflows/tests.yml`.
3. Re-run the corpus / pack-smoke tests locally (`NLOD_PACK=… NLOD_FORSKRIFT_PACK=… pytest -q`)
   and adjust any count floors that legitimately moved with the new corpus.
4. Commit the workflow pin (and any intentional expectation updates) together.
