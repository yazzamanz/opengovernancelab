---
title: International practice for mapping government services to legal provisions
type: research
date: 2026-12-18
status: proposed
related:
  issues: [6, 8, 9, 23]
  prs: [21]
sources:
  - id: cpsv-ap-320
    title: CPSV-AP 3.2.0 (SEMIC)
    url: https://semiceu.github.io/CPSV-AP/releases/3.2.0/
    kind: government
    note: SEMIC / EU
  - id: cpsv-ap-releases
    title: CPSV-AP releases on GitHub
    url: https://github.com/SEMICeu/CPSV-AP/releases
    kind: government
    note: SEMIC / EU
  - id: cpsv-ap-no
    title: CPSV-AP-NO v1.2.0, current (Digdir)
    url: https://data.norge.no/specification/cpsv-ap-no
    kind: government
    note: Digdir
  - id: cpsv-ap-no-v2
    title: CPSV-AP-NO draft v2 (Digdir)
    url: https://informasjonsforvaltning.github.io/cpsv-ap-no/
    kind: government
    note: Digdir
  - id: digdir-tjenestekatalog
    title: "Digdir: Tjeneste- og hendelseskatalog project"
    url: https://www.digdir.no/medfinansieringsordningen/digitaliseringsdirektoratet-tjeneste-og-hendelseskatalog/2962
    kind: government
    note: Digdir
  - id: finland-ptv-case
    title: Finland PTV case study (Interoperable Europe)
    url: https://interoperable-europe.ec.europa.eu/collection/semic-support-centre/one-source-many-services-how-finland-streamlined-public-service-descriptions-cpsv-ap
    kind: government
    note: EU
  - id: finland-ptv-api
    title: Finland PTV open API v11 (sampled)
    url: "https://api.palvelutietovaranto.suomi.fi/api/v11/Service?page=1"
    kind: government
    note: Finland
  - id: ptv-licence
    title: Finnish Service Catalogue open API licence (DVV)
    url: https://kehittajille.suomi.fi/services/servicecatalogue/utilisation-of-fsc-data-and-integrations/technical-documentation-for-implementers-of-integrations-version-11
    kind: government
    note: CC0, publisher waiver
  - id: netherlands-upl
    title: Netherlands UPL (KOOP)
    url: https://standaarden.overheid.nl/upl
    kind: government
    note: KOOP
  - id: flanders-oslo
    title: Flanders OSLO Dienstencataloog
    url: https://data.vlaanderen.be/doc/applicatieprofiel/dienstencataloog/
    kind: government
    note: Flanders
  - id: flanders-ipdc
    title: Flanders IPDC service register
    url: https://www.vlaanderen.be/digitaal-vlaanderen/onze-diensten-en-platformen/interbestuurlijke-producten-en-dienstencatalogus-ipdc
    kind: government
    note: Flanders
  - id: sdg-2018-1724
    title: SDG Regulation (EU) 2018/1724
    url: "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32018R1724"
    kind: government
    note: EU
  - id: openfisca
    title: "OpenFisca: coding a formula"
    url: https://openfisca.org/doc/coding-the-legislation/10_basic_example.html
    kind: independent
    note: open-source project
  - id: tno-flint
    title: "TNO: Rules as Code / FLINT"
    url: https://www.tno.nl/en/digital/data-sharing/rules-code/
    kind: independent
    note: independent research organisation
  - id: estonia-riha
    title: Estonia RIHA (RIA)
    url: https://www.ria.ee/en/state-information-system/data-based-governance-and-reuse-data/administration-system-riha-and-rihake
    kind: government
    note: RIA
  - id: uk-lgsl
    title: UK LGSL (LG Inform Plus)
    url: "https://standards.esd.org.uk/?uri=list/englishAndWelshServices&tab=details"
    kind: vendor
    note: LG Inform Plus
---

# International practice for mapping government services to legal provisions

## Maps cleanly onto OGL

- **EU CPSV-AP 3.2.0** (SEMIC, 2024) gives two routes from a service to law. The service can link straight to a Legal Resource (`cv:hasLegalResource`), or it can link via `cpsv:follows` to a Rule, and the Rule then points to the Legal Resource with `cpsv:implements`. Legal Resources follow the ELI (European Legislation Identifier) standard. CPSV-AP leaves the rules themselves out of scope, which fits a structure-only law graph.
- **CPSV-AP-NO** (current v1.2.0, May 2026) uses Lovdata ELI URLs in its example and can tie service requirements to single paragraphs (`§1a`). The draft v2 adds a "statutory service" class for services defined by law, not by one provider.
- **Netherlands UPL**: a national list of about 1,300 generic services, each with a legal basis. About 55,000 organisation-specific services are often labelled with the generic service name, like a national core plus a thin local layer.
- **Flanders**: the OSLO service-catalogue profile links a service to its legal basis and gives that basis an ELI status (in force, repealed), useful for flagging repealed targets. The IPDC register collects services from all levels.
- **Finland PTV**: shared national templates that municipalities enrich locally. An EU case study credits a 2016 participation law for the catalogue's completeness.
- **OpenFisca**: each coded rule lists links to the law text.

## Doesn't map / needs adaptation

- **Norway's catalogue is sparse.** Digdir's standard models the links, but measured data shows only 37 `cpsv:follows` links across 1,610 services, 14 to laws no longer current. I found no public Digdir statement on this.
- **Finland's legal-basis field is thin and messy.** The counts are the author's 18 Dec 2026 read of the PTV open API v11 (`GET /api/v11/Service`). The recorded slice is 2,956 services: 1,181 built from a shared template and 1,775 not. A legislation entry was present on 378 of the 2,956 (about 13%): 77 of the 1,181 template services (about 7%) and 301 of the 1,775 others (about 17%). The page range or filter that produced those 2,956 responses was not written down with the count, so the slice cannot be replayed from this note. A second recorded slice of 296 services was used for the link check: 31 of the 35 legislation entries pointed at Finlex, and some pointed at municipal PDFs. The Digital and Population Data Services Agency releases this API's content under CC0 (a copyright waiver). It is not a CC BY licence.
- **SDG Regulation 2018/1724** asks for clear, accurate information on rules and procedures, but sets no machine-readable link to a legal provision.
- **Rules-as-Code approaches interpret the law.** TNO's FLINT (Netherlands) breaks rules into actions, actors, conditions and results, and OpenFisca encodes how rules compute. Both belong outside the structure-only law graph.
- **Estonia RIHA** records legal bases of information systems, not citizen services. **UK LGSL** links council services to legal powers and duties, but full detail needs a subscription, so I did not verify it.
- **None of the sources I found separates asserted from inferred links or scores links.** OGL would go beyond current practice here.

## Recommended for OGL

1. **Adopt the CPSV-AP / CPSV-AP-NO vocabulary as is.** Use ELI as the canonical ID for every law target, including paragraphs. Keep asserted links apart from inferred ones (service → regulation → law through HJEMLER), and label each link with its route.
2. **Borrow the Dutch UPL pattern.** Keep a national list of generic services with their legal basis in the core. Let each kommune's services point to a generic service, and let local configuration add only local links.
3. **Add status and provenance to every link.** Record whether the target is in force or repealed, the source, the date retrieved and a score. Put inferred links in a human review queue, and publish precision and recall against a gold set.

## Sources

- [CPSV-AP 3.2.0 (SEMIC)](https://semiceu.github.io/CPSV-AP/releases/3.2.0/)
- [CPSV-AP releases on GitHub](https://github.com/SEMICeu/CPSV-AP/releases)
- [CPSV-AP-NO v1.2.0, current (Digdir)](https://data.norge.no/specification/cpsv-ap-no)
- [CPSV-AP-NO draft v2 (Digdir)](https://informasjonsforvaltning.github.io/cpsv-ap-no/)
- [Digdir: Tjeneste- og hendelseskatalog project](https://www.digdir.no/medfinansieringsordningen/digitaliseringsdirektoratet-tjeneste-og-hendelseskatalog/2962)
- [Finland PTV case study (Interoperable Europe)](https://interoperable-europe.ec.europa.eu/collection/semic-support-centre/one-source-many-services-how-finland-streamlined-public-service-descriptions-cpsv-ap)
- [Finland PTV open API v11 (sampled)](https://api.palvelutietovaranto.suomi.fi/api/v11/Service?page=1)
- [Netherlands UPL (KOOP)](https://standaarden.overheid.nl/upl)
- [Flanders OSLO Dienstencataloog](https://data.vlaanderen.be/doc/applicatieprofiel/dienstencataloog/)
- [Flanders IPDC service register](https://www.vlaanderen.be/digitaal-vlaanderen/onze-diensten-en-platformen/interbestuurlijke-producten-en-dienstencatalogus-ipdc)
- [SDG Regulation (EU) 2018/1724](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32018R1724)
- [OpenFisca: coding a formula](https://openfisca.org/doc/coding-the-legislation/10_basic_example.html)
- [TNO: Rules as Code / FLINT](https://www.tno.nl/en/digital/data-sharing/rules-code/)
- [Estonia RIHA (RIA)](https://www.ria.ee/en/state-information-system/data-based-governance-and-reuse-data/administration-system-riha-and-rihake)
- [UK LGSL (LG Inform Plus)](https://standards.esd.org.uk/?uri=list/englishAndWelshServices&tab=details)
