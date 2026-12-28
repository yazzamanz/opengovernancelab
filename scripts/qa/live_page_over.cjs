// node live_page_over.cjs PAGE.html route... : the live site's data with a page of our own, at 1920 and 375 px
const { chromium } = require('playwright'); const fs = require('fs');
const [page, ...routes] = process.argv.slice(2); const html = fs.readFileSync(page, 'utf8');
(async () => { const b = await chromium.launch();
  for (const w of [1920, 375]) for (const r of routes) { const p = await b.newPage({ viewport: { width: w, height: w > 1000 ? 1080 : 800 } }); const errs = [];
    p.on('pageerror', e => errs.push(String(e)));
    await p.route(u => u.pathname === '/' || u.pathname === '/index.html', rt => rt.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html }));
    await p.goto('https://forvaltningstvilling.no/' + r, { waitUntil: 'networkidle', timeout: 90000 }); await p.waitForTimeout(2500);
    const t = await p.evaluate(() => document.body.innerText);
    console.log(w, r, 'li:', await p.evaluate(() => document.querySelectorAll('main li, #app li').length), 'Det gikk ikke:', t.includes('Det gikk ikke'), 'null:', /\bnull\b|undefined/.test(t), 'wide:', await p.evaluate(() => document.documentElement.scrollWidth > innerWidth), 'errors:', errs.length, errs.slice(0, 2).join(' | '));
    await p.close(); }
  await b.close(); })();
