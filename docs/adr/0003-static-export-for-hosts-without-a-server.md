---
title: "ADR 0003: a build is also written as plain files, so the portal runs on a static host"
type: adr
date: 2026-12-20
status: proposed
source: "the owner's instruction in chat on 20 Dec 2026 to prepare an architecture that can be deployed on Cloudflare, Netlify or similar; written by the builder session (AI)"
related:
  issues: [116, 118, 124, 125]
  prs: [128, 129]
depends_on: "ADR 0002 (builds, a read-only database file per build, a read API)"
sources:
  - id: adr-0002
    title: "ADR 0002: immutable builds, one read-only database file per build, and a stateless read API"
    url: https://github.com/yazzamanz/opengovernancelab/blob/main/docs/adr/0002-builds-read-only-database-and-read-api.md
    kind: owner
  - id: cloudflare-pages-limits
    title: "Cloudflare Pages: limits"
    url: https://developers.cloudflare.com/pages/platform/limits/
    kind: vendor
    note: "20,000 files per site and 25 MiB per file on the free plan, as the builder remembers the page; not read again on 20 Dec 2026"
  - id: measured
    title: "Our own export of the build of the pinned packs, 20 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/tree/main/core/publish
    kind: owner
    note: "figures in the section Measured"
---

# ADR 0003: a build is also written as plain files, so the portal runs on a static host

Status: **proposed**. Only the owner marks it accepted.

## Context

ADR 0002 gives a build, a database file per build, and a read API [adr-0002]. The API is a program, and the database file is 260 MB. Cloudflare Pages, Netlify and hosts like them serve files; they run no program of ours and no database. The owner wants the portal on such a host.

## Decision

**The same build is also written out as a folder of plain files, and the portal page reads either the files or the API.**

`python -m ogl_publish export <database file> --out dist --site site/portal` writes:

| File | What it holds |
| --- | --- |
| `index.html` | the portal page |
| `_headers` | cache and safety headers, in the form both Cloudflare Pages and Netlify read |
| `data/build.json` | the build id, the sources with licence and licence flag, and the caveats every view shows |
| `data/documents.json` | every law and regulation: id, kind, titles, counts |
| `data/doc/<id>.json` | one document whole: sections with text, headings, what refers to it, what it refers to, EU acts |
| `data/eu_acts.json` | every EU act linked, with the documents that link it |
| `data/search/…` | a word index: which sections each word stands in, in files by the word's first letters |

The page asks one question at start: is there a `data/build.json` beside me? If yes it reads the files; if no it asks the API under `/v1`. The views are the same code in both cases, because the file reader gives the same answers in the same shape as the API routes.

Deploying is uploading the folder. No build runs on the host.

## Why this shape

- **One build, three ways to read it.** The files are read from the build's database file, not computed anew, and carry the build id. A comparison on the full build found no difference between the files and the API (below).
- **It fits any static host.** 7,276 files, the largest 1.2 MB. The export stops with an error if a file would pass 20 MB or the folder 18,000 files, which keeps it inside Cloudflare Pages' limits as I know them [cloudflare-pages-limits].
- **It scales with readers at no cost in servers.** Every request is a file from a content network. A reader who opens a section fetches one document file.
- **It scales with value cases the same way as ADR 0002.** A case adds its tables in a step; the export adds them to the document file or writes a file of its own.
- **No third-party code.** The page and the search are our own, with no library to load.

## What it costs

- **Search is plainer than the API's.** It finds the same sections and titles as the API for the same words, with or without a star (a test runs the page's own reader against the API; on the full build the totals equal the database's for every query tried). What differs is the order: sections with the words in their title come first, among the first 3,000 hits, and otherwise the order of the files; titles come with the short title first, then laws, then the shortest. 45 words that stand in more than 12,000 sections are not in the index (function words, the digits 1 to 5, and "forskrift", "krav", "ledd", "gjelder"); the page says so when one is asked for, and when a star would have taken one in. A star needs two letters before it.
- **No API for other programs on a static host.** The files are a stable, documented way to read the data, but they are not the `/v1` routes. Other programs and AI agents that need the API need it run somewhere (below).
- **A document is fetched whole.** Opening one section of a large law fetches up to 1.2 MB before compression.
- **The whole folder is uploaded for each build** (about 190 MB). Hosts upload only changed files, and most files do not change from one night to the next.

## The API on the same kind of host

Not built. Two ways, when it is wanted:

- **Cloudflare:** a Worker over D1, Cloudflare's database, which is SQLite. The tables and queries of ADR 0002 are plain SQLite, so the queries carry over; the routes would be written again in the Worker's language.
- **Any host that runs a container:** the Python API as it is, with the static site in front and `/v1/*` passed through.

## Measured

Export of build `bc93b6dbb4d7953c6` (both pinned packs) on one desk machine [measured]:

| | |
| --- | --- |
| Time to export | 6 seconds |
| Files | 7,276; 178 MB before compression |
| Largest document file | `law:1997-02-28-19`, 1.2 MB |
| Word files | 1,193; the largest 0.6 MB; 171,044 words |
| Files compared with the API | all 6,029 documents; for 150 sampled documents every section list, three sections each with text, references in and out, and EU acts; all 15,720 act and document pairs; 64 searches against the database's own word search. No difference |

Looked at in a browser, served by a plain file server with no API: search, forvaltningsloven § 28 with its 222 references, a document with 864 EU acts, and an EU act's page.

## Netlify, linked to the repository

The owner linked the repository to a Netlify project on 20 December 2026. Netlify then published the repository as it is: the front page was "not found", and the portal page under `/site/portal/` had no data. Two files change that:

- `netlify.toml` tells Netlify to skip every build a push starts. The site is not built from the repository, since the data is not in it.
- `.github/workflows/publish.yml` runs each night and by hand: it fetches Lovdata's two packs, builds the graph, makes the build (and stops if a hard check fails), writes it out as plain files, and uploads the folder to Netlify with Netlify's own command-line tool. It needs a Netlify access token as the secret `NETLIFY_AUTH_TOKEN` and the project's id as the variable `NETLIFY_SITE_ID`; the owner sets both. Without them it builds and checks, and uploads nothing.

Until the workflow has uploaded once, the site keeps showing what Netlify published last.

## Not done

- The workflow has not run. It cannot be tried before it is on the default branch and the owner has set the token.
- The reader in the page is now run by a test (Node) against the API on the same build, for documents, sections, references, EU acts and searches. The views that draw the page are still tested by hand in a browser.
- The limits of Netlify were not looked up; the figures above are well inside what I know of them.
- The nightly run fetches both packs whole each night and uploads the whole folder; Netlify keeps the files that did not change.
