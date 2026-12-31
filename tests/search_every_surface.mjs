// Types in the search of every surface of /tvilling/ and fails when the page stops with an error or the table does not follow.
//     node tests/search_every_surface.mjs ADDRESS
// ADDRESS is where the portal is served, as for open_every_page.mjs, which opens the pages and types nothing. On 31 December 2026 every search on
// «Statens krav» stopped with an error, and no test had typed there. Only GET and HEAD to the same host are let through. Needs Playwright; about a minute.
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
if (!/^https?:\/\//.test(process.argv[2] || "")) { console.error("node tests/search_every_surface.mjs ADDRESS"); process.exit(2); }
const base = new URL(process.argv[2]), browser = await chromium.launch(), faults = [];
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
await page.route("**/*", (route) => (new URL(route.request().url()).host === base.host && ["GET", "HEAD"].includes(route.request().method()) ? route.continue() : route.abort()));
let at = "";
page.on("pageerror", (e) => faults.push(`${at}: ${e.message}`));
await page.goto(new URL("tvilling/", base).href, { waitUntil: "networkidle" });
await page.waitForSelector("#q");
const ids = (await page.evaluate(() => U.map((u) => u.id))).filter((id) => id !== "stortinget"); // it opens as a part of Lovendringer
let tried = 0;
for (const id of ids) {
  at = `#${id}`;
  await page.evaluate((i) => (location.hash = i), id);
  await page.waitForFunction((i) => A.id === i, id, { timeout: 8000 }).catch(() => faults.push(`${at}: did not open`));
  await page.waitForTimeout(500);
  if (!(await page.$("#q"))) continue; // SIM Norge has no search
  tried++;
  for (const word of ["Bergen", "barnehage", "zzzz"]) {
    at = `#${id} «${word}»`;
    await page.fill("#q", word);
    await page.waitForTimeout(350);
    if (word === "zzzz" && (await page.evaluate(() => vis.length))) faults.push(`${at}: the table still has rows`);
    // Bergen is found on every surface: as a row, or as an offer beside the search
    if (word === "Bergen" && !(await page.evaluate(() => vis.some((r) => r.code === "4601") || document.getElementById("fl").innerText.includes("Bergen")))) faults.push(`${at}: the kommune is not found`);
  }
  await page.fill("#q", "");
}
await browser.close();
console.log(faults.length ? [...new Set(faults)].join("\n") : `ok: ${tried} of ${ids.length} surfaces searched`);
process.exit(faults.length || !tried ? 1 : 0);
