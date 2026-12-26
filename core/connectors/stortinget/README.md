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

The list of cases leaves out most of what a law case holds. This command asks for every law case of the session one by one (`sak?sakid=`). **A law decision can also be named by a case that is not a law case**, such as a member's bill handled together with a proposition, so the reference of every case in the list is read, and a case of another type that names a law decision is read in full too (`case_type` says what it is, and the manifest lists them). It then asks for each case's votes (`voteringer?sakid=`), and for the session's lists of law decisions and law remarks (`publikasjoner?publikasjontype=`). That is two calls per case read plus three, each begun at least 0.7 seconds after the one before: 213 calls for 2025-2026. The manifest says how many calls were made.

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
- **Reads chapter, post and amount out of budget decisions.** Only tables that follow "bevilges under" and have `Kap.`, `Post` and `Kroner` in the heading. The amount is the first `Kroner` column; the second is the chapter's sum. Other tables (authorisations, changes during the year) are counted and not read. A state enterprise's result (post 24, "Driftsresultat") has its amount on the last of the rows below it, and is read from there when the parts add up to it; with those four, the budgets for 2026 and 2027 balance to the krone. Any other post row without an amount is left out and counted (`post_rows_without_amount`).

The run fails (`ok: false`, exit code 1) when there are no cases, when an id occurs twice, or when a code is not in the code lists (decision kinds seen so far: `ANMOD`, `BUDSJETT`, `ANNET`, `GRUNNLOV`, `RO`). Exit code 2 means an answer could not be read and nothing was written.

## Recommendations on laws (issue #151)

```bash
python -m stortinget recommendations --out data/derived/stortinget [--before storting_recommendations.jsonl] [--most 900]
```

It lists the committees' recommendations of every session from 2000-2001 on (`publikasjoner?publikasjontype=innstilling`), keeps those on laws ("Innst. 302 L", before 2009 "Innst. O. nr. 20"), and reads each as XML (`publikasjon?publikasjonid=`), the newest first. From 2009-2010 to 2015-2016 the list leaves out the letter that says whether a recommendation is on a law, so for those sessions the connector also asks for the list of cases, which has it. It writes `storting_recommendations.jsonl` and `storting_recommendations.manifest.json`. One read before (`--before`) is not asked for again.

- **Kept are the paragraphs that name a section**, word for word, with the headings over them. A paragraph sums up the ministry's proposal, or gives the view of the committee or a part of it; the heading often says which.
- **The text of the law, and the proposals to vote over, are left out.** They are the law's words and not a reason for them.
- **What is stored names no private person**, since the stored copy is a public file. No field holds a name. A paragraph that seems to name a person, or stands under a heading that does, is left out and counted (`passages_that_name_a_person`), by the same rule as for the bills ([`kudos`](../kudos/README.md)). What an earlier run kept is held to the rule in every run, and the build holds the same rule. Members of Stortinget may be named, as its own text names them: a paragraph that names no one else gets `names_members_only`, anew in every run, and the build lets it through. A member is a whole name on Stortinget's list of representatives for that period (`representanter?stortingsperiodeid=`, one call per period), and a deputy counts where the paragraph lists the committee's members. The list is not stored. A name in the place of a party in a case is always held back, and so are a member whose name is written otherwise than on the list and a minister who was not elected.
- **The proposition's own remarks to each section are not here.** Stortinget's data does not hold the proposition, and regjeringen.no does not let programs read it.

## Committee hearings (issue #74)

For the list alone, with cases and deadlines but no programme and no inputs, add `--list-only`: one request, written to `stortinget_hearing_list_{session}.jsonl`. The published build uses this.

```bash
python -m stortinget hearings 2025-2026 --out data/derived/stortinget
```

It reads the committee hearings of the session (`horinger?sesjonid=`), the programme of each oral hearing (`horingsprogram`), and who sent input (`horingsinnspill` for an oral hearing, `skriftligInnspill` for a written one). It writes `stortinget_hearings_{session}.jsonl`, `stortinget_hearing_cases_{session}.jsonl` and `stortinget_hearings_{session}.manifest.json`. One call per written hearing and two per oral one: 400 calls and about seven minutes for 2025-2026.

- **A hearing is oral or written, and the two are separate hearings** even on the same case. Each is asked at the endpoint for its kind only; Stortinget answers with an error on the other one. A call that fails stops the run. It is never read as "no input".
- **A hearing on several cases gives one row per case** in `stortinget_hearing_cases_{session}.jsonl`.
- **Organisations are kept exactly as Stortinget writes them** (`organisation_as_written`). "NHO" and "Nho" are two strings. Nothing is merged and no organisation number is added.
- **A programme line** has its order, time slot and text. A line with a time slot and more than one part separated by `;` is an organisation followed by the people who appear for it, and the first part is `organisation_as_written`. The first part can also be an item on the agenda ("SENTRALBANKSJEFENS REDEGJØRELSE"); the reader does not tell the two apart. `text_as_written` is the line exactly as Stortinget gives it. A line with one part is a heading, a round of questions, or an organisation written alone; the reader does not decide which.
- **Input** is stored as id and date. **The text of an input is not stored.**
- **The sender of an input is shown only when it is an organisation.** Stortinget's field for the sender is free text that the sender fills in, and many senders are private persons who write their own name. The sender and the title are stored only on a positive sign that the sender is an organisation: the same string, without case and spaces, is an organisation on a hearing programme of the session; or it holds a word that only an organisation's name has (forening, forbund, kommune, AS, …) and has no comma and no "ved", which is how a person adds a workplace. Every other input has `organisation_as_written` and `title` null and `sender_kind` `anonymous` or `private_person` (the source's own words) or `not_shown`. An organisation the reader does not recognise is not shown either; the rule errs that way on purpose.
- **Persons.** A programme line that names people is kept as source text on the hearing (`text_as_written`). No field, id, index or count is made per person.
- The numbers Stortinget gives the status and the kind of hearing are kept next to the names its XML answer gives them (`publisert`, `avlyst`; `komite`, `kontroll`). An unknown number fails the run. A date Stortinget has not set (it writes year 1) is null.

On 19 December 2026, session 2025-2026: 351 hearings, 48 oral and 303 written; 338 on one case, 11 on two, 1 on three and 1 on four, which is 367 rows of hearing and case and 343 cases with a hearing. 42 oral hearings have a programme, with 2,840 lines, 1,803 of them an organisation with named speakers. 7,834 inputs to 305 hearings: the sender is shown for 3,745 (an organisation), 1,581 are anonymous and 269 from a private person by the source's own word, and 2,239 are not shown because nothing says the sender is an organisation. 2,437 different organisation strings are shown, on programmes and inputs together.

**This is participation in the formal channel:** who was on a hearing's programme and who sent input. It says nothing about what came of it, and the number of strings is not a number of organisations.

What the source does not hold:

- **Whether the government has followed up a request** (anmodningsvedtak). `follow_up` is always null here. The government reports this once a year in a white paper, which the [`regjeringen` connector](../regjeringen/README.md) reads.
- **One list of cases across sessions.** A case carried over to the next session is in both sessions' answers with the same id: 133 of the cases in 2025-2026 and 2026-2027. Whoever reads two sessions together must count a case once; `ogl_ontology.storting` does.
- **Laws passed.** The decision list has requests, budget decisions, general decisions and constitutional decisions. A law case is followed through its case record and status.

Not read yet: votes per party and representative, questions. For law cases, vote counts are read (above).

It links nothing. The laws a request names, and the check of budget amounts against DFØ, are in [`ogl_ontology.storting`](../../ontology/README.md).

Licence: Stortinget's terms say NLOD, without a version number. Attribution: "Kilde: Stortinget, data.stortinget.no".

## Riksrevisjonen's audits (issue #634)

```bash
python -m stortinget audits --out data/derived/stortinget
```

It lists every audit Riksrevisjonen has sent Stortinget as `Dokument 3:N` since the session 2023-2024, and reads the control committee's recommendation on each as XML (`publikasjon?publikasjonid=inns-…s`). The recommendation opens with Riksrevisjonen's own conclusions, assessment and advice. It writes `storting_audits.jsonl` and `storting_audits.manifest.json`.

- **Kept, word for word:** the conclusions, the sentences of the assessment where Riksrevisjonen gives one of its grades, and the advice. The committee's remarks, the minister's answer, one board member's own remark, the background and the earlier audit that a follow-up retells are left out. A sentence where the ministry or the committee speaks gives no grade, and one that points back ("Dette er kritikkverdig.") is kept with what it points to.
- **Ministries** are the ones the assessment or the advice names, else the conclusions, else the ones the audit says it is of; `ministries_from` says which. Two that have changed their name get today's.
- **Listed only:** an audit the committee has not finished, and the yearly collections (Dokument 3:1 and 3:2). `read` is false, and nothing is said of what they found.
- riksrevisjonen.no refuses programs, and is not asked.

`grades_of` gives each ministry its own grades: those of the graded passages that name it, or all when the audit is of it alone. `sentences` are the places of those passages in `graded_sentences`.

The run fails when there are too few audits, when more than a tenth cannot be read, or when a ministry is not one of today's.
