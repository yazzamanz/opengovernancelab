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

## The weekly read: which consultations state what came of them (issue #121)

```bash
python -m regjeringen consultation-results --state previous/consultation_results.jsonl --out out --since-year 2022
```

This is the small, repeated read behind "from consultation to vote". It finds the consultations whose page names the proposition, law or regulation that came of them, without reading every page every week.

**How it chooses.** It fetches the index (one request) and reads the page of a consultation only when the index marks it `Ferdigbehandlet` and it was sent in `--since-year` or later. In the 277 consultations sent in 2025, all read on 19 December 2026, every one of the 80 pages that stated a result had that status, and none of the 157 marked `Under behandling` stated one. That is one year's pages, not a rule of the site: a ministry that states a result and leaves the status alone is not found.

- A page that states a result is not read again.
- A page that states none is read again after `--reread-days` (180), until five years have gone since the consultation was sent. The section is filled in by hand, and often later.
- At most `--budget` pages in one run (150), newest first, then those read longest ago. The manifest says how many are left.

**What is asked for.** The index file and the consultation's own page (`…/id3048094/`). Never a list of responses, never an address with a parameter; `pages.allowed_page` refuses them before they are sent. regjeringen.no's robots.txt, read on 20 December 2026, disallows neither shape. One request at a time, three seconds apart, with the same back-off and the same stop at a challenge page as the other readers.

**What is kept.** `consultation_results.jsonl`: per page read, the title, the ministry, the links under "Høringsresultat", the day it was read and how many times. `--state` is that file from the run before. No fetched page is kept after the run, and since no list of responses is fetched, no name of anyone who answered is fetched either. The bodies invited to answer stand on the page; they are not read into the record.

**Where it runs.** The workflow `.github/workflows/consultation-links.yml` runs it on Sundays, then `core/ontology/lab/run_consultation_links.py` on its file, and keeps both files on the release `consultation-links` of the repository (data, not a version of the code). Nothing is committed. The first fill is about 760 pages; started by hand with `budget` 800 it takes about 40 minutes. After that a week is the index and a handful of pages. A run that stops at a challenge page keeps what it read and fails, so it is seen. GitHub turns off a scheduled workflow after 60 days without activity in the repository.

On 20 December 2026, a run with `--budget 30`: 758 finished consultations sent since 2022, the 30 newest read in 31 requests, 25 state a result, 31 links: 17 to a regulation, 7 to a proposition, 4 to another page on regjeringen.no, and 3 to files.

**A page without a stated result says nothing about what became of the consultation.**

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

## The newest consultations, from the RSS feed (issue #121)

```bash
python -m regjeringen consultation-feed --out data/derived/regjeringen
```

One request to `robots.txt`, and then at most one to the feed regjeringen.no offers for consultations. It writes `consultation_feed.jsonl`, one `ministry_consultation` per item: `id` (the same id as in the full list), `page_id`, `url`, `title`, `summary` and `published`.

- **100 newest only, and no deadline.** The deadline is on the consultation's page, which refuses programs. It is not read, and no way around the refusal is tried.
- **The address of the feed is close to what robots.txt asks programs to leave alone.** The feed's parameter is `documentType`; robots.txt names `documenttype`. The owner said yes to the feed on 22 December 2026, and the project manager decided on 23 December that robots.txt is read first and that this difference in case counts as a disallow. So the feed is asked for only when robots.txt answers 200 and no rule matches the address, without regard to case. An `Allow` does not open what a `Disallow` closes. A 403, a challenge page, a redirect or no answer means no request.
- **Today the feed is not read.** On 23 December 2026 `robots.txt` answered 403 with a challenge page from a cloud session. The portal then says that the ministries' consultations could not be fetched.
- **Licence.** The feed states none, so `licence_verified` is false. The build names the ground on which the short texts are quoted (`reuse_basis`, issue #456).
- **An answer that is not the feed stops the command** (`FeedError`). It is never read as "no consultations".

## The list of consultations, saved by a person (issue #576)

```bash
python -m regjeringen saved-list ~/Downloads/list.csv --saved-on 2026-12-25 --out data/derived/regjeringen
```

The site refuses programs the list of all consultations, but anyone can open it in a browser and save it: `https://www.regjeringen.no/no/dokument/hoyringar/oversyn-over-hoyringssaker/id546535/ExportAll/`. This command reads such a file and asks for nothing. It writes `consultation_list.jsonl`, in the shape of the feed's rows, with four fields the feed lacks: `ministry`, `deadline`, `status_as_written` and `list_saved`. `summary` is null, since the list has no text about each.

- **Kept:** consultations sent, or with a deadline, in the 365 days before the day the file was saved, or later. The manifest says how many rows the list had, and names those left out because they have no date sent.
- **The list is as old as the day it was saved** (`list_saved`). A consultation sent later is not in it, and a deadline moved since is not seen. A page that shows the rows says which day.
- **A file that is not the list stops the command** (exit code 2), a challenge page saved by mistake among them.
- **How it reaches the portal.** The file is kept as it was saved, but for one row whose title names a private person, in `core/connectors/regjeringen/saved/`, named by the day (`2026-12-25.csv`). It is a source for the build, not made by it. The build script reads the newest; the feed is asked for only when there is none or it cannot be read. To renew it: save the list again, take out the rows of `NAMES_A_PERSON` in `__main__.py` (and look for new titles that name a private person), add it under the new day's name and remove the old one. The command leaves those rows out in any case.
- **On 25 December 2026:** 5,088 rows as saved, 335 kept, 75 of them with a deadline that day or later, from 16 ministries.
- **When the site opens, nobody has to save it.** `python -m regjeringen fetch-list --out FOLDER` asks for the same file, only when `robots.txt` answers 200 and closes nothing that matches. The build tries it first and uses the saved copy until then. On 25 December 2026 `robots.txt` answered 403, so the list was not asked for.

## The ministries' circulars (rundskriv), when the site lets this client in

```bash
pip install -e .
python -m regjeringen circulars --out ~/rundskriv --id id3198347 --id id3197990
python -m regjeringen circulars --out ~/rundskriv --most 50
```

It runs only where regjeringen.no lets this client in, as it is. On 25 December 2026 the site answered this project's cloud with 403. That is the site's no to this program. **Nobody runs it from another machine or network to get past that no**, even though robots.txt allows the addresses and the program is slow (rule 2 in AGENTS.md, as read by the builder and project manager session on [#731](https://github.com/yazzamanz/opengovernancelab/pull/731)). So today it stops at its first request. It is part of no build and no workflow. Until the site opens, the ways to a circular are an open source that has it, or access or an export from those who run the site, which the owner asks for.

- **The first refusal ends the run.** robots.txt that is not given, or that closes the address for every program, for this one or for AI agents by name (`AI_AGENTS`); any answer but 200; a robot check; a redirect to anything but the same document; a document page with no title or no date where the reader looks for them, since its layout is then unknown. No address is asked again and no other name is tried. What was read before is kept, and the exit code is 2.
- **One request at a time**, three seconds apart, or longer when robots.txt has a `Crawl-delay`.
- **Only what is new or changed** since the last run in the same folder: a document is due when its row in the list is new or not the same. The list must hold as many rows as it states, and at least four fifths of the last one.
- **Only the document's own files.** The site keeps a document's files in one folder under `/contentassets/`. When a page links to several folders, only the folder with more than half of the files is taken as the document's own; the rest are listed in `files_not_fetched`, and so is every file after the first 20 (`MOST_FILES`). Tried on 21 saved pages on 25 December 2026: right for all but A-1/2026, whose one file is another document's guide. So the files' names are for a person to read too.
- **The folder** has `circulars_list.jsonl`, `circulars.jsonl` (one record per document: title, number, date, ministry, files with checksums, `look_at`) and `documents/<id>/`. Keep it outside the repository.
- **A fetched page is outside data.** `look_at` names what a person must see to before it is used: a title that is not the list's, no number, files left out, or a text that may name a private person. A list of given names cannot find every name.
- **What the list does not say:** whether a circular still applies.

How it comes into the project: the chosen documents, looked through, as a pull request, with the robots.txt of the run. Nothing fetched past a refusal comes in. Before that a person has looked for private persons' names, and each row says on what basis the text is reused (`reuse_basis`, #456).
