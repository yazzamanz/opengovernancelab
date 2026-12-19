# Real-data page (issue #46)

`index.html` shows what one law section touches: the regulations issued under it, the service areas that rest on it, and for a chosen kommune (or the whole country) the residents in the target group, the users SSB counts, and the projection to 2050.

It is one static file with no build step. It reads `data/impact.json`.

Every figure on the page comes from `data/impact.json`, and that file is built from the project's own outputs:

```bash
python site/build_data.py --regulations REG_DIR --service-links OUT/service_law_links_asserted.jsonl \
    --group-links SSB/group_links.jsonl --profiles SSB/kommune_user_groups.jsonl \
    --laws-pack gjeldende-lover.tar.bz2 --services OUT/fdk_services.jsonl \
    --users-manifest SSB/ssb_service_users.manifest.json
```

`REG_DIR` is the folder `python -m law_graph_agent.export_regulations` wrote to. Its manifest gives the date of the regulations pack; an export made before issue #63 has none, and the build then warns and the page says the date is unknown.

The file is committed (about 1 MB) so the page works when the folder is served as it is. Rebuild it when the inputs change; it records the checksums of what it was built from.

What the page says about itself, and must keep saying:

- **The row for the whole country shows SSB's own figure** (issue #61), read from the users connector's manifest. SSB withholds small counts for single kommuner, so adding up the kommuner gives too little: 32,078 against SSB's 37,278 users of institutions aged 67+ in 2025. Where a kommune is missing, the page gives the sum next to SSB's figure and shows no estimate for the country. Where SSB withholds the country figure too, the page shows the sum and says how many kommuner it covers.
- **Users per 100 residents above 100 are marked** (issue #62). Users are counted where the service is, residents where they live.
- **Links to laws and regulations go to the page for reading on lovdata.no** (issue #64), built from the document path Lovdata gives in the pack. A document without one is shown without a link. The ELI is shown as the identifier; opened in a browser it gives a table of metadata that Lovdata marks as a beta. The footer links each SSB table and says when it was fetched.
- **"Forskrifter" on the page means regulations** (issue #60). Lovdata's pack of central regulations also holds delegations, instructions and Storting resolutions. The page counts them apart, and marks such a document in the list of what is issued under a section.
- **The footer says how old the law data is** (issue #63): the date Lovdata last changed each of the two packs the page was built from. Lovdata changes its packs every night; the page does not follow.
- Figures marked ≈ are this project's estimate (today's share of users times projected residents), not SSB figures.
- The links from service area to target group are curated by the project and not reviewed.
- It does not answer what a change costs, and it is not a simulation of a specific change.

This page is not the prototype at preeminent-griffin-279432.netlify.app. That prototype's source is not in this repository and its figures are illustrative.

To look at it locally: `python -m http.server --directory site` and open the address it prints.
