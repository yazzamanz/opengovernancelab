# Altinn resource registry connector

Package `altinn_resources` (issue #7). It reads every resource in Altinn's resource registry and writes one record per resource.

```bash
python -m altinn_resources resources --out data/derived/services
python -m altinn_resources resources --out data/derived/services --fdk data/derived/services/fdk_services.jsonl
```

It writes `altinn_resources.jsonl` (about 3 MB, not committed) and `altinn_resources.manifest.json`.

| Source | What |
| --- | --- |
| `https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist` | The whole registry in one answer, about 5 MB. |
| `https://data.brreg.no/enhetsregisteret/api/enheter/{orgnr}` | One request per owner, for the organisation form and sector of the body that owns a resource. |

## What a resource is

A resource is what access in Altinn is given to. It can be an app or a form, a message box, a data interface for Maskinporten, a consent. Most are not services people receive. So the id is `altinn:resource:{identifier}`, not `service:…`.

## Level

The issue asks for the level of government of each resource's owner. The connector reads it from Enhetsregisteret for the owner's organisation number, and never from a name. In this order:

1. the owner's own organisation form (`KOMM` kommune, `FYLK` fylkeskommune, `IKS` interkommunalt, `STAT` stat) or administration sector (6100 `stat`; 6500 `kommunal_sektor`, the local sector without a form that tells kommune from fylkeskommune);
2. the same for the units above it, nearest first. Husbanken is a unit under a ministry, and gets `stat` from the ministry;
3. a sector that says who owns an undertaking: state-owned (`statlig_eid_virksomhet`: Norges Bank, Norsk helsenett) or municipally owned (`kommunalt_eid_virksomhet`).

When none of these says, `level` is null. A private company or an association is not placed, and is not called "other". `level` is also null when the owner has no organisation number, or Enhetsregisteret does not have it. `level_basis` says which.

An owner whose name has a word starting with "test" is marked `owner_name_says_test`. That is the one thing read from a name. Its resources are kept.

## On 19 December 2026

| | Count |
|---|---|
| Resources | 2,258 |
| Owners with an organisation number | 85. The registry's short codes number 119: some owners are written with two |
| Apps and forms / access resources / message boxes / Maskinporten interfaces | 973 / 569 / 377 / 285 |
| Owned by the state | 2,031 (23 read from a unit above the owner) |
| Owned by a state-owned undertaking | 31 |
| Owned by a kommune | 138, from 4 kommuner |
| Owned by an interkommunalt selskap / a municipally owned company | 9 / 1 |
| No level: the rule cannot place the owner | 18, from 8 owners |
| No level: Enhetsregisteret does not have the owner | 25, from 2 owners |
| No level: the owner has no organisation number | 5 |
| Owner's name says test | 58 |
| In Felles datakatalog as well | 1,578 |
| In the registry and not in the catalogue | 680: 380 apps, 285 Maskinporten interfaces, 15 others |
| In the catalogue and not in the registry | 24 |

The acceptance criterion asked for a level on every resource. 48 have none, and the manifest names their owners. Two of the eight owners the rule cannot place are public: a unit of Oslo kommune and Statens pensjonskasse, whose records in Enhetsregisteret carry neither a sector nor a unit above.

## Limits

- **No legal basis.** The registry states no law for a resource. Nothing is inferred.
- **Kommune resources are few and from few kommuner.** 138 resources from 4 kommuner is what those kommuner have registered in Altinn. It says nothing about what the other kommuner offer.
- **Status is kept as written.** 959 resources have no status in the registry.
- **The comparison with the catalogue** uses a catalogue file fetched at another time. A resource registered or removed in between shows as a difference.
- **Licence:** none was found for the registry's content. The manifest records it as unclaimed and unverified.
