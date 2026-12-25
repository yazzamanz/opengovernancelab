"""read.py URL OUT.txt : saves the text a page (or PDF) shows. Asks robots.txt first and stops when it says no, or when the site refuses. Never go round that."""
import sys,subprocess,urllib.request,urllib.robotparser,urllib.parse,os,ssl,time
def rules(text):
    """The lines of a robots.txt, without the invisible mark some files begin with: it hid the first rule, often the one that closes the site."""
    return text.lstrip('\ufeff').splitlines()
if __name__!='__main__': raise SystemExit   # test_read.py takes only what stands above
u,out=sys.argv[1:3];p=urllib.parse.urlsplit(u)
if p.hostname and (p.hostname.endswith('lovdata.no') or p.hostname.endswith('regjeringen.no')): sys.exit('NOT READ: this project does not ask this site here')
rp=urllib.robotparser.RobotFileParser()
try:
    r=subprocess.run(['curl','-sSL','-m','30','-w','\n%{http_code}',f'{p.scheme}://{p.netloc}/robots.txt'],capture_output=True,text=True).stdout.rsplit('\n',1)
    if r[1] in('401','403'): sys.exit('NOT READ: robots.txt answers '+r[1])
    rp.parse(rules(r[0]) if r[1]=='200' and '<html' not in r[0].lower() else [])
except OSError: pass
if not rp.can_fetch('Mozilla/5.0',u) or not rp.can_fetch('*',u): sys.exit('NOT READ: robots.txt says no')
time.sleep(1)
h=subprocess.run(['curl','-sSL','-m','90','-o',out+'.raw','-w','%{http_code} %{content_type}',u],capture_output=True,text=True).stdout
if h[:3]!='200': sys.exit('NOT READ: '+h)
if 'pdf' in h.lower() or open(out+'.raw','rb').read(5)==b'%PDF-':
    subprocess.run(['pdftotext','-layout',out+'.raw',out],check=True)
else:
    js="""const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto(process.argv[1],{waitUntil:'domcontentloaded',timeout:60000});await p.waitForTimeout(6000);const t=await p.evaluate(()=>document.body.innerText+'\\n\\nLINKS\\n'+[...document.querySelectorAll('a[href]')].map(a=>a.innerText.trim().replace(/\\s+/g,' ').slice(0,90)+' -> '+a.href).join('\\n'));require('fs').writeFileSync(process.argv[2],t);await b.close()})().catch(e=>{console.error(String(e).slice(0,300));process.exit(1)})"""
    subprocess.run(['node','-e',js,u,out],env={**os.environ,'NODE_PATH':subprocess.run(['npm','root','-g'],capture_output=True,text=True).stdout.strip()},check=True)
os.remove(out+'.raw');print('saved',os.path.getsize(out),'bytes')
