# The further word rules and the reading by AI, and how they were judged

`ogl_ontology.duties.otherwords` marks sections in forms the first duty reader does not know (issues #327, #375). Two AI models then read every section that names a kommune and that the first reader does not mark. The result and its limits are in `docs/lab/2026-12-22-more-kommune-duties-rules-and-ai.md`.

| File | What it is |
|---|---|
| `sample.json` | `marked`: all 304 sections the further rules mark, nothing drawn. `unmarked`: 277 sections they do not mark, from the 300 unmarked ones of the shared sample of `model_reading_test` (PR #476) |
| `labels_builder.json` | Opus 5.6's answer to each of them. The file has this name because `labelled_counts.py` asks for it; the builder session did not label |
| `labels.json` | Fable 5.2's answer |
| `counts.json` | the count of the rules, held to their version |
| `ai_reading.json` | every one of the 4,407 sections with Opus' answer, and Fable's where it read the section |
| `for_a_lawyer.json` | the 127 sections where the two disagree, with the words in question |

The question is `model_reading_test/question_duty.md`, word for word. The readers were not told which sections the rules mark. The rules were fixed and committed (6d8c541) before anyone who wrote them saw the sample or an answer.

`python core/ontology/lab/run_duty_other_words_test.py GRAPH.json` makes the figures again and calls no model.
