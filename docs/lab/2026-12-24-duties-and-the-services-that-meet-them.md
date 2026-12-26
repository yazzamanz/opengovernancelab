---
title: "Duties and the services that meet them: 290 sections ask for a service, and our list has none for 97"
type: lab
date: 2026-12-24
status: proposed
source: "Lovdata's open pack gjeldende-lover of 24 December 2026; this project's list of 95 services (core/publish/drafts/service_types.jsonl)"
related:
  issues: [641, 603, 606, 233]
---

# Duties and the services that meet them

**Of 1,000 sections of law that may put a duty on a kommune, two AI models read 290 as asking for a service to someone. For 97 of those, no service on this project's own list of 95 covers what the law asks for.** Nobody has checked the reading. The gap is in our list first of all: it says nothing about whether kommuner give the service.

## What the sections ask for

| What the section asks for | Sections | With a service on the list |
| --- | --- | --- |
| A service to a user | 290 | 193 |
| How a service or a case is handled | 270 | 197 |
| Something the kommune does for itself | 379 | not asked |
| No duty on a kommune found | 61 | not asked |

Sorting first matters. Without it, the 379 sections about the kommune's own organisation, budget and plans would all look like duties without a service.

## The 97

They fall in some clear groups, among them:

- **Private kindergartens:** approval, supervision and four kinds of grant (barnehageloven §§ 14, 14 a, 19, 19 a, 19 b, 19 c and 53).
- **Elections:** early voting, voting at home or in an institution, help to vote.
- **School:** advice on education and work, social advice, follow-up of pupils who are away, sign language, braille.
- **Preparedness:** public shelters, protection against floods and landslides, help to businesses.
- **Building:** supervision, unlawful building, cost sharing for roads and water.
- **Nature and animals:** licence to hunt elk, sick or injured game, access to a vet.
- **Health and care for some groups:** people in prison, children placed outside the home, the advisory unit for drug cases.

## A look at what kommuner show

On the same day we looked for words in the page addresses of the 243 of 357 kommuner whose own list of pages a program may read (the reading of 24 December for the two first laws). These are minimums, since a page can have another name:

| Word in the address | Kommuner of 243 |
| --- | --- |
| Shelters ("tilfluktsrom") | 100 |
| Vet ("veterinær") | 95 |
| Sick, injured or dead game | 91 |
| Grants to private kindergartens | 51 |
| Advisory unit for drug cases | 50 |
| Proposals from residents ("innbyggerforslag") | 38 |

So for these the service exists, and our list should have it. These counts are not on the portal.

## How it was read

- Claude Opus 5.6 and Claude Fable 5.2 read every section, without seeing each other's answers. The question is in `core/ontology/lab/duty_service_reading/question.md`, and all the answers are beside it.
- They sorted 914 of 1,000 the same way. In 113 they differed on the sort, or on whether a service covers the duty or which. A third reading by Claude Opus 5.6, with both answers beside the text, decided.
- Where both named services, only those both named are kept.
- Two models agreeing does not show that they are right. How often they are right is not measured.

## Not done

- Central regulations, laws not in force, duties on the fylkeskommune alone, and the sections of laws that came on the lists of candidates later the same day (issue #606).
- A settled answer on help in accidents (sosialtjenesteloven, the paragraph issue #641 asks about). The two readers differed; the third reading tied it to psychosocial preparedness. Helseberedskapsloven § 2-2 was read as a duty to have a plan, not a service.
- New services on our list for the 97. That is the natural next step.
- A person's reading (#96).
