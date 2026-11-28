"""LLM-free fallback entries (used while no LLM credits are available).
Wikipedia: short lead excerpt + 2-3 salient sentences (CC BY-SA 4.0, attributed) + rule-based tags.
Articles (copyrighted): title + <=200-char snippet + link only.
These entries carry x=1 and are replaced by LLM-derived entries when enrichment is re-run."""
import json,re,glob,math
from collections import Counter
V=json.load(open('data/vocab.json'))
done=set()
for f in glob.glob('data/enriched/*.jsonl'):
    if 'extractive' in f: continue
    for l in open(f):
        try: done.add(json.loads(l)['src_key'])
        except: pass
RULES={ # tag -> regex cues (lowercase text)
 'industries':{'political campaigns':r'\b(campaign|election|candidate|primary|ballot|voters?|electoral)\b','advertising & marketing services':r'\b(advertising agency|ad agency|agency|advertis\w+ campaign|commercials?|creative director)\b',
  'social media':r'\b(youtube|tiktok|instagram|facebook|twitter|social media|influencer)\b','creator economy':r'\b(youtuber|influencers?|creators?|multi-channel network|streamer)\b',
  'media & publishing':r'\b(magazine|newspaper|publisher|media company|television network)\b','entertainment & film':r'\b(film|movie|hollywood|television series)\b',
  'food & beverage':r'\b(beverage|soft drink|beer|food|snack|coffee|restaurant)\b','retail':r'\b(retailer|stores|department store|supermarket)\b','fashion & apparel':r'\b(apparel|clothing|fashion|footwear|sneaker)\b',
  'automotive & mobility':r'\b(automobile|car maker|automaker|vehicles?)\b','beauty & personal care':r'\b(cosmetics|beauty|skincare|shampoo|deodorant)\b','public relations':r'\b(public relations|pr firm|publicity)\b',
  'talent & staffing':r'\b(talent agency|talent management|represents? (actors|artists|athletes))\b','sports':r'\b(sports?|athletes?|nfl|nba|olympic)\b','advocacy & nonprofits':r'\b(advocacy|nonprofit|non-profit|activis\w+)\b',
  'government & public sector':r'\b(government|governor|senate|congress|legislature|mayor|council)\b','software & SaaS':r'\b(software|saas|app)\b','telecom':r'\b(telecom|wireless|mobile phone carrier)\b'},
 'gtm':{'TV & broadcast':r'\b(television|tv ad|commercials?|broadcast|super bowl)\b','grassroots organizing':r'\b(grassroots|volunteers?|organiz\w+)\b','door-to-door & canvassing':r'\b(door-to-door|canvass\w*|door knocking)\b',
  'digital organizing':r'\b(online|internet|email|digital)\b','influencers & creators':r'\b(influencers?|youtubers?|creators?)\b','PR & earned media':r'\b(press coverage|media coverage|publicity|earned media)\b',
  'word of mouth & virality':r'\b(viral|word of mouth|meme)\b','celebrity & endorsements':r'\b(endorse\w*|celebrit\w+|spokes\w+)\b','events & field':r'\b(rall(y|ies)|events?|stunt)\b','direct mail':r'\b(direct mail|mailers?)\b',
  'paid ads':r'\b(ad spend|ad buys?|advertising spending|paid advertising)\b','platform algorithms':r'\b(algorithm)\b','awards & reputation':r'\b(cannes|clio|d&ad|effie|award)\b'},
 'challenges':{'fundraising':r'\b(fundrais\w+|raised \$|donors?|super pac)\b','name recognition':r'\b(name recognition|little-known|unknown|underdog|long shot)\b','voter turnout':r'\b(turnout)\b',
  'negative campaigning':r'\b(attack ads?|negative ad\w*|smear)\b','crisis & reputation':r'\b(controvers\w+|backlash|boycott|scandal|criticis\w+)\b','incumbent competition':r'\b(incumbent|dominan\w+|market leader)\b',
  'regulation & legal':r'\b(lawsuit|regulat\w+|banned|ftc|court)\b','winning new clients & pitching':r'\b(accounts?|clients?|pitch\w*)\b','creative quality':r'\b(creative|copywrit\w+|tagline|slogan)\b',
  'message discipline':r'\b(message|messaging|slogan)\b','coalition building':r'\b(coalition|endorse\w+|union)\b','polling & targeting':r'\b(poll\w*|targeting|microtarget\w*)\b','overexpansion':r'\b(overexpan\w+|expanded too)\b',
  'fraud & governance':r'\b(fraud|embezzl\w+|accounting)\b','unit economics & burn':r'\b(losses|burn rate|unprofitable)\b','client concentration':r'\b(lost the account|largest client)\b'},
 'business_models':{'agency retainer':r'\b(agency|agencies)\b','donations & small-dollar fundraising':r'\b(small-dollar|small donors?|grassroots donors?|individual contributions)\b','large-donor & PAC fundraising':r'\b(super pac|pac|wealthy donors?|self-fund\w*)\b',
  'advertising-supported':r'\b(ad revenue|advertising revenue|ad-supported)\b','talent management commission':r'\b(talent management|commission)\b','franchise':r'\b(franchis\w+)\b','subscription':r'\b(subscription|subscribers)\b',
  'sponsorships & brand deals':r'\b(sponsor\w+|brand deals?)\b','holding company / roll-up':r'\b(holding company|acquired by (wpp|omnicom|publicis|interpublic|dentsu|havas))\b'},
}
def tags(text,v):
    low=text.lower();out={}
    for f,rs in RULES.items():
        sc=[(t,len(re.findall(r,low))) for t,r in rs.items()]
        sc=[(t,n) for t,n in sc if n>=(1 if f!='industries' else 2)]
        sc.sort(key=lambda x:-x[1]);out[f]=[t for t,_ in sc[:4]]
    if v=='politics' and 'political campaigns' not in out['industries']: out['industries'].insert(0,'political campaigns')
    if v=='advertising' and not out['industries']: out['industries']=['advertising & marketing services']
    return out
SENT=re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9"“])')
CUE=re.compile(r'\b(campaign|strategy|raised|spent|ads?|advertis\w+|slogan|volunteers?|voters?|won|defeated|lost|percent|%|million|billion|launched|founded|grew|revenue|clients?|viral|award|boycott|backlash|polls?|turnout|endorse\w+|grassroots|television|digital|social media)\b',re.I)
def salient(text,k=3):
    body=re.sub(r'\s+',' ',text)
    ss=[s for s in SENT.split(body)[2:120] if 60<len(s)<320 and not s.startswith(('See also','References','External'))]
    sc=[(len(CUE.findall(s))+(1 if re.search(r'\d',s) else 0),i,s) for i,s in enumerate(ss)]
    top=sorted(sc,key=lambda x:-x[0])[:k];top.sort(key=lambda x:x[1])
    return ' '.join(s for _,_,s in top if _>=2)
def year(t,title):
    m=re.search(r'\b(19[0-9]{2}|20[0-2][0-9])\b',title) or re.search(r'\b(18[5-9][0-9]|19[0-9]{2}|20[0-2][0-9])\b',t[:600])
    return int(m.group(1)) if m else 0
def outcome(low,kind):
    if re.search(r'\b(ceased operations|went bankrupt|filed for (chapter 11 )?bankruptcy|defunct|shut down|liquidat\w+|collapsed|discontinued)\b',low[:3000]): return 'failure'
    if kind in('ad_campaign',) and re.search(r'\b(award|successful|increased sales|iconic|popular)\b',low[:3000]): return 'success'
    return 'neutral'
def kw(title,text):
    words=re.findall(r'\b[A-Z][a-zA-Z&\-]{2,}(?:\s[A-Z][a-zA-Z&\-]{2,})?\b',text[:4000])
    c=Counter(w for w in words if w.lower() not in title.lower() and w not in('The','This','In','It','He','She','They','His','Her','American','United States'))
    return [w for w,_ in c.most_common(6)]
out=[]
w=json.load(open('data/raw/wiki_text.json'))
for x in w:
    if x['url'] in done: continue
    if x['vertical']=='business' and x['kind'] not in('niche','case_study') and not any(c in x.get('via','') for c in('scandal','failures','Defunct online','Chapter 11','Dot-com','ceased','bankruptcy')): continue
    if x['kind']=='person': continue
    t=x['text'];lead=' '.join(SENT.split(re.sub(r'\s+',' ',t))[:2])[:420]
    if len(lead)<60: continue
    kind={'niche':'company'}.get(x['kind'],x['kind'])
    tg=tags(t[:6000],x['vertical'])
    out.append(dict(relevant=True,extractive=True,title=x['title'],kind=kind,vertical=x['vertical'],is_vc=x['kind']=='vc_firm',industries=tg['industries'],business_models=tg['business_models'],
        stages=[],gtm=tg['gtm'],challenges=tg['challenges'],keywords=kw(x['title'],t),outcome=outcome(t.lower(),kind),year=year(t,x['title']),summary=lead,story=salient(t)[:800],
        lessons=[],contrarian='',transferability=3,src_key=x['url'],src_type='wikipedia',sources=[{'label':'Wikipedia','url':x['url']}],lic='CC BY-SA 4.0 (Wikipedia excerpt)'))
nw=len(out)
arts=[]
for f in glob.glob('data/raw/articles/*.json')+['data/raw/exa_text.json']:
    arts+=json.load(open(f))
for a in arts:
    if a['url'] in done: continue
    snip=re.sub(r'\s+',' ',a['text'])[:200].rsplit(' ',1)[0]+'…'
    tg=tags(a['text'][:5000],a['vertical'])
    out.append(dict(relevant=True,extractive=True,title=a['title'],kind='article',vertical=a['vertical'],is_vc=a.get('src_type','') in('article:a16z','article:nfx'),industries=tg['industries'],business_models=tg['business_models'],
        stages=[],gtm=tg['gtm'],challenges=tg['challenges'],keywords=kw(a['title'],a['text']),outcome='neutral',year=int((a.get('date') or '0')[:4] or 0) if (a.get('date') or '')[:4].isdigit() else 0,
        summary=snip,story='',lessons=[],contrarian='',transferability=3,src_key=a['url'],src_type=a.get('src_type','article'),sources=[{'label':a.get('src_label','Source'),'url':a['url']}],lic='link + short snippet only'))
with open('data/enriched/zz_extractive.jsonl','w') as f:
    for d in out: f.write(json.dumps(d)+'\n')
print('wiki extractive',nw,'articles',len(out)-nw,Counter(d['vertical'] for d in out))
