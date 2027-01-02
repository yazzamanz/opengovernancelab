# Start this in your own country

This project began in Norway. Anyone may take it and start the same work for another country: a state, a municipality, a university or a group of volunteers. The code is [Apache-2.0](../../LICENSE), and you need no permission from us.

**What you can expect.** The way of working, the rules, the checks and the database can be taken over now. The readers of Norwegian law and the text on the portal cannot: they are made for Norway, and you replace them. We tried it on 26 December 2026 with one Act from the United Kingdom. The law came through to the database and the read API. The portal's own pages did not open it. [What works and what does not](#what-works-today-and-what-does-not) has the whole result.

| Read this | When |
| --- | --- |
| This page | First |
| [Which sources to find](sources.md) | You want to know what data your country needs, and which parts to skip at first |
| [How the agents work](agents.md) | You want AI agents to build it with you |
| [What the working folder holds](project-folder.md) | You want to set up the shared folder and memory the agents use |
| [Norwegian words in the code](glossary.md) | A name in the code makes no sense |
| [The first law](../../Examples/first-law/README.md) | You are ready to run something |

## The idea in short

1. **Law as a graph.** Every law, section and reference becomes a row with a fixed id, so a program can ask what rests on what.
2. **Facts beside the law.** Services, users, costs, forms and hearings are tied to the sections they concern. Every fact links to its source.
3. **AI reads across, people decide.** AI writes summaries and proposals, always marked as AI, and never decides. The principle is in [AGENTS.md](../../AGENTS.md#what-we-build-ai-analysis-with-people-in-control).
4. **A page for each role.** A mayor, a ministry adviser and a lawyer each open a page that says what is changing and what they must decide.

## Start in seven steps

### 1. Decide what must be decided by a person

Write down, before any code:

- Who owns the project and answers for it. Say on every page that it is not a public body's service, if it is not.
- Which law is open to reuse in your country, and on what ground. Norway's ground is in [the contract, section 6](../contract/CONTRACT.md). It is Norwegian law and does not hold for you.
- What your privacy law asks. Ours are the hard checks in [`privacy.py`](../../core/publish/ogl_publish/privacy.py), and some of them look for Norwegian identity numbers and words.
- Who the first reader is, and one question that reader has. Start with one role and not nine.

### 2. Make your own copy

Fork the repository, or copy it, and run the tests as in the [README](../../README.md#quick-start). Before you publish anything, make sure that nothing in your copy points at ours:

- **Turn off the scheduled workflows** in `.github/workflows/`. They read Norwegian sites and keep files on this repository's releases. Take back one at a time, when it reads your own sources.
- **The count of page views.** Set your site's address in [`teller.js`](../../site/portal/src/teller.js) (`LIVE_SITE`), and your countries, time zone and the endings of your municipalities' domains in [`teller.mjs`](../../netlify/lib/teller.mjs). With another address in `LIVE_SITE` than your own, nothing is counted. The privacy statement says what is counted: change both together.
- **Readers' reports.** Set `FEEDBACK_REPO` to your own repository where the site is hosted. Without it, a report from your readers becomes a public issue in the Norwegian project ([`feedback.mjs`](../../netlify/functions/feedback.mjs)).
- **Names and addresses.** Put your portal's name, its address and your repository's address in [`address.json`](../../core/publish/ogl_publish/address.json). The build's own code reads them there. Take `earlier_address` away unless your portal has moved from another address. The pages and other files still write ours: find the rest with `grep -rn "yazzamanz/opengovernancelab\|forvaltningstvilling" --exclude-dir=docs .` and change them.
- **Name and owner.** Give the portal a name of your own, write your own [privacy statement](../../site/portal/src/privacy.js) and your own contact in [SECURITY.md](../../SECURITY.md).

### 3. Bring in one law

Follow [the first law](../../Examples/first-law/README.md). It takes one Act from its publisher to the database in two commands. Then write the same small reader for a law of yours. Choose one that gives local government a clear duty, such as care for the elderly.

### 4. Bring in all the law

- Prefer the publisher's own bulk files to page by page reading. Obey `robots.txt`, and never go around a robot check.
- Keep the checks from the example: every word of a section is in the graph, in order, and the number of sections is the number in the file.
- Add references between sections. Take the links the publisher has made first. Read citations from the text only after that, and count on a drawn sample how often you are right.
- Change the limits in [`check_graph.py`](../../scripts/check_graph.py). It asks for ten named Norwegian laws and at least 4,000 documents.

### 5. Tie on services and figures

Take one service area the whole way before you take the next: the law, who has the right to it, how many use it and what it costs. [Which sources to find](sources.md) says what each Norwegian source gives, so that you can look for yours.

If your country has a service catalogue in the EU's vocabulary CPSV-AP, the connector [`public_services`](../../core/connectors/public_services/README.md) reads it as it is, with `ogl-public-services rdf FILE --key NAME --jurisdiction XX`.

### 6. Build the page for your first role

The text of the portal stands inside the scripts in [`site/portal/src/`](../../site/portal/src/), in Norwegian. There is no file of translations yet ([#786](https://github.com/yazzamanz/opengovernancelab/issues/786)). The database and the read API do not depend on it, so you can also write a new page of your own over the API. What a role's page must do is in [AGENTS.md](../../AGENTS.md#what-we-build-ai-analysis-with-people-in-control), and how we test it with tasks is in [the persona workbenches](../design/2026-12-22-persona-workbenches.md).

### 7. Set up the agents, and publish

[How the agents work](agents.md) has the roles, the rules and texts to start them with. The portal is plain files and runs on any web host ([ADR 0003](../adr/0003-static-export-for-hosts-without-a-server.md)).

Do not publish before someone other than the author has opened the pages, followed the links and checked the figures against the source.

## What works today, and what does not

Tried on 26 December 2026 with the Care Act 2014, read from legislation.gov.uk: 132 sections and 2,348 paragraphs. The nine schedules and the references between sections were not read.

| Part | Result |
| --- | --- |
| The graph schema (`schema.yaml`) | Works, with one error: the rule for a law's address takes only `https://lovdata.no/eli/…` ([#784](https://github.com/yazzamanz/opengovernancelab/issues/784)) |
| The hard checks and the database (`ogl_publish.build`, `store`) | Work, for the step that reads the graph |
| The read API (`/v1/documents`, `/v1/sections`, `/v1/search`) | Answers with the British text. The caveats it sends with every answer still say that the data is Lovdata's ([#786](https://github.com/yazzamanz/opengovernancelab/issues/786)) |
| `python -m ogl_publish build` | Not usable: it requires Lovdata's two packs. The example has a small command in its place |
| The portal's page for a law or a section | Does not open: it asks for tables on EU acts and changes that this build does not have ([#785](https://github.com/yazzamanz/opengovernancelab/issues/785)) |
| `python -m ogl_publish export` (the plain files) | Stops, for the same reason |
| The readers of duties, rights and kinds of duty | Not tried. They look for Norwegian words, and must be written again for your language |
| The readers of Norwegian sources (`core/connectors/`) | Of no use as they are, but good patterns. `public_services` is made for any country |
| The rules, the roles and the way of testing | Do not depend on Norway, apart from the names of the sources |

What must be done to free the code from Norway is in [#784](https://github.com/yazzamanz/opengovernancelab/issues/784), [#785](https://github.com/yazzamanz/opengovernancelab/issues/785) and [#786](https://github.com/yazzamanz/opengovernancelab/issues/786). If you start in another country, open an issue and say so. What you need first should be done first.

## What not to copy

- **Norwegian duties, services and faults** in `core/publish/drafts/` and `core/publish/sources/`. They are Norwegian law read by AI, and not checked by a lawyer.
- **Our figures for how often the readers are right.** They hold for Norwegian text. Make your own count.
- **Our legal grounds** for reuse, and our privacy text.
