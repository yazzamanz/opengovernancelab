# Bufdir connector

Package `bufdir` (issue #152). It reads the guidance Bufdir (Barne-, ungdoms- og familiedirektoratet) publishes on how the law is to be applied: rundskriv, veiledere, retningslinjer and tolkningsuttalelser. For kommunal barnevern these documents say much of what barnevernsloven asks for in practice.

```bash
python -m bufdir documents --out data/derived/bufdir --cache .cache/bufdir
```

It reads `https://www.bufdir.no/sitemap.xml` and then each document it lists under `/fagstotte/produkter/`, `…/lover-og-regelverk/tolkningsuttalelser/` and `…/tolkningsuttalelser-fra-bfd/`. It asks for one page at a time, with a pause of three seconds, and keeps the pages in the cache folder so a rerun asks for nothing twice. A first run takes about twenty minutes. A page in the cache carries the time it was read, and is asked for again when it is a week old. It writes `bufdir_documents.jsonl` (veiledere, rundskriv and retningslinjer), `bufdir_statements.jsonl` (tolkningsuttalelser, in the same form) and `bufdir_documents.manifest.json`. Nothing is committed.

## What a record holds

| Field | What it is |
| --- | --- |
| `document_title`, `document_url` | the document's own title and address (`page_title` and `page_url` are the same: a document is one page) |
| `kind` | a word of the title (rundskriv, veileder, retningslinje and so on), or `tolkningsuttalelse` for a document on that list; empty when the title says none |
| `issuer` | Bufdir, or Barne- og familiedepartementet for the letters Bufdir publishes for the ministry |
| `published`, `date_label` | the date the document gives and the word it gives it by: "Publisert", "Dato", or the date its entry in the list starts with |
| `last_changed` | "Sist faglig oppdatert", where the document says so |
| `publisher_notice` | what the box Bufdir has set above the text of some documents says of the document being updated or revised, word for word, for example that the content is not updated to the new barnevernslov |
| `names` | the short names the document itself explains, by a link to the act or in brackets after its title |
| `passages` | each paragraph, heading, list point or cell with a "§": its text, the heading it stands under, the id that heading is reached by, and its links to Lovdata |

## What it does not do

- **It does not decide which section is cited.** The build does (`ogl_publish.citedin`), since it has the names and sections of the acts in force.
- **Only the passage that names a section is quoted.** The build keeps the title, the date, the address, the words of each citation and that passage (`ogl_publish.quoting.quotable`, issue #456). No licence for these pages was found on 22 December 2026; the ground for quoting them is `reuse_basis` åndsverkloven § 14 first paragraph, with offentleglova § 7 beside it. What the page sets out as a quotation has `quotes_others`, and is not quoted.
- **It names no receiver of a letter.** The lines at the top of a tolkningsuttalelse are not kept, and nor are the headings inside it. A letter may be about a person's case, so the build publishes its title, date and citations, and a sentence only when it speaks of the law in general.
- **It follows no redirect.** A redirect is written down in `pages_moved`. When Bufdir does not answer or answers 429 or 5xx, the page is asked for twice more, after 15 and 60 seconds. Up to five pages that still do not answer, or have a layout the reader does not know, are left out; with more the run fails. A refusal (401, 403) stops the run at once.
- **It says which pages it did not read.** Each gets a record with its address, its title when an older copy in the cache gives it, and why (`left_out`). The build puts them in its notes and the page says so. That a page was not read says nothing about the document.
- **It does not call a document outdated or binding.** The notice is Bufdir's own.
- **PDF files are not read.** The list of veiledere also links to some on `cms.bufdir.no` and to other publishers' pages.

## Where it runs

The workflow `.github/workflows/publisher-documents.yml` runs `documents` once a week and keeps the citations and the passages that can be quoted, not the whole pages, on the release `publisher-documents`. The portal's build reads that copy and never the site. [The note on the stored copy](../../../docs/lab/2026-12-22-stored-publisher-documents.md) says what it holds and how to run it by hand.
