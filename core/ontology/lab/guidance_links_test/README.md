# How the links from rundskriv and veiledere to sections are judged

`ogl_publish.citedin` ties a page of a public body's document to the sections it names (issue #152). This folder holds the test of it, on Udir's documents. The program, this question and the draw were committed and pushed before any drawn place was judged.

## The draw

A place is one page and one section. Places are put in the order of `sha256("guidance-links-test-1|" + page id + "|" + section id)` and taken from the top. Nobody picks.

| Group | Drawn from | Number |
|---|---|---|
| `tied` | places where the page is tied to the section | 60 |
| `too_old` | places where the number was found and the page is not tied, since it was last changed before the law took effect or the section got its number | 20 |

`sample.json` holds the ids. `python core/ontology/lab/run_guidance_links_test.py draw …` writes the passages and the sections' text for the readers, in one order that does not show the group. That file is not committed: the passages are Udir's.

**Version 2.** Version 1 refused every section that was changed on a day when any other section of the law was moved. Both readers found 9 of its 20 drawn refusals to be true links. Version 2 refuses such a section only when another section says it had the number until then, or when ten or more sections were moved that day. Its rules and its draw (`sample_2.json`, with `guidance-links-test-2|` in the order) were committed and pushed before any place in it was judged: 40 `tied`, 20 `too_old`, and `newly_tied`, the places version 1 refused and version 2 ties (20, or all when there are fewer). Some places can be in both draws.

**Version 3.** Version 2 tied 3 of 40 drawn places wrongly: "Økonomiforskriften til barnehageloven § 7" to the act, a repealed section inside a range, and a citation of the penal code of 1902 on a page changed a month after the new one took effect. Version 3 refuses the first two kinds. The third stays a known fault. Its draw (`sample_3.json`, `guidance-links-test-3|`), again pushed before it was judged, has 40 `tied` and the `newly_refused` (20, or all when there are fewer), where `yes` means that a true link was left out. The runner draws only the newest version's sample; the code of an earlier draw is in the commit that made it.

## The question

**Does the passage, where it says `words`, mean this section, with what the section is about today?** `same_section` is `yes` or `no`.

- `yes`: the passage says something about the rule that stands in the section. Later changes of wording do not matter while the section is about the same thing.
- `no`: the passage means a section of another law, or the number has since been given to a rule about something else. `why` says which.
- When the passage only gives the number and says nothing of the rule, judge from the law, the page's date and what the passage is about. If that does not settle it, `same_section` is `no` and `why` is `cannot_tell`.
- Judge from the row given. A reader may use what they know of the law, and says so in `note`.

For `tied` and `newly_tied`, `yes` is right. For `too_old`, `yes` means that a true link was left out.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the program.
- `labels.json`: a second reader's, a separate AI agent that got this question and the rows, and was not told the group.
- `sample_2.json`, `labels_2_builder.json`, `labels_2.json`: the same for version 2, and so on.
- `counts.json`: the figures, with checksums of the draw and the labels.
