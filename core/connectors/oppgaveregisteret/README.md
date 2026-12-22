# Oppgaveregisteret connector

Package `oppgaveregisteret` (issue #87). It reads Brønnøysund's register of reporting duties (Oppgaveregisteret): the forms state bodies use to collect information from businesses, and the legal basis each form states.

```bash
python -m oppgaveregisteret forms --out data/derived/services
python core/ontology/lab/run_asserted.py data/derived/services/oppgaveregisteret_legal_links.jsonl \
    gjeldende-lover.tar.bz2 data/derived/services
```

The first command reads the open API (`https://data.brreg.no/oppgaveregisteret/api/skjema`, two requests today) and writes `oppgaveregisteret_forms.jsonl`, `oppgaveregisteret_legal_links.jsonl` and `oppgaveregisteret.manifest.json`. The second is the resolver the project already has. It looks every link up in the law graph and writes `service_law_links_asserted.jsonl`. Nothing is committed.

## Why this source

Felles datakatalog holds 1,610 services, and 8 of them state a legal basis. Those 8 are forms from this register. The register itself has 908 forms, and every one states its legal basis.

## What a form states, and what is read from it

The register gives each legal basis as a law title, Lovdata's date code (`LOV-2022-05-12-28`), a reference in free text (`§§ 3-2b, 8-2`), and the regulations under that law.

- **One link per law, per section and per regulation.** The link has the shape the public-service connector writes (`type: service_legal_link`), so the same resolver reads it.
- **The Lovdata address is built from the date code, in the short form the register itself writes** (`https://lovdata.no/lov/2001-06-15-75/§17`, `https://lovdata.no/forskrift/2016-09-05-1035/§11`). It names the document by kind, date and number; no folder of Lovdata's site is guessed. The section numbers are read from the free text and added to it. `target_url_built_by: connector` marks a built address.
- **An address the source wrote out itself is used as it is,** one link per address when the reference holds several.
- **A section is read after a `§` sign, or when the whole reference is numbers with a hyphen** (`9-3`, `6-7, 10-1, 10-2, 11-4`; issue #314). `reference_without_a_section_sign` still marks the link. `19`, `kap. 6` and `§7.10` give no section, since a number alone can be a chapter; the link then points to the law. `1-3` alone can be one section or three, so it is not read either and is marked `reference_may_be_a_span`. Numbers after "nr.", "ledd" (also `1-ledd`), "bokstav" and in brackets are not sections.
- **A letter after a space is looked up before the link moves** (issue #341). `§ 6 b` can be section 6 b or point b in section 6, and only the packs can say. The connector gives the address of section 6 and writes the number with its letter beside it (`section_with_the_letter_after_a_space: 6b`). The resolver sends the link to section 6b when the pack has it, and leaves it on section 6 when not. Only the first letter is read (`§ 6-1 a, b, c`), and `h)` is always a point.
- **`$ 10` and `paragraf 18` are read as `§ 10` and `§ 18`** (issue #341): "$" is a slip for "§". Where the reference has no "§" at all, `reference_without_a_section_sign` still marks the link.
- **A span of sections gives one link per section** (issue #314): `§§ 4-1 til 4-3`, `§ 7-5-10 til § 7-5-12` and `§§ 3 - 6` are counted out by the citation reader's rule (`expand_range`). The span is kept as written (`spans_as_written`), and a link to a section whose number the reference does not write has `section_between_the_ends_of_a_span`. A section with a letter between the ends (4-2a) is not known here and gets no link. A span that cannot be counted (`§§ 3a til 3c`, `§§ 4-1 til 5-3`) gives its two ends, with `reference_may_be_a_span` set and carried to the resolved link.
- **`§§ 32-41` can be one section or a span.** It is kept as written, marked `reference_may_be_a_span`, and looked up as one section. If the law has no such section, the link stays at the law.
- **A section of another document is not read.** In `§ 10 jf. forskrift 12. juni 2010 nr. 815 § 3` only `10` belongs to this law. A bare year (`2024`) is not a section.
- **What the source wrote is kept beside what was read:** `title_as_written`, `date_code_as_written`, `reference_as_written`.
- **Nothing is inferred.** No link is made from a form's name or purpose.

A form record (`type: reporting_form`) has the id `service:brreg:{guid}`, the id Felles datakatalog's eight forms already have. It holds the form's name and number, the body that owns it, its purpose, the target group the register states (industry codes, number of units) and its web addresses. The register names bodies and forms. No field that could name a person is read.

## What the form asks for, and how long it takes

A record also has `content`: the kinds of information the form asks for, attachments, registers it reuses, when it is sent in and by which deadline, industries, languages, and the register's time per submission and submissions per year. `hours_per_year` is worked out from the last two. The register's own page writes the time in minutes. On 22 December 2026 all 908 forms had both numbers, and they give 9.2 million hours a year.

Is `antallPrAar` for the whole country, and not what one business sends? 428 forms' uses state a number of periods a year. In 355 of them the submissions are within a factor of two of the number of units times the periods, so the number is read as a national total. (KOR, the register for kommuner, is not so clear, and is not multiplied.) Some bodies write round guesses such as 10.

## Dead web addresses

```bash
python -m oppgaveregisteret check-links data/derived/services/oppgaveregisteret_forms.jsonl
```

This asks each address once (one at a time per host, half a second between, never lovdata.no) and keeps those that answer 404 or 410 in `oppgaveregisteret/data/not_found.json`. On 22 December 2026 it was 274 of 748 addresses, and 244 forms had no other address. A login page, a refusal or no answer is not counted as dead. A sample of 81 was asked again as a browser would, and all 81 were still 404. Run it again now and then, and commit the file.

## What the register gave on 19 December 2026

| | Count |
|---|---|
| Forms, all published | 908, from 53 bodies |
| Links stated | 2,202: 1,309 to laws, 893 to regulations |
| Law links resolved to a section in the law graph | 812 |
| Law links to a law in the current pack, without a section or with one the graph does not have | 324 (17 of them state a section the graph does not have) |
| Law links to a law that is not in the current pack | 171, to 34 laws |
| Links whose reference is or may be a span of sections | 34 (16 written with "til" or a spaced dash, not expanded) |
| Law links where the title the form writes and the law its code names share no word | 10 of 1,136 compared (8 pairs of title and law) |
| Links with no readable target | 2 (one date code that is not a date code, one address on Lovdata Pro) |
| Forms with at least one link to a section | 534 |
| Forms with at least one link to a current law or section | 796 |
| Distinct laws and sections reached | 117 laws, 295 sections |

The table above is from the run without the regulations pack. With it (issue #89, 19 December 2026):

| Regulation links | Count |
|---|---|
| To a document in the pack of central regulations | 743 of 893 (715 central regulations, 28 delegations of authority), 242 documents |
| To a regulation that is not in that pack | 150, to 71 regulations. Not called repealed: local regulations and others were never in the pack |
| Stating a section | 529 |
| Resolved to a section in the regulation | 449, on 308 sections, from 261 forms |
| Stating a number that is a heading over a group of sections | 5: §§ 7-3, 7-6, 7-10 and 8-4 of skatteforvaltningsforskriften. "§ 7-6" stands over §§ 7-6-1 to 7-6-7. The link names the group and lands on no single section |
| Stating a section the regulation does not have | 7 |
| A number alone after a double section sign, not looked up | 9 ("§§ 15-19", "§§ 95-97" and the like: a section or a span, the text does not say) |
| Section not looked up, regulation not in the pack | 59 |
| Title the form writes and the regulation its code names share no word | 8 links, 6 pairs. Two are spellings ("Fôrvareforskriften", "Ekslplosivforskriften"); the mark does not tell those apart |
| Code says law, and a regulation in the pack has the number | 3 codes: `LOV-2007-06-29-876`, `LOV-2010-04-29-611`, `LOV-2020-12-17-2950`. Marked, not corrected |

With both packs, 1,261 of the 2,202 links land on a section and 1,879 on a document in a pack. Seven law links that wrote a number alone after a double section sign are no longer looked up either; none of them had landed on a section, so the law figures above stand.

The first run of this check gave 401 regulation sections. The law graph's parser then cut three-part section numbers to two ("§ 7-5-10" became 7-5; issue #100), so 45 links were not found and 8 came out ambiguous. With the parser mended, those 45 are found and nothing is ambiguous.

The tables above are from before issue #314. The same 2,202 links, read again with the rules above against the packs of 19 December 2026:

| | Before | After |
|---|---|---|
| Links | 2,202 | 2,280 |
| Links that land on a section | 1,261 | 1,350 |
| Links to a section 1 that skatteloven does not have, read from "1-ledd" | 7 | 0 |
| Links whose reference is or may be a span that is not counted out | 34 | 19 |

And after issue #341, on the same statements and packs:

| | Before | After |
|---|---|---|
| Links | 2,280 | 2,285 |
| Links that land on a section | 1,350 | 1,359 |
| Links moved from a section to the lettered section after it (6b, 27a, 8-2a, 2-1b) | | 4 |
| Links with a letter after a space that is no section in the pack (left on the section) | | 6 |
| Links with a letter after a space to a law that is not in the pack | | 1 |

The register was not asked again: its statements were put together from the portal's `data/form_links.json`, which gives the same 2,202 links with the rules from before.

## Limits

- **Scope.** These are duties of businesses to report to the state. The register does not hold the services people receive, so it does not answer who is affected by a welfare service.
- **A form can write one law's title and another law's code.** Five pairs in the register do: a form writes matloven with the code of personopplysningsloven, Akvakulturloven with the code of havne- og farvannsloven, statistikkloven with the code of folkeregisterloven, and two tax laws with the code of the act that put the penal code into force. The link follows the code, because that is what the source states as the id, and the resolved link is marked `title_as_written_names_another_document` with both titles on it. The target is not corrected. Three more pairs are marked for a misspelt title or an address written as the title. Regulation titles are not compared.
- **A law that is not in the current pack is not called repealed.** No source here says so. Thirty-three forms cite the statistics act of 1989 (`LOV-1989-06-16-54`), which is not in the pack.
- **The eight forms that are also in Felles datakatalog get links from both sources.** The link ids differ, and both are kept.
- **The reader of free-text references is rule-based and conservative.** A reference it cannot read gives a link to the law, never a guessed section.
- **Licence.** Brønnøysundregistrene publishes open data under NLOD. The terms for this API were not confirmed from a primary page; the manifest says `verified: false`.
