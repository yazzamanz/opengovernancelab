// node service.cjs PORT DATADIR : every service type's page, the text shown against the section's own text in the export
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:' + process.argv[2] + '/', DATA = process.argv[3];
const types = JSON.parse(fs.readFileSync(DATA + '/service_types.json', 'utf8'));
const docs = {};
const doc = id => docs[id] || (docs[id] = JSON.parse(fs.readFileSync(DATA + '/doc/' + id.replace(':', '-') + '.json', 'utf8')));
const squash = s => String(s || '').replace(/\s+/g, ' ').trim();
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const out = { errors: [], pages: 0, quotes: 0, textWrong: [], countWrong: [], wide: [], missingSection: [], notInBuild: null, sample: null, longest: null };
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await ctx.newPage();
  page.on('pageerror', e => out.errors.push(String(e)));
  page.on('response', r => { if (r.status() >= 400) out.errors.push(r.status() + ' ' + r.url()); });
  let longest = 0;
  for (const t of types) {
    await page.goto(B + '?s=' + encodeURIComponent(t.id) + '#service-type/' + encodeURIComponent(t.id));
    await page.waitForSelector('main h1'); await page.waitForTimeout(1200);
    out.pages++;
    const got = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, marks: document.querySelectorAll('main .tag.warn').length, quotes: [...document.querySelectorAll('main .lawquote')].map(q => ({ href: q.querySelector('h3 a').getAttribute('href'), head: q.querySelector('h3').innerText, text: (q.querySelector('.text') || {}).innerText || null, docs: [...q.querySelectorAll('ul.list li a')].map(a => a.getAttribute('href')), all: q.innerText })) }));
    if (got.sw > 376) out.wide.push(t.id + ' ' + got.sw);
    const inBuild = t.legal_basis.filter(b => b.in_build);
    if (got.quotes.length !== inBuild.length) out.countWrong.push(t.id + ' quotes ' + got.quotes.length + ' basis ' + inBuild.length);
    for (let i = 0; i < inBuild.length && i < got.quotes.length; i++) {
      const b = inBuild[i], q = got.quotes[i]; out.quotes++;
      const d = doc(b.document_id);
      const sections = d.sections || []; const row = sections.find(s => (s.id || s[0]) === b.section_id);
      if (!row) { out.missingSection.push(b.section_id); continue; }
      const own = squash(row.text !== undefined ? row.text : row[row.length - 1]);
      if (squash(q.text) !== own) out.textWrong.push({ type: t.id, section: b.section_id, page: squash(q.text).slice(0, 120), own: own.slice(0, 120) });
      if (own.length > longest) { longest = own.length; out.longest = { type: t.id, section: b.section_id, chars: own.length, sw: got.sw }; }
    }
    if (t.id === 'service_type:midlertidig-botilbud' || (!out.sample && /botilbud/.test(t.id))) out.sample = { id: t.id, marks: got.marks, quotes: got.quotes.map(q => q.all) };
  }
  // one service with a basis that is not in the build: the export answers as usual, the page is given a changed list
  const victim = types.find(t => t.legal_basis.length > 1);
  await page.route('**/data/service_types.json*', async route => { const r = await route.fetch(); const list = await r.json(); const v = list.find(x => x.id === victim.id); v.legal_basis[0].in_build = false; await route.fulfill({ response: r, json: list }); });
  await page.goto(B + '?s=x#service-type/' + encodeURIComponent(victim.id)); await page.waitForSelector('main h1'); await page.waitForTimeout(1500);
  out.notInBuild = await page.evaluate(() => ({ quotes: document.querySelectorAll('main .lawquote').length, basisList: [...document.querySelectorAll('main section.group')][0].innerText.slice(0, 500) }));
  out.notInBuild.victim = victim.id + ' with ' + victim.legal_basis.length + ' bases, first set to not in build';
  await page.unroute('**/data/service_types.json*');
  // the note of a service page, and the link from the kommune page
  await page.goto(B + '?s=y#service-type/' + encodeURIComponent('service_type:barnehageplass')); await page.waitForSelector('.takeaway'); await page.waitForTimeout(1500);
  await page.click('text=Kopier som notat'); await page.waitForTimeout(400);
  const note = await page.evaluate(() => navigator.clipboard.readText()); out.note = { len: note.length, hasHeading: /## Hva loven sier om tjenesten/.test(note), marks: (note.match(/\[Ikke validert\]/g) || []).length };
  await page.goto(B + '?s=z#kommune/0301'); await page.waitForSelector('.stats .stat'); await page.waitForTimeout(3000);
  out.kommune = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, links: [...document.querySelectorAll('main a')].filter(a => a.textContent === 'Les lovteksten og kravene').length, first: ([...document.querySelectorAll('main a')].find(a => a.textContent === 'Les lovteksten og kravene') || {}).getAttribute && [...document.querySelectorAll('main a')].find(a => a.textContent === 'Les lovteksten og kravene').getAttribute('href') }));
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
