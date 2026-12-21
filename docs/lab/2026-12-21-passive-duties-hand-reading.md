---
title: "Passive duties: a hand reading of 250 of the 7,600 unmarked sections, and narrower rules for the duty reader"
type: lab
date: 2026-12-21
status: proposed
source: "Lovdata's open packs gjeldende-lover and gjeldende-sentrale-forskrifter, fetched 2026-12-21; Menon 143/2026 and Menon 46/2022 via core/ontology/lab/report_requirements; KOSTRA guide chapter 7 via core/ontology/lab/duty_pattern_test"
related:
  issues: [254, 122, 214]
  prs: [239, 260]
---

# Passive duties: what the 7,600 hits are, and how to find the few that count

Issue #254 asks whether the duty reader should be widened to passive duties ("Det skal utarbeides …"). QA's full-graph run on PR 260 found 7,600 unmarked sections in force with the battery's passive form. This note reads a stratified sample of them by hand, writes narrower rules from what it finds, and tests those rules on a holdout drawn after they were fixed and against the outside lists. It changes nothing in the reader. The data, the labels and the runner are in `core/ontology/lab/passive_duty_test/` and `core/ontology/lab/run_passive_duty_test.py`.

## The answer

1. **The passive form is far too broad: about 3 per cent of its hits put a duty on a kommune.** We estimate 261 such sections among the 7,600 (point estimate; the stratum ranges sum to 155 to 958). Widening the reader with the form as it stands would add some 7,300 false marks.
2. **Almost all of them are where you would expect.** 25 per cent of the passive sections that name a kommune carry a kommune duty, 6 per cent of those in laws with other kommune duties, and none of the 40 read from the other 5,753 (upper bound 9 per cent).
3. **Five narrow rules find about 110 of them at 77 per cent precision.** They fire on 143 sections, not 7,600. On the holdout of 43 rule hits read after the rules were fixed, 33 were right (Wilson 95 % range 62 to 87 per cent). That is roughly 42 per cent of the estimated 261; in-sample recall is 61 per cent and flatters.
4. **Against the outside lists the gain is small, because the misses there are mostly not passives.** Of the 8 Menon 2026 law sections the reader misses, the rules find 3 (pbl §§ 12-1, 12-14, 19-2). Three others (pbl §§ 11-10, 11-11, 12-7) are powers, "kan … gis bestemmelser", and no duty rule should find them. Menon 2022's 10 law sections are all marked already.

## How it was done

The 7,600 sections were split into three strata and drawn by hash, 170 in all (`names_kommune` 80 of 791, `kommune_law_no_kommune_word` 50 of 1,056, `other_law` 40 of 5,753). One AI reader read each section's passive sentences, and the whole section where they were unclear, and asked: does a passive here put a duty on a kommune, a fylkeskommune or one of their bodies, read with the law around it? The definition is wider than `duty_pattern_test/README.md` on one point, the one #254 names: a duty on kommunestyret, barnevernstjenesten or the school counts when the law makes that body the kommune's. A power ("kan") is no duty. A kommune that is only heard, paid or named is no bearer.

After the rules were written, a holdout was drawn with a second salt from the sections not yet read: 50 where a rule fires and 30 that name a kommune where none fires. All 250 labels, with a note each, are in `labels.json`.

## What the false hits are

Of the 147 sections read as `no` in the first sample, most fall in five groups:

| Group | Example | Why the form matches |
| --- | --- | --- |
| Another body acts | "skal godkjennes av departementet", "skal treffes av barneverns- og helsenemnda" | the agent is in the sentence |
| A power | "Kommunen kan bestemme at det skal nedlegges …" | the passive sits inside a "kan" |
| Private parties and courts | tax, company, insurance, court procedure | the form is common legal Norwegian |
| A definition or counting rule | "skal anses", "skal regnes som" | not a duty at all |
| The kommune only named | "skal det innhentes uttalelse fra … kommunestyre" | the kommune is the one heard |

In the `names_kommune` stratum many hits are on "kommunikasjon", which `names_a_kommune` counts as a kommune.

## The rules

All rules read only a passive sentence that is not excluded: no "kan"/"kunne" before "skal", and no other agent ("av departementet", "av nemnda", "Kongen … kan"). The words "fast", "best" and the like at the end of the match are not passives ("skal bu fast").

| Rule | Fires when | Sample (right/fired) | Holdout (right/fired) |
| --- | --- | --- | --- |
| R1 | the kommune or a kommune body is the agent: "skal besørges av kommunen" | 2/2 | 3/4 |
| R2 | the section is in kommuneloven | 8/8 | 18/22 |
| R3 | the chapter title names a kommune | 3/4 | 6/14 |
| R4 | the sentence names a kommune instrument: kommuneplan, "kommunens …" | 1/1 | 2/2 |
| R5 | the chapter is one where the kommune is the authority that acts (`authority_map.json`) | 5/5 | 13/18 |
| R6 | the section also has a kommune body as subject of "skal" | 4/4 | 4/6 |
| **R1, R2, R4, R5, R6** | the proposal | **15/15** | **33/43** |

R3 is left out: chapter titles such as "Kommunale pensjonsordninger" and "Flertallsvalg ved kommunestyrevalg" govern insurers and voters.

R5 is the rule that carries over. Laws often say once who the authority is, and passive procedure follows: pbl § 3-3 and § 12-1 for plans, § 25-1 for inspection, § 32-1 for enforcement; opplæringslova § 28-1 makes the kommune answer for "plikter på … skolen"; barnevernsloven chapter 15 makes barnevernstjenesten the kommune's. The map holds 18 chapters, each with its basis section. It is a table a person can check and extend, not a pattern.

## What the rules miss

In the holdout of sections that name a kommune and where no rule fires, 5 of 30 carry a kommune duty (17 per cent, range 7 to 34): about 100 of the 601. They are election procedure ("Alle stemmesedler skal telles to ganger i kommunen"), a regional plan that "skal legges til grunn for … kommunal planlegging", and duties conditional on a kommune's own decision. A rule for "i kommunen" as place of the act would catch some, at an untested cost.

Two gaps lie in the battery itself, not in the sample:

- Its passive form wants "-es" or "-ast" and so misses short verbs in "-as": "skal vedtas", "skal tas". 170 sections hold only such a passive.
- It allows one word between "skal" and the verb, so "skal kommuneplanens arealdel følges" and "skal berørte offentlige organer … varsles" (pbl § 11-12, a Menon section) are not seen.

## The outside lists

| List | Sections | Not marked by the reader | Of those, with the passive form | Found by a rule |
| --- | --- | --- | --- | --- |
| Menon 143/2026, law sections | 9 | 8 | 6 | 3 |
| KOSTRA guide chapter 7 | 19 | 16 | 4 | 3 |
| Duty test, unmarked sections read as a duty | 6 | 6 | 2 | 0 |

Menon 2026 lists sections behind requirements it wants changed, and three of them are powers. Recall against it should be counted on the five that are duties, or the list should mark powers apart. The KOSTRA guide cites law to place costs, not to list duties: one of the three it "finds" is folkehelseloven § 8, which puts the duty on businesses.

## What the builder can take from this

1. Do not widen the reader with the battery's passive form.
2. If passives are added, add them as a second method with its own label, not as `subject_beside_duty_verb`, from R1, R2, R4, R5 and R6 with the exclusions, and with `method_version` 2. Expect about 140 more candidates at about three in four right.
3. Make the authority map a data table that a person keeps, with a basis section per row, and grow it from each law's competence section (helse- og omsorgstjenesteloven § 3-1, barnevernsloven chapter 15, opplæringslova § 28-1).
4. Fix the two battery gaps above before the next count, so the misses are counted on a fair base.
5. The forms with a kommune body as subject (94 unmarked sections) are a separate and likely larger gain; R6 already leans on them.

## Limits

- One AI reader, reading once. No lawyer has judged a section, and no second reader has read the same ids, so there is no agreement figure.
- The rules were written after the first sample was read. The holdout precision is the fair figure; the recall estimate rests on the stratum estimates and is rough.
- The strata were drawn on the reader as it is (method version 1). A change to the reader changes the population.
- The `other_law` stratum gave no duty in 40, but its population is 5,753, so up to about 500 could still be there.
