# Reference files shipped with the connector

| File | What it is | Source | Licence |
| --- | --- | --- | --- |
| `CPSV-AP-NO_shacl_shapes_v1.ttl` | SHACL rules for CPSV-AP-NO, version 1.2.000 (modified 2026-05-05). Unchanged copy; sha256 `4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172` | `Informasjonsforvaltning/cpsv-ap-no`, `shacl/`, commit `d2c8734` | CC BY 4.0, Informasjonsforvaltning, Digitaliseringsdirektoratet (stated in the file) |
| `no_current_laws.json` | Law ids and the ELI Lovdata states for each, for the 753 laws in the "gjeldende lover" pack dated 2026-12-16 (pack sha256 `433ebd31318b873773ffe37b80001b32929ba8b6a4378bb865e2b6057227ab4b`). No law text | `https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2`, built by `lab/build_law_reference.py` | NLOD 2.0, Lovdata (as stated in `docs/architecture.md`) |
