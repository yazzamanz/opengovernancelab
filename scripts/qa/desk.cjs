// Desktop check: the portal's main audience is a high-resolution office screen.
const { chromium } = require('playwright');
(async () => { const [B, out, ...hashes] = process.argv.slice(2); const b = await chromium.launch();
  for (const [w, h] of [[1920, 1080], [2560, 1440]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } }); const errs = [];
    p.on('pageerror', e => errs.push(e.message)); p.on('request', r => { if (!r.url().startsWith(B)) errs.push('outside ' + r.url()); });
    await p.goto(B); await p.waitForTimeout(1500);
    for (const hash of hashes) {
      await p.goto(B + hash); await p.waitForTimeout(3000);
      const m = await p.evaluate(() => { const main = document.querySelector('main') || document.body; const r = main.getBoundingClientRect();
        const ps = [...main.querySelectorAll('p, li')].map(e => e.getBoundingClientRect().width); const longest = Math.max(0, ...ps);
        const cs = getComputedStyle(main.querySelector('p') || main); const ch = parseFloat(cs.fontSize) * 0.5;
        return { mainLeft: Math.round(r.left), mainWidth: Math.round(r.width), widestText: Math.round(longest), charsPerLine: Math.round(longest / ch), font: cs.fontSize, scrollW: document.documentElement.scrollWidth }; });
      console.log(w + 'x' + h, decodeURIComponent(hash), JSON.stringify(m));
      await p.screenshot({ path: `${out}/desk-${w}-${hashes.indexOf(hash)}.png` }); }
    console.log('errors', errs); await p.close(); }
  await b.close(); })();
