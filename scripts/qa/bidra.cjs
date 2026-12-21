// node bidra.cjs PORT : the Bidra page and the suggestion form, in Chromium. The function is answered by a stand-in here.
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:' + process.argv[2] + '/';
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const out = { errors: [], posted: [] };
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await ctx.newPage();
  page.on('pageerror', e => out.errors.push(String(e)));
  page.on('response', r => { if (r.status() >= 400) out.errors.push(r.status() + ' ' + r.url()); });
  await page.route('**/api/feedback', async route => { out.posted.push(JSON.parse(route.request().postData())); await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify({ number: 999, url: 'https://github.com/yazzamanz/opengovernancelab/issues/999' }) }); });
  await page.goto(B + '?b=1#bidra'); await page.waitForSelector('main h1'); await page.waitForTimeout(800);
  out.bidra = { sw: await page.evaluate(() => document.documentElement.scrollWidth), h1: await page.textContent('main h1'), takeaway: !!(await page.$('.takeaway')),
    text: (await page.evaluate(() => document.querySelector('main').innerText)),
    links: await page.$$eval('main a', as => as.map(a => a.getAttribute('href'))),
    menu: await page.$$eval('header nav a', as => as.map(a => a.textContent + '=' + a.getAttribute('href'))) };
  const copyBtn = await page.$('text=Kopier oppdraget til agenten din');
  if (copyBtn) { await copyBtn.click(); await page.waitForTimeout(400); out.brief = await page.evaluate(() => navigator.clipboard.readText()); }
  await page.screenshot({ path: __dirname + '/bidra-' + process.argv[2] + '.png', fullPage: false });
  // the area follows the view until the reader chooses
  const area = () => page.$eval('#feedback-area', s => s.value);
  out.areaFollow = {};
  for (const h of ['lab', 'kommune/0301', 'forms', 'changes', 'assistant', 'bidra', '']) { await page.evaluate(x => { location.hash = x; }, h); await page.waitForTimeout(500); out.areaFollow[h || '(front)'] = await area(); }
  await page.selectOption('#feedback-area', 'data'); await page.evaluate(() => { location.hash = 'lab'; }); await page.waitForTimeout(500); out.areaAfterChoice = await area();
  out.areaOptions = await page.$$eval('#feedback-area option', os => os.map(o => o.value));
  out.kinds = await page.$$eval('#feedback-form input[name=kind]', os => os.map(o => o.value));
  await page.fill('#feedback-message', 'Dette er en test fra QA, sendt til en stedfortreder.'); await page.click('#feedback-form button[type=submit]'); await page.waitForTimeout(800);
  out.result = await page.textContent('#feedback-result');
  out.buildSent = out.posted.length > 0 && /^b[0-9a-f]{16}$/.test(out.posted[out.posted.length-1].build) ? 'ok' : 'FAIL: report carries no build id';
  out.formWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  out.pictures = await page.$eval('#feedback-pictures', s => s.innerHTML).catch(() => null);
  // PR 170 only: the patch form on #bidra
  await page.goto(B + '?b=2#bidra'); await page.waitForSelector('main h1'); await page.waitForTimeout(600);
  out.patchForm = await page.evaluate(() => { const f = document.querySelector('main form'); return f ? { fields: [...f.querySelectorAll('input, textarea, select')].map(e => (e.name || e.id) + ':' + e.type + (e.required ? ':required' : '')), text: f.innerText } : null; });
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
