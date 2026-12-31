// QA kit (#1550, the owner's demo of 31 Dec 2026): at 1366 and 1280 px with a kommune locked the menu keeps its surfaces; on a phone the top bar has a search button.
// Usage: node scripts/qa/laptop_phone_check.cjs <base>. Read the output: «Meny» in the list at 1366/1280, or «topq visible false», is the fault.
const {chromium,devices}=require('playwright');(async()=>{const [base]=process.argv.slice(2);const b=await chromium.launch();
for(const w of [1366,1280]){const p=await (await b.newContext({viewport:{width:w,height:800}})).newPage();const e=[];p.on('pageerror',x=>e.push(x.message));
 await p.goto(base+'/tvilling/',{waitUntil:'networkidle'});await p.waitForTimeout(800);const box=p.locator('input[type=search]:visible').first();await box.fill('Bergen');await box.press('Enter');await p.waitForTimeout(1500);
 await p.locator('button:visible',{hasText:/^Åpne Bergen/}).first().click();await p.waitForTimeout(2500);
 const m=await p.evaluate(()=>({meny:[...document.querySelectorAll('#top button, #top a')].filter(x=>x.offsetParent).map(x=>x.innerText.trim()).filter(Boolean).slice(0,12),sx:document.documentElement.scrollWidth-document.documentElement.clientWidth}));
 console.log(w,JSON.stringify(m),e.slice(0,2));if(w===1366)await p.screenshot({path:'m1366.png'});await p.close();}
const p=await (await b.newContext({...devices['iPhone 13']})).newPage();const e=[];p.on('pageerror',x=>e.push(x.message));
await p.goto(base+'/tvilling/#kart',{waitUntil:'networkidle'});await p.waitForTimeout(1500);
const btn=p.locator('#topq');console.log('topq visible',await btn.isVisible().catch(()=>false));
if(await btn.isVisible().catch(()=>false)){await btn.click();await p.waitForTimeout(2500);console.log('after', await p.evaluate(()=>({hash:location.hash,focus:document.activeElement&&document.activeElement.id,top:document.getElementById('q')&&Math.round(document.getElementById('q').getBoundingClientRect().top)})));}
console.log('phone errors',e.slice(0,2));await b.close()})();
