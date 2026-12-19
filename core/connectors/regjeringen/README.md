# Regjeringen connector

Package `regjeringen` (issue #56). It reads the government's yearly report to Stortinget on requests (anmodningsvedtak) from regjeringen.no and writes one record for each request a ministry reports on.

```bash
python -m regjeringen requests 2026-2027 --out data/derived/regjeringen
```

The session is the one the report was presented in. The report of 2026-2027 is Meld. St. 4 (2026–2027). It lists every request from session 2025-2026, and older requests the ministries still report on. Each ministry's chapter repeats what the ministry writes in its budget proposition.

It writes `government_follow_up_{session}.jsonl` (about 2 MB) and `government_follow_up_{session}.manifest.json`. Nothing is committed.

| Source | What |
| --- | --- |
| `{front page of the report}?ch=1`, `?ch=2`, … | One page per chapter, read until the site answers that the page does not exist. 18 pages for the 2026-2027 report, with half a second between them. |

What the connector reads from a ministry's chapter:

- **The table at the top**: session, request number, keyword, and whether the ministry ends its reporting (`Ja`/`Nei`). This gives `reporting_ends`. The column heading is kept in `status_heading`, because the ministries word it differently (one writes "Følgt opp").
- **The text about each request**, under a heading such as "Vedtak nr. 81, 5. desember 2025": the request as the report quotes it (`request_text_in_report`) and what the ministry writes (`follow_up_text`). Only the quote that comes first is the request. A quote further down is a committee remark or a proposal the ministry cites, and stays in the ministry's text. One known limit follows from this: where Stortinget's request is an opening, a list and a closing sentence, and the report sets the list as plain text between two quotes, the closing sentence ends up in `follow_up_text` (request 1022 of 2025-2026). The status is not affected.

Row and text are put together by request number inside the chapter. The id is `regjeringen:follow_up:{report session}:{chapter}:{session}:{number}`, with `.{point}` when the row is one point of a request (`35-31` is point 31 of request 35).

**`reporting_ends` is the ministry's view.** Stortinget's control committee goes through the report afterwards and decides whether it agrees. That decision is not in this source.

What the report gets wrong is listed in the manifest and not corrected. For the 2026-2027 report, read on 19 December 2026:

- 971 rows in 16 ministries' tables: 533 where reporting goes on, 437 where the ministry ends it, 1 with an empty status.
- The report's own table 1.1 says 486 requests from 2025-2026, 272 of them still reported on. The ministries' tables hold 483 and 271. For every older session the two counts are the same.
- One row has no text. One row names a session that does not exist ("2022–2025"); the session of the section its text stands under is used. One text stands under another session's heading than its row gives. One request is reported by two ministries.

The run fails (`ok: false`, exit code 1) when no table row is read, when a row has a number or a status the reader does not know, or when an id occurs twice. Exit code 2 means a page could not be fetched and nothing was written.

**Only the 2026-2027 report is known to read cleanly.** The address of a report cannot be worked out from its year, so other reports are given with `--url` and `--name`. The report of 2025-2026 was tried: it fails the checks, because that year's chapters are laid out differently (one ministry has an extra column, one has no session headings, points are written "35 nr. 42").

## The consultation index (issue #73)

```bash
python -m regjeringen consultations --out data/derived/regjeringen
```

regjeringen.no offers the list of every ministry consultation (høring) since 2009 as one CSV file. The command fetches it in one request, from an address without parameters, and writes `consultations.jsonl` (6 MB), `consultations_summary.json` and `consultations.manifest.json`.

One record per consultation: `id` (`regjeringen:consultation:{page id}`, the number in the page's address), title, address, ministry, date sent, deadline, the length of the deadline, and the status.

Four things in the file are not what they look like:

- **The column `Dager` is not the number of days between the two dates.** In 4,336 of 5,083 rows it is one less; in 713 it is equal. The length of a deadline is computed here from the two dates (`deadline_length_days`), and `Dager` is kept as written (`days_as_written`). It matters: 441 consultations have exactly six weeks. Counted with `Dager`, 21.5 % would be under six weeks. Counted by the dates, 13.8 % are.
- **The ministry is the name the source gives today, for every year** (`ministry_as_named_today`). Digitaliserings- og forvaltningsdepartementet has rows from before it existed. It is not the ministry at the time.
- **The status is the source's own label, kept by hand** (`status_as_written`). 462 consultations sent three or more years ago are not marked finished.
- **22 rows have a deadline before the date sent, and one has both on the same day.** They get no length and no mark, and are counted.

The site serves the rows in a different order on every fetch, so the file's checksum changes while the rows are the same. The manifest also has `rows_sorted_sha256`, a checksum over the sorted rows, which changes only when a row does.

On 19 December 2026: 5,083 consultations from 16 ministries. Of the 5,060 with a usable deadline, the median is 78 days; 696 (13.8 %) are under six weeks and 2,654 (52.5 %) under twelve weeks. `consultations_summary.json` has the same per year, per ministry, and per ministry and year.

**`under_six_weeks` and `under_twelve_weeks` are deadline lengths, not findings.** The rules allow a shorter deadline for some matters, EEA matters among them, and the file does not say which matters those are.

Not covered: consultations by directorates and other agencies, consultations before 2009, and matters that were never sent on consultation.

## Consultation pages (issue #75)

```bash
python -m regjeringen consultation-pages --index data/derived/regjeringen/consultations.jsonl \
    --cache ~/ogl-cache/regjeringen --year 2025 --out data/derived/regjeringen
```

For each consultation in the index it reads the consultation's page and its list of responses, and writes `consultation_pages.jsonl` and `consultation_pages.manifest.json`.

**What is asked for, and how.** Two shapes of address and no others: the page (`…/id3048094/`) and its list of responses (`…/id3048094/?showSvar=true`, and `&page=2` and on when the list is longer than 100). The reader refuses any other address before it is sent: the site's robots.txt disallows the address of a single response and the filter parameters. One request at a time with three seconds between; every page is cached, so a rerun asks for nothing twice; when the site answers 429 the reader waits and tries again; a page that asks the client to prove it is a browser stops the run and is never read as a consultation. The manifest lists every address requested.

**The cache holds the pages as the site served them, names included. Keep it outside the repository.**

What a record holds:

- **The ministry's case reference**, kept together with the ministry (`ministry_case`). The number is unique inside one ministry only, so it is never used alone.
- **`result_links`**: what the ministry links to under "Høringsresultat" on the page: the regulation, law or proposition that came of the consultation, when the ministry has put it there.
- **`paper_links`**: the consultation letter and paper.
- **`invited_lines`**: how many bodies were invited to answer. A count, not a list.
- **`responses`**: how many responses the list holds in each sender category, in the source's own words ("Kommune", "Privatperson", "Bruker- og interesseorganisasjon", …), and the total the page states.

**What is not kept.** No name of a sender, no address of a response and no text of a response, in any record, manifest or log. A category is a count of responses, not of organisations, and the list of responses is not claimed to be complete.

A page whose layout the reader does not know is listed in the manifest and nothing is read from it; that fails the run.

On 19 December 2026, the 277 consultations sent in 2025: all 277 pages read in 894 requests (277 pages and 617 list pages), no wait asked for by the site, no unknown layout. 276 have a case reference. 272 have a list of responses, with 42,194 responses in all, and the number counted equals the number the page states on every one. 31,161 of the responses are from private persons, 19,749 of them to a single consultation. 80 pages have result links, 102 in all: 40 to a proposition, 31 to a law or regulation on lovdata.no, and 31 to other pages and documents.

It links nothing. The join to Stortinget's requests is in [`ogl_ontology.storting`](../../ontology/README.md).

Licence: regjeringen.no states terms of use for pictures and video only. A white paper is a document from a public authority, which åndsverkloven § 14 leaves without copyright; that is our reading of the law, not a statement from the source, so the manifest has `licence.verified` false. Attribution: "Kilde: regjeringen.no".

## What a proposition says about consultations (issue #76)

```bash
python -m regjeringen proposition-statements --cases data/derived/stortinget/stortinget_law_cases_2025-2026.jsonl \
    --cache ~/ogl-cache/regjeringen-propositions --out data/derived/regjeringen
```

For each proposition the law cases name, it reads the proposition chapter by chapter and keeps the paragraphs that say a proposal was sent on consultation, with the dates as written. It writes `proposition_consultation_statements.jsonl` and its manifest. `--case-id` and `--proposition-id` narrow the run.

**What is asked for.** Three shapes of address and no others: the resolver (`https://www.regjeringen.no/id/PRP…`, the address Stortinget's data gives), the proposition's page, and one chapter (`?ch=N`). One request at a time, three seconds apart, cached.

**What is read.** A sending with a full date beside it: "sendte 9. oktober 2024 på høring", "på høyring 13. januar 2023", "høringsnotat 2. februar 2023". The deadline is the date after the word "frist" in the same paragraph or at the start of the next.

**What is not read.**

- A sending with a year only ("i 2021") or no date.
- A plan to send something on consultation.
- A sentence that says a proposal has not been on consultation. It is counted, and gives no statement.

For the 70 propositions sampled for the test: 802 chapters read, 171 statements in 62 propositions, and 9 propositions with a sentence saying something was not consulted.

A statement is what the proposition says. It can name a consultation the proposal rests on, one it only refers to, or one that another body sent. Which page of the consultation index it means is a separate question; see `core/ontology/README.md`.
