# law_graph_agent — TODO

Phase 1:

- [x] `mission.md` with hard guardrails
- [x] `schema.yaml` with Digdir Vedlegg A edges (validator SSOT)
- [x] Real NLOD parser (`article.legalArticle` / `legalP` / `documentBody`)
- [x] Offline real HOL excerpt fixture + synthetic dual-path fixture
- [x] CLI for local HTML/XML / `.tar.bz2` (`--member`, `--pack-report`)
- [x] Automated schema, determinism, and negative validation tests
- [x] GitHub Actions pytest workflow

Later:

- [ ] Resolve remaining empty historical NLOD members that truly have no article/legalP body (not Art I–IV; those are supported)
- [ ] Temporal versioning (what applied when?)
- [ ] Richer resolution of `reference` nodes to concrete section IDs across laws
- [ ] Wire `HJEMLER` joins once CPSV-AP-NO connector lands (Phase 2)
