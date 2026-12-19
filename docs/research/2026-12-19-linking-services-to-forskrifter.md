---
title: "Linking catalogue services to forskrifter: seven methods tested on real data"
type: research
date: 2026-12-19
status: proposed
source: "experiment run on 19 Dec 2026 against the Felles datakatalog download of 18 Dec and the pinned Lovdata packs"
related:
  issues: [8, 23]
  prs: [38]
---

# Linking catalogue services to forskrifter: seven methods tested on real data

The owner asked for research and tests of methods that connect public services to forskrifter. This note records what was measured. It is a note only: no method here is built into the project, and no link from it is emitted.

## Conclusion

**No automatic method is good enough yet.** One method is precise, and it covers 12 of 1,610 services: the service text names the regulation. The best text-similarity ranking puts a correct regulation first for 7 of 40 sampled services.

## How to read the numbers

- The judgements were made by an AI (Claude), not by a lawyer, from regulation titles and opening text, with full-text searches for about 30 pairs. Treat precision as roughly ±15 points.
- The sample is 40 services: the 8 with stated law links, and 32 drawn across 31 authorities. 587 service–regulation pairs were judged: 33 correct, 24 plausible, 527 wrong, 3 unknown.
- One variant (g) was chosen after seeing the failures, so its result is optimistic.
- The judgements are kept in [`data/2026-12-19-service-forskrift-judgements.jsonl`](data/2026-12-19-service-forskrift-judgements.jsonl) and the evaluation output in [`data/2026-12-19-service-forskrift-eval.json`](data/2026-12-19-service-forskrift-eval.json). The scripts were scratch work and are not in the repository, so the run cannot be repeated from the repository as it stands.

## What the data looks like

**Services (1,610).** 1,602 are Altinn resources and 8 are Brønnøysund forms. 292 are message boxes migrated from Altinn 2 with no subject content. There are 77 authorities. The median text (title, description and keywords together) is 533 characters, and 364 services have keywords.

**Mentions of regulations in service text.** No service has a `FOR-` id or a date-and-number citation. 26 contain the word "forskrift": 12 resolve to a regulation in the pack, 7 name a regulation that does not resolve (not in the pack, or repealed), and 7 are generic ("lov og forskrift").

**Regulations.** The pinned pack has 5,276 files. 350 are amending or commencement acts and were left out as candidates, leaving 4,926.

## Results

Coverage is over all 1,610 services. Precision is on the 40-service sample.

| Method | Services with a suggestion | First suggestion correct | Correct among top five | Services with a correct one in top five |
| --- | --- | --- | --- | --- |
| a. Service text names the regulation | 12 | 11 of 12 | 13 of 14 suggestions | 12 of 12 |
| b. Shared law section (the `DELER_LOVHJEMMEL` join on main) | 7 | not ranked | 3 of 19 | 3 of 40 |
| c1. BM25 on regulation title | 1,513 | 3 of 39 | 6 of 192 | 5 of 40 |
| c2. BM25 on title and text | 1,574 | 4 of 40 | 16 of 200 | 13 of 40 |
| d. c2 filtered by ministry | 1,338 | 4 of 37 | 14 of 182 | 11 of 40 |
| d. c2 re-ranked by authority | 1,574 | 7 of 40 | 18 of 200 | 15 of 40 |
| e. Law first, then its regulations | 1,313 | 3 of 36 | 7 of 155 | 7 of 40 |
| f. Combined (a, c2, d, e) | 1,574 | 6 of 40 | 17 of 200 | 14 of 40 |
| g. d re-rank, no delegation acts, abstain on empty text | 1,177 | 7 of 33 | 16 of 161 | 13 of 40 |

Method a was judged on all 12 services it covers; none of them fell in the 40-service sample.

## Why the automatic methods fail

- **Homonyms.** Tree "felling" matched hunting regulations; "forenklet registermelding" matched "forenklet forelegg".
- **Services without content still get matches.** Migrated message boxes matched delegation acts.
- **Right law, wrong document.** Delegation acts, transitional rules and sector-specific regulations rank above the general one.
- **The ministry filter removes true answers.** Brønnøysundregistrene sits under one ministry; its regulations sit under two others.
- **Going through the law inherits the law-title errors.**
- **Topical is not governing.** A regulation about the same subject is not necessarily the one a service rests on.
- **No score separates right from wrong.** None of the logged features (similarity score, title score, authority prior, law hop) told a correct first hit from a wrong one. An honest confidence value cannot be derived from them.

## How many services have a governing central regulation at all

In the sample of 40: 17 have one confirmed, 10 plausibly have one that was not confirmed, 6 appear to rest on a law, a consent or a budget only, and 7 could not be judged (3 of them migrated message boxes). So at most 27 of 40, with 17 confirmed.

## Recommendation

These are the builder's inferences from the measurements, not measurements.

1. **Explicit mention is the only method fit to emit**, as suggested links marked `unreviewed`, with the matched text as evidence. It is not built. The owner decided on 2026-12-19 to keep this work as a note.
2. **Text similarity should not be emitted as links.** The authority re-ranked top five could serve as a candidate list for a human reviewer: a correct regulation was in the top five for 15 of 40 services, against 17 known to have one.
3. **The shared-law join stays context**, as the contract says. 3 of 19 section-level matches were correct.

## Not done, and not verified

- No embedding method was tried; no model was installed.
- The map from authority to ministry (60 authorities) was written from the model's own knowledge and was not checked.
- The law suggestions inside method e were not judged on their own.
- The pack has no repealed or local regulations, so a service resting on one cannot be matched.
- The builder spot-checked the counts (12 services and 14 suggestions for method a; 587 judgements over 52 services) and did not re-judge any label.
