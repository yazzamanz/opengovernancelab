# Sections that never name a kommune: what two AI models said (issue #606)

**First batch:** every section in force in valgloven, barnevernsloven, opplæringslova and barnehageloven that was on no list of duties and that no model had read. 273 sections, in the build of 22 December 2026. The laws were chosen because the check of issue #594 found most of the clear misses there; within a law nothing was chosen. A few name an election board that the earlier round did not know as a body of a kommune.

| File | What it is |
|---|---|
| `question.md` | the question, as both models got it: that of `model_reading_test`, with rules for schools, for roles anyone can have, and for rights |
| `ai_reading.json` | the answer of Opus 5.6 and of Fable 5.2 to each section, unreviewed |

Each model read all 273 without the other's answers. Both got up to 14 sections of the same law that name a kommune, to see who acts. They agree on 266 (kappa 0.95). Both say duty for 112, of which 38 are borderline by at least one. Those 112 are in `core/publish/drafts/duty_finds.jsonl`.

| Law | Read | Duty by both | Of them clear |
|---|---|---|---|
| Valgloven | 66 | 24 | 13 |
| Barnevernsloven | 92 | 11 | 8 |
| Opplæringslova | 90 | 62 | 53 |
| Barnehageloven | 25 | 15 | 0 |

An AI session of the same model as the first reader looked at 15 of the clear ones and 10 of the noes, drawn with seed 606, and would have changed none. That is a check for slips and not a measure of how often they are right. No person has read them.

**Second batch, the same day:** the same kind of section in the 56 other laws and the 142 regulations with at least three sections on the lists: 3,301 and 3,268 sections, in 51 parts. Each part was read by both models apart, with up to nine sections of the same document that name a kommune. Both say duty for 107 in laws (34 clear) and 468 in regulations (230 clear); they agree on 3,234 and 3,217 (kappa 0.75 and 0.94). `ai_reading.json` holds both batches, 6,842 sections, as the models answered. The build leaves out 15 of the 687 finds: 12 fall only on an election board that is not a kommune's, and 3 are chapters whose words are also found in a chapter inside them (`core/publish/ogl_publish/steps/moreduties.py`). The result is in `docs/lab/2026-12-24-kommune-duties-against-a-delegation-register.md`.
