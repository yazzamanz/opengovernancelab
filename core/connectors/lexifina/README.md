# Lexifina connector

Package `lexifina` (issues #556 and #578). It reads what the sections of 29 laws said on earlier days from [lexifina/norway-law](https://github.com/lexifina/norway-law), a git history that Lexifina has made from Norsk Lovtidend, and checks each version before the portal shows it.

```bash
python -m lexifina fetch --out data/derived/lexifina        # about 6,000 small files, each at a fixed commit; two to three minutes
python -m lexifina check --versions data/derived/lexifina/lexifina_versions.jsonl --laws gjeldende-lover.tar.bz2 \
    --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 --out data/derived/lexifina
```

No law text is committed: `pinned.json` has only the commits, days, acts and file names, and one checksum of the whole. `fetch` reads from raw.githubusercontent.com. Lovdata's packs are NLOD 2.0, and Lexifina's own compilation is CC0 1.0, as [its README](https://github.com/lexifina/norway-law) states. The page names both.

## The check

1. Every new wording is looked for in the act that made it (`wording.py`). Either the act prints the section whole and the two are the same, or the new wording is worked out from the one before: all the words the act gives are there, only what it replaces or repeals is gone, and the order is kept. On 28 December 2026: of 6,082 changes, 4,470 stand there whole, 1,511 are worked out, 88 were settled by an AI that read them (listed in `read_by_ai.json`), and 13 were not found.
2. Every act in Lovdata's note under a section must have a version, on the day the note gives, or be explained in that file. This finds the three known gaps, one in plan- og bygningsloven § 26-1 and two in tvisteloven § 34-7. The page says that the wording is missing there and quotes the act.
3. An act can take effect before the day it is dated (issue #1142). Lexifina gives such a version the act's day. Where Lovdata's note gives an earlier day, and the act says itself that it comes into force on that day (with Lovdata's field «I kraft fra» for the act giving that day and no other), the version begins then and keeps the act's day as `dated`; the page says so. Where only the note gives the earlier day, the version keeps the act's day. On 31 December 2026 that moved ten versions of skatteforvaltningsloven, all from lov 12. januar 2024 nr. 7 («Loven trer i kraft 1. januar 2024»). § 8-8 keeps 22 June 2018: lov 22. juni 2018 nr. 71 says the change took effect at once, and the note's 1 January 2018 is on the list of faults.
4. The newest version must be the text the portal has. `ogl_publish.earlierlaw` asks this when the site is written.

A section that fails is held back and named in the log. `not_shown` in `read_by_ai.json` names those where an AI found the fault in Lexifina's text. The tests behind the check are in [the note on 29 laws](../../../docs/lab/2026-12-28-lexifina-whole-corpus.md) and [the first note](../../../docs/lab/2026-12-26-lexifina-older-versions.md).

Grunnloven is in their repository and not here: its amendments are not announced as acts, so this check cannot follow them.

## The laws Lexifina does not have

`check` also reads every act in the same packs and takes the earlier wordings Norsk Lovtidend prints whole, for all other laws in force (`printed.py`). They are marked `made_from: lovtidend`, and the page names only Norsk Lovtidend for them. A change of a part is shown as a gap with the act's words, and a wording whose days are not known is left out. On 28 December 2026 that gave 1,884 sections in 243 laws. How it was tried is in [the note](../../../docs/lab/2026-12-28-earlier-wordings-from-lovtidend.md). It adds about a minute to `check`.

## A newer commit, or another law

Change `COMMIT` and `AS_OF`, or `LAWS`, in `history.py`, clone the repository, run `python -m lexifina pin --clone FOLDER`, and then both commands. Read each line the log names against the act before you add it to `read_by_ai.json`. Do not add a line to make the log quiet.
