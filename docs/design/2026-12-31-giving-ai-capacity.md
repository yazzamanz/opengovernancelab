---
title: "Giving AI capacity: a wish for your own AI, or money through GitHub Sponsors"
type: design
date: "2026-12-31"
status: proposed
source: "The owner on 31 December 2026, in a project thread: an easy way to give AI capacity, tied to wishes the giver has; both ways opened together"
related:
  issues: [1531, 645]
---

# Giving AI capacity

## The two ways

1. **«Gi KI-kraft».** The visitor picks a wish on `#bidra`, copies the task text and gives it to their own AI. It works on the giver's own subscription and from the giver's own GitHub account. The result is a pull request, and QA reads and tests it like any other.
2. **«Gi penger til KI-kraft».** A link to the owner's page on GitHub Sponsors. The portal itself takes no money.

Nobody is asked for a login or an API key. [Anthropic's consumer terms](https://www.anthropic.com/legal/consumer-terms) forbid sharing either (read 31 December 2026), and we would not want to hold one.

A gift subscription is not a third way today: [their sale is stopped](https://support.claude.com/en/articles/12938627-how-to-gift-a-claude-subscription) (read 31 December 2026).

## Where the wishes come from

`scripts/on_the_way.py` reads the open issues with the label `agent-ready` when the portal is built. An issue is a wish when it also has this part:

```
### Ønske
**Tittel på norsk**
Ett avsnitt på norsk: hva leseren av portalen får.
```

At most 70 characters in the title and 260 in the text, and no address. Issues made from the portal's form are never shown: a reader's wish becomes an issue of its own once someone here has gone through it. A wish that an open pull request names is taken, and is left out. Issues with a `priority:` label come first, so that is how a wish is lifted.

## How to open it

Both ways are hidden until `SPONSORS` in `scripts/on_the_way.py` has an address. Before that line is filled in:

1. The owner's page on GitHub Sponsors is live, and the address has been opened.
2. Skatteetaten has answered the owner on tax. If the answer depends on whether a giver can lift a wish, the text on `#bidra` is changed first.
3. The owner has said yes to the ground rules in [docs/giving/README.md](../giving/README.md).
4. At least three open issues have the part `### Ønske`.
5. The first line of docs/giving/README.md no longer says that we have not opened.

To close it again, empty the line and build.

## Ground rules (proposed, not yet confirmed by the owner)

- A gift can lift a wish in the queue. It never changes facts, findings or conclusions.
- What came in and what it was used for is shown each month, as sums and without names.
