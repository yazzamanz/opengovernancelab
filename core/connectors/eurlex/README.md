# EUR-Lex connector

Package `eurlex` (issue #577). It reads the EU acts that Norwegian law names, and the decisions of the EEA Joint Committee, from the Publications Office of the European Union.

```bash
python -m eurlex acts --wanted FILE --out data/derived/eurlex --cache .cache/eurlex [--before eu_acts.jsonl] [--most 6000]
python -m eurlex decisions --out data/derived/eurlex --cache .cache/eurlex [--before eea_decisions.jsonl] [--most 8000]
```

`acts` writes `eu_acts.jsonl` and `eu_acts.manifest.json`; `decisions` writes `eea_decisions.jsonl` and its manifest (`eea.py`). Nothing is committed.

## What is asked for

Two addresses, both on publications.europa.eu, one request at a time with half a second between: the SPARQL endpoint (60 acts in one question) and `/resource/celex/NUMBER`, which leads to a document's English page. A 429 or a 5xx is asked again after 10, 30 and 90 seconds, and then the run stops; a 403 stops it at once. eur-lex.europa.eu is only linked to.

`--wanted` is lines with a CELEX number, followed by `text` when the text is wanted too; or the rows of the build's table `eu_act_mention` as JSON. For those rows the text is wanted when a document carries the act out or a law names it; for the rest only the data are fetched. A number whose kind of act is not known (`32007*0069`, as some links have it) is listed in the manifest and not asked for: before 2015 a directive, a regulation and a decision could all have number 69.

The data on every act are asked for on every run. A text is asked for once: with `--before` it is kept unless `PARSER_VERSION` in `acts.py` is raised.

## What a record holds

| Field | What it is |
| --- | --- |
| `document_title`, `adopted`, `in_force_in_eu`, `end_of_validity`, `eea_relevance`, `eli` | the Publications Office's data; null where it has none, or where it says two things. `adopted` is the day in the act's own title when it has one. `eea_relevance` is also true when the title says "Text with EEA relevance" |
| `consolidated` | the newest consolidated version whose day has come |
| `text_read`, `layout` | whether the text was read, and from which of three layouts |
| `recitals`, `articles` | number, title, the headings an article stands under, and the text with its numbering, a line for each paragraph or point |
| `annexes` | headings only |
| `parts_not_read` | paragraphs of the main body that no rule placed |

An act without articles (some recommendations) has one entry with number, heading and title null. A "Sole Article" has number null and that title.

## What it does not do

- **It does not hold the act as it stands today.** The text is the act as first adopted. Later changes are in the consolidated version, which is linked and not read.
- **It does not say that an act applies in Norway.** `in_force_in_eu` is about the EU, and `eea_relevance` is the EU's own mark, not a decision by the EEA Joint Committee.
- **It leaves out** the citations ("Having regard to ..."), footnotes and their marks, tables of contents, the text of the annexes, and everything from "Done at" on, so nobody who signed is named. A formula that is an image becomes `[image not shown]`.
- **It has no text for every act.** Some have no English page (404), and only data are kept.

The layout `plain` (old pages, with no marks in the source) is read by rules on the words. There a title or a heading is this reader's finding, some footnote marks are left standing as "(3)", and scanning errors in the source are kept as they are.

The publisher allows reuse under Commission Decision 2011/833/EU (`licence_verified` true). Attribution: "© European Union. Kilde: Den europeiske unions publikasjonskontor (EUR-Lex)". Only the version in the Official Journal is authentic.
