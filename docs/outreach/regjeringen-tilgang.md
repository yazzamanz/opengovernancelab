# Forespørsel om tilgang til regjeringen.no

Sendt av eieren av prosjektet 22. desember 2026 til Departementenes digitaliseringsorganisasjon (DIO), som drifter regjeringen.no: redaksjonen@dio.dep.no. Svar er ikke ført inn her ennå.

Teksten under er utkastet, skrevet av en KI-økt samme dag. Brevet som ble sendt, ber også om høringsfrister og åpne høringer. Det sier at vi planlegger å lese RSS-strømmen i det nattlige bygget, og at vi slutter hvis de har innvendinger.

---

**Til:** [organet som drifter regjeringen.no]
**Fra:** [navn og e-postadresse]
**Emne:** Maskinell tilgang til høringer og rundskriv på regjeringen.no

Hei,

Jeg skriver på vegne av Open Governance Lab, et privat initiativ med åpen kildekode (Apache-2.0) som bygger en åpen kunnskapsgraf over norsk regelverk (portalen «Lovgraf Norge»). Vi er ikke et offentlig organ. Koden ligger her: https://github.com/yazzamanz/opengovernancelab

**Hva som har skjedd**

Den første kjøringen av vår ukentlige lesing av høringsoversikten (startet for hånd 22. desember 2026) ble avvist. Den første forespørselen (CSV-eksporten på `/no/dokument/hoyringar/oversyn-over-hoyringssaker/id546535/ExportAll/`) fikk HTTP 403 i tre forsøk. Da vi forberedte lesing av rundskriv, ble også forespørsler fra en skytjener om `/robots.txt` og `/sitemap.xml` avvist med 403 og en nettleserkontroll fra Cloudflare. Vi forsøker ikke å komme rundt slike sperrer, og spør derfor dere.

**Hva vi ønsker å lese**

- *Høringer:* oversikten over høringer (CSV-eksporten, én forespørsel) og siden til hver ferdigbehandlede høring fra de siste årene. Fra siden tar vi vare på tittel, departement, adresse og lenkene under «Høringsresultat». Selve siden lagres ikke.
- *Rundskriv:* departementenes rundskriv. Disse leser vi ikke i dag. Vi vil ta vare på tittel, nummer, departement, dato, hvilke lovbestemmelser rundskrivet viser til, og lenke til det. Teksten gjengis ikke.

**Hvorfor**

Vi vil vise hva som kom ut av en høring (proposisjon, lov eller forskrift), slik departementet selv oppgir det, og hvilke rundskriv som forklarer en lovbestemmelse. Leseren får lenke til kilden på regjeringen.no, og kilden oppgis.

**Hvor ofte og hvor mye**

- Én kjøring i uken.
- Én forespørsel om gangen, med tre sekunder mellom hver.
- Høyst 150 sider i en kjøring, i tillegg til oversiktsfilen.

**Personopplysninger**

Vi henter ikke svarlistene eller høringssvarene i denne lesingen, og dermed ingen navn på dem som har svart. Navn på saksbehandlere eller kontaktpersoner registreres ikke.

**Det vi ber om**

Ett av disse to:

1. en åpen eksport (datastrøm eller fil) over høringer med resultat, og over rundskriv, eller
2. at en navngitt klient med begrenset frekvens slipper gjennom. Klienten oppgir seg som `opengovernancelab-regjeringen/<versjon>`.

Si gjerne fra hvis dere heller vil ha andre tidspunkter, lavere frekvens eller andre vilkår, eller hvis det allerede finnes en løsning vi bør bruke. Vi vil også gjerne vite hvilken lisens eller hvilke vilkår som gjelder for viderebruk av disse opplysningene.

Vennlig hilsen
[navn]
