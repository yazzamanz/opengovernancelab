# Domstol connector

Package `domstol` (issue #153). It reads what Høyesterett itself says of its decisions on domstol.no: the title, the summary, the sections the case was about, and the key paragraphs.

```bash
python -m domstol decisions --out data/derived/domstol --cache .cache/domstol [--before court_decisions.jsonl] [--most 400]
```

It reads the site's sitemap and then the page of each decision from 1 November 2021 on, one at a time with three seconds between, the full bench first. A decision read before is not asked for again unless the sitemap says the page has changed. It writes `court_decisions.jsonl` and `court_decisions.manifest.json`. Nothing is committed.

## What a record holds

| Field | What it is |
| --- | --- |
| `number`, `kind`, `published` | the court's number (HR-2026-2500-A), its word for the decision (Dom, Kjennelse, Beslutning) and the day |
| `document_title`, `summary` | the court's own title and summary, word for word |
| `area` | the line "Rettsområde", which most often ends in the sections the case was about |
| `key_paragraphs` | the line "Nøkkelavsnitt" |
| `paragraphs_dropped` | how many paragraphs or lines were left out, because they seem to name a person or the reader does not know them. The line with the parties, the judges and the links are no part of the summary and are not counted |
| `passages` | the title, the area and the paragraphs with a "§", for the build's citation reader |

## What it does not do

- **It names no person.** The lines with the parties, their counsel and the judges are dropped on reading. A paragraph with what looks like a full name, or a judge's name, is dropped and counted. The test is by capital letters and a list of words that bodies and places have, so it can drop too much; it cannot promise to catch a single surname.
- **It reads nothing from before 1 November 2021.** From that day the court takes the names of private persons out of every decision before it is published. Older civil decisions can hold them.
- **It does not read the decision itself.** The text is a PDF under `/globalassets`, which robots.txt disallows. The page links to it.
- **It does not read other courts.** The courts of appeal and the district courts publish on lovdata.no, which this project never asks for pages.
- **It does not decide which section is cited.** The build does (`ogl_publish.steps.legalsources`, with `ogl_publish.citedin`).

No licence is stated for the pages (`licence_verified` false). Attribution: "Kilde: Høyesterett, domstol.no.".
