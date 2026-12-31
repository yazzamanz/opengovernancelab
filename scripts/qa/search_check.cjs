// QA kit: search on the first page (/tvilling/) must find a kommune by its name (issue #1540, found in the owner's demo on 31 Dec 2026).
// Usage: node scripts/qa/search_check.cjs <base url> [width]. Prints one line per search; exits 1 when a kommune name finds no kommune.
// Laws and services are printed for the record, and only kommune names are judged.
const { chromium } = require("playwright");
(async () => {
  const [base, w0] = process.argv.slice(2);
  const b = await chromium.launch();
  const KOMMUNER = ["Bergen", "Oslo", "Tromsø", "Fyresdal", "Kárášjohka", "Ålesund"], OTHER = ["barnehage", "plan- og bygningsloven"];
  let bad = 0;
  for (const t of [...KOMMUNER, ...OTHER]) {
    const p = await (await b.newContext({ viewport: { width: +w0 || 1920, height: 1080 } })).newPage(), errors = [];
    p.on("pageerror", (x) => errors.push(x.message));
    await p.goto(base + "/tvilling/", { waitUntil: "networkidle" });
    await p.waitForTimeout(800);
    const box = p.locator("input[type=search]:visible").first();
    await box.fill(t);
    await p.waitForTimeout(1500);
    await box.press("Enter");
    await p.waitForTimeout(2500);
    const seen = await p.evaluate((name) => {
      const text = document.body.innerText, url = location.href;
      // A kommune is found when the page went to it (#kommune), or when a row, a choice or a link in view is the kommune itself:
      // a link or button to #kommune, or a table row whose type cell says «Kommune». A regulation that names the kommune is not it.
      const named = [...document.querySelectorAll("a, button, [role=option], tr")].filter((x) => x.offsetParent && x.innerText.includes(name));
      const asKommune = named.some((x) => /#kommune/.test(x.getAttribute("href") || "") || /Gå til kommunen|kommunesiden/i.test(x.innerText) ||
        (x.tagName === "TR" && [...x.querySelectorAll("td")].some((td) => td.innerText.trim() === "Kommune")));
      return { url: url.replace(/^https?:\/\/[^/]+/, ""), asKommune, count: (text.match(/(\d[\d ]*) av [\d ]+ rader/) || [""])[0] };
    }, t);
    // An offer to open the kommune («Åpne Bergen», #1541) counts only when pressing it lands on the kommune page with the kommune chosen.
    let opened = null;
    if (KOMMUNER.includes(t) && !seen.asKommune && !/#kommune/.test(seen.url)) {
      const offer = p.locator("button:visible", { hasText: new RegExp("^(Åpne|Gå til) " + t) }).first();
      if (await offer.count()) {
        await offer.click();
        await p.waitForTimeout(2500);
        opened = await p.evaluate((name) => ({ url: location.hash, named: document.body.innerText.includes(name) }), t);
      }
    }
    seen.opened = opened;
    const isKommune = KOMMUNER.includes(t), ok = !isKommune || seen.asKommune || /#kommune/.test(seen.url) || (opened && /^#(kommune|min)/.test(opened.url) && opened.named);
    if (!ok) bad++;
    console.log((ok ? "ok   " : "FAIL ") + JSON.stringify({ t, ...seen, errors: errors.slice(0, 2) }));
    if (errors.length) bad++;
    await p.close();
  }
  // A search on each surface must not stop with a page error (#1541: every search on «Statens krav» did).
  for (const id of ["krav", "kommune", "lover", "tjenester", "skjemaer", "departement"]) {
    for (const q of ["Bergen", "plan"]) {
      const p = await (await b.newContext({ viewport: { width: +w0 || 1920, height: 1080 } })).newPage(), errors = [];
      p.on("pageerror", (x) => errors.push(x.message));
      await p.goto(base + "/tvilling/#" + id, { waitUntil: "networkidle" });
      await p.waitForTimeout(1500);
      const box = p.locator("input[type=search]:visible").first();
      if (!(await box.count())) { console.log("FAIL " + JSON.stringify({ surface: id, q, why: "no search box" })); bad++; await p.close(); continue; }
      await box.fill(q);
      await p.waitForTimeout(1500);
      await box.press("Enter");
      await p.waitForTimeout(1500);
      const rows = await p.evaluate(() => (document.body.innerText.match(/(\d[\d ]*) av [\d ]+ rader/) || [""])[0]);
      if (errors.length) bad++;
      console.log((errors.length ? "FAIL " : "ok   ") + JSON.stringify({ surface: id, q, rows, errors: errors.slice(0, 2) }));
      await p.close();
    }
  }
  await b.close();
  console.log(bad ? `search_check: ${bad} problem(s)` : "search_check: ok");
  process.exit(bad ? 1 : 0);
})();
