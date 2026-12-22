---
title: "Decisions of 22 Dec 2026: cell size, size of an elected body, access to regjeringen.no"
type: notes
date: 2026-12-22
status: draft
source: "what the owner told the operator session on 22 Dec 2026, about 08:00 UTC, as the operator session passed it to a builder session (AI), which wrote this note"
related:
  issues: [121, 152, 258, 271]
  prs: []
---

# Decisions of 22 Dec 2026

On 22 Dec 2026, about 08:00 UTC, the owner told the operator session two things:

- "You can connect to any site, especially official ones like regjeringen.no."
- The operator session is to settle the remaining open questions by best practice.

Each decision below is dated 22 Dec 2026 and was **delegated by the owner to the operator session**. This note is a record written by another session, not the owner's own voice.

## 1. The smallest cell size for counts from readers is 10

A smaller count, zero too, is written `under 10`. It was already built as a proposal for #258: `SMALLEST_CELL` in [`privacy.py`](../../core/publish/ogl_publish/privacy.py), with the rule in [the contract](../contract/CONTRACT.md#fields-that-could-be-about-a-person). [SECURITY.md](../../SECURITY.md) now says the same.

## 2. The size of an elected body is `organisation`

How many members a body has (kommuneloven § 5-5) is the duty kind `organisation`, not `norm`. It is a working rule, not a legal judgement; the reasons are in [the comment on #271](https://github.com/yazzamanz/opengovernancelab/issues/271). The next change to the duty-kind reader applies it under a new rules version, with a labelled count.

## 3. regjeringen.no: ask for access, do not get around the block

- On 22 Dec the workflow `consultation-links` was run once by hand ([run 51005712245](https://github.com/yazzamanz/opengovernancelab/actions/runs/51005712245)). It failed at once: the first request, `ExportAll` of the consultation index, got HTTP 403 after 3 attempts.
- A builder session in a cloud session got 403 with a Cloudflare challenge on `/robots.txt` and `/sitemap.xml`, before any rundskriv page was asked for ([#152](https://github.com/yazzamanz/opengovernancelab/issues/152)).
- The project does not try to get around bot protection. The owner's words about connecting to any site do not change that.
- The next step is a request for access, drafted in [regjeringen-tilgang.md](../outreach/regjeringen-tilgang.md). The owner sent it the same day.
