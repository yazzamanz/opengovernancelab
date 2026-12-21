# QA lessons -> checks (continuous learning log)
Each entry: date, what happened, the check that now catches it.

- 2026-12-21  Lovdata published new packs; CI pins (tests.yml) are stale, 2 pack tests fail on fresh packs
  (767 laws vs 754; 2026-12-18 laws not in public_services reference). CI passes only via its cache.
  Check: preflight.sh compares live pack sha256 with the pins in tests.yml and says DRIFT.
- 2026-12-21  Stand-in server answered HEAD with 501 -> page lost the build id in a report.
  Check: serve_page.py answers HEAD; bidra.cjs asserts posted.build is non-empty.
- 2026-12-21  Two QA sessions active: old QA merged PR 169 a minute after the new QA was named.
  Check: before any merge, read the PR's latest reviews and merged state; never merge if another QA posted on that head.
