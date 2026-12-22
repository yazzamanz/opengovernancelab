# Reference files shipped with the connector

| File | What it is | Source | Licence |
| --- | --- | --- | --- |
| `CPSV-AP-NO_shacl_shapes_v1.ttl` | SHACL rules for CPSV-AP-NO, version 1.2.000 (modified 2026-05-05). Unchanged copy; sha256 `4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172` | `Informasjonsforvaltning/cpsv-ap-no`, `shacl/`, commit `d2c8734` | CC BY 4.0, Informasjonsforvaltning, Digitaliseringsdirektoratet (stated in the file) |
| `no_current_laws.json` | Law ids and the ELI, title and short title Lovdata states for each, for the 781 laws in the "gjeldende lover" pack dated 2026-12-22 (pack sha256 `2668bc57052d0b3a3799a8fa4e3a928b565f2772de777224056882670d5e147c`). No law text | `https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2`, built by `lab/build_law_reference.py` | NLOD 2.0, Lovdata (as stated in `docs/architecture.md`) |
| `no_current_regulations.json` | Id, title and short title of the 5,325 regulations in the "gjeldende sentrale forskrifter" pack dated 2026-12-22 (pack sha256 `621e94d79b1639212be345a2017e0df49a30473f731754dfc1325d8c277c20af`), so that a citation by name can be read (issue #319). No regulation text | `https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2`, built by `lab/build_law_reference.py --regulations` | NLOD 2.0, Lovdata (as stated in `docs/architecture.md`) |
