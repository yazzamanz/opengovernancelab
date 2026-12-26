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
    note: "20,000 files per site on the free plan, 100,000 on a paid one, and 25 MiB per file; read on 26 Dec 2026"
  - id: netlify-file-limit
    title: "Netlify's support on its forum: the limit of 54,000 files is per directory"
    url: https://answers.netlify.com/t/is-there-a-storage-or-file-count-limit-for-business-plan-hosting/118172
    kind: vendor
    note: "An answer of 9 May 2024; read on 26 Dec 2026"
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
| `favicon.svg` | the icon in the browser's tab. Every page names it, so no browser asks for `/favicon.ico` |
| `_headers` | cache and safety headers, in the form both Cloudflare Pages and Netlify read |
| `_redirects` | only when the folder is built for `https://forvaltningstvilling.no`: the earlier address, `forvaltningstvilling.netlify.app`, forwards each page to the same page there; `/api/*` is not forwarded, so «Si fra» also works from the earlier address |
| `404.html` | what the host shows for an address the folder does not have: in Norwegian, with ways on. Netlify and Cloudflare Pages both use a file of this name |
| `data/build.json` | the build id, the sources with licence and licence flag, and the caveats every view shows |
| `data/documents.json` | every law and regulation: id, kind, titles, counts |
| `data/doc/<id>.json` | one document whole: sections with text, headings, what refers to it, what it refers to, EU acts |
| `data/eu_acts.json` | every EU act linked, with the documents that link it |
| `data/search/…` | a word index: which sections each word stands in, in files by the word's first letters |

The page asks one question at start: is there a `data/build.json` beside me? If yes it reads the files; if no it asks the API under `/v1`. The views are the same code in both cases, because the file reader gives the same answers in the same shape as the API routes.

Deploying is uploading the folder. No build runs on the host.

## Why this shape

- **One build, three ways to read it.** The files are read from the build's database file, not computed anew, and carry the build id. A comparison on the full build found no difference between the files and the API (below).
- **It fits any static host.** 7,276 files, the largest 1.2 MB. The export stops with an error if a file would pass 20 MB or the folder 30,000 files. The limit was 18,000 until 26 Dec 2026, inside Cloudflare Pages' free plan [cloudflare-pages-limits]; the portal had by then grown to about 17,800 files, and Netlify, where it is, takes more [netlify-file-limit]. Past 20,000 files, moving to Cloudflare Pages would need a paid plan.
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

The owner linked the repository to a Netlify project on 20 December 2026 and wants Netlify to build it, each night and when the repository changes. Netlify first published the repository as it is: the front page was "not found" and the portal page had no data. Two files change that:

- **`scripts/netlify_build.sh`** is the build. It installs the repository, fetches Lovdata's two packs, builds the law graph, reads Brønnøysund's register of reporting forms and looks each stated legal basis up in the packs (issue #117; the script stops if the register cannot be read), makes the build with its hard checks, loads it, and writes the plain files into `dist/` with the portal page. A failed check fails the script, and Netlify keeps what was published before. Before the folder is left for publishing, `scripts/check_export.py` runs the page's own reader over it in Node and compares with the build's database: a document, its sections, the references to the most referred section, an EU act, and searches with and without a star; a difference fails the script. No time of fetching goes into the build, so the same packs and the same code give the same build id and the same files byte for byte, and a night when Lovdata changed nothing publishes nothing new (two runs in a clean copy gave the same checksum over the whole folder). The earlier page for six sections is not put in `dist/`: its data file is built from sources whose licence the contract marks as not verified, and issue #125 says such data is not offered for download until the publisher has confirmed.
- **`netlify.toml`** names that script as the build command, `dist` as the folder to publish, and Python 3.12. It also says when to build: when a build hook asked for it (the nightly run), and on every push to the production branch. A deploy preview of a pull request is skipped when the pull request changed nothing the portal is made from (`core/publish`, the law graph agent, `site`, the script, the configuration). Until 21 Dec 2026 a push to main could be skipped too, and was, wrongly, when the last thing built was the preview of the pull request just merged.

The script is not tied to Netlify. Cloudflare Pages takes the same command and the same folder.

**The nightly run** (issue #611) is the workflow `.github/workflows/nightly-build.yml`. At 03:11 UTC it calls a build hook on Netlify, waits, and is red unless a production build was published (`scripts/nightly_build.py`). The owner makes the hook on Netlify and keeps its address in the repository secret `NETLIFY_BUILD_HOOK`. Lovdata's packs carry times around 02:30 UTC. Until 24 December 2026 there was no nightly run: the portal was built only when something was merged.

**Time, measured on 22 December 2026** (issue #432), on a cloud machine with four cores, from an empty folder and without the publishers' own pages: 11 min 56 s with the sources asked one after another, of which about 220 seconds were spent waiting for answers. The sources are therefore asked beside the rest, one job per publisher, and each is waited for in the step that needs it: 10 min 3 s, with the same files byte for byte. The issue has the time of each step.

**Stortinget is asked once a day, not in every build** (issue #432). It takes about 300 calls one after another, longer than all the computing before the build, and the service does not say which cases have changed. The nightly build asks for every case. A build by day takes the answers an earlier build got the same day in UTC, and never older ones (`scripts/same_day.py`). The portal says on which day Stortinget was read. That day is a part of the build, so builds of different days have different ids.

**When a source does not answer** (issue #432). Oppgaveregisteret, KOR, Regel-IDE and Helsedirektoratet are asked again at most twice, after 15 and 60 seconds or as long as they ask for in `Retry-After`, and only when there was no answer or it was 429 or 5xx. A refusal is never asked again. If Helsedirektoratet's comments still cannot be read, those of an earlier build are used, at most 14 days old, and the portal shows the day they were read. **SSB** is asked once more after a 400, which it at times answers to a request that is right, and the same holds for its figures: those of an earlier build are used, at most 14 days old, and the portal shows the day (issue #547). A 401 or 403 from SSB stops the build. Any other source that cannot be read stops the build at the next step, and the live site stays as it is. The last line of the log gives the step, the exit code, the memory the container says was used, and the source.

**When the portal's own domain does not answer** (issue #729), the build reads the live site at `main--forvaltningstvilling.netlify.app`, the branch address of `main`. The older `forvaltningstvilling.netlify.app` forwards to the domain, so it cannot stand in for it. If neither answers, the last line before the build stops names both addresses and why.

**What the build before made is taken again when nothing it rests on has changed** (issue #432). Each step that only computes is run through `scripts/step_store.py`, which records every file the step opens and every folder it lists, and keeps the output with their checksums. A missing or damaged store gives a full build and never another result; the checks, the build itself and everything that asks a source always run. The log says for each step whether it was reused or why it was run, and in one line how many were (`[store] reused 7 of 10 steps`). The published `data/store.json` says the same, for those who cannot read the host's log. On Netlify the store is in the build cache, which needs no token. `OGL_STORE_DIR=` (empty) builds everything anew.

**On a night when a few files in the packs changed, only those are read** (issue #432). What a reader found in one file is kept by a checksum of the file and of the reader's rules (`law_graph_agent.kept`), in the same store. The rules are the reader's source and the versions of Python and of every installed package, so a changed line reads every file again.

**Time.** In a clean copy with a new Python environment and the packs already on disk, the whole script took 1 minute on a desk machine with 20 cores. The law graph is read in as many processes as the machine has; the graph is the same byte for byte whatever the number (checked against the graph QA built: same checksum). On one core that step takes about a minute and a half of processor time. Netlify's build limit as I know it is 15 minutes.

## Not done

- The build has not run on Netlify. It ran in a clean copy on a desk machine. What can differ there: the build image's Python and `curl`, the number of cores, and the two environment variables the skip rule reads (`INCOMING_HOOK_TITLE`, `INCOMING_HOOK_URL`), which are from my knowledge of Netlify and not tried.
- The reader in the page is now run by a test (Node) against the API on the same build, for documents, sections, references, EU acts and searches. The views that draw the page are still tested by hand in a browser.
- The limits of Netlify were not looked up; the figures above are well inside what I know of them.
- Each build fetches both packs whole from Lovdata and writes the whole folder; Netlify keeps the files that did not change.
