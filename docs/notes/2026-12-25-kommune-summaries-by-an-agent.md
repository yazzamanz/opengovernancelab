---
title: "AI summaries of the kommuner: how an agent writes, checks and hands them in"
type: notes
date: 2026-12-25
status: draft
source: "the owner's requests of 24 and 25 Dec 2026 (summaries for all kommuner, and to make it a job for the external computer); written by an AI session from 74 drafts and the faults found when 1,100 of their sentences were judged one by one"
related:
  issues: [160, 582, 583, 635, 668, 669, 691]
  prs: [413, 672, 714, 722, 726, 739]
---

# AI summaries of the kommuner: how an agent writes, checks and hands them in

Every kommune gets a summary on its page: what is going on, what changes, what hangs together, and what has to be decided, with alternatives. An agent writes it before the build. This note is all an agent needs. The issue (#635) names the batches.

The reader is the ordfører or kommunedirektør of one kommune. They have little time. The text is public and marked as AI's, and each claim leads to its source.

**The rule above all others: no sentence goes further than its facts, headlines and titles included.** In the first ten drafts, 182 of 1,100 sentences did, and 24 more had a source against them. A kommune's leader who meets one wrong sentence about their own budget stops reading.

## 1. The program

```bash
python scripts/kommune_briefs/brief.py batches            # what is left, batch by batch
python scripts/kommune_briefs/brief.py sheet 1151         # figures, national facts, the state's grant, ROBEK, links
python scripts/kommune_briefs/brief.py fetch 1151 URL     # one page, PDF or Framsikt plan, as text (--js: drawn by a script, such as a party's own budget on Framsikt, /polsim/)
python scripts/kommune_briefs/brief.py fetch-draft 1151   # every source a draft already rests on
python scripts/kommune_briefs/brief.py check 1151         # the faults a program can see
python scripts/kommune_briefs/brief.py show 1151          # for the second reader
python scripts/kommune_briefs/brief.py changed 1151       # for the third reader
python scripts/kommune_briefs/brief.py add 1151           # into model_drafts.jsonl
python scripts/kommune_briefs/national_facts.py           # do the national facts still say what their sources say?
```

It needs `pdftotext` (poppler) for PDFs, and Node with Playwright for `--js`. SSB's figures come from the build that is live, so the fingerprint (`figures_sha256`) is the build's own; never make it in another way. Fetched pages go to a work folder outside the repository and are not committed.

## 2. Three roles, three separate readings

Each role is a fresh agent that has not seen the others' notes. Give the reader the text and the sources, never the writer's reasons.

1. **The writer** makes `scripts/kommune_briefs/drafts/CODE.json` (`state: unread`) until `check` says PASS. Where a draft lies there already, skip this step.
2. **The second reader** runs `fetch-draft` if nothing is fetched, then `show`, and judges every sentence and every fact: *holds*, *too far*, or *against a source*. It writes the verdicts down first, with counts, and only then mends the draft and sets `state: judged`.
3. **The third reader** runs `changed`, judges only the sentences and facts that are new, and mends by cutting. When nothing is left, `state: read`. `add` takes no other.

To keep the cost down: one agent takes three or four kommuner; it reads `show`, which has the words around each quote, and opens a whole document only when that is not enough; the program finds missing quotes, typed figures, projections without an owner and texts that are too long, so no reader looks for those.

**The drafts that lie in `drafts/` as `unread`** (59, from 25 December) were written before some of these rules. `rests_on` and `council_unread` were set from the titles and from what the draft says it has not found, not from a new reading of the budget: the second reader confirms both, and looks once more for the council's decision. Mend what `check` finds first. Most often it is a projection without its owner ("SSB venter"), a fact with four quotes or more (split it, or keep the three that carry it), or a pattern that rests on one document.

## 3. The writer

1. `sheet CODE`. Then read the kommune's own budget for 2027 and plan for 2027–2030: the council's decision, the introduction, the economy chapter, the table of the kommune's own targets, the table of savings, investments, and the largest services. Read the decision and the tables to the end before choosing what to tell.
2. No budget among the links? Search the web, then `fetch`. After about six honest tries, use the newest there is and say so.
3. Look for one or two real events outside the budget (a large employer, a school, a landslide, supervision) on a public body's own page. No newspapers.
4. Write. Aim for 3 changes, 3 patterns, 2 or 3 decisions with 2 or 3 alternatives, 1 to 4 lines under `unsure`. One alternative must have the field `Teknologi`. 330 to 850 words, titles counted. Shorter is better: each sentence costs the reader time and must be proved. A lower figure is never called a saving: write «kutt», «reduksjon» or «lavere ramme», not «innsparing» or «spare» (AGENTS.md rule 5). The source's own word may stand in «».

### What the text rests on

`rests_on` is `council`, `proposal`, `older` or `none`. The owner's answer on 25 December was not to wait, so a kommune whose council decision cannot be read gets its summary all the same. The draft then has `council_unread`, and the page says it in a box right under the headline (#739):

- `{"read": "formannskapets innstilling til budsjett for 2027", "dated": "2026-11-24"}`: what was read instead, in 10 to 160 letters without a figure, and its day or null. The page writes it after "KI har i stedet lest".
- `{"read": null, "dated": null}`: no budget was read (`rests_on` is `none`).
- Left out when the text rests on the council's decision. `add` refuses any other text without it, and so does the build (#779): one source must then have a title that says it is the decision on the 2027 budget, such as "Budsjett 2027 og økonomiplan 2027–2030, kommunestyrets vedtak 10. desember 2026" or "Møteprotokoll, kommunestyret 10. desember 2026". Write such a title only for a document that is the decision. A plan from last December is `older`, however well it reads.

No proposal is told as decided.

- A Framsikt chapter named "Budsjettvedtak" is written as if decided also when the publication is only a recommendation. The front page, the introduction and the kommune's own page tell the truth.
- An edition after the vote keeps the kommunedirektør's old text in most chapters. What was changed stands in the decision and in rows named "Politisk vedtak".
- After the budget meeting has been held, write "foreslo", not "foreslår".

### The kommune's own answers on preparedness

`sheet` lists what the kommune answered DSB in its yearly survey, each with an id (`dsb-ku-exercise`) you may name like any national fact. Three things hold:

- It is what the kommune answered. Write "Kommunen svarer selv at …", never that it is so.
- A question the kommune did not answer is not in the list. That is never a "no".
- The rule or advice beside an answer was tied to it by AI and nobody has checked it. No answer shows that the law is broken, so do not say so.

### The climate

`sheet` lists what Norsk klimaservicesenter has computed for the kommune (`climate-sea-level` and the like). Three things hold:

- The figures are computed for a scenario with high emissions. They are not measured, and no forecast for a given year. Say whose they are and for what scenario.
- The rise of the sea is very uncertain. Say so where you use it.
- The allowance for heavy rain is advice, and the same in the whole country. It says nothing special about this kommune, so it is no pattern on its own.

### The committee on the health service (NOU 2026: 12)

`nou12` (emergency primary care to the specialist health service, and small kommuner merging) and `nou-frist` (the deadline, 2 February 2027) are national facts. For a small kommune the merging is the heavier of the two: say it in the title and ask what they will answer.

### Sites that refuse programs

`fetch` asks robots.txt and stops at a refusal. It uses the project's own name, and it judges the new address when a page sends it on. **Never go around a refusal**: no browser's name, no cache, no copy made for the purpose. Note it in `unsure` ("Kommunens nettsider er stengt for programmer") and go on with what is open: SSB, the auditors, the state, a neighbour's joint plans. No program asks for lovdata.no's pages, nor for case papers in meeting portals (Elements, Acos, 360, eInnsyn), which can name private persons. **regjeringen.no is not asked at all, also where it answers:** it refuses programs on some networks, and reading it from another counts as getting around that. Use another publisher (Stortinget, the directorates, Kudos), or a copy published elsewhere, and name the copy. A site whose certificate cannot be verified is not read either: never turn the check off (komrevnord.no, 25 December; Vadsø's draft rests on a report there and does not name ROBEK yet, so it needs other sources). As of 24 December baerum.kommune.no, vadso.kommune.no and statsforvalteren.no refused.

### Hard rules

- **No figure is typed in.** SSB's stand as `{pop:80+:2040}` in the text and in that statement's `facts`. Everything else is told in words: "nær halvparten", "flere titalls millioner". Allowed digits: years, dates, ages, the number of an NOU. `{diff:…}`, `{omsorg:add:…}` and `{skole:add:…}` have no sign: say more or less yourself.
- **Each own fact has 1 to 3 `quotes`**, each 20 to 700 letters, word for word, whole sentences or whole rows. A row carries the statement only with its unit and years, so quote the heading too when they are needed.
- **The facts for all kommuner say where their words stand** (`find`, issue #669): `brief.py` puts it there, and the build looks the words up. A line written before 27 December 2026 has to be made again, since a fact without proof now stops the build.
- **No private person is named**, nor the ordfører. Say the role.
- **`fakta`** is what a source says. Anything you read out of it is **`analyse`**. Alternatives are always proposals.
- A pattern rests on two different documents. A decision has alternatives from different fields, each with an honest `gives` and `costs`.
- Moving money between budgets may be proposed where it makes sense (the owner, 25 December 2026): what it rests on, for and against, who gets less. Never as the only alternative.
- Say what a law requires only when a quoted source says it.
- In ROBEK? The text says so (fact `robek`).
- The state's grant changed after Stortinget's vote (`sheet` has both figures). A budget made from the October figure is told as that.
- The model that writes is named: `generated_by` in the draft, `{"model": "Claude Opus", "version": "5.6"}`, if it is another than the one in `kommuner.json`.

### Words

Plain bokmål, "dere", short sentences, no jargon, no dash as punctuation. "Netto driftsresultat" is explained the first time ("det som er igjen når drift, renter og avdrag er betalt"). The headline is true of this kommune and hardly of any other. The finished summaries in `core/publish/drafts/model_drafts.jsonl` for 5001 and 4647 are the examples to follow.

## 4. The faults that were found, so look for these

| Fault | Example |
| --- | --- |
| A projection told as what will happen | "Tallet går fra … til … i 2040". Say "SSB venter". A forecast by the kommune is the kommune's: "Byrådet venter". |
| A possibility told as certain | `gives`: "Fagfolk får mer tid". Say "kan gi". |
| "Bare", "alle", "først nå", "igjen", "uansett" | "Planen når målet bare i årene med havbrukspenger" |
| One of several reasons told as the reason | The source says "hovedårsaken" |
| Two things of the same name taken as one | The fund as SSB counts it, and as the kommune does. Debt before and after deductions, held against one limit. |
| A share told as a number, or a small share told as few | "Få ansatte har helsefag", when more than half have |
| Right for one year, said of another | Loans cost more than care in 2028, told of 2027 |
| "Over 80 år" for SSB's 80+ | Those who are 80 are counted. Say "80 år og eldre" |
| Out of date | "Eieren har ikke bestemt seg", from a text of October. Say when. |
| A proposal or a trial told as a fixed arrangement | |
| Half a table | Money also set aside; a tax cut partly made up for |
| **The heavy thing left out** | A fund emptied, a large deficit, a school that may close. It stood in the same document. |
| Water and sewage set against care | Fees pay for them, not the same money |
| The title goes further than its text | |

**Cut, do not soften.** Replace the sentence by what the fact says. Never add a claim to mend one. A text that has lost its point after the cuts is written again from the source.

## 5. The draft

```json
{
 "state": "unread", "rests_on": "proposal", "council_unread": {"read": "…", "dated": "2026-11-24"}, "written_on": "2026-12-27",
 "headline": {"kind": "analyse", "text": "…", "facts": ["x-gjeld", "pop:80+:2040"]},
 "summary": [{"kind": "fakta", "text": "…", "facts": ["…"]}],
 "changes": [{"title": "…", "when": "Fra 1. august 2027", "status": "vedtatt", "until": null,
              "fact": {"kind": "fakta", "text": "…", "facts": ["…"]}, "here": {"kind": "analyse", "text": "…", "facts": ["…"]}}],
 "patterns": [{"title": "…", "kind": "analyse", "text": "…", "facts": ["two documents"]}],
 "decisions": [{"title": "A question they must answer?", "when": "2027", "why": {"kind": "analyse", "text": "…", "facts": ["…"]},
                "options": [{"field": "Teknologi", "title": "…", "gives": "…", "costs": "…", "facts": ["…"]}]}],
 "unsure": ["…"],
 "own_facts": {"x-gjeld": {"source": "x-utv", "statement": "…", "quotes": ["word for word"]}},
 "own_sources": {"x-utv": {"publisher": "X kommune", "title": "Økonomiplan 2027–2030", "url": "the ADRESSE line of the fetched file", "read_on": "2026-12-27"}}
}
```

`status` is `vedtatt`, `på høring`, `foreslått`, `pågår`, `ventet` or `uavklart`. `until` is the day after which the change is past, or null. National facts are named by id alone.

## 6. Before the pull request

1. Every kommune in the batch: `check` says PASS and `state` is `read`. Then `add`.
2. `node scripts/source_passages.mjs --only <part of an address>` finds the quotes on the live pages.
3. The full test suite and `scripts/docs_lint.py`, once, at the end.
4. The pull request holds only the new lines in `model_drafts.jsonl` and the drafts that went away. A fault in the program or in this note is its own pull request.
5. It says, per kommune: what the text rests on, sentences judged, cut or corrected, and against a source; which sites refused; and the tokens used in all and per kommune.

QA reads the summary as the leader of that kommune. If more than one sentence in fifty goes too far after all three readings, stop, say which kind of fault it is, and mend this note before the next batch.

A summary goes out of the build by itself when a figure of SSB's that it rests on changes (`figures_changed`). It then has to be read again. SSB publishes new KOSTRA figures in March and June.
