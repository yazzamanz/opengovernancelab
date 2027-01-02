---
title: "Going back to an earlier version of the site, and what to do when it has been changed by others"
type: notes
date: 2027-01-02
status: draft
source: "security review before the opening, 2 Jan 2027; written by an AI session (Claude Opus 5.6)"
related:
  issues: []
  prs: [1633]
---

# Going back to an earlier version of the site

Netlify keeps every version it has published, whole, for 90 days on paid plans ([Netlify's documentation](https://docs.netlify.com/site-deploys/manage-deploys/), read 2 January 2027). Going back is a button, takes effect at once and builds nothing. Only the owner can press it.

## Is the site what we published?

```bash
git fetch origin main && python scripts/live_match.py
```

It makes the pages again from the commit the site says it is built from, and compares them with the site. `ALERT` means that something differs. `NOT READ` means that it could not see, which is not a pass. What it cannot see stands at the top of the script: the data files, the pages in `les/`, and the functions.

## Going back (the owner, about two minutes)

1. Open [the list of deploys](https://app.netlify.com/projects/forvaltningstvilling/deploys).
2. Choose **Lock to stop auto publishing**. Without this the next merge or the nightly build puts the newer version back.
3. Open the last good version in the list. Its own address, `https://<id>--forvaltningstvilling.netlify.app`, shows it before anyone else sees it.
4. Press **Publish deploy**.
5. Run `live_match.py` again. It should say `ok` and name the older commit.

Then the fault is taken out of `main` with a pull request that reverses it, through QA as always. When that is merged, choose **Unlock to start auto publishing**.

**Do not stay on the old version longer than needed.** A build takes some things over from the live site, such as the earlier wordings of sections. What was added after the old version is not there to take over, so compare `data/section_history.json` at the two addresses before unlocking.

## When someone has got in

Go back first, as above. Then the owner, in this order:

1. GitHub: change the password, sign out all sessions, and remove tokens and apps that are not known.
2. Netlify: the same, then make a new `GITHUB_FEEDBACK_TOKEN` and a new build hook, and delete the old ones.
3. The domain (Subsys): check that it still points to Netlify. `live_match.py` checks that too.
4. Stop the AI sessions until it is known how it happened. Write nothing in public about how before the hole is closed.

## What was tried

On 2 January 2027, without touching the live site: two earlier versions (1 January and 31 December) were opened at their own addresses. All their pages were what their commits give (61 and 60 files), the functions answered, and the front page, a search and the kommune page worked in a browser on the newer of them. **The button itself was not pressed**, since that would change the live site.
