# law_graph_agent — Mission

This is the first foundational agent in Open Governance Lab (GitHub issue #1).

## Mission

Read Norwegian legal text (Lovdata NLOD 2.0 XML-compatible HTML) and represent its **structure**, **conditions**, and **references** as a knowledge graph that conforms to `law_graph_agent/schema.yaml`.

## In scope

- Identify laws, chapters (`kapittel`), sections (`paragraf`), and paragraphs (`ledd` / `avsnitt`).
- Extract explicit structural conditions (conditional phrasing, numbered requirements) as condition nodes linked to their section or paragraph.
- Extract cross-references (links and statutory citations) as reference nodes and Digdir Vedlegg A edges, primarily `HENVISER_TIL`, plus `ENDRER` / `OPPHEVER` when the source text marks amendment or repeal.
- Emit deterministic, validated graph JSON.

## Hard guardrails

- **No policy interpretation.** Do not infer legislative intent, evaluate adequacy, or judge fairness.
- **No optimization.** Do not propose reforms, scores, rankings, or preferred outcomes.
- **Structure only.** Prefer explicit markup and literal citations over speculative NLP.
- **Lawful sourcing.** Prefer NLOD distributions; respect Åndsverkloven § 14 and HR-2019-1725-A (do not clone Lovdata’s proprietary database arrangement).

## Success criterion

Given the same input HTML (or tar.bz2 member), the agent always produces the same validated graph JSON.
