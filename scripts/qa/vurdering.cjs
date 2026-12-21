// node vurdering.cjs PORT : the link from a draft to the form with the kind "vurdering" set
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:' + process.argv[2] + '/';
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const out = { errors: [], posted: [] };
  const page = await (await browser.newContext({ viewport: { width: 375, height: 812 } })).newPage();
  page.on('pageerror', e => out.errors.push(String(e)));
  page.on('response', r => { if (r.status() >= 400) out.errors.push(r.status() + ' ' + r.url()); });
  await page.route('**/api/feedback', async route => { out.posted.push(JSON.parse(route.request().postData())); await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify({ number: 999, url: 'https://github.com/yazzamanz/opengovernancelab/issues/999' }) }); });
  for (const hash of ['kommune/0301', 'service-type/service_type:barnehageplass']) {
    await page.goto(B + '?v=' + encodeURIComponent(hash) + '#' + hash); await page.waitForTimeout(4000);
    const link = await page.$('text=Si hva som stemmer og hva som ikke stemmer');
    const r = { link: !!link, sw: await page.evaluate(() => document.documentElement.scrollWidth) };
    if (link) {
      r.attr = await link.evaluate(a => a.getAttribute('onclick'));
      r.before = await page.$eval('#feedback-form input[name=kind]:checked', i => i.value).catch(() => 'none');
      await link.click(); await page.waitForTimeout(600);
      r.after = await page.$eval('#feedback-form input[name=kind]:checked', i => i.value).catch(() => 'none');
      r.hash = await page.evaluate(() => location.hash);
      r.area = await page.$eval('#feedback-area', s => s.value);
      r.viewStill = await page.textContent('main h1').catch(() => 'NO H1');
      r.sentence = await link.evaluate(a => a.parentElement.innerText);
    }
    out[hash] = r;
  }
  await page.fill('#feedback-message', 'En faglig vurdering fra QA, sendt til en stedfortreder.'); await page.click('#feedback-form button[type=submit]'); await page.waitForTimeout(800);
  out.result = await page.textContent('#feedback-result');
  await page.goto(B + '?v=b#bidra'); await page.waitForSelector('main h1'); await page.waitForTimeout(600);
  out.bidra = { sw: await page.evaluate(() => document.documentElement.scrollWidth), forms: await page.$$eval('main form', f => f.length), text: await page.evaluate(() => { const h = [...document.querySelectorAll('main h2')].find(x => /GitHub-konto/.test(x.textContent)); return h ? h.parentElement.innerText : null; }), words: await page.evaluate(() => /patch|Vei 2/i.test(document.querySelector('main').innerText)) };
  const copyBtn = await page.$('text=Kopier oppdraget til agenten din');
  out.brief = await page.$eval('main textarea[readonly]', t => t.value).catch(() => null);
  out.kinds = await page.$$eval('#feedback-form input[name=kind]', os => os.map(o => o.value + '=' + o.parentElement.textContent.trim()));
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
