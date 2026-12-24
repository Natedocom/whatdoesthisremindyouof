"""Combine the open ad-archive builders (Living Room Candidate, Duke AdViews, Library of Congress, Ad Council),
dedupe within the new set and against the existing corpus, and write data/enriched/archives.jsonl (derived data, CC BY 4.0)."""
import sys,json,re,glob,collections
sys.path.insert(0,'pipeline')
import archives_lrc, archives_duke, archives_loc, archives_adcouncil

def b(o): return o[0] if isinstance(o,tuple) else o
def nt(t): return re.sub(r'[^a-z0-9]','',t.lower())[:60]
def nu(u): return u.split('#')[0].rstrip('/')

HIST='https://www.adcouncil.org/about-us/our-history'
# historic Ad Council campaigns that continue on a current cause page: merge into that page's entry
MERGE={'smokey-bear':'wildfire-prevention','love-has-no-labels':'acceptance-and-understanding','love-your-mind':'adult-mental-health',
       'paper-ceiling':'skills-first-hiring','agree-to-agree':'youth-firearm-injury-prevention'}

def adcouncil():
    rows=b(archives_adcouncil.build())
    hist=[e for e in rows if e['archive'].get('historic')]
    cur={e['sources'][0]['url'].rsplit('/',1)[1]:e for e in rows if not e['archive'].get('historic')}
    out=[]
    for e in hist:
        slug=e['src_key'].split('#')[-1]
        if slug in MERGE and MERGE[slug] in cur:
            c=cur[MERGE[slug]]
            if len(e['summary'])>len(c['summary'])*0.6 and e['summary'] not in c['summary']:
                c['summary']=(c['summary']+' History: '+e['summary'])[:600]
            c['story']=(c['story']+' '+e['story']).strip()[:900]
            c['lessons']=list(dict.fromkeys(e['lessons']+c['lessons']))[:4]
            c['keywords']=list(dict.fromkeys(e['keywords']+c['keywords']))[:8]
            if e.get('outcome') in ('success','failure','mixed'): c['outcome']=e['outcome']
            if not c.get('year'): c['year']=e['year']
            c['title']=c['title'].replace(' (current)',' (Ad Council)') if '(current)' in c['title'] else c['title']
            c['sources'].append({'label':'Ad Council, Our History','url':HIST})
            continue
        e['sources']=[{'label':'Ad Council, Our History','url':f'{HIST}?campaign={slug}'}]
        e['src_key']=e['sources'][0]['url']
        out.append(e)
    for e in cur.values():
        if '(current)' in e['title']: e['title']=e['title'].replace(' (current)',' (Ad Council)')
        out.append(e)
    return out

def existing():
    us=set(); ts={}
    for f in sorted(glob.glob('data/enriched/*.jsonl')):
        if f.endswith('archives.jsonl'): continue
        for l in open(f):
            try: d=json.loads(l)
            except Exception: continue
            if not d.get('relevant') or not d.get('sources'): continue
            us.add(nu(d['sources'][0].get('url','')))
            ts[nt(d.get('title',''))]=d.get('title')
    return us,ts

def main():
    groups=[('lrc',b(archives_lrc.build())),('duke',b(archives_duke.build())),('loc',b(archives_loc.build())),('adc',adcouncil())]
    ex_u,ex_t=existing()
    seen_u=set(); seen_t={}; out=[]; stats=collections.defaultdict(collections.Counter)
    for name,rows in groups:
        for e in rows:
            stats[name]['built']+=1
            if name=='duke' and e['archive']['spots']==1 and not e.get('year'):
                stats[name]['undated_singleton']+=1; continue
            u=nu(e['sources'][0]['url']); k=nt(e['title'])
            if u in ex_u or k in ex_t:
                stats[name]['dup_existing']+=1; print('dup existing',name,e['title'],'<->',ex_t.get(k,'')); continue
            if u in seen_u:
                stats[name]['dup_url']+=1; continue
            if k in seen_t:
                prev=seen_t[k]
                if name=='duke' and prev.get('archive',{}).get('source')=='Duke AdViews':
                    # same brand/product split across brand spellings: merge spot counts into the earlier entry
                    prev['archive']['spots']+=e['archive']['spots']
                    n=prev['archive']['spots']
                    prev['summary']=re.sub(r'holds \d+ vintage',f'holds {n} vintage',prev['summary'])
                    stats[name]['merged_title']+=1; continue
                stats[name]['dup_title']+=1; print('dup title',name,e['title'],'<->',prev['title']); continue
            seen_u.add(u); seen_t[k]=e; out.append(e); stats[name]['kept']+=1
    with open('data/enriched/archives.jsonl','w') as f:
        for e in out:
            e.pop('archive',None)
            f.write(json.dumps(e,ensure_ascii=False)+'\n')
    for n,s in stats.items(): print(n,dict(s))
    print('written',len(out),collections.Counter(e['src_type'] for e in out),collections.Counter(e['vertical'] for e in out))

if __name__=='__main__':
    main()
    import archives_tags  # era/brand/category/tactic tags + summaries that name the ad's subject
