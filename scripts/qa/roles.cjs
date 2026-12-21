const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:8808/';
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const out = { roles: {}, errors: [] };
  const mk = async (opts, init) => {
    const ctx = await browser.newContext(opts);
    if (init) await ctx.addInitScript(init);
    const page = await ctx.newPage();
    page.on('pageerror', e => out.errors.push(String(e)));
    page.on('response', r => { if (r.status() >= 400) out.errors.push(r.status() + ' ' + r.url()); });
    return page;
  };
  // 1. every role, desktop
  let page = await mk({ viewport: { width: 1200, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  await page.goto(B); await page.waitForSelector('li.card'); await page.waitForTimeout(800);
  const all = await page.$$eval('li.card:not(.later) h3', hs => hs.map(h => h.textContent));
  out.allCount = all.length;
  out.options = await page.$$eval('#vis-som option', os => os.map(o => o.value + '=' + o.textContent));
  for (const opt of out.options.map(o => o.split('=')[0]).filter(Boolean)) {
    await page.selectOption('#vis-som', opt); await page.waitForTimeout(700);
    const mine = await page.$$eval('#mine-tittel ~ ul li.card h3', hs => hs.map(h => h.textContent));
    const rest = await page.$$eval('#bruk-tittel ~ ul li.card h3', hs => hs.map(h => h.textContent));
    const both = [...mine, ...rest];
    out.roles[opt] = {
      mine: mine.length, rest: rest.length, missing: all.filter(t => !both.includes(t)), dup: both.filter((t, i) => both.indexOf(t) !== i),
      banner: (await page.textContent('.workspace')).replace(/\s+/g, ' '), start: await page.$eval('.workspace a', a => a.getAttribute('href')),
      h1s: await page.$$eval('main h1', h => h.length), mineTitles: mine, stored: await page.evaluate(() => localStorage.getItem('lovgraf.rolle')),
    };
  }
  await page.reload(); await page.waitForSelector('li.card');
  out.afterReload = { value: await page.$eval('#vis-som', s => s.value), banner: !!(await page.$('.workspace')) };
  await page.goto(B + '?k=1#kommune/0301'); await page.waitForSelector('.stats .stat'); await page.waitForTimeout(3000);
  out.osloTiles = await page.$$eval('main ul.stats .stat', ts => ts.map(t => t.innerText.replace(/\n+/g, ' | ')));
  out.tabs = await page.$$eval('.tabs button', bs => bs.map(b => b.textContent));
  out.changed = (await page.$eval('#k-endringer', s => s.innerText)).replace(/\n+/g, ' | ');
  await page.click('.tabs button:nth-child(2)'); out.focusAfterTab = await page.evaluate(() => document.activeElement.id);
  out.takeawayAfterBanner = await page.evaluate(() => { const w = document.querySelector('main .workspace'); return w && w.nextElementSibling && w.nextElementSibling.className; });
  await page.click('text=Kopier som notat'); await page.waitForTimeout(500);
  const note = await page.evaluate(() => navigator.clipboard.readText());
  out.noteHead = note.slice(0, 520); out.noteHasK = /^K$/m.test(note);
  await page.goto(B + '?k=2'); await page.waitForSelector('li.card'); await page.selectOption('#vis-som', 'kommuneleder'); await page.waitForTimeout(600);
  out.kommuneStart = await page.$eval('.workspace a', a => a.getAttribute('href'));
  await page.goto(B + '?k=3#kommune'); await page.waitForSelector('.stats .stat'); await page.waitForTimeout(3000);
  out.allTiles = await page.$$eval('main ul.stats .stat', ts => ts.map(t => t.innerText.replace(/\n+/g, ' | ')));
  await page.goto(B + '?k=4#section/section:1967-02-10-0:kapittel-6-paragraf-1'); await page.waitForSelector('.takeaway'); await page.waitForTimeout(2500);
  await page.click('text=Kopier som notat'); await page.waitForTimeout(500);
  const n2 = await page.evaluate(() => navigator.clipboard.readText());
  out.sectionNote = { len: n2.length, explorerText: /Velg en boks/.test(n2) };
  await page.goto(B + '?k=5#assistant'); await page.waitForSelector('main h1'); await page.waitForTimeout(500);
  out.assistant = (await page.textContent('main')).match(/Reglene assistenten får.*?Det du bør vite.*?Det du selv/s)[0].replace(/\s+/g, ' ');
  // 2. phone width
  page = await mk({ viewport: { width: 375, height: 812 } });
  await page.goto(B); await page.waitForSelector('li.card'); await page.selectOption('#vis-som', 'horingsinstans'); await page.waitForTimeout(700);
  out.phone = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, lens: document.getElementById('vis-som').getBoundingClientRect().toJSON(), labelFor: document.querySelector('label[for=vis-som]').textContent.trim().slice(0, 8) }));
  await page.screenshot({ path: __dirname + '/phone-home.png' });
  await page.goto(B + '?p=1#kommune/0301'); await page.waitForSelector('.stats .stat'); await page.waitForTimeout(3000);
  out.phoneKommune = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth }));
  await page.screenshot({ path: __dirname + '/phone-kommune.png' });
  await page.goto(B + '?p=2'); await page.waitForSelector('li.card'); await page.focus('#vis-som'); await page.keyboard.press('ArrowDown'); await page.waitForTimeout(700);
  out.keyboard = { value: await page.$eval('#vis-som', s => s.value), banner: !!(await page.$('.workspace')), focusStill: await page.evaluate(() => document.activeElement.id) };
  // 3. storage blocked
  page = await mk({ viewport: { width: 1200, height: 900 } }, () => { Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError'); } }); });
  await page.goto(B); await page.waitForSelector('li.card'); await page.selectOption('#vis-som', 'utreder'); await page.waitForTimeout(700);
  out.blocked = { cards: (await page.$$('li.card:not(.later)')).length, banner: !!(await page.$('.workspace')), value: await page.$eval('#vis-som', s => s.value) };
  await page.goto(B + '?b=1#kommune/0301'); await page.waitForSelector('.stats .stat', { timeout: 15000 }).catch(() => {});
  out.blocked.kommune = await page.textContent('main h1').catch(() => 'NO H1');
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
