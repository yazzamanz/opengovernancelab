const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ permissions: ['clipboard-read', 'clipboard-write'], viewport: { width: 1200, height: 900 } });
  const page = await ctx.newPage();
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('response', r => { if (r.status() >= 400) errors.push(r.status() + ' ' + r.url()); });
  const read = () => page.evaluate(async () => { const items = await navigator.clipboard.read(); const o = {}; for (const it of items) for (const t of it.types) o[t] = await (await it.getType(t)).text(); return o; });
  const out = {};
  for (const [key, hash] of JSON.parse(process.argv[2])) { try {
    await page.goto('http://127.0.0.1:8807/?c=' + key + '#' + hash); await page.waitForSelector('.takeaway', { timeout: 20000 }); await page.waitForTimeout(2500);
    await page.click('text=Kopier som notat'); await page.waitForTimeout(600);
    const note = await read(); const status1 = await page.textContent('.takeaway [role=status]');
    await page.click('.takeaway summary'); await page.click('text=Kopier utdrag og oppgave'); await page.waitForTimeout(600);
    const brief = await read(); const status2 = await page.textContent('.takeaway [role=status]');
    const tasks = await page.$$eval('#assistent-oppgave option', os => os.map(o => o.textContent));
    fs.writeFileSync(__dirname + '/' + key + '.note.html', note['text/html'] || ''); fs.writeFileSync(__dirname + '/' + key + '.note.txt', note['text/plain'] || ''); fs.writeFileSync(__dirname + '/' + key + '.brief.txt', brief['text/plain'] || '');
    const h = note['text/html'] || '';
    out[key] = { status1, status2, noteTypes: Object.keys(note), briefTypes: Object.keys(brief), plainLen: (note['text/plain']||'').length, htmlLen: h.length, briefLen: (brief['text/plain']||'').length,
      tables: (h.match(/<table/g)||[]).length, trs: (h.match(/<tr/g)||[]).length, headings: (h.match(/<h[1-4]/g)||[]).length, marksHtml: (h.match(/\[Ikke validert\]/g)||[]).length, marksPlain: ((note['text/plain']||'').match(/\[Ikke validert\]/g)||[]).length,
      hrefRel: (h.match(/href="(?!https?:)/g)||[]).length, hrefAbs: (h.match(/href="https?:/g)||[]).length, controls: /<(button|select|input|textarea|svg)/.test(h), tasks };
  } catch (e) { out[key] = { failed: String(e).slice(0,120), main: (await page.textContent('main')).slice(0,200) }; } }
  out.errors = errors;
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
