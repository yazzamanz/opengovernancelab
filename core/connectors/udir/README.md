# Udir connector

Package `udir` (issue #152). It reads the rundskriv and veiledere Utdanningsdirektoratet (Udir) publishes on the law for barnehage and skole, so that the build can show under a section which of them name it.

```bash
python -m udir guidance --out data/derived/udir --cache .cache/udir
```

## Which documents

Udir keeps two lists itself: [Rundskriv og veiledere – barnehage](https://www.udir.no/regelverk-og-tilsyn/barnehage/rundskriv-og-veiledere/) and [Rundskriv og veiledere – skole og opplæring](https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-veiledere/). The connector reads the documents these lists link to on udir.no, and every chapter page under each one's own address. Nothing is chosen by this project. A document the lists hold on another site is named in the manifest and not read.

Udir's letters of interpretation (tolkningsuttalelser), its pages with one page per section of a law, and other articles are not read.

## What a record holds

One record per page, in `udir_guidance.jsonl`:

| Field | What it is |
| --- | --- |
| `document_url`, `document_title`, `listed_as` | the document's front page, its title, and the title Udir's list gives it |
| `page_url`, `page_title` | the page, and its own title |
| `kind` | what Udir calls it in the page's markup: "Rundskriv", "Veiledning", "Regelverk", "Tema" |
| `published`, `last_changed` | the dates in the page's markup |
| `publisher_status`, `historic` | Udir's own word on the status ("Gyldig innhold") |
| `passages` | the page's text: each paragraph, list item and table row, with the heading it stands under, that heading's anchor, and its links to Lovdata |
| `provenance` | the page, when it was read, and a checksum of it |

The passages are read by the build to find citations (`ogl_publish.citedin`). It quotes the passage that names a section, with its date and link (`ogl_publish.quoting`, issue #456), and nothing else of the page. A passage the page sets out as a quotation has `quotes_others`, and is not quoted.

## What was read on 22 Dec 2026

31 documents on 231 pages: 11 that Udir calls "Rundskriv", 8 "Veiledning", 11 "Regelverk" and 1 "Tema". Three more chapter addresses now lead to a heading on a page that was read; the manifest lists them under `pages_moved`. One listed document is Helsedirektoratet's.

## What the build makes of it

On the packs of the same week, 27 of the 31 documents are tied to 298 sections with 563 rows: 21 by Udir's own link, 542 by a citation. Among them are 100 sections of opplæringslova and 30 of barnehageloven. Not tied: 287 places with no law named beside the number, 53 on pages older than the law or the number, 27 citations of a law or section that is not in the build, 16 of a regulation under an act, and 4 others. No document was found to say itself whether it is binding.

## Licence and limits

- **Licence.** Udir states NLOD for the data on data.udir.no ([vilkår for bruk](https://www.udir.no/om-udir/data/vilkar-for-bruk/), read 22 Dec 2026). No licence was found stated for the ordinary web pages. So the build says that no licence is stated, and `licence_verified` is false (rule 6). The build links to the pages and quotes the passages that name a section, on the ground `reuse_basis` names (åndsverkloven § 14 first paragraph, with offentleglova § 7 beside it, issue #456).
- **What is asked for.** One page at a time, with a pause of three seconds, about twelve minutes for a run with an empty cache. The weekly run asks for the two lists and the sitemap, and then only for the pages whose time in the sitemap has changed (`known` in `run_guidance`, issue #432). udir.no sends no ETag or Last-Modified, so a conditional request is not possible. robots.txt disallows `/api/`, `/PrintPageAsPdfService/`, `/beta/`, `/gamlesider/` and `/ny-forside/`; the reader refuses every address outside `/regelverk-og-tilsyn/` and `/regelverkstolkninger/` but `/sitemap.xml`.
- **A page the reader does not know the form of stops the run**, and so does any answer but 200, 404, 410 and a redirect. A redirect is written down in `pages_moved` and never followed, since it could lead to any site. When Udir does not answer or answers 5xx, the page is asked for twice more, after 15 and 60 seconds.
- **Approval.** The owner approved Udir as a source under the grant recorded on issue #191.

## Where it runs

The workflow `.github/workflows/publisher-documents.yml` runs `guidance` once a week and keeps the citations and the passages that can be quoted, not the whole pages, on the release `publisher-documents`. The portal's build reads that copy and never the site. [The note on the stored copy](../../../docs/lab/2026-12-22-stored-publisher-documents.md) says what it holds and how to run it by hand.
