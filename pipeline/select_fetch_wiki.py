"""Select the most notable candidates per source bucket, then fetch article text (wikitext, 50 per request) and strip to plain text."""
import sys,json,re,time
sys.path.insert(0,'pipeline');import wiki
import mwparserfromhell as mw
C=json.load(open('data/raw/wiki_candidates_ranked.json'))
import os
if os.path.exists('data/raw/wiki_niche_candidates.json'):
    have={c['title'] for c in C}
    C+=[c for c in json.load(open('data/raw/wiki_niche_candidates.json')) if c['title'] not in have]
CAP={'cat:Defunct airlines of the United States':40,'cat:Talent agencies':60,'cat:Political books':80,'cat:Books about politics of the United States':50,
'cat:American political consultants':140,'cat:American advertising executives':90,'cat:Social media influencers':50,'cat:Fast-food chains of the United States':130,
'cat:Restaurant chains in the United States':90,'cat:Clothing brands of the United States':130,'cat:Consumer electronics brands':90,'cat:Business models':260,
'cat:Viral marketing':160,'cat:Software companies based in the San Francisco Bay Area':200,'cat:Financial technology companies':220,'cat:Online marketplaces':220,
'cat:Video game companies of the United States':70,'cat:Real estate companies of the United States':60,'cat:Franchises':80,'cat:Holding companies of the United States':40,
'cat:Pricing':90,'cat:Management':50,'cat:Online retailers of the United States':160,'cat:Defunct retail companies of the United States':200,
'cat:Mobile applications':120,'cat:Internet celebrities':20,'cat:Personal care brands':60,'cat:Drink companies of the United States':70,
'cat:Electric vehicle manufacturers of the United States':50,'cat:Artificial intelligence companies':110,'cat:Community organizing':60,
'cat:California ballot propositions':160,'search:intitle:"presidential campaign"':380,'search:intitle:"Senate election in"':220,
'search:intitle:"gubernatorial election"':170,'search:intitle:"mayoral election"':90,'cat:Video hosting':80,'cat:Strategic management':130,
'search:"creative agency" founded':160,'search:"marketplace" startup founded commission':170,'search:"direct-to-consumer" brand founded':260,
'search:"influencer marketing"':180,'search:"unicorn" startup valuation':170,'search:"ceased operations" startup':160,'cat:Advertising slogans':160,
'cat:Multi-channel networks':120,'cat:Advertising campaigns':260,'cat:Advertising agencies of the United States':190}
MINV={'person':800}
groups={}
for c in C:
    if c.get('disamb') or c.get('length',0)<4500: continue
    if c['kind']=='person' and c['length']<15000: continue
    if c['kind']=='niche': groups.setdefault('niche',[]).append(c);continue
    groups.setdefault(c['via'],[]).append(c)
sel=[]
for via,g in groups.items():
    g.sort(key=lambda c:-c['length'])
    sel+=g[:CAP.get(via,150) if via!='niche' else 99999]
print('selected',len(sel))
from collections import Counter
print(Counter(c['vertical'] for c in sel))
def plain(wt):
    try:
        code=mw.parse(wt)
        for t in code.filter_templates(recursive=False):
            try: code.remove(t)
            except: pass
        s=code.strip_code()
    except Exception: s=wt
    s=re.sub(r'\n==+\s*(References|External links|See also|Further reading|Notes|Bibliography|Sources|Citations)\s*==+.*','',s,flags=re.S|re.I)
    s=re.sub(r'<ref[^>]*>.*?</ref>|<ref[^>]*/>','',s,flags=re.S)
    s=re.sub(r'\n{2,}','\n',s);s=re.sub(r'[ \t]+',' ',s)
    return s.strip()
done={}
try: done={d['title']:d for d in json.load(open('data/raw/wiki_text.json'))}
except Exception: pass
todo=[c for c in sel if c['title'] not in done]
for i in range(0,len(todo),40):
    ch=todo[i:i+40]
    r=wiki.get(dict(action='query',prop='revisions|info',inprop='url',rvprop='content',rvslots='main',titles='|'.join(c['title'] for c in ch),redirects='1'))
    pages={p['title']:p for p in r['query']['pages']}
    norm={}
    for k in ('normalized','redirects'):
        for n in r['query'].get(k,[]): norm[n['from']]=n['to']
    for c in ch:
        t=c['title'];t2=norm.get(norm.get(t,t),norm.get(t,t))
        p=pages.get(t2)
        if not p or 'revisions' not in p: continue
        wt=p['revisions'][0]['slots']['main'].get('content','')
        txt=plain(wt)
        if len(txt)<800: continue
        d=dict(c);d['title']=p['title'];d['url']=p.get('fullurl') or 'https://en.wikipedia.org/wiki/'+p['title'].replace(' ','_');d['text']=txt[:9000]
        done[c['title']]=d
    if (i//40)%10==0:
        print(i,len(todo),len(done),flush=True)
        json.dump(list(done.values()),open('data/raw/wiki_text.json','w'))
    time.sleep(1)
json.dump(list(done.values()),open('data/raw/wiki_text.json','w'))
print('fetched',len(done))
