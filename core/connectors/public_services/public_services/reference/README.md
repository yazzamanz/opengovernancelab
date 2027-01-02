# Reference files shipped with the connector

| File | What it is | Source | Licence |
| --- | --- | --- | --- |
| `CPSV-AP-NO_shacl_shapes_v1.ttl` | SHACL rules for CPSV-AP-NO, version 1.2.000 (modified 2026-05-05). Unchanged copy; sha256 `4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172` | `Informasjonsforvaltning/cpsv-ap-no`, `shacl/`, commit `d2c8734` | CC BY 4.0, Informasjonsforvaltning, Digitaliseringsdirektoratet (stated in the file) |
| `no_current_laws.json` | Law ids and the ELI, title and short title Lovdata states for each, for the 738 laws in the "gjeldende lover" pack dated 2027-01-01 (pack sha256 `58e72b06fd7fe7870eab3056c6cc132131d4683363346a3724b3316c2f7aaa75`). No law text | `https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2`, built by `lab/build_law_reference.py` | NLOD 2.0, Lovdata (as stated in `docs/architecture.md`) |
| `no_current_regulations.json` | Id, title and short title of the 5,154 regulations in the "gjeldende sentrale forskrifter" pack dated 2027-01-01 (pack sha256 `ae9c377b5df942e91af8fa24cf93cf0d5c6807b1a74d0da7a2f81c8e017a9e7a`), so that a citation by name can be read (issue #319). No regulation text | `https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2`, built by `lab/build_law_reference.py --regulations` | NLOD 2.0, Lovdata (as stated in `docs/architecture.md`) |
