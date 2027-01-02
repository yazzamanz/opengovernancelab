// QA kit: load pages with the Content-Security-Policy from _headers put on every response, and list any violation or page error.
// Usage: serve a built dist on 127.0.0.1:8980, write the policy line to a file, then: node scripts/qa/csp_check.cjs policy.txt
const {chromium}=require('playwright');const fs=require('fs');
const POL=fs.readFileSync(process.argv[2],'utf8').trim(), B='http://127.0.0.1:8980';
const pages=['/','/#lover','/#tjenester','/#service-type/service_type%3Aplass-i-sykehjem','/#arbeidsbenk/innbygger/service_type%3Aplass-i-sykehjem','/#kommune','/#stortinget','/#skjemaer','/#lovlab','/#simnorge','/#simnorge/gulvet','/#personvern','/#feedback','/#utforsk',
 '/tvilling/','/tvilling/#lover','/tvilling/#tjenester','/tvilling/#kommune','/tvilling/#landet','/tvilling/#forvaltningen','/tvilling/#krav','/tvilling/#borgerreisen','/tvilling/#simnorge','/tvilling/#om','/tvilling/en.html',
 '/les/','/les/departementer.html','/les/drift.html','/demo/byggesak/','/demo/dagpenger/','/demo/skoleskyss/','/velkommen/','/404.html'];
(async()=>{const b=await chromium.launch();const c=await b.newContext({viewport:{width:1920,height:1080}});
await c.route('**/*',async r=>{const resp=await r.fetch();const h={...resp.headers(),'content-security-policy':POL,'permissions-policy':'camera=(), microphone=(), geolocation=(self), payment=()'};await r.fulfill({response:resp,headers:h})});
await c.addInitScript(()=>{window.__v=[];document.addEventListener('securitypolicyviolation',e=>window.__v.push(e.violatedDirective+' '+e.blockedURI+' '+(e.sourceFile||'').slice(-40)+':'+e.lineNumber))});
const out=[];for(const u of pages){const p=await c.newPage();const err=[];p.on('pageerror',x=>err.push(x.message.slice(0,120)));p.on('console',m=>{if(m.type()==='error'&&/Content.Security|Refused/.test(m.text()))err.push(m.text().slice(0,160))});
 try{await p.goto(B+u,{waitUntil:'load',timeout:60000});await p.waitForTimeout(u.includes('#sim')||u.includes('tvilling')?5000:3000);
 if(u==='/tvilling/'){await p.click('#fbb').catch(()=>{});await p.waitForTimeout(800)}
 const v=await p.evaluate(()=>window.__v).catch(()=>['eval failed']);const txt=await p.evaluate(()=>document.body.innerText.length);out.push([u,txt,v,err])}catch(e){out.push([u,'ERR '+e.message.slice(0,80)])}await p.close()}
for(const o of out)console.log(JSON.stringify(o));await b.close()})();
