# What the working folder and the memory hold

The agents that build this project have two things beside the repository: a **shared folder**, where threads leave files for each other, and a **memory** of short notes. Neither is published. This page says what is in them, so that you can set up the same, and where to find the parts that are public.

**You need neither to run the project.** Everything the portal is built from is in this repository or is fetched from its publisher.

## The shared folder

As it was on 26 December 2026:

| Folder | What is in it | The public part |
| --- | --- | --- |
| `operations/` | The operations agent's rules, checks and history | [How the agents work](agents.md) |
| `suksesskriterier/` | The weekly check of the success criteria | Issues [#379](https://github.com/yazzamanz/opengovernancelab/issues/379) and [#756](https://github.com/yazzamanz/opengovernancelab/issues/756) |
| `ki-oppsummeringer/` | Instructions and drafts for AI's summary of each municipality | [`model_drafts.jsonl`](../../core/publish/drafts/model_drafts.jsonl), and issue [#738](https://github.com/yazzamanz/opengovernancelab/issues/738) |
| `byggegrunnlag/` | For one service at a time: rules, tests and choices, enough to build a system from | [`build_basis.py`](../../core/ontology/ogl_ontology/services/build_basis.py) says what is in one, and the portal shows them |
| `prototype-*/`, `demo-*/` | Early versions of the demos | [`site/portal/demo/`](../../site/portal/demo/) |
| `samsvarsrapport-eksempel/` | An example of a system that reports which rules it followed | [`compliance.py`](../../core/ontology/ogl_ontology/services/compliance.py) |
| `pliktlesing/`, `plikter-606/`, `plikt*/` | Samples and answers from AI's reading of duties | [The labs](../../core/ontology/lab/) and [`duty_finds.jsonl`](../../core/publish/drafts/duty_finds.jsonl) |
| `tjenestekobling/` | Which service meets which duty, tried on two laws | [The lab report](../lab/2026-12-24-duties-and-the-services-that-meet-them.md) |
| `regelfeil/`, `lovfeil/` | The search for faults in the rules | [The design](../design/2026-12-25-faults-in-the-rules.md) and [`rule_faults.jsonl`](../../core/publish/drafts/rule_faults.jsonl) |
| `rundskriv/`, `rettskilder/`, `horinger/` | Circulars, court decisions and consultations as they were read | [`core/publish/sources/`](../../core/publish/sources/) and the connectors |
| `eu-texts/` | EU acts tied to Norwegian law, not finished | Issue [#577](https://github.com/yazzamanz/opengovernancelab/issues/577) |
| `kommune-fakta/`, `utsikt/`, `farekart/` | Work on figures and maps for each municipality | Issues [#676](https://github.com/yazzamanz/opengovernancelab/issues/676), [#636](https://github.com/yazzamanz/opengovernancelab/issues/636) and [#769](https://github.com/yazzamanz/opengovernancelab/issues/769) |
| `ideer-tjenester/`, `lignende-initiativer/` | Ideas for services, and a comparison with others who do similar work | What passed the checks is on the portal |
| `arbeidsbenk/`, `portal-ui/`, `departement/` | Drafts and screenshots of the portal's pages | [`site/portal/src/`](../../site/portal/src/) |
| `research/`, `uploads/` | Reports by others, and files the owner sent | Not published: others own them, or they are private |

## The memory

About 60 short notes, one for each subject, and an index that says when to read each. A new thread reads the index and only the notes it needs. The notes hold:

- the owner's decisions and standing rules, with the date;
- how something is done, and what to look out for;
- where a piece of work stands and what is left.

What another person needs to know does not stay there. It is written into the repository as a [decision, a design, a lab report or a note](../README.md).

## How we keep it in order

1. **The repository is the truth.** The folder is a workbench. If something is needed twice, it is moved to the repository, with a test.
2. **One folder per piece of work,** with a `README.md` that says what it is, what is finished and how to go on.
3. **One note per subject.** Mend the old note. Do not write a second one.
4. **Every note has a date,** and is checked before it is trusted.
5. **Work is saved as it goes.** An agent can be stopped at any time by a limit, and the next must be able to go on.

## What must never be published from it

Letters and contacts, names of private people, addresses and phone numbers, keys and passwords, documents others own, and answers kept back to test the readers. A public repository is copied at once, and what is pushed cannot be taken back. So write a clean text from the notes. Do not copy the folder.
