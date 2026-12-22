# Nav connector

Package `nav_no` (issues #152 and #191). It reads which veiledere Arbeids- og velferdsdirektoratet publishes to sosialtjenesteloven, the law a kommune applies in the Nav office, and which sections each one cites.

```bash
python -m nav_no guides --out data/derived/nav_no --cache .cache/nav_no
```

It reads one page, [Tolkning av sosialtjenesteloven](https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven), and each PDF listed there under "Veiledere til sosialtjenesteloven". It asks for one address at a time, with a pause of three seconds. It writes `nav_guides.jsonl` and `nav_guides.manifest.json`. Nothing is committed.

## How a section is tied to a veileder

By the veileder's own citation:
- `publisher_link`: the PDF links the citation to the section's address at Lovdata. The address is read, never asked for.
- `cited_in_text`: the words name a law right before the sign ("sotjl. § 18"), and `ogl_ontology.ids` reads them.

A § with no law named right before it, or with a name that two current laws share, is tied to nothing. The manifest lists each one under `citations_not_linked` with the reason. "Forvaltningsloven" is such a name: the acts of 1967 and 2025 are both in the list of current laws. "fvl." is the 1967 act's short name alone, so it is read.

## What a record holds

| Field | What it is |
| --- | --- |
| `rundskriv`, `rundskriv_title` | a short name made from the title, and the title as Nav writes it in the link |
| `document_kind` | "Veileder", Nav's own word. These are not rundskriv |
| `issuer` | Arbeids- og velferdsdirektoratet |
| `published`, `last_changed` | the dates on the front page. "Sist oppdatert november 2026" is `2026-11`; no day is made up |
| `document_id`, `section_number` | the law and the section cited |
| `link_basis`, `cited_as` | how the tie was made, and the citation as written; empty when only the link names the section |
| `page_url`, `section_url` | the PDF, and the PDF at the first page that cites the section outside its table of contents |
| `comment` | always empty: the text is not republished |
| `provenance` | the PDF, when it was read, and its checksum |

The names of authors in the files' properties are not read.

## What was read on 22 Dec 2026

| Veileder | Pages | Sections | Citations tied | Not tied |
| --- | --- | --- | --- | --- |
| § 17 om opplysning, råd og veiledning | 25 | 29 | 103 | 15 |
| Vurdering av lovlig opphold for EØS-borgere | 12 | 13 | 26 | 4 |
| Økonomisk stønad etter sosialtjenesteloven | 14 | 11 | 18 | 6 |

53 records. Of the 25 citations not tied, 12 have a word before the sign that is no current law or regulation ("etter § 19"), 8 say "forvaltningsloven", and 5 name no law right before the sign.

None of the three says of itself whether it is binding, so no record says so.

## Reading the PDFs

`pdftext.py` reads PDFs made by Microsoft Word with the standard library, so the build needs no new dependency. A file of another kind stops the run with a reason; no letter is guessed. On 22 Dec 2026 its text was the same as `pdftotext`'s, letter for letter without spaces, on all 51 pages, apart from page headers and footers, which it keeps apart.

## Licence and limits

- **Licence.** No licence for these documents was found on nav.no, so none is claimed and `licence_verified` is false.
- **Limits.** nav.no has no robots.txt (404). The reader refuses any address but the one page and PDFs under `/_/attachment/inline/`, and does not follow a redirect.
- **Not here.** Nav's rundskriv, hovednr. 35 to this law among them, are published at lovdata.no only, and are not read. So a section with no row here may still be explained in Nav's rundskriv.
- **Approval.** The owner approved Arbeids- og velferdsdirektoratet as a source under the grant recorded on issue #191.
