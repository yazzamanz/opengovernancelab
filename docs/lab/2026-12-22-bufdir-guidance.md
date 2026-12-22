---
title: "Bufdir's rundskriv, veiledere and tolkningsuttalelser: what they cite, and which barnevernslov"
type: lab
date: 2026-12-22
status: proposed
source: "The 233 documents on Bufdir's lists, read 22 December 2026; Lovdata's open packs of current laws and central regulations of 22 December 2026 (NLOD 2.0)"
related:
  issues: [152, 191]
---

# Bufdir's rundskriv, veiledere and tolkningsuttalelser

The connector `bufdir` read every document Bufdir's sitemap has on its lists of guidance: 69 veiledere, rundskriv, retningslinjer and the like, 161 tolkningsuttalelser, and 3 letters from the ministry. None was left out in this reading; when a page cannot be read, the build's notes and the page say which. DFØ 2024:10 counts 44 for kommunal barnevern; the 69 also cover adoption, krisesentre, familievern and universell utforming, so the two figures are not of the same thing.

## What could be tied, and what could not

`ogl_publish.citedin` tied 144 documents to 829 sections, in 1,485 rows (a row is one document and one section): 1,362 found by the program in the text, 123 by Bufdir's own links to Lovdata. The guides give 1,146 of the rows and the letters 339. 89 documents are tied to no section. Places not tied:

| Why | Places |
|---|---|
| a § with no law named beside it | 1,832 |
| the law or regulation is not in the data, among them barnevernloven of 1992 | 1,652 |
| the section was added, moved or given up after the document was written | 210 |
| the law took effect after the document was written | 182 |
| the number is not in the law today | 99 |
| the citation could not be read whole | 53 |
| other | 3 |

So a document may deal with a section and not be listed under it.

## Barnevernloven of 1992 and barnevernsloven of 2021

The act of 2021 took effect on 1 January 2023, and its section numbers mean other rules than those of 1992. A document is read as it was on its own date, so none from before 2023 is tied to the new act. 41 of the 69 guides and 138 of the 164 letters are from before 2023. 14 guides and 23 letters are tied to sections of the new act.

The table shows each guide that cites either act by section, or that carries Bufdir's own notice that it is not updated to the new act. It gives each document's own date and what it cites, and passes no judgement on whether the document can be used. A mention of the older name in a document from after 2023 can be a comparison with the earlier rule.

| Document | Published | Last changed | Sections of the act of 2021 it is tied to | Places that cite "barnevernloven §" | Bufdir's own notice |
|---|---|---|---|---|---|
| [Politi og barnevern - nasjonale retningslinjer for samhandling](https://www.bufdir.no/fagstotte/produkter/politi_og_barnevern___nasjonale_retningslinjer_for_samhandling/) | 2020-05-28 |  | 0 | 32 | yes |
| [Familieråd - en håndbok for kommunal barnevernstjeneste](https://www.bufdir.no/fagstotte/produkter/familierad/) | 2021-04-16 |  | 0 | 7 |  |
| [Barn med nedsatt funksjonsevne - veileder barnevern og helse- og omsorgstjenester](https://www.bufdir.no/fagstotte/produkter/barn_med_nedsatt_funksjonsevne___veileder_barnevern_og_helse__og_omsorgstjenester/) | 2021-04-27 |  | 0 | 14 | yes |
| [Mediekontakt – Gode råd om mediekontakt](https://www.bufdir.no/fagstotte/produkter/mediekontakt___gode_rad_om_mediekontakt/) | 2021-04-27 |  | 0 | 0 | yes |
| [Barn i utlandet - retningslinjer om etterlatte barn i utlandet](https://www.bufdir.no/fagstotte/produkter/retningslinjer_om_etterlatte_barn_i_utlandet/) | 2021-05-03 |  | 0 | 33 | yes |
| [Hvordan håndtere bekymring for at ansatte har utsatt barn for vold eller seksuelle overgrep - veileder for utarbeidelse av plan](https://www.bufdir.no/fagstotte/produkter/hvordan_handtere_bekymring_for_at_ansatte_har_utsatt_barn_for_vold_eller_seksuelle_overgrep___veileder_for_utarbeidelse_av_plan/) | 2021-05-08 |  | 0 | 1 |  |
| [Mindreårige ofre for menneskehandel - veileder for barnevernet](https://www.bufdir.no/fagstotte/produkter/mindrearige_ofre_for_menneskehandel/) | 2021-05-08 |  | 0 | 27 | yes |
| [Årleg etterfølgjande kontroll av godkjende private og kommunale barneverninstitusjonar - retningslinjer](https://www.bufdir.no/fagstotte/produkter/arlig_etterfolgende_kontroll_av_godkjente_private_og_kommunale_barneverninstitusjoner___retningslinjer/) | 2021-05-09 |  | 0 | 0 | yes |
| [Årleg oppfølging av statlege barneverninstitusjonar - retningslinjer for statleg regional barnevernstyresmakt](https://www.bufdir.no/fagstotte/produkter/arlig_oppfolging_av_statlige_barneverninstitusjoner___rutiner_for_statlig_regional_barnevernmyndighet/) | 2021-05-09 |  | 0 | 0 | yes |
| [Negativ sosial kontroll, tvangsekteskap og æresmotivert vold - en veileder til barnevernstjenesten](https://www.bufdir.no/fagstotte/produkter/negativ_sosial_kontroll_tvangsekteskap_og_aresrelatert_vold___en_veileder_til_barnevernstjenesten/) | 2021-05-15 |  | 0 | 2 |  |
| [Lovbrudd: Retningslinjer for barnevernets ansvar for barn som begår lovbrudd](https://www.bufdir.no/fagstotte/produkter/lovbrudd_retningslinjer_for_barnevernets_ansvar_for_barn_som_begar_lovbrudd/) | 2021-05-20 |  | 0 | 31 | yes |
| [Omsorgssenter: Retningslinjer for kvalitet og godkjenning](https://www.bufdir.no/fagstotte/produkter/omsorgssentre_retningslinjer_for_kvalitet_og_godkjenning_av_omsorgssentre/) | 2021-05-26 |  | 0 | 0 | yes |
| [Veiledning til FN-konvensjonen om rettighetene til mennesker med nedsatt funksjonsevne (CRPD)](https://www.bufdir.no/fagstotte/produkter/crpd/) | 2021-06-23 |  | 0 | 2 |  |
| [Internkontroll for kommunens barnevernstjeneste - en veileder](https://www.bufdir.no/fagstotte/produkter/veileder_internkontroll_for_kommunens_barnevernstjeneste/) | 2022-03-02 |  | 0 | 17 | yes |
| [Tilsyn med barn i fosterhjem – opplæringsmateriell](https://www.bufdir.no/fagstotte/produkter/fosterhjem-tilsyn-informasjon/) | 2022-05-19 |  | 0 | 0 | yes |
| [Kunnskapsbasert retningslinje for utredning av omsorgssituasjonen for barn mellom 0-6 år](https://www.bufdir.no/fagstotte/produkter/utredning_familier_med_barn_0_6_ar/) | 2023-01-19 |  | 2 | 0 |  |
| [Faglige råd for Bufetats vurdering av tilbud om tverrfaglig helsekartlegging](https://www.bufdir.no/fagstotte/produkter/faglige-rad-for-bufetats-vurdering-av-tilbud-om-tverrfaglig-helsekartlegging/) | 2023-04-27 |  | 2 | 0 |  |
| [Omsorgsendrende hjelpetiltak for familier med barn 0-6 år – kunnskapsbasert retningslinje](https://www.bufdir.no/fagstotte/produkter/omsorgsendrende-hjelpetiltak-0-6-ar/) | 2023-06-16 |  | 3 | 0 |  |
| [Kunnskapsbasert retningslinje for akuttarbeid i kommunal barnevernstjeneste](https://www.bufdir.no/fagstotte/produkter/akuttarbeid-i-barnevernstjenesten--kunnskapsbasert-retningslinje/) | 2023-10-23 |  | 11 | 1 |  |
| [Veileder for vurderinger og kompenserende tiltak ved flyttinger i barnevernet](https://www.bufdir.no/fagstotte/produkter/barnevern-flytting-kompenserende-tiltak/) | 2024-01-15 |  | 2 | 0 |  |
| [Tilstandsrapportering for kommunale barnevernstjenester](https://www.bufdir.no/fagstotte/produkter/tilstandsrapportering_for_kommunale_barnevernstjenester/) | 2024-03-25 |  | 1 | 0 |  |
| [Veileder om barnevernstjenestens oppfølging av barn i fosterhjem](https://www.bufdir.no/fagstotte/produkter/oppfolging-fosterhjem/) | 2024-04-19 |  | 5 | 0 |  |
| [Rundskriv om ansvarsforhold og beslutningsmyndighet for barn som bor i fosterhjem eller på institusjon](https://www.bufdir.no/fagstotte/produkter/rundskriv-om-ansvarsforhold-og-beslutningsmyndighet-for-barn-i-fosterhjem-eller-institusjon/) | 2026-01-05 |  | 9 | 0 |  |
| [Veileder for barnevernstjenestens tiltak og oppfølging av barn med særlig beskyttelsesbehov](https://www.bufdir.no/fagstotte/produkter/veileder-barn-med-sarlige-beskyttelsesbehov/) | 2026-03-25 |  | 32 | 1 |  |
| [Samvær: gjennomføring av samvær etter omsorgsovertakelse – kunnskapsbasert retningslinje](https://www.bufdir.no/fagstotte/produkter/samvar--retningslinje-for-gjennomforing-av-samvar-etter-omsorgsovertakelse/) | 2026-04-01 |  | 10 | 0 |  |
| [Barnevernsrundskrivet](https://www.bufdir.no/fagstotte/produkter/saksbehandlingsrundskrivet/) | 2023-03-30 | 2026-04-16 | 165 | 11 |  |
| [Oppvekstrundskrivet](https://www.bufdir.no/fagstotte/produkter/oppvekstrundskrivet/) | 2026-08-24 |  | 7 | 3 |  |
| [Rapporteringskrav til barnevernsregisteret](https://www.bufdir.no/fagstotte/produkter/rapporteringskrav-til-barnevernsregisteret/) | 2026-09-29 |  | 9 | 0 |  |
| [Rundskriv til krisesenterlova (20/2026)](https://www.bufdir.no/fagstotte/produkter/rundskriv-til-krisesenterlova/) | 2026-01-01 | 2026-09-29 | 8 | 1 |  |

## How often a tie is right

The share for `citedin` was measured on Udir's documents (38 of 40, `docs/lab/2026-12-22-guidance-links.md`). On Bufdir's there is an indication and not a measurement of that program: 200 citations were drawn and labelled for an earlier reader on this branch (commits 402a3df, db78d94 and 4cac677, in that order; its folder was removed when the shared program took over). Two AI readers found the same 138 of 140 links right. Of those 138, `citedin` ties 122; the rest are mostly a bare § that is not joined straight to its law. It also ties one of the two wrong ones. No lawyer has judged a citation.

## Known faults

- **A changed number in a regulation is not seen**, since the build does not read the notes under regulations.
- **The date is the one Bufdir gives.** A page with no "Sist faglig oppdatert" may have been changed after the day it was published, and is then read as older than it is.
- **PDF files and the guides on other publishers' pages** that Bufdir's list links to are not read.
- **Licence.** None was found on the pages, in the site's footer or on the pages about the site. The text is therefore not republished and `licence_verified` is false.
