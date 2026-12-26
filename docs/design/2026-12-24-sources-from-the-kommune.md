---
title: "Sources from the kommune itself: how a kommune adds to and corrects its page"
type: design
date: 2026-12-24
status: proposed
source: "the owner's question in the project thread on 24 Dec 2026 (can a kommune give tips and sources from its own online resources, such as the saksliste); a program's reading of the kommuner's own sites the same day; written by a project session (AI)"
related:
  issues: [605, 822, 536, 131, 171, 160]
  prs: []
depends_on: "the feedback form and its rule of proof (docs/design/2026-12-20-feedback-from-the-portal.md)"
sources:
  - id: issue-605
    title: "Issue #605: the owner's question and what is built first"
    url: https://github.com/yazzamanz/opengovernancelab/issues/605
    kind: owner
  - id: presse
    title: "Norsk Presseforbund: Digitale møteportaler i norske kommuner, 23 Sep 2024"
    url: https://presse.no/wp-content/uploads/2024/09/Digital-moteportaler-i-norske-kommuner-23.09.2024.pdf
    kind: independent
  - id: altinget
    title: "Altinget, 20 Apr 2026: Offentlige data blokkeres av private IT-leverandører (opinion, by the people behind Innsyn.no and Demokratibasen)"
    url: https://www.altinget.no/artikkel/offentlige-data-blokkeres-av-private-it-leverandoerer
    kind: independent
---

# Sources from the kommune itself

Status: **proposed**. Two steps are built: a link on the kommune's page with a tip in the form, and the coming meetings of the kommuner whose calendar a program may read. The later steps are not.

## The question

Can a kommune that takes the portal into use give tips and sources from its own online resources, so that its page is corrected and extended [issue-605]? Until now it could only use the form for errors and suggestions.

## Where the case papers are

On 24 December 2026 a program read the front page of each of the 357 kommuner in Enhetsregisteret and up to four pages about politics or access on the same site, where robots.txt allowed it. It looked for the link to political meetings.

- **For 249 kommuner a link was chosen** by the words in it and in its address. An AI session read through the list and took out the ones that led elsewhere. Nobody has checked them one by one.
- **108 have none.** On some the site turned programs away or gave them an empty page, on others no link was recognised. It does not mean that the kommune publishes nothing.
- **About 200 kommuner link to a supplier's or eInnsyn's system** for meetings, records or both. The most common was Elements (104 kommuner), then Acos Innsyn (`innsynpluss.onacos.no`, with older addresses at `onacos.no`, 53) and 360 (34). A kommune can link to more than one.
- **Those systems turn programs away.** robots.txt said `Disallow: /` for everyone at `prod01` and `prod02.elementscloud.no`, `innsynpluss.onacos.no`, `opengov.360online.com`, one Documaster site and `api.einnsyn.no`. We respect that (AGENTS.md rule 2). Others who collect these papers describe the same wall, and say that suppliers advise kommuner against letting collectors in [altinget].

Norsk Presseforbund's count from 2024 is about something else, the closed portals where politicians prepare: at least 156 kommuner used one [presse].

## How we know that it comes from the kommune

**We do not need to know who sent the tip. We need to see that the kommune published the source.** A tip is used when the link leads to the kommune's own site, or when a page on that site links to it. Anyone can check that, and nobody has to log in or give a name. The site's address is the one in Enhetsregisteret.

What this cannot do is carry something the kommune has not published. That is intended: the portal shows open sources.

## What is built

1. **The kommune's page** has a section "Fra kommunens egne nettsider" with the link to meetings and case papers, the page it was found on and the day. Where none was found, the page says so and asks for a tip.
2. **The form** has the choice "Tips om en kilde fra kommunen". It asks for the link and what it shows, without an account. Sent from a kommune's page, the report carries the kommune's number.
3. **The file** `core/publish/sources/kommune_sources.jsonl` holds the addresses. A tip that holds becomes a line there through a pull request, tested by QA like everything else.

**Private persons.** Case papers can name them, and are not read into the build (AGENTS.md rule 3). What is read since 26 December is described next.

## The coming meetings (issue #822)

The owner asked on 26 December 2026 that the sakslister themselves are used, and that a page says so when a kommune's system keeps programs out. Each of the 249 addresses was asked once that day:

| What a program met | Kommuner |
|---|---|
| A calendar with agendas on the kommune's own site (Acos' website module) | 59 |
| The address is in a closed system | 79 |
| The page can be read, but it links to a closed system | 58 |
| The kommune's own robots.txt closes the page | 21 |
| No list recognised, eInnsyn only, or no answer | 32 |

**How the 59 are read.** By the connector `kommune_outlook`, source `meetings`, at most once a day, under its own name. It reads robots.txt first and stops at a no. The list answers only a visitor who has opened the page, through a cookie the page gives everyone. The connector opens the page and keeps that cookie for the visit. It does not send the site's `X-Anti-CSRF` header or pretend to be a browser. A redirect is followed only on the same site: another site has a robots.txt of its own, and is never asked. If a kommune or Acos says that programs are not wanted there, the kommune comes off the list.

**What is let through.** On 2,077 real titles from 58 kommuner, many pointed to somebody's house (an address or a property number in a building case) and a few to a person. A list of names to remove can never be complete, so the filter works the other way: a title is shown only when it comes from a kommunestyre or formannskap, is about a public subject on a list, and has nothing that looks like a name, a property, an application, a complaint or an appointment. An AI session read the 418 titles that an early version kept and found no private person among them; nobody else has. The run that day showed 333 titles of the about 1,200 on the agendas of the newest council meetings. The page gives the number left out and links to the whole agenda.

**The build looks again.** The step has its own check for names, properties and addresses, and stops the build if one has come through.

**When programs are turned away**, the page says so and that it is often the supplier's setting, and has a ready-written e-mail the reader can send. The letter names robots.txt only for systems whose robots.txt has been read. The portal sends nothing.

**Known limits.** Few agendas for January were out at Christmas, so most coming meetings had only a day. A meeting can be moved after it was read. Kommuner with other website systems are not read yet.

## How a tip is worked

`gh issue list --label feedback:kilde --state open`. For each one:

1. Is the link on the kommune's own site, or does a page there link to it? If not, answer in the issue and stop. The label `source:official` does not settle this: it says that the site is an official one, not that it is this kommune's.
2. Meetings and case papers: write or change the line, with the page it was found on and the day.
3. Another kind of source (budget, plan, local regulation): there is no place for it yet. Say so in the issue and link it to the issue for that kind.
4. The source shows that something on the page is wrong: follow "A report with a source" in the note on the feedback form.

## Later, when a kommune wants it

- **A list on the kommune's own site.** One small file with its sources, which the build reads. The kommune then updates its page without asking us. It needs a kommune that will try it, and a decision on the format.
- **Notices of new cases.** Possible only where the system lets programs in. The kommune is the supplier's customer and can ask for that, or for an open feed.
- **AI that reads case papers** and says which decisions rest on which law. It needs the same access, and a way to keep private persons out before anything is stored.
