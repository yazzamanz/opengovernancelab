# Nav connector

Package `nav_no` (issues #152 and #191). It reads the veiledere and the tolkningsuttalelser Arbeids- og velferdsdirektoratet publishes to sosialtjenesteloven, the law a kommune applies in the Nav office.

```bash
python -m nav_no guides --out data/derived/nav_no --cache .cache/nav_no
python -m nav_no statements --out data/derived/nav_no --cache .cache/nav_no
```

It reads one page, [Tolkning av sosialtjenesteloven](https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven), and each PDF listed there under "Veiledere til sosialtjenesteloven". It asks for one address at a time, with a pause of three seconds. `guides` writes `nav_guides.jsonl` and `nav_guides.manifest.json`; `statements` asks for the page only and writes `nav_statements.jsonl` and `nav_statements.manifest.json`. Nothing is committed. What follows is about the veiledere, up to the heading "The tolkningsuttalelser".

## What a record holds

One record for each veileder, in the shape the build reads for all publishers whose documents name sections (`DOCUMENTS` in `core/publish/ogl_publish/steps/rundskrivcomments.py`):

| Field | What it is |
| --- | --- |
| `id` | `nav:` and a short name made from the title, which stays when the file is revised |
| `document_title`, `page_title` | the title as Nav writes it in the link |
| `document_url`, `page_url` | the PDF |
| `kind` | "Veileder", Nav's own word. These are not rundskriv |
| `published`, `last_changed` | the dates on the front page. "Sist oppdatert november 2026" is `2026-11`; no day is made up |
| `publisher_status` | always empty: Nav gives none |
| `passages` | the text of each page of the PDF, with Nav's own links to Lovdata on it (an address in Lovdata Pro is written in the open form, for the same place); a table of contents comes last |
| `provenance` | the PDF, when it was read, and its checksum |

The passages are for reading citations. The build quotes the sentence that names a section, with its date and link (issue #456), and nothing else of the text. The names of authors in the files' properties are not read.

## How a section is tied to a veileder

The build does it (`ogl_publish/citedin.py`, the same for all publishers): by Nav's own link to the section at Lovdata, whose address is read and never asked for, or by a citation in the text that names its law ("sotjl. § 18"), which is a suggestion and unreviewed. The row opens the PDF at the page.

On 22 Dec 2026, with that day's packs from Lovdata, the three veiledere gave 60 rows on 53 sections:

| Veileder | Pages | Sections |
| --- | --- | --- |
| § 17 om opplysning, råd og veiledning | 25 | 35 |
| Vurdering av lovlig opphold for EØS-borgere | 12 | 14 |
| Økonomisk stønad etter sosialtjenesteloven | 14 | 11 |

11 rows rest on Nav's own link and 49 on a citation. 15 places were tied to nothing: 14 name no law beside the number ("etter § 19"), and one has a slip in the text ("§§ 20 eller 20 ai vedtak"). None of the three says of itself whether it is binding.

## Reading the PDFs

`pdftext.py` reads PDFs made by Microsoft Word with the standard library, so the build needs no new dependency. A file of another kind stops the run with a reason; no letter is guessed. So does a broken or hostile file: a length that is not in the file, pointers in a ring, pages that are not a tree, or more work than `MOST_WORK`, one sum for everything that can grow faster than the file. Whatever that sum misses is stopped too: the connector reads each PDF in a process of its own, with a limit of 60 seconds and 2 GB, and takes in no more than 10 MB of its answer (`MOST_ANSWER`). On 22 Dec 2026 its text was the same as `pdftotext`'s, letter for letter without spaces, on all 51 pages, apart from page headers and footers, which it keeps apart.

## The tolkningsuttalelser

They are the directorate's answers to questions about the law, listed on the page under "Uttalelser og presiseringer til rundskrivet". An answer is a letter, and a letter may describe a case, so `statements` keeps only:

- the title, the theme and the date;
- the sentences that hold a §, for reading citations. Where the letter has a heading for the directorate's own assessment, only sentences after it.

The build publishes the title, theme, date, address and citations, and a sentence only when it speaks of the law in general (`ogl_publish.quoting.quotable`, issue #456). All 134 titles were read on 22 Dec 2026: none names a private person. A new title that holds a national identity number, "med hilsen" or "herr"/"fru" and a name stops the run. No program can see every name, so new titles are worth a look.

On 22 Dec 2026 there were 134 items. 6 only point to another one or to a file. Of the other 128, 95 gave 226 rows, 20 hold no §, and 3 have no date of their own and are tied to nothing. 479 of 3,073 sentences were kept. The same letter may stand under more than one title, as Nav lists it.

## Licence and limits

- **Licence.** No licence for these documents was found on nav.no, so none is claimed and `licence_verified` is false. The ground for quoting them is `reuse_basis` åndsverkloven § 14 first paragraph, with offentleglova § 7 beside it.
- **Limits.** nav.no has no robots.txt (404). The reader refuses any address but the one page and PDFs under `/_/attachment/inline/`, and does not follow a redirect.
- **A citation over two pages** is not joined; none was on 22 Dec 2026.
- **Not here.** Nav's rundskriv, hovednr. 35 to this law among them, are published at lovdata.no only, and this connector does not read them. An edition of hovednr. 35 from July 2020 was found elsewhere, and what it asks of a kommune is in `circular_requirement`.
- **Approval.** The owner approved Arbeids- og velferdsdirektoratet as a source under the grant recorded on issue #191.

## Where it runs

The workflow `.github/workflows/publisher-documents.yml` runs `guides` and `statements` once a week and keeps the citations and the passages that can be quoted, not the whole pages, on the release `publisher-documents`. The portal's build reads that copy and never the site. [The note on the stored copy](../../../docs/lab/2026-12-22-stored-publisher-documents.md) says what it holds and how to run it by hand.
