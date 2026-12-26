# Which sources to find in your country

Each row is a kind of source. The Norwegian one is only an example of what it gives. Start with the first group. Everything else can wait, and the project is of use without it.

For each source, find out before you write code: who publishes it, whether it can be downloaded in bulk, what `robots.txt` says, what licence the publisher itself states, and how often it changes. If no licence is stated, write that down. Do not write that there is one.

## First: the law

| What you need | In Norway | What it gives |
| --- | --- | --- |
| Acts in force, as text a program can read | Lovdata's open pack of current laws ([law_graph_agent](../../core/agents/law_graph_agent/README.md)) | The graph itself |
| Regulations in force, with the section each is issued under | Lovdata's open pack of central regulations | Who decided the details, and on what basis |
| A fixed address for each law | ELI, the European Legislation Identifier | Links that still work next year |

What we have seen of other countries' sources, on 26 December 2026:

| Country | Source | What we found |
| --- | --- | --- |
| United Kingdom | [legislation.gov.uk](https://www.legislation.gov.uk/developer) | XML for each Act. States the Open Government Licence v3.0. Tried in [the first law](../../Examples/first-law/README.md) |
| Finland | [Finlex open data](https://finlex.fi/en/open-data) | Akoma Ntoso XML and a REST interface, as the page says. We found no licence on that page. Not tried |
| Germany | [gesetze-im-internet.de](https://www.gesetze-im-internet.de/hinweise.html) | XML with a daily table of contents, as the page says. We found no licence on that page. Not tried |

For the rest of Europe, the EU keeps a [list of countries that use ELI](https://eur-lex.europa.eu/eli-register/implementing_countries.html). If your country publishes in [Akoma Ntoso](https://docs.oasis-open.org/legaldocml/akn-core/v1.0/akn-core-v1.0-part1-vocabulary.html), an open standard for legal documents, write your reader for that, and others can use it too.

**If your law is only on paper or in PDF,** begin with the few laws that matter most to your first reader. Text read by a machine from a picture must be checked against the page before it is shown.

## Second: what one service area needs

| What you need | In Norway | Connector |
| --- | --- | --- |
| Residents by age and place, today and ahead | Statistics Norway (SSB) | [ssb_pxweb](../../core/connectors/ssb_pxweb/README.md) |
| Users and cost of each local service | KOSTRA, the figures every municipality must report | [ssb_pxweb](../../core/connectors/ssb_pxweb/README.md) |
| A catalogue of public services | Felles datakatalog (CPSV-AP) | [public_services](../../core/connectors/public_services/README.md) |
| The borders of the municipalities | Kartverket | [kartverket](../../core/connectors/kartverket/README.md) |

Statistics offices in several countries [use the same system as Norway, PxWeb](https://scb.se/en/services/statistical-programs-for-px-files/px-web/pxweb-examples). If yours does, much of `ssb_pxweb` can be used again: change the address and the table numbers.

## Third: how the law is read, and how it changes

| What you need | In Norway | Connector |
| --- | --- | --- |
| The gazette: each act as it was announced | Norsk Lovtidend | [lovtidend](../../core/connectors/lovtidend/README.md) |
| Bills, committee work, votes and hearings | Stortinget's open data | [stortinget](../../core/connectors/stortinget/README.md) |
| The government's remarks to each section of a bill | Kudos | [kudos](../../core/connectors/kudos/README.md) |
| Consultations open for comment | regjeringen.no | [regjeringen](../../core/connectors/regjeringen/README.md) |
| Circulars and guides from the directorates | Health, schools, labour and welfare, children and family | [helsedirektoratet](../../core/connectors/helsedirektoratet/README.md), [udir](../../core/connectors/udir/README.md), [nav_no](../../core/connectors/nav_no/README.md), [bufdir](../../core/connectors/bufdir/README.md) |
| Decisions of the supreme court | domstol.no | [domstol](../../core/connectors/domstol/README.md) |

## Fourth: the state's own machinery

| What you need | In Norway | Connector |
| --- | --- | --- |
| Forms businesses must fill in, with their legal basis | Oppgaveregisteret | [oppgaveregisteret](../../core/connectors/oppgaveregisteret/README.md) |
| What municipalities must report to the state | KOR | [kor](../../core/connectors/kor/README.md) |
| The state budget, line by line | DFØ | [dfo_statsregnskap](../../core/connectors/dfo_statsregnskap/README.md) |
| Digital services in use | Altinn's resource registry | [altinn_resources](../../core/connectors/altinn_resources/README.md) |
| Preparedness, climate and hazards per municipality | DSB and others | [kommune_outlook](../../core/connectors/kommune_outlook/README.md) |

## Files written by hand

These hold choices we made, not data someone published. Write your own.

| File | What it holds |
| --- | --- |
| [`service_areas.csv`](../../core/ontology/ogl_ontology/groups/data/service_areas.csv) | Each service area, the age group it is for, and the section that says so |
| [`service_area_costs.csv`](../../core/ontology/ogl_ontology/groups/data/service_area_costs.csv) | Which lines of the accounts belong to which service area |
| [`duty_kinds.json`](../../core/ontology/ogl_ontology/duties/data/duty_kinds.json) | The kinds of duty, and the words that show each kind |
| [`core/publish/drafts/`](../../core/publish/drafts/) | Everything AI has written for the portal, one row per text, all marked as unreviewed |

## A connector, in short

Every connector does the same: it reads one publisher, writes one record per line in a `.jsonl` file, and writes a manifest with the address, the day, the licence and checksums. It changes no words. When a source cannot be read, it says so and invents nothing. [`kartverket`](../../core/connectors/kartverket/README.md) is a small one to begin with.
