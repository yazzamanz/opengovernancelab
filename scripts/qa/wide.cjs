// node wide.cjs PORT hash... : which elements reach past a 375 px viewport on each view
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  // base removed
  // exe: system Playwright browser
  const browser = await chromium.launch({ headless: true });
  const page = await (await browser.newContext({ viewport: { width: 375, height: 812 } })).newPage();
  for (const hash of process.argv.slice(3)) {
    await page.goto('http://127.0.0.1:' + process.argv[2] + '/?w=' + encodeURIComponent(hash) + '#' + hash); await page.waitForTimeout(3500);
    const r = await page.evaluate(() => { const cw = document.documentElement.clientWidth; return { sw: document.documentElement.scrollWidth, wide: [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > cw + 1).slice(0, 6).map(e => e.tagName + '#' + e.id + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right)) }; });
    console.log(hash || '(front)', JSON.stringify(r));
  }
  await browser.close();
})().catch(e => { console.error('FAILED', e); process.exit(1); });
