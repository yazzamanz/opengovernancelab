# Helsedirektoratet connector

Package `helsedirektoratet` (issues #152 and #191). It reads Helsedirektoratet's lovkommentarer: rundskriv published as a law "med kommentarer", where the directorate comments on each section. For a kommune these comments often say most about what a section requires in practice.

```bash
python -m helsedirektoratet commentaries --out data/derived/helsedirektoratet --cache .cache/helsedirektoratet
```

It reads `https://www.helsedirektoratet.no/sitemap.xml` and then each chapter page of every `/rundskriv/<name>-med-kommentarer/` the sitemap lists. One rundskriv, helse- og omsorgstjenesteloven med kommentarer, is on the site but not in the sitemap: its first page is asked for by name (`NOT_IN_THE_SITEMAP`), and the chapters are the ones that page links to. The manifest says how many pages came from the sitemap (`pages_in_the_sitemap`) and lists a first page that gave no chapters (`first_pages_without_chapters`). It asks for one page at a time, with a pause of three seconds, and keeps the pages in the cache folder so a rerun asks for nothing twice. It writes `helsedirektoratet_commentaries.jsonl` and `helsedirektoratet_commentaries.manifest.json`. Nothing is committed.

A second command reads five pages of the directorate's guides (veiledere) that say in plain words what a service is (issue #454):

```bash
python -m helsedirektoratet guides --out data/derived/helsedirektoratet --cache .cache/helsedirektoratet
```

The pages are named one by one in `guides.PAGES`: four from the guide to IPLOS registration (støttekontakt, helsetjenester i hjemmet, praktisk bistand, dagaktivitetstilbud) and "Begrepsbruk" in the guide on psychosocial measures after crises. It writes `helsedirektoratet_guides.jsonl`, one record per page: the guide's title, the page's heading, its text with one line per paragraph, its "Siste faglige endring" as a date, and where it was read. What a page sets out as a quotation is not kept. A page that cannot be read is named in the manifest and the others are still written. To quote another page, add it to `PAGES` and to the service's line of kind `service_type_description` in `core/publish/drafts/service_types.jsonl`; a test holds the two together.

## How a comment is tied to a section

Each section block on a page carries the section in the publisher's own markup:
- `data-lovdata-url="NL/lov/1999-07-02-63/§2-1"` names the law or regulation;
- the block's id `kapittel-2-paragraf-1` is Lovdata's own anchor.

Together they give the section id of this project's build, `section:1999-07-02-63:kapittel-2-paragraf-1`, with no guess. A block without them is listed in the manifest (`blocks_not_read`) and nothing is read from it.

## What a record holds

| Field | What it is |
| --- | --- |
| `rundskriv`, `chapter_page`, `page_url`, `section_url` | where the comment stands |
| `rundskriv_title` | the rundskriv's own title, as the page's breadcrumb names it; empty if the page has none |
| `chapter_heading` | the page's first heading: the chapter's |
| `document_id`, `section_id`, `lovdata_url` | the section it is about |
| `heading` | the section's heading, as the page writes it |
| `comment` | "Helsedirektoratets kommentarer" as plain text; empty for a section with no comment, for example a repealed one |
| `comment_characters` | the comment's length |
| `last_changed` | "Siste faglige endring" as a date |
| `provenance` | the page, when it was read, and a checksum of the page |

The law text the page quotes is not kept: it is Lovdata's, and the build already has it.

## What was read on 21 Dec 2026

- **Pages:** the sitemap listed 44 chapter pages of six lovkommentarer. 37 were read. The 7 pages of psykisk-helsevernforskriften answered 404, and the manifest lists them as gone.
- **Sections:** 232 section blocks, 212 with a comment. All 232 land on a section of the build:
  - pasient- og brukerrettighetsloven: 67;
  - helsepersonelloven: 48;
  - abortloven: 24;
  - psykisk helsevernloven: 11;
  - alkoholforskriften: 82.
- **Not read:** three blocks of alkoholforskriften have no section link and are listed in the manifest.

## What was added on 22 Dec 2026

Helse- og omsorgstjenesteloven med kommentarer: 13 pages, 90 section blocks, 89 with a comment. Chapters 1 to 4 are written; the directorate says that the rest is being written.

## What was added on 25 Dec 2026

Personer uten fast opphold i riket (last changed 8 June 2026), which comments on each section of forskrift 16 December 2011 no. 1255. It is not called "med kommentarer" and is not in the sitemap, so it is asked for by name (`NAMED`, `NOT_IN_THE_SITEMAP`): 8 section blocks, 7 with a comment. Comments to a letter ("§ 5 bokstav a") are blocks of their own without a link to the section. Their text goes after the comment to the section above, under its own heading, and only when the heading names that section. Chapters 4 and 5, on payment, are not set out by section and are not in these records; what they ask of a kommune is in `core/publish/drafts/circular_requirements.jsonl`.

The directorate has 21 rundskriv in its sitemap. The others with requirements for kommuner are not set out by section either. One of them, on child welfare and health, is read for its requirements in the same file. Not read yet: the police and health services, coercion against people with intellectual disabilities (a PDF from 2015), voluntary organisations, images and recordings, and the development of AI.

## A comment goes on under its own headings

A heading inside a comment ("Første ledd", "10.1.1 Virkeområde") used to end it. Until 25 December 2026, 34 of 232 comments were therefore cut short, 11 of them to nothing. The comment now goes on under the heading, and ends where the page's own block ends.

## Licence and limits

- **Licence.** Helsedirektoratet states that content fetched from helsedirektoratet.no is under the Norwegian licence for public data (NLOD), and that Helsedirektoratet is to be named as the source (helsedirektoratet.no/om-oss/apne-data-api/om-api-tjenesten, read 21 Dec 2026). That page is about the directorate's open data APIs; the rundskriv pages are ordinary web pages, not API content. So the licence is not marked as verified (rule 6): it is NLOD as the publisher states it for its open data, as for SSB and Felles datakatalog.
- **Limits.** robots.txt allows `/rundskriv/`. `commentaries` refuses any address but the sitemap, the shape `/rundskriv/<name>-med-kommentarer/<page>` and the pages of the rundskriv in `NAMED`. robots.txt allows `/veiledere/` too (read 23 Dec 2026), and `guides` refuses any address that is not in its list.
- **Approval.** The owner approved Helsedirektoratet as a source under the grant recorded on issue #191.
