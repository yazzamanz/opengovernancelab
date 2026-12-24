---
title: "From first principles: what governing could be when reading and calculating are cheap, and what we build of it before the January beta"
type: design
date: 2026-12-24
status: proposed
source: "the owner's direction of 24 Dec 2026, quoted below; worked out by the UI session (AI). The figures are the project's own arithmetic on SSB's tables 07459, 14746 and 12367, from the live build that day."
related:
  issues: [160, 161, 464, 470, 583, 584, 585, 590]
  prs: [552, 586, 589]
---

# From first principles, until the January beta

The owner on 24 Dec 2026: politicians and governmental representatives "will default towards bringing things into how they operate today. And I don't want to be confined by that. So I would like us to just work through first principle thinking and on the basis of what we are able to create now, and keep on pushing until January. [...] Then we will publish as a beta for national feedback and improvement."

So this note does not ask how to make a better case paper. It asks what the case paper was for.

## What was scarce, and what is scarce now

Case papers, council meetings, yearly budgets, hearings and application forms are answers to a shortage. Reading everything was impossible, calculating was slow, and people had to be in the same room. Each form is a way to live with that.

| The form today | The shortage it answers | Is it still short? |
| --- | --- | --- |
| A case paper with one recommendation | nobody could read all the sources or work out several courses | No. Several courses can be worked out and checked against their sources |
| A budget once a year | figures came once a year and took months to put together | Partly. Accounts are yearly, but laws and projections change in between |
| A hearing with a deadline | letters had to be sent, collected and read | Reading is not. What people have lived through still has to be told by them |
| Each kommune finds its own answer | nobody could see who else had the same problem | No. See below |
| A rule says how, not only what | nobody could check results, so the method was checked instead | Partly. Some results are measured, many are not |

**What is still short:** attention, trust, people to do the work, money, and knowledge of how things really are for those concerned. No model gives us those. A page earns its place if it saves attention, or builds trust, or helps people and money go further.

**What stays, whatever is cheap:** people decide, the law binds, rights are not weighed away, a minority stays visible, no private person is named. These are not habits from an older time. They are the point.

## A test of the idea, on our own data

If kommuner had never been drawn on a map, whom would a kommune work with? Those who face the same thing at the same time. We looked at all 357 in the build, from 2026 to 2040 in SSB's main alternative.

- **217 kommuner** get more residents aged 80 and over and fewer aged 19 to 66. In 170 of them the number aged 6 to 15 falls too.
- **For each resident aged 80 and over** there are 12.3 aged 19 to 66 in the country today, and 7.8 in 2040. No kommune is under five today. 96 are in 2040.
- **Who faces the same?** We called two kommuner alike when their size is within a factor of 1.5, the change in residents aged 80 and over within 10 percentage points, and the change in ages 19 to 66 within 5. The median kommune then has 6 others like it, and 34 have none. On average 84 % of them are in another fylke. For 127 kommuner every one is.
- **They spend differently.** Among kommuner alike in this way (groups of four or more), the highest net spending on home services and nursing homes per resident aged 80 and over is 1.6 times the lowest, at the median.

Ålesund's are Karmøy, Bodø, Moss, Fredrikstad, Tønsberg, Sandefjord, Larvik and Arendal. None is a neighbour.

**What this does not say.** The limits are ours, and other limits give other groups. The spending covers all ages, divided by residents aged 80 and over. A difference in spending is not waste and not quality: need, distance, the price of work and the way accounts are kept all count. It is a reason to ask, and it names whom to ask.

## Six things that could not be made before

In the order we would take them. Each is drawn from what the build already holds, unless it says otherwise.

### 1. "Samme framtid": whom you should talk to (small)

On the kommune's page: the kommuner that face the same change at the same time, what they spend on the same service, and what differs. The rule for "alike" stands on the page, and the reader can move the limits. In the order of the kommune number, never best to worst. With no kommune alike, the page says so and shows which limit shuts them out.

**Why first:** it needs no new source and no AI text, and a kommune can act on it the same day.

### 2. A decision that says when its ground moves (medium)

A decision rests on assumptions: a figure, a section, a date. Our six sheets already name theirs. The build compares them every night, but today a sheet whose ground has moved is only taken off the page. Turn that round: keep the question on the page and say "Grunnlaget er endret: SSB regner nå med …" or "§ … er endret", with before and after. A decision is then something that is kept up, not a paper in an archive. This builds on #470. The AI's text is still taken away until it is written again, since it no longer fits.

### 3. From the goal, not from the rule (medium, AI proposal)

For one service: what is it for, in one sentence from the purpose section of its law. Then every demand on it, in two groups. **What must be true** for the person ("forsvarlig", "innen tre uker"), and **how it must be done** (a plan, a form, a role, a report). The first group is what a new service has to keep. The second is where the room is, and the page says who can change each one: the kommune, a ministry or Stortinget. The sorting is AI's proposal, marked and unreviewed, and each row opens its section. Nursing home places and kindergarten places first, since both have a decision sheet.

### 4. "Hvem kan endre dette?": for anyone (medium)

A citizen meets a rule, not a ministry. From a section: who made it, on what authority, who can change it, and what is on its way now. Then a text the reader can copy and send, with the section and what it leads to. The portal sends nothing. Most of the parts are in the build: `act_origin`, the legal basis, the ministry of each act, and the changes ahead (#568).

### 5. One change, everyone it reaches (large, #161)

Choose a section and strike it out. The page shows which services, forms, duties, regulations and kommuner's costs rest on it. Elected members, officials and citizens look at the same picture, from their own side. Lovlab and the workbench have half of this each.

### 6. "Det ingen spurte om" (medium, AI analysis)

A short list for the whole country, renewed with the build: a duty no form or guide mentions, two laws that ask for the same report, a reference to a section that is gone, a projection no plan has room for. Each is a question with its proof beside it, not a verdict. The counts come from the build. What they may mean is AI's analysis and is marked.

## What we leave out, also from first principles

- **A score for a kommune, a politician or an alternative.** A single number hides the choice that people are there to make.
- **An AI that recommends the decision.** It can show courses, consequences and what nobody has assessed. Choosing between them is the part that belongs to people. This is our judgement; we have not measured it.
- **Votes or opinions gathered on the portal.** Whoever finds the page is not the people.
- **Anything that watches the reader.** What a kommune looks at is its own business.

## The pages in the January beta

For the list in #590. We would hold the beta to these, and leave out what is not ready instead of showing it half done.

| Must hold | How we know | Carried by |
| --- | --- | --- |
| Each kommune has one way in | from the front page to a decision in three presses | #584 |
| A claim shows its proof where it stands | the source's words are open beside every duty, sum and deadline in the six sheets | #583, #589 |
| A kommune without a sheet still gets something of its own | "Samme framtid" and the key figures on all 357 pages | 1 above |
| The elected member has a page | five questions to bring to the meeting, each with its source | #585 |
| Someone who is none of these finds a use for it | "Hvem kan endre dette?" from every section | 4 above |
| It works for all | the persona battery passes, accessibility has no faults on all pages, and nothing scrolls sideways at 375 px | each pull request |
| It says what it is | "Beta" on every page, what is not validated, and one way to report an error | #590 |

Number 2 comes next if there is time. Numbers 3, 5 and 6 are what we would show as "på vei".

## What we are unsure of

- Nobody outside the project has tried any of this. Our own checks find faults in the pages, not whether they help anyone. That is what January is for.
- "Alike" is measured on population and size only. Income, distance and centrality may matter more. SSB has a classification for this (KOSTRA groups); it is not in the build.
- Number 3 may turn out to be hard. Many sections mix the goal and the method in one sentence. We would try one service and count how often two readings agree before doing more.
