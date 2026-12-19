# Stortinget connector

Package `stortinget` (issue #53). It reads the cases and decisions of one session from Stortinget's open data service and writes one record for each.

```bash
python -m stortinget session 2026-2027 --out data/derived/stortinget
```

It writes `stortinget_cases_{session}.jsonl`, `stortinget_decisions_{session}.jsonl` and `stortinget_{session}.manifest.json` (counts per type, status and kind, checksums of the two answers, `ok`). The answers carry the time they were made, so the checksums differ on every fetch and cannot tell whether the content changed. Session 2025-2026 is about 3 MB. Nothing is committed.

| Source | What |
| --- | --- |
| `https://data.stortinget.no/eksport/saker?sesjonid=…&format=json` | Every case of the session: title, type, status, documents, committee, topics, proposers. |
| `https://data.stortinget.no/eksport/stortingsvedtak?sesjonid=…&format=json` | Every decision of the session, with its text as markup. |

Two calls per session. The service allows 100 calls a minute.

## Law cases in full (issue #71)

```bash
python -m stortinget law-cases 2025-2026 --out data/derived/stortinget
```

The list of cases leaves out most of what a law case holds. This command asks for every law case of the session one by one (`sak?sakid=`). **A law decision can also be named by a case that is not a law case**, such as a member's bill handled together with a proposition, so the reference of every case in the list is read, and a case of another type that names a law decision is read in full too (`case_type` says what it is, and the manifest lists them). It then asks for each case's votes (`voteringer?sakid=`), and for the session's lists of law decisions and law remarks (`publikasjoner?publikasjontype=`). That is two calls per case read plus three, with 0.7 seconds between calls: 213 calls and about four minutes for 2025-2026. The manifest says how many calls were made.

It writes `stortinget_law_cases_{session}.jsonl`, `stortinget_publications_{session}.jsonl` and `stortinget_law_cases_{session}.manifest.json`.

What a `storting_law_case` holds:

- **`publications`**: every document Stortinget lists for the case, with Stortinget's own id (`storting:publication:inns-202526-372l`, `…:vedtak-202526-072`), the number Stortinget gives its kind (`type_code`) and the name the XML answer gives that number (`type_name`: `regjering`, `dok8`, `innstilling`, `lovvedtak`, `lovanmerkning`, `referat`). A number without a name fails the run.
- **`proposition_ids`**: the proposition has no id at Stortinget. Its address is the government's resolver, and the id is taken from it: `regjeringen:document:PRP202520260042000DDDEPIS`. It is never read from the link text. A case without a proposition has none.
- **`law_decision_ids`** and **`law_remark_ids`**: the law decisions and law remarks in that list. A part of the reference that cannot be read as a range ("Lovvedtak 9-3", years that are not one session) is kept in `reference_parts_not_read` and listed in the manifest.
- **`law_decision_ids_in_reference`** and **`law_remark_ids_in_reference`**: the ones the case's reference text names, where "Lovvedtak 91-96 (2024-2025)" gives six ids. The two are kept apart: a document named in the text is not thereby published.
- **`events`**: the dated events of the handling, in Stortinget's order, each with its code (`FREMMET`, `BEH1LOV`, `LOVVEDT`, …) and the name of the step it belongs to. **Stortinget does not document the codes. They are kept as given and no meaning is added.** Stortinget writes year 1 for an event without a date; those have `date: null`.
- **`votes`**: id, time, topic, whether it was adopted, and the counts for, against and absent. Who voted what is not stored, and no person is.

The manifest sets the session's list of law decisions against the cases: for 2025-2026, 96 law decisions are listed and the 104 law cases refer to all 96. One case of another type names a law decision and is read too.

Not claimed: that votes are complete before session 2011-2012, when Stortinget's vote data starts.

What the connector does to the answers:

- **Builds ids from Stortinget's own numbers**: `storting:case:{id}` and `storting:decision:{id}`.
- **Gives the numeric codes their names.** The JSON answer has case type, status and document group as numbers. The names are the ones the XML answer gives for the same cases.
- **Turns the decision text into plain text**, one line per paragraph or table row.
- **Reads chapter, post and amount out of budget decisions.** Only tables that follow "bevilges under" and have `Kap.`, `Post` and `Kroner` in the heading. The amount is the first `Kroner` column; the second is the chapter's sum. Other tables (authorisations, changes during the year) are counted and not read. A post row without an amount is left out and counted (`post_rows_without_amount`): four in the 2026 budget, all post 24 "Driftsresultat", where the parts are on the rows below.

The run fails (`ok: false`, exit code 1) when there are no cases, when an id occurs twice, or when a code is not in the code lists (decision kinds seen so far: `ANMOD`, `BUDSJETT`, `ANNET`, `GRUNNLOV`). Exit code 2 means an answer could not be read and nothing was written.

What the source does not hold:

- **Whether the government has followed up a request** (anmodningsvedtak). `follow_up` is always null here. The government reports this once a year in a white paper, which the [`regjeringen` connector](../regjeringen/README.md) reads.
- **One list of cases across sessions.** A case carried over to the next session is in both sessions' answers with the same id: 133 of the cases in 2025-2026 and 2026-2027. Whoever reads two sessions together must count a case once; `ogl_ontology.storting` does.
- **Laws passed.** The decision list has requests, budget decisions, general decisions and constitutional decisions. A law case is followed through its case record and status.

Not read yet: votes per party and representative, questions, hearings. For law cases, vote counts are read (above).

It links nothing. The laws a request names, and the check of budget amounts against DFØ, are in [`ogl_ontology.storting`](../../ontology/README.md).

Licence: Stortinget's terms say NLOD, without a version number. Attribution: "Kilde: Stortinget, data.stortinget.no".
