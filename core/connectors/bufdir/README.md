# Bufdir connector

Package `bufdir` (issue #152). It reads the guidance Bufdir (Barne-, ungdoms- og familiedirektoratet) publishes on how the law is to be applied: rundskriv, veiledere, retningslinjer and tolkningsuttalelser. For kommunal barnevern these documents say much of what barnevernsloven asks for in practice.

```bash
python -m bufdir documents --out data/derived/bufdir --cache .cache/bufdir
```

It reads `https://www.bufdir.no/sitemap.xml` and then each document it lists under `/fagstotte/produkter/`, `…/lover-og-regelverk/tolkningsuttalelser/` and `…/tolkningsuttalelser-fra-bfd/`. It asks for one page at a time, with a pause of three seconds, and keeps the pages in the cache folder so a rerun asks for nothing twice. A first run takes about twenty minutes. It writes `bufdir_documents.jsonl` and `bufdir_documents.manifest.json`. Nothing is committed.

## What a record holds

| Field | What it is |
| --- | --- |
| `document_title`, `document_url` | the document's own title and address (`page_title` and `page_url` are the same: a document is one page) |
| `kind` | a word of the title (rundskriv, veileder, retningslinje and so on), or `tolkningsuttalelse` for a document on that list; empty when the title says none |
| `issuer` | Bufdir, or Barne- og familiedepartementet for the letters Bufdir publishes for the ministry |
| `published`, `date_label` | the date the document gives and the word it gives it by: "Publisert", "Dato", or the date its entry in the list starts with |
| `last_changed` | "Sist faglig oppdatert", where the document says so |
| `publisher_notice` | the box Bufdir has set above the text of some documents, word for word, for example that the content is not updated to the new barnevernslov |
| `names` | the short names the document itself explains, by a link to the act or in brackets after its title |
| `passages` | each paragraph, heading, list point or cell with a "§": its text, the heading it stands under, the id that heading is reached by, and its links to Lovdata |

## What it does not do

- **It does not decide which section is cited.** The build does (`ogl_publish.citedin`), since it has the names and sections of the acts in force.
- **The paragraphs are not published.** No licence for these pages was found on 22 December 2026, so the build keeps the title, the date, the address and the words of each citation.
- **It names no receiver of a letter.** The lines at the top of a tolkningsuttalelse are not kept.
- **It does not call a document outdated or binding.** The notice is Bufdir's own.
- **PDF files are not read.** The list of veiledere also links to some on `cms.bufdir.no` and to other publishers' pages.
