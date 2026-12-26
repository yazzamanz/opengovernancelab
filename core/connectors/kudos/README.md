# Kudos connector

Package `kudos` (issue #574). It reads what the ministry wrote of each section in the government's bills (Prop. L, Prop. LS and Ot.prp.), from Kudos, DFØ's open collection of public documents.

```bash
python -m kudos bills --out data/derived/kudos [--before bill_remarks.jsonl] [--most 600] [--minutes 25]
```

It reads Kudos' open list of documents and then the PDF of each bill, one at a time with a pause. A bill read before is not asked for again unless the list says it has changed or `READER` in `bills.py` is raised. It writes `bill_remarks.jsonl` and its manifest. Nothing is committed. The first copy is whole after four or five runs.

## What a record holds

| Field | What it is |
| --- | --- |
| `series`, `number`, `letters`, `session`, `document_title` | which bill it is |
| `ministry` | the author, as Kudos gives it |
| `page_url`, `document_url`, `publisher_url` | the bill at Kudos, the PDF that was read, and the address at the publisher |
| `proposed` | number and title of each section in the proposed law, for following a section that Stortinget gave another number |
| `passages` | one per heading with a section number: `heading`, the headings above it (`under`), `page`, `text`, and `paragraphs_left_out` |
| `left_out` | why nothing was read: the file has no text, has a password, or does not allow copying |

## Choices

- **The PDF, not Kudos' plain text.** The plain text mixes the two columns where a heading breaks a column, and can put a remark under the wrong section. `pdf.py` reads each line with its place and size, and is the only module that uses `pypdf`. Many files from 2010 to 2016 are encrypted with an empty password and allow copying; the extra `crypto` is for those. No password is ever tried but the empty one, and a file whose own flags do not allow copying is listed as not read (5 of 2,067 on 24 December 2026).
- **One file per bill.** A bill can stand in the list more than once, and in English. The Norwegian one with an address at the publisher is chosen, and its first file; the others are corrections and annexes.
- **`abstract` is not read.** Kudos does not say who wrote it.
- **Only the ministry's remarks.** Chapters on present law and on the consultation can have the same kind of heading and are left out.

## What it does not do

- **It names no private person.** A paragraph with a given name followed by another name is left out and counted, and so are one that names a private party in a case ("Testesen mot Norge", "Testesen v. Estonia", "C-1/02 Testesen", "Testesen-saken") and a remark whose heading has a name. States, bodies, companies, trade marks and places stay: `people.py` lists them, and any other name in a party's place is held back until someone has read it and added it. "A mot Norge" names nobody and stays. What an earlier run kept is held to the same rule in every run, and in every build. The test rests on a list of given names, so it cannot promise to catch every name.
- **It does not decide which law or section a remark belongs to.** The build does (`ogl_publish.steps.billremarks`).
- **It leaves out what is set in small type**: footnotes, and a table where its letters are small.
- **It does not take an odd answer for a bill.** A file that is cut short or is no PDF is asked for again in the next run.
- **It does not read NOUs** (issue #575). `pdf.py` and the reading of the list can be used for them.

Publisher of the collection: DFØ (Direktoratet for forvaltning og økonomistyring), https://kudos.dfo.no/apne-data. Its limits are 180 requests a minute and 5,000 an hour; the connector keeps one connection open, since many new ones are reset, waits a second between requests and asks for at most 600 files in a run. The list itself may be asked for twice a minute and ten times an hour; a run asks once, and once more after a minute if that fails. No licence is stated for the documents (`licence_verified` false). Attribution: "Kilde: regjeringens lovproposisjoner, lest i Kudos (DFØ).".
