// node service2.cjs PORT DATADIR : the two lists under each quoted section, against the edges in the export
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:' + process.argv[2] + '/', DATA = process.argv[3];
const types = JSON.parse(fs.readFileSync(DATA + '/service_types.json', 'utf8'));
const docs = {};
const doc = id => docs[id] || (docs[id] = JSON.parse(fs.readFileSync(DATA + '/doc/' + id.replace(':', '-') + '.json', 'utf8')));
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const out = { errors: [], pages: 0, headerShown: 0, textShown: 0, headerOwn: 0, textOwn: 0, wrong: [], wide: [], old: [], botilbud: null, biggest: null };
  const page = await (await browser.newContext({ viewport: { width: 375, height: 812 } })).newPage();
  page.on('pageerror', e => out.errors.push(String(e)));
  page.on('response', r => { if (r.status() >= 400) out.errors.push(r.status() + ' ' + r.url()); });
  let big = 0;
  for (const t of types) {
    await page.goto(B + '?s2=' + encodeURIComponent(t.id) + '#service-type/' + encodeURIComponent(t.id));
    await page.waitForSelector('main h1'); await page.waitForTimeout(1200);
    out.pages++;
    const got = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, text: document.querySelector('main').innerText, quotes: [...document.querySelectorAll('main .lawquote')].map(q => {
      const lists = [...q.querySelectorAll('ul.list')];
      const h = (/som hjemmel \((\d+)\)/.exec(q.innerText) || [])[1], m = (/i teksten \((\d+)\)/.exec(q.innerText) || [])[1];
      return { header: h ? Number(h) : 0, text: m ? Number(m) : 0, items: lists.map(l => l.querySelectorAll('li').length), all: q.innerText }; }) }));
    if (got.sw > 376) out.wide.push(t.id + ' ' + got.sw);
    for (const words of ['Hva loven sier om tjenesten', 'Det er her kravene', 'gitt med hjemmel i paragrafen']) if (got.text.includes(words)) out.old.push(t.id + ': ' + words);
    const inBuild = t.legal_basis.filter(b => b.in_build);
    inBuild.forEach((b, i) => {
      const edges = doc(b.document_id).referred_by.filter(r => r[0] === 'HJEMLER' && r[4] === b.section_id);
      // the export's row: [type, from document, from section, number, target section, raw]; the evidence stands on the sender's side
      const sender = e => doc(e[1]).refers_to.filter(x => x[0] === 'HJEMLER' && x[2] === b.section_id && (x[1] || null) === (e[2] || null));
      const header = new Set(), text = [];
      for (const e of edges) { if (e[5] === 'metadata basedOn') header.add(e[1]); else text.push(e); }
      out.headerOwn += header.size; out.textOwn += text.length;
      const q = got.quotes[i] || { header: -1, text: -1 };
      out.headerShown += Math.max(q.header, 0); out.textShown += Math.max(q.text, 0);
      if (q.header !== header.size || q.text !== text.length) out.wrong.push({ type: t.id, section: b.section_id, page: [q.header, q.text], own: [header.size, text.length] });
      if (header.size > big) { big = header.size; out.biggest = { type: t.id, section: b.section_id, header: header.size, items: q.items, sw: got.sw }; }
    });
    if (t.id === 'service_type:midlertidig-botilbud') out.botilbud = got.quotes.map(q => q.all);
  }
  await page.goto(B + '?s2=k#kommune/0301'); await page.waitForSelector('.stats .stat'); await page.waitForTimeout(3000);
  out.kommune = await page.evaluate(() => ({ lovteksten: [...document.querySelectorAll('main a')].filter(a => a.textContent === 'Les lovteksten').length, oldLink: [...document.querySelectorAll('main a')].filter(a => a.textContent === 'Les lovteksten og kravene').length, sw: document.documentElement.scrollWidth }));
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
