const { chromium } = require('playwright');
const B = 'http://127.0.0.1:' + process.argv[2] + '/';
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 375, height: 812 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const p = await ctx.newPage(); const errors = [];
  p.on('pageerror', e => errors.push(String(e))); p.on('response', r => { if (r.status() >= 400 && !r.url().includes('/v1/')) errors.push(r.status() + ' ' + r.url()); });
  const S = 'section:2009-12-18-131:kapittel-4-paragraf-12';
  const out = {};
  for (const [k, h] of [['section', 'section/' + S], ['lab', 'lab/' + S], ['doc', 'document/law:2009-12-18-131'], ['ovn', 'section/section:2026-05-22-895:paragraf-1'], ['bhg', 'section/section:2005-06-17-64:paragraf-12'], ['st', 'service-types']]) {
    await p.goto(B + '?t=' + k + '#' + h); await p.waitForTimeout(4000);
    const r = await p.evaluate(() => { const m = document.querySelector('main'); const t = m.innerText;
      const grab = re => (t.match(re) || []).slice(0, 4);
      return { sw: document.documentElement.scrollWidth, h1: (m.querySelector('h1') || {}).innerText,
        lines: grab(/.*(hjemmel|Hjemmel).*/g), legend: [...document.querySelectorAll('svg text, .legend, .g-legend li')].map(e => e.textContent).filter(x => /hjemmel/i.test(x)).slice(0, 5) }; });
    await p.screenshot({ path: __dirname + '/p177-' + k + '.png', fullPage: true });
    if (k === 'section' || k === 'lab') { const btn = await p.$('text=Kopier som notat'); if (btn) { await btn.click(); await p.waitForTimeout(500); const note = await p.evaluate(() => navigator.clipboard.readText()); r.note = note.split('\n').filter(l => /hjemmel/i.test(l)).slice(0, 8); r.noteLen = note.length; } }
    out[k] = r;
  }
  out.errors = errors; console.log(JSON.stringify(out, null, 1)); await b.close();
})();
