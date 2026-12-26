# Lovtidend connector

Package `lovtidend` (issue #70, step 1 of the law chain). It reads Norsk Lovtidend avd. I, Lovdata's open packs of laws as they were announced, and writes for each law where it came from: the proposition, the committee's recommendation and Stortinget's law decision.

```bash
curl -O https://api.lovdata.no/v1/publicData/get/lovtidend-avd1-2001-2025.tar.bz2   # 69 MB
curl -O https://api.lovdata.no/v1/publicData/get/lovtidend-avd1-2026.tar.bz2        # 2 MB, rebuilt every night
python -m lovtidend origin --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \
    --out data/derived/lovtidend
```

It writes `law_origin.jsonl` (6 MB), `law_decision_links.jsonl` (3 MB) and `law_origin.manifest.json`. Nothing is committed. The connector reads packs that are already on disk and makes no request itself.

## What it reads

Lovdata writes one line in the header of every law in Lovtidend (the field `miscInformation`):

> Prop. 42 L (2025–2026), Innst. 372 L (2025–2026), Lovvedtak 72 (2025–2026). Stortingets første og andre gangs behandling hhv. 4. og 8. juni 2026. Fremmet av Kunnskapsdepartementet.

Before October 2009 Stortinget sat in two chambers and the documents had other names (`Ot.prp.nr.54`, `Innst.O.nr.20`, `Besl.O.nr.15`). Both forms are read.

- **`citations`**: every document in the list before the first full stop, in order, with `kind`, `number`, `letter` (`L`, `LS`, `S`), `session` and the text as written. Kinds: `prop`, `ot_prp`, `ot_meld`, `innst`, `innst_o`, `lovvedtak`, `besl_o`, `besl_l`, `lovanmerkning`, `dokument_8`, `dokument`, `representantforslag`, `stortingsvedtak`.
- **`law_decisions`**: the law decisions among them (`lovvedtak`, and `besl_o` before 2009), each with `stortinget_publication_id`: the id Stortinget's data service gives that decision, such as `vedtak-202526-072` or `beso-200001-015`.
- **`changes_laws`**: the laws the header says the act changes.
- **`handling_text`** and **`proposed_by`**: the rest of the line, as text.
- **`not_read`**: anything in the list the reader does not recognise. Nothing is made of it.

A document written without a session takes the session of the next one that has it, which is how Lovdata writes a list with one session at the end; `session_inherited` marks it.

**The link from law to law decision is Lovdata's statement.** `law_decision_links.jsonl` has one link per decision: `type: HAR_LOVVEDTAK` (the law has this law decision), `link_class: asserted`, `method: source_asserted`, `asserted_by: lovdata`, with the whole line as evidence and a hashed id like the project's other links. It carries no confidence, because nothing is inferred.

## What the packs gave on 19 December 2026

- 3,103 laws from 2001 to 2026, all with an origin line, and all with a law decision in it: 3,107 links, because four laws from 2001 and 2002 name two decisions each.
- One law decision has an inherited session (`LOV-2005-12-09-115`). Four stretches of text were not read ("Del I", "Del II", "unntatt Del I pkt. 2", "kapittel 10").
- One law file carries a regulation's id in its header (`legacyID` `FOR-2022-10-21-85` and `dokid` `LTI/forskrift/2022-10-21-85` for what its title, file name and origin line say is a law). The date and number are kept, and the manifest lists it.
- All 437 laws in this project's law graph dated 2001 or later have a record. The 312 older ones cannot: the packs start in 2001.

**Checked against Stortinget, outside the connector:** I fetched Stortinget's own lists of law decisions for the 28 sessions 1999-2000 to 2026-2027 (3,283 decisions) and looked up every `stortinget_publication_id`. All 3,107 are there. The connector itself does not ask Stortinget; step 2 of the law chain (issue #71) brings those lists into the `stortinget` connector, where the check belongs.

## Which parts of which laws an act changes (issue #72, second part)

```bash
python -m lovtidend changes --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \
    --out data/derived/lovtidend
```

It writes `law_changes.jsonl` (5 MB) and `law_changes.manifest.json`.

From 2022 on, and for most acts only from 2024 on, Lovdata marks each change in an amending act with an attribute naming what is changed: `data-change-part="lov/1997-02-28-19/§22-9"`. There are four: `data-change-part`, `data-add-new-part`, `data-move-part` and `data-repeal-part`.

- **One record (`law_change`) per item.** An attribute can hold several paths separated by spaces; each is its own record. A move is written `from;;to` and is one record with both ends (`moved_to`).
- **Only known shapes are read.** Lovdata does not document the format. The reader knows the whole law, a section (`§22-9`, `§23a`, `§4A-5`), a chapter (`kap5A`, `KAPITTEL_5-1`), a part (`del2`), the steps `ledd`, `setning`, `nummer`, `bokstav` and `avsnitt`, and `overskrift`. Anything else is listed in `items_not_read` with the file and the value, and gives no record. Nothing is guessed.
- **How it is counted:** 4,367 attributes hold 5,818 items; 5,771 were read (3,636 change, 1,185 add, 529 move, 421 repeal) and 47 were not. Counted as attributes, 2026 alone has 799 change, 215 add, 80 move and 76 repeal.
- **The 47 that were not read** are malformed in the source: a move with one end missing, a path cut short (`…/setning/`), two paths run together, a value with `endrer=` in front, `KAPITTEL_5-1-3` with no law, a section without its `§`.
- **Five records name a document the act's own header does not list.** They are kept, flagged with `document_in_the_acts_list: false`, and listed in the manifest.

**No marking is not no change.** The manifest gives coverage by year: no act before 2022 has markings, 1 of 122 in 2022, 34 of 116 in 2023, 93 of 100 in 2024, 126 of 130 in 2025 and 88 of 91 in 2026.

The connector does not look the section up in the law graph. That is done in [`ogl_ontology.lawchain`](../../ontology/README.md), which writes a link only where the section is a node of the graph.

## Local regulations: Norsk Lovtidend avd. II (issue #276)

```bash
curl -O https://api.lovdata.no/v1/publicData/get/lovtidend-avd2-2001-2025.tar.bz2   # 25 MB
curl -O https://api.lovdata.no/v1/publicData/get/lovtidend-avd2-2026.tar.bz2        # 2 MB, rebuilt every night
python -m lovtidend local --pack lovtidend-avd2-2001-2025.tar.bz2 --pack lovtidend-avd2-2026.tar.bz2 \
    --out data/derived/lovtidend
```

It writes `local_regulations.jsonl` (37 MB) and `local_regulations.manifest.json`: one record per regulation that a kommune, a fylkeskommune or a regional state body made under a law, read from the header of its file and nothing else.

- **`legal_basis`**: the header's own list of legal bases (`basedOn`, "Hjemmel"), one entry per link, such as `lov/1981-03-13-6/§26`: the document in the law graph's id (`law:1981-03-13-6`) and the number after `§` as written. A link of another shape (a chapter, an EU act, words) keeps `read: false`. The build looks the number up among the sections of that document; the connector makes no section id.
- **`issued_by`**: the words after "Fastsatt av" (or "Fastsett av", "Vedtatt av") in the header's line, as written, up to the first date written as day, month name and year (a date written another way stays in). Where several bodies share that date, all of them are kept; where each has its own date, only the first. A regulation made "ved kgl.res." has none.
- **`issuer_level`**: `kommune` or `fylkeskommune` only when those words name one of their bodies (kommunestyre, bystyre, heradsstyre, formannskap, byråd, bydelsutval, "… kommune"; fylkesting, fylkesutval, fylkesråd, "… fylkeskommune"). Fylkesmannen, Statsforvalteren and the directorates have none, and neither has a line that names one of them first ("Statsforvalteren i Innlandet i samråd med Innlandet fylkeskommune").
- **`kommune_name`** and **`kommune_county`**: the kommune and county the header's "Gjelder for" names, when it names exactly one kommune ("Lillesand kommune, Agder") and the level is `kommune`. The name is the pack's, as it was then; the pack gives no kommune number and none is made.
- **`applies_to`**, **`title`**, **`date`**, **`published`**, **`date_in_force_raw`**, **`changes_documents`**: as the header writes them.

**What the packs gave on 26 December 2026:** 22,787 regulations (21,153 and 1,634). 20,218 have an issuer read; 13,974 are made by a kommune body and 606 by a fylkeskommune body; 13,572 name one kommune. Their headers list 60,726 links of legal basis; 25 are of another shape. On the law graph of that day, 39,572 links land on exactly one section, 7,020 name a whole document, 100 name a section number that no section of the document has in that graph, and 14,009 name a document that is not in the packs of current law (9,553 a law, 4,456 a regulation). Not being in the packs does not make a document or a section repealed; the packs do not say why it is not there. No link named two sections.

**A regulation missing from the pack of this year is not thereby repealed.** The packs hold regulations as they were announced; whether one is still in force is not in them. Licence as for avd. I.

## Which decrees set a law in force (issue #283)

```bash
python -m lovtidend in-force --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \
    --out data/derived/lovtidend
```

It writes `in_force_decrees.jsonl` (2 MB) and `in_force_decrees.manifest.json`: the regulations titled "Ikraftsetting av lov …", "Delt ikraftsetting av lov …" and the like, each with the laws it is about and the dates of its own field "I kraft fra". The pack of current laws can lag behind them.

- **Found by title.** A decree on an earlier decree ("Endring av delt ikraftsetting …", "Utsatt ikrafttredelse …") has `kind: change`; its date is often the day of that decision and not of entry into force. Delegations, transitional rules and changes to other regulations are not read.
- **The law must stand in both the title and the field "Hjemmel".** They disagree in six files, by a mistake in one of them. Ten titles name the law without date and number, and four files say they are withdrawn. These twenty are left out and listed in the manifest with the reason.
- **Only what begins with a date is a date.** Anything else in the field is kept in `conditions`.
- **Which sections a decree sets in force is not read.** A title without "Delt" is not a statement that the whole law is meant.

On the packs of 19 December 2026: 2,136 decrees (36 of them changes) on 1,866 laws; 11 have no date.

## Which laws and regulations an act repeals whole (issue #554)

```bash
python -m lovtidend repeals --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \
    --out data/derived/lovtidend
```

It writes `repeals.jsonl` (5 MB) and `repeals.manifest.json`. A law that is not in the pack of current law has not thereby been repealed; the sentence in the act that repeals it is the evidence, and each record holds it.

- **Read from Lovdata's marking** (`data-repeal-part` with a whole document) and from the words: "Fra samme tid oppheves lov X", "Forskrift Y … oppheves", and items under "Følgende lover oppheves:".
- **Only whole documents.** "§ 3 i lov X", "lov X § 3", "med unntak av" and "for så vidt gjelder" give nothing, and neither does a law the sentence names on the way.
- **A record does not say the repeal has taken effect.** Some name a later date, and 73 of the documents repealed were still in the pack of current law.

On the packs of 23 December 2026: 5,789 repeals.

## When the run fails

`ok: false` and exit code 1 when there is no law, an id occurs twice (the same law in two packs), a law has no origin line, a law's line names no law decision, or a law decision has years that are not one session. For `local`: no regulation, or one id twice (the same regulation in two packs). Exit code 2 means a pack could not be read, or a file has no id of the form `FOR-…-N`, and nothing was written.

## What it does not hold

- **Laws announced before 2001.** The open packs start on 1 January 2001.
- **Whether Stortinget's date equals the law's date,** and anything else from Stortinget's side. That is step 2.
- **Which section an act changes.** That is step 3 (issue #72).
- **The text of the preparatory works.** The line names them; Lovdata's open data does not hold them.

Licence: this project's contract records NLOD 2.0 for Lovdata's open packs. The page that describes the Lovtidend series names no licence in its text, so the manifest has `licence.verified` false. Attribution: "Kilde: Lovdata, Norsk Lovtidend".
