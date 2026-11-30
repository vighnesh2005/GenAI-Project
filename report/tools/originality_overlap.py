"""Originality check: word-run overlap between report paragraphs and cited abstracts."""
import json, re, sys, glob, difflib, xml.etree.ElementTree as ET
from pathlib import Path
orig, tex = Path(sys.argv[1]), Path(sys.argv[2])
ns={'a':'http://www.w3.org/2005/Atom'}
src={}
for e in ET.parse(orig/'arxiv.xml').getroot().findall('a:entry',ns):
    i=e.find('a:id',ns).text.rsplit('/',1)[1].split('v')[0]
    src['arXiv:'+i]=(' '.join(e.find('a:title',ns).text.split()),' '.join(e.find('a:summary',ns).text.split()))
for f in orig.glob('oa_*.json'):
    d=json.loads(f.read_text()); inv=d.get('abstract_inverted_index')
    if inv:
        pos={p:w for w,ps in inv.items() for p in ps}
        src[f.stem[3:]]=(d.get('title',''),' '.join(pos[k] for k in sorted(pos)))
    else:
        src[f.stem[3:]]=(d.get('title',''),'')
print(f"sources: {len(src)}; with abstract: {sum(1 for v in src.values() if v[1])}")
toks=lambda t: re.findall(r"[a-z0-9]+",t.lower())
def clean(t):
    t=re.sub(r"(?<!\\)%.*","",t)
    t=re.sub(r"\\cite\{[^}]*\}|\\ref\{[^}]*\}|\\label\{[^}]*\}","",t)
    t=t.replace("\\sys","ChronoGraphRAG").replace("\\vrag","VersionRAG Flat")
    t=re.sub(r"\\[A-Za-z]+\*?","",t); return t
body=tex.read_text().split("\\begin{document}")[1]
sections=re.split(r"\\section\{([^}]*)\}",body)
paras=[]
paras.append(("Abstract",clean(re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}",body,re.S).group(1))))
for name,txt in zip(sections[1::2],sections[2::2]):
    if name not in ("Introduction","Related Works","Methodologies","Experiments","Conclusion and Future Works"): continue
    for k,p in enumerate(re.split(r"\n\s*\n",txt)):
        c=clean(p)
        if len(toks(c))>=12: paras.append((f"{name} ¶{k}",c))
def longest_run(a,b):
    sm=difflib.SequenceMatcher(None,a,b,autojunk=False)
    m=max(sm.get_matching_blocks(),key=lambda x:x.size); return m.size,' '.join(a[m.a:m.a+m.size])
def ngrams(a,n): return {tuple(a[i:i+n]) for i in range(len(a)-n+1)}
rows=[]; flags=[]
for name,p in paras:
    pt=toks(p); best=(0,'','')
    for k,(title,ab) in src.items():
        if not ab: continue
        at=toks(ab); n,run=longest_run(pt,at)
        if n>best[0]: best=(n,run,k)
        if n>=8: flags.append((name,k,n,run))
        # sentence-level paraphrase screen
        for s in re.split(r"(?<=[.;])\s+",p):
            st=toks(s)
            if len(st)<8: continue
            for a in re.split(r"(?<=[.])\s+",ab):
                atk=toks(a)
                if len(atk)<8: continue
                r=difflib.SequenceMatcher(None,st,atk,autojunk=False).ratio()
                sh=len(ngrams(st,3)&ngrams(atk,3))
                if r>=0.45 or sh>=4: flags.append((name,k,f"para r={r:.2f} tri={sh}",s.strip()[:120]+" || "+a[:120]))
    rows.append((name,len(pt),best[0],best[1],best[2]))
print("\n| Paragraph | words | longest shared run | run | source |\n|---|---|---|---|---|")
for r in rows: print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
print("\nFLAGS:"); [print(f) for f in flags]
