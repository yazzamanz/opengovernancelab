# KOR connector

Package `kor` (issue #235). It reads Kommunalt rapporteringsregister: the reporting duties the state has put on kommuner and fylkeskommuner, and the legal basis each one states. By kommuneloven § 16-2 and KOR-forskriften (FOR-2019-11-18-1521) the state bodies report their duties to the register, and Brønnøysundregistrene keeps it.

```bash
python -m kor duties --out OUT
python core/ontology/lab/run_asserted.py OUT/kor_legal_links.jsonl gjeldende-lover.tar.bz2 LINKS gjeldende-sentrale-forskrifter.tar.bz2
```

The first command writes `kor_duties.jsonl`, `kor_legal_links.jsonl` and `kor.manifest.json`. The second is the resolver the project already has. Nothing is committed.

| | |
|---|---|
| Publisher | Brønnøysundregistrene |
| Address | `https://data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter` (one request, version 2 of the API). The names of the bodies come from Enhetsregisteret, at the address the register gives for each (about 14 requests) |
| Licence | NLOD 2.0, stated by Brønnøysundregistrene in its own entry for the register in Felles datakatalog |

**The licence is read in every run.** `licence.verified` is true only when that entry has Brønnøysundregistrene as its publisher, is about the register's address and states NLOD 2.0. If the entry says something else or cannot be read, the flag is false and the data is still written. The entry gives the address of the register's search page; the API is the one that page itself reads and offers for download. The names from Enhetsregisteret are names of public bodies. A body that register does not have (HTTP 404 or 410) keeps its number and gets no name, and the manifest lists it under `owners_not_found_in_enhetsregisteret`; any other error stops the run, and so does finding none of them.

## What to know about the data

- **A duty is a form or a data delivery, not a section of law.** Several can rest on one section.
- **The reference is free text,** read by the rules of the connector `oppgaveregisteret`. What was written is kept beside what was read.
- **The minutes are per submission.** The API's documentation does not name the unit; the register's own page writes "minutter" after the figures.
- **`submissions_per_year` is not one kind of figure.** Statistisk sentralbyrå mostly gives the sum for the country (357), Utdanningsdirektoratet gives what one kommune sends (1). Do not multiply it by the minutes, and do not add up the rows.
- **Some legal bases are old.** A law that is not in the packs is marked `not_in_current_pack` and never called repealed.
- No field that could name a person is read.

## What the register gave on 22 December 2026

79 duties from 14 bodies, 51 of them from Statistisk sentralbyrå, last approved between 4 March 2022 and 9 March 2026. They state 182 legal bases: 167 to a document in the packs, 81 of those to a section, and 15 to a document that is not in the packs. `docs/lab/2026-12-22-kor-register.md` sets them beside the project's drafts.
