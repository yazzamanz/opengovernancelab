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

## The notes under a section (issue #72, first part)

In the current-laws pack a section that has been changed ends with a note from Lovdata, such as "Endra ved lover 9 juni 2006 nr. 17, 29 juni 2007 nr. 92 (ikr. 1 juli 2007 iflg. res. 29 juni 2007 nr. 757)". Each act in it is a link.

```bash
python -m law_graph_agent.section_notes --laws gjeldende-lover.tar.bz2 --out /tmp/notes
```

It writes `section_notes.jsonl` (one record per note, 17 MB), `section_amendment_links.jsonl` (31 MB) and `section_notes.manifest.json`. Nothing is committed.

- **Every act in a note gets a role, read from the words in front of it.** `amending_act`: the note says the part was changed, added or repealed by ("ved", "med") this act. `changed_the_amending_act`: "som endret ved lov X", or "endret ved lov X" inside a parenthesis, where X changed the amending act and not the section. `commencement`: "iflg. lov X" inside a parenthesis. `reference`: after "se", "sjå" or "jf.". `corresponds_to`: after "Svarer til". `not_read`: anything else. In a list, an act after a comma, "og", a closed parenthesis or acts written without a link has the role of the act before it. "Som endret ved lov X" in the singular is about X alone, and the act after it goes on with the role the list had; "som endret ved lover X, Y og Z" covers the acts up to and with the one after "og", and then the list goes on as before. Lovdata often puts the word "lov" or "lover" inside the link, so it is read together with the words in front.
- **A link `HAR_ENDRINGSLOV` goes from the part of the law to each `amending_act`, and to no other.** It is Lovdata's statement. Whether the note says "endret", "tilføyd" or "opphevet" is kept in its own words (`note_starts`, `evidence`), not in a field. Every act stays in the note's record with its role.
- **The part is looked up in the graph of the same file.** A note under a section gives a link from that section's node; a note under the document gives one from the law. A note under a chapter gives no link, because chapters are not matched to graph nodes; it is still a record.
- **A link to a regulation in a note is a commencement order,** not an amending act, and gives no link. `HIST/` links are earlier versions and get no target. A link to a section of another law is a reference and gives no link.
- A note under an element the reader does not know fails the run.

On the pinned pack: 15,177 notes in 580 laws (the nynorsk file of the Constitution is left out, as in the combined graph), 55,383 links in them (34,136 to laws, 21,183 to regulations, 36 to earlier versions, 28 to other things), and 33,919 of the links to laws name a whole act: 32,236 as amending act, 1,270 as an act that changed the amending act, 24 on commencement, 23 as a reference, 23 after "Svarer til", and 343 whose role was not read. That gives 30,888 amendment links from 13,940 parts of laws to 3,082 acts. Of the 28,886 sections of laws in the graph, 13,940 have at least one.

**Not claimed:** that the list of acts under a section is complete back in time, or who wrote a change.

## How old the law data is

Lovdata rebuilds its public packs every night under the same file name. One day after the pin of 16 and 18 December 2026, the
laws pack had 13 new and 38 changed files, and the regulations pack 33 new, 2 removed and 2 changed.

- **The pin is renewed by hand, not on a schedule.** It changes when someone updates the checksums below in a
  pull request. Until then every build reads the pinned packs, however old they are.
- **The date of a pack is read from the pack** (`law_graph_agent/packs.py`): the time of the newest file in
  it. For the pinned packs that is 22 December 2026 for both. For the laws
  pack it agrees to the minute with `lastModified` in Lovdata's list at
  `https://api.lovdata.no/v1/publicData/list` on the day it was pinned.
- **Where the date goes:** `meta.pack_dates` in the combined graph, `laws_pack_date` and
  `regulations_pack_date` in the regulations export's manifest and in `site/data/impact.json`, and the
  footer of the page.

A change in the law after the pack date is not in any figure this project shows.

## CI — updating the NLOD pack pin

GitHub Actions (`.github/workflows/tests.yml`) pins the Lovdata packs with
exact SHA-256 digests (no cache `restore-keys`):

- Laws: `NLOD_PACK` / `NLOD_PACK_SHA256` (currently `2668bc57…`) for
  `gjeldende-lover.tar.bz2`.
- Regulations: `NLOD_FORSKRIFT_PACK` / `NLOD_FORSKRIFT_PACK_SHA256`
  (currently `621e94d7…`) for `gjeldende-sentrale-forskrifter.tar.bz2`.

Lovdata serves only its newest packs. The pinned ones are read from GitHub's cache, or else from the release
`test-packs` of this repository, where the workflow keeps each pinned edition (`scripts/test_packs.sh`), so a new
pack from Lovdata does not stop the tests. To move the tests to a newer pack:

1. Download the new pack and compute `sha256sum` of the archive.
2. Set the matching `*_SHA256` value in `.github/workflows/tests.yml`.
3. Re-run the corpus / pack-smoke tests locally (`NLOD_PACK=… NLOD_FORSKRIFT_PACK=… pytest -q`)
   and adjust any count floors that legitimately moved with the new corpus.
4. Commit the workflow pin (and any intentional expectation updates) together.
