        f: (r) => (negOf(r.e) ? nf(negOf(r.e)[0]) + " %" : "–"),
        tip: "Andelen voksne som sier at det skjedde dem siste 12 måneder. SSB spurte i 2020 og 2021 om tolv hendelser.",
        wd: 138,
      },
      num("Byrde for én",'''),
 ('["Det jeg trenger", r.e.b.join(". ")],','''["Det jeg trenger", r.e.b.join(". ")],
        negOf(r.e) ? ["Skjedde siste år", NEGA.map((a, i) => (negOf(r.e)[i + 1] == null ? null : a + ": " + nf(negOf(r.e)[i + 1]) + " %")).filter(Boolean).join(", ") + ". SSB, 2020 og 2021"] : [],'''),
 ('links: [null, null],','links: [null, LIFE?.neg?.[e.id] ? NEGU : null],'),
 ('sort: 3,','sort: 5,')])
c=open(b+'stil-reise.css').read()
c=c.replace('#reise[data-style="liv"][data-out="1"] .on2 {','''#reise[data-low="1"][data-style="liv"][data-out="1"] .rn {
  min-height: 32px;
  height: 32px;
}
#reise[data-low="1"][data-style="liv"][data-out="1"] .rn small {
  display: none;
}
#reise[data-low="1"][data-style="liv"][data-out="1"] .rn.hot b {
  -webkit-line-clamp: 1;
}
#reise[data-style="liv"][data-out="1"] .on2 {''',1)
open(b+'stil-reise.css','w').write(c)
N={"ledig":[7,16,11,4,0],"brudd":[4,11,6,2,1],"gjeld":[9,13,14,7,2],"syk":[7,5,6,7,9],"narmest":[18,24,20,18,13],"dod":[14,16,15,14,12],"syktbarn":[1,None,1,1,1],"parorende":[4,2,3,5,3],"vold":[3,7,4,2,None]}
for f in ('pub/life.json','wrt/life.json'):
    p='/tmp/claude-0/s/585049243484/scratchpad/'+f;L=json.load(open(p));L['neg']=N;json.dump(L,open(p,'w'),ensure_ascii=False,separators=(',',':'))
