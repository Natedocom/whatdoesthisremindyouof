"""Merge enriched entries -> dedupe -> embed (cached) -> write the serving bundle:
netlify/functions/data/corpus.json.gz, vectors.bin (int8, N x 384), scales.bin (float32 per row)."""
import json,glob,gzip,os,re,sys,hashlib,base64
import numpy as np
sys.path.insert(0,'pipeline');import gem
from concurrent.futures import ThreadPoolExecutor
OUT='netlify/functions/data'
CACHE='data/raw/emb_cache_bge_small.jsonl'
EMB_MODEL='BAAI/bge-small-en-v1.5'
ents=[]
for f in sorted(glob.glob('data/enriched/*.jsonl')):
    for l in open(f):
        try: d=json.loads(l)
        except: continue
        if not d.get('relevant'): continue
        if not d.get('summary') or (not d.get('lessons') and not d.get('extractive')): continue
        if not d.get('sources') or not d['sources'][0].get('url','').startswith('http'): continue
        d['_file']=os.path.basename(f);ents.append(d)
print('relevant entries',len(ents))
# dedupe by source url and by normalized title (keep the richer one)
def nt(t): return re.sub(r'[^a-z0-9]','',t.lower())[:60]
seen_u={};seen_t={};out=[]
for d in ents:
    u=d['sources'][0]['url'].split('#')[0].rstrip('/')
    k=nt(d['title'])
    if u in seen_u: continue
    if k in seen_t and d.get('kind')!='podcast': continue
    seen_u[u]=1;seen_t[k]=1;out.append(d)
ents=out;print('after dedupe',len(ents))
cache={}
if os.path.exists(CACHE):
    for l in open(CACHE):
        k,v=l.rstrip('\n').split('\t');cache[k]=v
def etext(d):
    return f"{d['title']}. {d.get('kind','')} ({d.get('vertical','')}). {d['summary']} {d.get('story','')} Lessons: {' '.join(d.get('lessons',[]))} Industries: {', '.join(d.get('industries',[]))}. Model: {', '.join(d.get('business_models',[]))}. Channels: {', '.join(d.get('gtm',[]))}. Challenges: {', '.join(d.get('challenges',[]))}. Keywords: {', '.join(d.get('keywords',[]))}."
for d in ents: d['_et']=etext(d);d['_h']=hashlib.sha1(d['_et'].encode()).hexdigest()[:16]
todo=[d for d in ents if d['_h'] not in cache]
print('to embed',len(todo))
from fastembed import TextEmbedding
_m=TextEmbedding(EMB_MODEL,threads=8)
with open(CACHE,'a') as cf:
    for n in range(0,len(todo),256):
        batch=todo[n:n+256]
        vs=list(_m.embed([d['_et'][:1200] for d in batch],batch_size=32))
        for d,x in zip(batch,vs):
            b=base64.b64encode(np.array(x,dtype=np.float16).tobytes()).decode();cache[d['_h']]=b;cf.write(f"{d['_h']}\t{b}\n")
        print('embedded',n+len(batch),len(todo),flush=True)
ents=[d for d in ents if d['_h'] in cache]
V=np.stack([np.frombuffer(base64.b64decode(cache[d['_h']]),dtype=np.float16).astype(np.float32) for d in ents])
V/=np.linalg.norm(V,axis=1,keepdims=True)+1e-9
mx=np.abs(V).max(axis=1,keepdims=True)+1e-9
Q=np.round(V/mx*127).astype(np.int8)
scales=(mx[:,0]/127).astype(np.float32)
os.makedirs(OUT,exist_ok=True)
Q.tofile(f'{OUT}/vectors.bin');scales.tofile(f'{OUT}/scales.bin')
from collections import Counter
rows=[]
for i,d in enumerate(ents):
    r=dict(id='e'+hashlib.sha1(d['sources'][0]['url'].encode()).hexdigest()[:8],t=d['title'][:200],k=d.get('kind'),v=d.get('vertical'),vc=bool(d.get('is_vc')),ind=d.get('industries',[])[:5],bm=d.get('business_models',[])[:5],
           st=d.get('stages',[])[:4],gtm=d.get('gtm',[])[:5],ch=d.get('challenges',[])[:5],kw=d.get('keywords',[])[:8],o=d.get('outcome'),y=d.get('year') or 0,
           s=d['summary'][:400],w=(d.get('story') or '')[:900],l=[x[:260] for x in d.get('lessons',[])[:4]],c=(d.get('contrarian') or '')[:260],tr=d.get('transferability') or 3,
           src=d['sources'][:2],sty=d.get('src_type') or 'x')
    if d.get('show'): r['show']=d['show']
    if d.get('date'): r['date']=d['date']
    if d.get('extractive'): r['x']=1;r['lic']=d.get('lic')
    rows.append(r)
meta=dict(n=len(rows),embedding=EMB_MODEL,extractive=sum(1 for r in rows if r.get('x')),by_vertical=Counter(r['v'] for r in rows),by_kind=Counter(r['k'] for r in rows),by_source=Counter(r['sty'] for r in rows),vc=sum(1 for r in rows if r['vc']))
with gzip.open(f'{OUT}/corpus.json.gz','wt',encoding='utf-8') as f: json.dump(dict(meta=meta,entries=rows),f,separators=(',',':'))
json.dump(meta,open('data/corpus_stats.json','w'),indent=1)
print(json.dumps(meta,indent=1))
print('sizes MB',os.path.getsize(f'{OUT}/corpus.json.gz')/1e6,os.path.getsize(f'{OUT}/vectors.bin')/1e6)
