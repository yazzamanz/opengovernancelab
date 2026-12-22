---
title: "The stored copy of Udir's, Nav's and Bufdir's documents: what it holds, and that it gives the same rows"
type: lab
date: 2026-12-22
status: proposed
source: "The five files the connectors udir, nav_no and bufdir wrote on 22 December 2026; Lovdata's open packs of current laws and central regulations of the same day (NLOD 2.0)"
related:
  issues: [152]
---

# The stored copy of Udir's, Nav's and Bufdir's documents

Reading the three sites politely takes about half an hour. Until now every build did it. Now a workflow reads them once a week, and every build reads the copy it keeps.

## The answer

The rows are the same, field for field, from the copy as from the connectors' own files, and so are the counts of places that were not tied.

| File | Records | Rows from the connector's file | Rows from the copy, the same | Characters of page text kept |
| --- | --- | --- | --- | --- |
| `udir_guidance` | 231 | 563 | 563 | 26,850 of 1,045,917 (3 %) |
| `nav_guides` | 3 | 60 | 60 | 3,592 of 127,713 (3 %) |
| `nav_statements` | 128 | 226 | 226 | 12,972 of 79,960 (16 %) |
| `bufdir_documents` | 69 | 1,146 | 1,146 | 129,436 of 1,138,485 (11 %) |
| `bufdir_statements` | 164 | 339 | 339 | 78,413 of 742,380 (11 %) |

The connectors for Nav's statements and for Bufdir already drop every sentence or paragraph without a section sign, so their shares are of a smaller text.

## Where it is, and how old

- One file, `publisher-documents.tar.gz`, on the release `publisher-documents` of this repository. It is public, so the build needs no token.
- It is written on Sundays. The build's log says how old each source is, and `OLD` after 21 days. The portal shows the day beside the documents.
- The checksums stand in the same file, so they show damage and not that someone replaced the file. Only those who can write to the repository can do that.
- A copy that is not there or not whole stops the build, and the site stays as it is. `OGL_PUBLISHERS_OPTIONAL=1` lets one build go on when there is no copy.

## Why the text is cut

The connectors' files hold the pages' text, since a citation is read where it stands. The publishers state no licence for the pages, and the contract says that the text is not republished. A file on a public release is published. So each passage is cut to its citations: the name of the law and the section numbers, with no sentence around them. A letter may describe a person's case, and no sentence of a letter may be published (AGENTS.md rule 3).

The cut follows the reader in `ogl_publish.citedin` and `ogl_publish.modeltext`. When that reader learns to look further from the section sign, the cut must follow, and `tests/test_publisher_documents.py` holds examples of both.

## Only what changed is asked for

Udir sends no ETag and no Last-Modified, so a conditional request is not possible. Its sitemap has the time each page was last changed, to the second. The weekly run reads the sitemap and the two lists, and asks only for the pages with another time than when they were read. A document whose set of pages in the sitemap has changed is read whole, since a new chapter shows on the page above it.

On 22 December 2026 the sitemap had 182 of the 231 pages. The other 49 are asked for every week, since nothing says that they have not changed.

It is not known whether every change on a page changes its time in the sitemap. So all pages are read again at least every fourth week, and whenever the reader's code has changed.

## When a source is kept from before

Each source stands alone. It is kept from the copy before, and the workflow fails so that it is seen, when:

- robots.txt or the site refuses;
- a check of the connector fails;
- it has under four fifths of the records, documents or section signs of the copy before;
- it has fewer pages than the build accepts.

A person looks. If the publisher did take documents down, run the workflow by hand with the source's name under `accept`.

## The first run

A scheduled workflow exists only once it is on `main`. Until the first run there is no copy, and a build stops. So in a new repository, start the workflow by hand before the first build, or build with `OGL_PUBLISHERS_OPTIONAL=1`. When a new source is added, the copy has none of it until the next run.

## Not known

- Whether the three sites answer GitHub's runners as they answered the cloud session these files were read from.
- Whether the cut gives the same rows for pages written after 22 December 2026. The build does not have the whole text to compare with.
