// QA kit (#1544, 31 Dec 2026): press every ready-made question in Analyser on Kommune, over each theme and each tab (Nå, Framover, Problemer, Først).
// Fails a question that shows NaN/undefined/Infinity, draws almost nothing or scrolls sideways. Usage: node scripts/qa/kommune_analyse_check.cjs <base> <width>
// Lesson: at desktop width «Tjenester» is also a link in the top bar; buttons inside #top are left out, or the check leaves the page.
const {chromium}=require('playwright');(async()=>{const [base,w]=process.argv.slice(2);const b=await chromium.launch();
const p=await (await b.newContext({viewport:{width:+w,height:+w>400?1080:800}})).newPage();const e=[];p.on('pageerror',x=>e.push(x.message));
await p.goto(base+'/tvilling/#kommune',{waitUntil:'networkidle'});await p.waitForTimeout(1500);
await p.locator('button:visible,a:visible',{hasText:/^Analyser$/}).first().click();await p.waitForTimeout(2000);
let total=0,bad=[],seen=new Set();
for(const th of ['Folk','Økonomi','Tjenester','Verdier','Regler','Klima']){
 const t=p.locator('button:not(#top *):visible',{hasText:new RegExp('^'+th+'$')}).first();if(!await t.count()){bad.push('no theme '+th);continue;}await t.click();await p.waitForTimeout(800);
 for(const ask of ['Nå','Framover','Problemer','Først']){const a=p.locator('button:visible',{hasText:new RegExp('^'+ask+'$')}).first();if(!await a.count())continue;await a.click();await p.waitForTimeout(500);
  const Q=(await p.locator('button:visible',{hasText:/\?$/}).allInnerTexts()).map(x=>x.trim());
  for(const q of Q){if(seen.has(q))continue;seen.add(q);const bt=p.locator('button:visible',{hasText:q}).first();if(!await bt.count())continue;await bt.click({timeout:5000}).catch(()=>{});await p.waitForTimeout(700);total++;
   const r=await p.evaluate(()=>{const m=document.querySelector('main')||document.body;return {nan:/NaN|undefined|Infinity/.test(m.innerText),svg:document.querySelectorAll('svg circle, svg rect, svg path').length,sx:document.documentElement.scrollWidth-document.documentElement.clientWidth}});
   if(r.nan||r.svg<5||r.sx>0)bad.push(th+'/'+ask+': '+q+' '+JSON.stringify(r));}}}
console.log(w,'pressed',total,'bad',bad.length,JSON.stringify(bad.slice(0,6)),'errors',e.slice(0,3));await b.close()})();
