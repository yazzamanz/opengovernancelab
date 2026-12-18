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
