---
title: "ADR 0004: the data is made on GitHub, and the host makes only the pages"
type: adr
date: 2026-12-27
status: proposed
source: "the owner's question in chat on 27 Dec 2026, whether the solution can be split in parts now that it is very big; written by a project thread (AI)"
related:
  issues: [432, 611, 900, 903]
  prs: [901, 902]
depends_on: "ADR 0002 (one read-only database file per build) and ADR 0003 (the build as plain files)"
sources:
  - id: measured
    title: "Our own runs of the build script, 27 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/issues/903
    kind: owner
    note: "figures in the section Measured"
  - id: merges
    title: "The merges to main from 24 to 27 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/commits/main
    kind: owner
    note: "counted with git diff --name-only on each merge"
---

# ADR 0004: the data is made on GitHub, and the host makes only the pages

Status: **proposed**. Only the owner marks it accepted.

## Context

Every build on Netlify asked all the sources, read the whole law, made the database and wrote the pages, also when a pull request changed one button. On 27 December 2026 the morning build was stopped by Netlify's limit of about 18 minutes. The build can be made faster (issue #900), and it still grows with every source.

## Decision

**The build script has two parts. The line between them is the database file of ADR 0002.**

| Part | From | To | Where it runs |
| --- | --- | --- | --- |
| Data | the sources, Lovdata's packs, the drafts | the database file, with the packs, the kommune boundaries and the earlier law texts | GitHub, by the workflow `portal-data`: each night, and after a merge that changed what the data is made from |
| Pages | that data, `site/portal`, the live site's kept wordings | the folder `dist/`, checked | Netlify, in every build |

The data is kept on the release `portal-data`, under a **key**: a checksum of every file the data can be made from. A build on Netlify works out the key of its own commit and takes the data with that key. **When there is none, it makes the data itself, as before.** The same script does both, so there is one description of how the data is made.

Data is not taken when

- it was made by other code (another key);
- it is more than 36 hours old, or 6 hours for the nightly build;
- the build is for the live site and Lovdata has published a newer pack since;
- it is not whole.

**A file counts as a part of the data until somebody says that it does not** (`PAGE_FOLDERS` and `PAGE_FILES` in `scripts/portal_data.py`). The workflow deletes the page files before it makes the data, so a step that began to read one of them fails there.

## Why this line and not one per topic

- A site of its own for SIM Norge, Lovlab or the kommune pages would still need the same database, so the long part would be made once for each. Each publish of a site also costs credits.
- Of the 204 merges from 24 to 27 December, about one in four changed no data code [merges]. Most changes cross topics: a source, a step and a page. A line between topics would be crossed by most of them.
- The hard checks, the export and the comparison with the live site stay in one place and run in every build.

## What it costs

- **After a merge that changes the data, the next build is only short when the workflow has finished.** A build that starts at the merge finds nothing with its key and makes everything. For a short build: merge with `[skip netlify]`, wait until `portal-data` is green, then publish.
- A preview of a pull request that changes the data makes everything, since only reviewed code on main may keep data.
- The database file can be downloaded by anyone. What it holds is checked for personal data in the build (`ogl_publish.privacy`), and the pages are made from it. If a name must be taken out in a hurry, the files on the release must be deleted too; the three newest are kept.
- The figures of a build by day are from the data's own time and not from the minute of the build. The pages show the day each source was read, as before.

## How to turn it off

`OGL_TAKE_DATA=0` in Netlify's environment, or delete the release. Every build then makes everything.

## Measured

On a cloud machine with four cores, from an empty store, before pull requests 901 and 902:

| | Seconds |
| --- | --- |
| The data part | 769 |
| Both parts in one build, while other tests ran on the machine | 866 |
| The page part, with the data taken from a server on the same machine | 136, of which 118 for the kept wordings and the export |

The kept data is 163 MB to fetch and 693 MB as a database. The two ways gave the same site: 18,774 files, the same byte for byte but for `data/portal_data.json` and `data/store.json`, which are about the build. The data was made with the page files deleted, and the other build from the whole repository.

**On Netlify and GitHub, on 27 December 2026 after the merge.** The first build that took the data was 20aa4379. It went live 2 minutes and 21 seconds after it began, against 13 minutes and 6 seconds for the build that made everything the same morning (4dd8647c, with 901 and 902). `data/portal_data.json` said `"taken": true`, and the 185 kept wordings were the same in number. The workflow took between 12 and 19 minutes when it did not have to wait for an earlier run of its own.

The hard checks also stopped data on GitHub twice that afternoon, for a row without the mark that AI wrote it. No build on Netlify was started for it, and the site stayed as it was.

**SSB is asked once a day too** (issue #951). The workflow keeps what SSB, Stortinget and DFØ answered between its runs, in GitHub's cache, and a run by day uses the answers of the same day in UTC. The nightly run asks everyone again. Figures SSB publishes at 08:00 are therefore on the portal after the next nightly run, not after the next merge.

## How a publish is done

1. Merge what changes the data with `[skip netlify]` in the merge message.
2. Wait until `portal-data` is green for the newest commit on main. When it is red, mend that first.
3. Merge last, without the mark, a pull request that changes only page files (`python scripts/portal_data.py page-side` lists them). Its data has the same key, so the build is short.
4. When it is live, `data/portal_data.json` on the site says `"taken": true`. If it says `false`, the build made everything itself: the site is right, and it took longer.

Changes go live when they are ready, not at fixed hours. The owner on 28 December 2026: "Det er kult om vi kan pushe live når ting er klart." Until then, changes to the data waited for 07:00, 13:00 or 19:00.

- QA tests changes to the data together. Operations suggests batches of about three to five that touch different parts, so that one fault does not hold back many others.
- A change to the data goes live only on a tree that QA has built for real: `scripts/netlify_build.sh`, `check_export` and `node tests/open_every_page.mjs` on exactly that commit, or a page-side change over it. A pull request merged after that build goes out with the next publish, never unchecked in this one.
- A batch that has passed is merged with `[skip netlify]`. As soon as `portal-data` is green for the newest commit on main, it is published by a page-side pull request merged without the mark. That is the only way to publish. `page_side()` in `scripts/portal_data.py` decides what is page-side (`python scripts/portal_data.py page-side` lists it). Any other merge without the mark makes Netlify make everything itself, and on 27 December 2026 such a build was stopped at the limit of about 18 minutes. The same build took QA 21 minutes on a loaded machine on 28 December.
- Only one `portal-data` run works at a time. A merge while one runs waits, and a newer merge replaces the one waiting, so of the commits that wait only the newest is made. Wait for the run of the newest commit on main before the publishing merge; one push too many can add a whole run (about 12 to 25 minutes).
- Each publish costs credits, so there are at most thirteen a day in all, and more only when the owner asks. A private person's name, a wrong statement of the law and a broken site are put right at once, also past that number.

### The fast lane for the user interface

The owner said yes to this on 28 December 2026. A pull request that changes only page files goes out as soon as QA has passed it, within the same thirteen a day.

1. QA reads small page-only pull requests first.
2. The lane is open when `portal-data` is green for the newest commit on main. A merge that changes the data closes it until the data is made again, so changes to the data are merged together, not one by one.
3. QA merges without the mark. When several are ready, all but the last carry `[skip netlify]`, and they share one publish.
4. Everything already merged goes live with it, also changes to the data whose data is made.
5. A page that needs a new value from the data goes out together with that data. It is merged with the changes to the data, and the lane stays closed until `portal-data` is green for a commit that holds both.
6. The other way round holds too: new data can break an old page. On 28 December 2026 services without words on whom they are for stopped the citizens' list for 15 minutes (pull request #1117). So the pages are opened over the new data before a merge, and again on the live site after every publish. `node tests/open_every_page.mjs ADDRESS` does it in about a minute.

## Next

- Run only the tests a change can affect on a pull request, and the whole suite on main.
- Done in issue #1072: the large parts of the page (SIM Norge, the bench in Lovlab, the Twin and the workbenches) are fetched when they are opened.
