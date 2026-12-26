---
title: "Denmark's task catalogue (FORM) as an outside checklist: home nursing and home care"
type: research
date: 2026-12-25
status: proposed
source: "comparison made by an AI agent (Claude Fable 5.2, working as an outside contributor) on 25 Dec 2026, from FORM version 2.28.3 read once from api.form-online.dk, the project's draft service types in core/publish/drafts/service_types.jsonl, and the law texts in the portal's own data files"
related:
  issues: [596]
  prs: []
---

# Denmark's task catalogue as an outside checklist: home nursing and home care

> **Read this first.** An AI agent (Claude Fable 5.2) made this comparison on 25 Dec 2026. No lawyer and no person who knows Danish or Norwegian care law has read it. Danish law is not Norwegian law. **A gap in the table is a question to look into, never a finding** that Norway or this project lacks something. The words that describe the Danish tasks are the agent's own; FORM's text is not copied here, because the service states no licence that we found.

## What was compared

- **The Danish side:** FORM, the Danish public sector's shared catalogue of tasks, version **2.28.3** (the file says it was made on 2 Dec 2026), fetched once on **25 Dec 2026 at 17:05 UTC** from `https://api.form-online.dk/resources/`. The site has no `robots.txt` (the address gives 404). The whole catalogue holds 3,330 tasks, and 1,225 of them name the kommune as an authority.
- **The area:** home nursing and home care. In FORM that is three groups: 20.10.20 (kommune nursing), 26.11.02 (care for the elderly) and 26.11.05 (help for people with reduced ability to function). Together they hold 22 tasks. **21 name the kommune** and are in the table. The one left out, 20.10.20.30, is acute nursing run by the region.
- **The Norwegian side:** the 95 draft service types in `core/publish/drafts/service_types.jsonl` as they stand on `main` at commit `1b9618b6`. They are drafts by an AI session and marked `unreviewed`.
- **Norwegian law:** read from the portal's own data files (`https://forvaltningstvilling.no/data/doc/`, law data of 24 Dec 2026): helse- og omsorgstjenesteloven (hol, LOV-2011-06-24-30), pasient- og brukerrettighetsloven (pbrl, LOV-1999-07-02-63), forskrift om habilitering og rehabilitering (FOR-2011-12-16-1256) and kvalitetsforskriften (FOR-2003-06-27-792). No page at lovdata.no was asked for.

## How to read the table

- **Same** means that one of our service types seems to cover the same help to the same people. It does not mean that the rights or the conditions are the same.
- **Missing here** means that we found a section of Norwegian law that suggests a duty of this kind, and no service type of ours for it.
- **Not in Norway** means that the task is not the kommune's in Norway, as far as the law we read says.
- **Unsure** means that the agent could not place it. The line says why.

## The table

| FORM number | The Danish task, in our words | Result | Our service type, or the Norwegian section | Why |
| --- | --- | --- | --- | --- |
| 20.10.20.05 | How the kommune sets up its nursing, also through private providers | Unsure | none; hol § 3-1 fifth paragraph | This is about how the service is run, not help that a person gets. The Norwegian rule that a kommune may give the service itself or by agreement with others is in hol § 3-1. Our service types describe help to people, so it is not clear that this should be one. |
| 20.10.20.10 | Deciding who gets home nursing, after a doctor has referred the person | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | The decision belongs to the service (hol § 3-2 first paragraph no. 6 a, pbrl § 2-1). We found no rule in the files read that asks for a doctor's referral in Norway. |
| 20.10.20.15 | The nursing itself in the home | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | Health services in the home, hol § 3-2 first paragraph no. 6 a. |
| 20.10.20.20 | Health advice, guidance and seeking out people who may need nursing | Missing here | hol § 3-3 first paragraph | The kommune shall promote health and prevent illness, among other things by information, advice and guidance. Our type `service-type-opplysning-raad-og-veiledning` rests on sosialtjenesteloven § 17 and is about social services, so it is not the same. |
| 20.10.20.25 | Making sure the home nurses have the common care aids they need | Unsure | closest: forskrift om habilitering og rehabilitering § 9 | The Danish task reads as equipment for the nurses' work. The Norwegian section is about aids for the patient or user. They may not be the same thing. |
| 26.11.02.10 | Preventive work so that elderly people keep their abilities | Missing here | hol § 3-3 first and third paragraph; hol § 3-2 first paragraph no. 1 | The service shall work for welfare and activity measures for the elderly. We have no service type for prevention among the elderly. We found no section on preventive home visits in the files read. |
| 26.11.02.20 | Working together with volunteers and local groups in elderly care | Missing here | hol § 3-10 third paragraph | The service shall make room for cooperation with voluntary organisations. This is a duty on how the kommune works, so it may not belong among service types. |
| 26.11.02.30 | One joined offer of care, practical help and rehabilitation for the elderly | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | Norway has no joined offer by that name in the law we read, but the parts are there: hol § 3-2 first paragraph no. 5 and no. 6 a and b. hol § 4-1 a asks that the whole offer hangs together. |
| 26.11.02.40 | The elderly person's free choice between providers of care and meals | Unsure | none found | A search of hol for "brukervalg" gave nothing. A kommune may use private providers (hol § 3-1), but we found no duty to offer a choice. We did not read kommuneloven or the procurement rules for this. |
| 26.11.02.50 | Inspection of elderly care | Not in Norway | hol § 12-3 | In Norway the state's Statsforvalteren inspects the kommune's care services. It is not the kommune's own task under the law we read. |
| 26.11.05.03 | General offers that activate people and prevent need for help | Missing here | hol § 3-3 third paragraph | Our closest type, `service-type-dagaktivitetstilbud-demens`, is only for people with dementia who live at home (hol § 3-2 first paragraph no. 7). |
| 26.11.05.05 | Assessing a person who asks for personal help and care | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | The assessment and the decision are part of the service. pbrl § 2-1 gives the right, and pbrl § 2-7 says which rules hold for the decision. |
| 26.11.05.10 | Delivering the help, with a choice between providers | Unsure | none found | The delivery itself is covered by `service-type-helse-og-omsorgstjenester-i-hjemmet`. The duty to offer a choice is the same open question as in 26.11.02.40. |
| 26.11.05.15 | Personal help and care, such as help to wash and dress | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | Personal assistance, hol § 3-2 first paragraph no. 6 b. |
| 26.11.05.20 | Practical help in the home, such as cleaning and washing clothes | Same | `service-type-helse-og-omsorgstjenester-i-hjemmet` | Practical help is named in hol § 3-2 first paragraph no. 6 b. |
| 26.11.05.25 | Meals for people who cannot cook for themselves | Missing here | kvalitetsforskriften § 3; hol § 3-2 first paragraph no. 6 b | The regulation asks for fitted help at meals. Meals brought to the home may be a part of practical help and not a service of its own; we found no section that names it. |
| 26.11.05.30 | A short, time-limited course of rehabilitation before other help is given | Same | `service-type-habilitering-og-rehabilitering` | hol § 3-2 first paragraph no. 5. We found no Norwegian rule that rehabilitation must be tried before other help. |
| 26.11.05.35 | Relief for a spouse, parent or other close person who cares for someone | Same | `service-type-stoette-til-paaroerende` | hol § 3-6 no. 2, relief measures. |
| 26.11.05.40 | Support with advice and training in daily skills for people with much reduced ability | Unsure | closest: `service-type-helse-og-omsorgstjenester-i-hjemmet` and `service-type-stoettekontakt` | hol § 3-2 first paragraph no. 6 b names "opplæring" as part of personal assistance. Whether that is the same help as the Danish one, we cannot say. |
| 26.11.05.42 | Support for people who are homeless or may become so | Unsure | closest: `service-type-bistand-til-bolig` and `service-type-midlertidig-botilbud` | Ours are about getting and keeping a home; the drafts name sosialtjenesteloven § 15 and § 27 as their basis, and we did not read that law for this note. The Danish task is about support and skills for the person. Follow-up in the home may lie in hol § 3-2 first paragraph no. 6 b. |
| 26.11.05.45 | Retraining and rehabilitation in the home for the elderly | Same | `service-type-habilitering-og-rehabilitering`; also `service-type-fysioterapi-og-ergoterapi` | hol § 3-2 first paragraph no. 5. |

## The count

Of 21 Danish kommune tasks: **9 same, 5 missing here, 1 not in Norway, 6 unsure.**

## The questions the gaps raise

Each of these is a question for a person who knows the field, not a proposal to add a service type.

1. Should prevention and health advice in the care services (hol § 3-3) be a service type? Three Danish tasks point there: 20.10.20.20, 26.11.02.10 and 26.11.05.03.
2. Is a meal brought to the home a service of its own in Norwegian kommuner, or always a part of practical help? (26.11.05.25)
3. Do duties on how the kommune works, such as cooperation with volunteers (hol § 3-10), belong among service types at all? (26.11.02.20 and 20.10.20.05)
4. Is there a Norwegian rule on free choice of provider that we did not find? (26.11.02.40 and 26.11.05.10)

## What was not checked

- Only the three FORM groups above were read. The groups next to them, 26.11.10 and 26.11.12 (group-based and time-limited support, treatment for drug users, sheltered work and more), were left out.
- The other way round was not checked. Our types `service-type-plass-i-sykehjem`, `service-type-brukerstyrt-personlig-assistanse`, `service-type-stoettekontakt`, `service-type-dagaktivitetstilbud-demens` and `service-type-individuell-plan-og-koordinator` have no Danish task in these three groups. They may have one in another group.
- The Danish laws that FORM names were not read. The Danish tasks are understood from FORM's short descriptions only.
- "None found" means that a search of the law files named above gave nothing. Other Norwegian laws and regulations were not read.
- The whole comparison was made once, by one AI agent, with no second reader.
