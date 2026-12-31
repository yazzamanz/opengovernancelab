// Landet: press every question at a width; fails on NaN/undefined, sideways scroll, or «blitt bedre/dårligere» without the AI mark. Usage: S=<dir> node scripts/qa/landet_check.cjs <base> <width>
const {chromium}=require('playwright');const [base,w]=[process.argv[2],+process.argv[3]];
(async()=>{const b=await chromium.launch();const c=await b.newContext(w===375?{viewport:{width:375,height:812},isMobile:true}:{viewport:{width:w,height:w>2000?1440:1080}});const p=await c.newPage();
const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.goto(base+'/tvilling/#landet',{waitUntil:'networkidle'});await p.waitForTimeout(2000);
const qs=await p.locator('button:not(#top *):visible').allInnerTexts();const qq=qs.filter(t=>/\?$/.test(t.trim()));let bad=[],n=0;
for(const q of qq){await p.locator('button:not(#top *):visible',{hasText:q.trim()}).first().click().catch(()=>{});await p.waitForTimeout(700);n++;
 const t=await p.evaluate(()=>document.querySelector('main,#app,body').innerText);const sw=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
 if(/NaN|undefined|Infinity/.test(t))bad.push(q+': NaN');if(sw)bad.push(q+': sideways');
 if(/(blitt bedre|blitt dårligere)/.test(t)&&!/KI har valgt hva som er bedre/.test(t))bad.push(q+': no KI mark');}
const t=await p.evaluate(()=>document.body.innerText);
console.log(w,'questions',n,'bad',JSON.stringify(bad),'errors',errs.length,'fordi',(t.match(/er bedre, fordi/g)||[]).length);
await p.screenshot({path:process.env.S+'/q1558_gate_'+w+'.png'});await b.close()})();
