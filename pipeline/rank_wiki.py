import sys,json,time
sys.path.insert(0,'pipeline');import wiki
from concurrent.futures import ThreadPoolExecutor
C=json.load(open('data/raw/wiki_candidates.json'))
titles=[c['title'] for c in C]
def batch(ts):
    out={}
    cont={}
    while True:
        r=wiki.get(dict(action='query',prop='info|pageprops',ppprop='disambiguation',titles='|'.join(ts),**cont))
        for p in r['query']['pages']:
            if 'missing' in p: continue
            d=out.setdefault(p['title'],dict(length=0,views=0,disamb=False))
            if 'length' in p: d['length']=p['length']
            if 'pageviews' in p: d['views']=sum(v or 0 for v in p['pageviews'].values())
            if 'pageprops' in p: d['disamb']=True
        if 'continue' in r: cont={k:v for k,v in r['continue'].items()}
        else: break
    time.sleep(1.0)
    return out
chunks=[titles[i:i+50] for i in range(0,len(titles),50)]
res={}
with ThreadPoolExecutor(1) as ex:
    for i,o in enumerate(ex.map(batch,chunks)):
        res.update(o)
        if i%50==0: print(i,len(chunks),flush=True)
for c in C:
    c.update(res.get(c['title'],dict(length=0,views=0,disamb=True)))
json.dump(C,open('data/raw/wiki_candidates_ranked.json','w'))
print('done',sum(1 for c in C if c['length']))
