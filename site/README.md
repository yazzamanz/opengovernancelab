# Real-data page (issue #46)

`index.html` shows what one law section touches: the regulations issued under it, the service areas that rest on it, and for a chosen kommune (or the whole country) the residents in the target group, the users SSB counts, and the projection to 2050.

It is one static file with no build step. It reads `data/impact.json`.

Every figure on the page comes from `data/impact.json`, and that file is built from the project's own outputs:

```bash
python site/build_data.py --regulations REG_DIR --service-links OUT/service_law_links_asserted.jsonl \
    --group-links SSB/group_links.jsonl --profiles SSB/kommune_user_groups.jsonl \
    --laws-pack gjeldende-lover.tar.bz2 --services OUT/fdk_services.jsonl
```

The file is committed (under 1 MB) so the page works when the folder is served as it is. Rebuild it when the inputs change; it records the checksums of what it was built from.

What the page says about itself, and must keep saying:

- Figures marked ≈ are this project's estimate (today's share of users times projected residents), not SSB figures.
- The links from service area to target group are curated by the project and not reviewed.
- It does not answer what a change costs, and it is not a simulation of a specific change.

This page is not the prototype at preeminent-griffin-279432.netlify.app. That prototype's source is not in this repository and its figures are illustrative.

To look at it locally: `python -m http.server --directory site` and open the address it prints.
