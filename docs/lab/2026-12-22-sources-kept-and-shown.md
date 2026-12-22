---
title: "What each source says, what the build keeps, and what the portal shows"
type: lab
date: 2026-12-22
status: proposed
source: "The owner's message of 22 December 2026 (issue #429); the connectors, build steps and page source of this repository on that day"
related:
  issues: [429, 73, 74, 75, 76, 121, 235]
  prs: [428]
---

# What each source says, what the build keeps, and what the portal shows

The owner said on 22 December 2026 that too little of what the sources say is lifted into the portal. This note goes through every connector and says where the content stops.

## The answer

**The biggest loss is whole datasets, not fields.** Six reads work, are tested and are fed to no build. A reader cannot see any of it. The first two are the consultation before a law and the hearing in Stortinget, which the portal itself says are missing ("Høringen før forslaget er ikke koblet på ennå").

| Read by | What it holds, as counted in the connector's README | In the build | Next step |
| --- | --- | --- | --- |
| `regjeringen consultations`, `consultation-pages`, `consultation-results` | 5,083 consultations from 16 ministries with deadlines; for those of 2025 the case reference and 42,194 responses, most from private persons | No | A page for each consultation: deadline, length, ministry, what came of it. Counts of responses only, never a private person's name |
| `stortinget hearings` | 351 committee hearings in 2025-2026, 343 cases with a hearing, who was on the programme | No | Under each case on the law decision's page: the hearing, its deadline and the number of inputs. Programme lines name people and stay out |
| `regjeringen proposition-statements`, `requests` | What a proposition says of the consultation; Stortinget's requests to the government | No | After the two above, since they need the same page |
| `dfo_statsregnskap appropriations` | The state budget per year and post, 2014 to 2026 | No | First establish the licence. The README says it is not established |
| `altinn_resources resources` | 2,258 resources with the level of the owner | No | Most are access rights and not services. Useful as a "this can be done digitally" mark on a form, not as a page of its own |
| `ssb_pxweb regions`, `tables` | Region codes over time; SSB's list of tables | No | None. They are for the other reads, not for a reader |

`lovtidend changes` and `ssb_pxweb duty-indicators` are also unused on main, and had open pull requests when this was written (#279 and #422, since merged). Pull request #444 takes up the consultations and the hearings.

## Fields inside the sources that are built

| Source | Shown before | Lifted now | Left out, and why |
| --- | --- | --- | --- |
| Oppgaveregisteret (forms) | Title, owner, legal basis | Time, content, deadlines, attachments (#428) | Contact persons: private persons are never kept |
| Felles datakatalog (services) | Title, body | Descriptions (#428) | Contact points and e-mail (may be persons); keywords and life events (few services have them); the raw RDF names |
| KOR (reporting duties) | Nothing | A page for each of the 79 duties and a page that compares them; the duties on the section and the law; a warning when the register's title and code point to different documents | Submissions are shown as written and never multiplied into hours: they are not clearly national totals |
| Sections that ask for reports (this project's reader) | Nothing | On the same page as KOR and on the section, marked "Ikke validert" | Nothing |
| Norsk Lovtidend | Proposal, recommendation, law decision | The days Stortinget dealt with the law, as the line in Lovtidend writes them | The parts of the line the reader did not recognise |
| Stortinget's law cases | Documents, events, votes, short text | Nothing | Codes Stortinget does not explain (kept in the tooltip); which vote an alternative belongs to, given as an id only; minutes |
| Udir | Title, kind, page, date, whether it binds | Udir's own word on the status ("Gyldig innhold") | The text of the pages: no licence was found stated |
| Nav | Title, theme or page, date, citation | Nothing | The text of the letters: a letter may describe a person's case |
| Helsedirektoratet | The comment to each section, whole | Nothing | The law text the page quotes: it is Lovdata's, and the build has it |
| SSB and KOSTRA | Users, cost, forecast, KOSTRA functions | The provision an age limit is written in | Names of codes and tables that the source line already gives |

## How it stays this way

`tests/test_portal_shows_sources.py` fails when the API gives an answer no page asks for, or when a table of the build has a column no page names, unless the list in the test gives a reason. It is a weak check: a name in the page's source does not prove that a reader sees the value. It does not see a connector that no build reads. The first table above is the record of those.

## Not checked

What each publisher offers beyond what our connectors ask for was not gone through here. The READMEs name some: votes per party and questions in Stortinget, the state accounts at DFØ, and Udir's letters of interpretation.
