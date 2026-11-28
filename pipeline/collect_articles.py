"""Collect article URLs from public sitemaps, fetch and extract text (trafilatura).
Text is used only to derive short summaries/lessons; the corpus stores the link, not the article."""
import requests,re,json,random,time,sys,os
import trafilatura
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36 whatdoesthisremindyouof-bot'}
SRC=[
# name, vertical, kind, label, sitemap(s), include regex, exclude regex, cap
('pg','business','essay','Paul Graham',None,None,None,260),
('firstround','business','essay','First Round Review',['https://review.firstround.com/sitemap.xml'],r'review\.firstround\.com/[a-z0-9-]{12,}/?$',r'/(tag|author|page|series)/',420),
('yc','business','essay','Y Combinator Library',['https://www.ycombinator.com/library/sitemap.xml'],r'/library/[A-Za-z0-9]+-',r'categories=',320),
('nfx','business','essay','NFX',['https://www.nfx.com/sitemap.xml'],r'nfx\.com/post/',None,260),
('a16z','business','essay','a16z',['https://a16z.com/post-sitemap.xml','https://a16z.com/post-sitemap2.xml'],r'a16z\.com/[a-z0-9-]{10,}/?$',r'/(podcast|announcement|video)',260),
('effie','advertising','ad_campaign','Effie',['https://www.effie.org/sitemap.xml'],r'effie\.org/(case|work|case_database|blog|insight)',None,250),
('dandad','advertising','ad_campaign','D&AD',['https://www.dandad.org/sitemap.xml'],r'dandad\.org/(awards/professional|work)',None,450),
('twg','advertising','article','Think with Google',['https://www.thinkwithgoogle.com/sitemap.xml'],r'thinkwithgoogle\.com/.*(case-stud|marketing-strategies|consumer-insights|future-of-marketing)',None,300),
('wwp','advertising','article','Win Without Pitching',['https://www.winwithoutpitching.com/sitemap.xml'],r'winwithoutpitching\.com/[a-z0-9-]{8,}',r'(welcome|about|contact|login|cart|events|privacy|terms|course|workshop|podcast-episode)',220),
('ami','advertising','article','Agency Management Institute',['https://www.agencymanagementinstitute.com/sitemap.xml'],r'agencymanagementinstitute\.com/[a-z0-9-]{10,}/?$',r'(podcast|episode|ami_video)',200),
('tubefilter','advertising','article','Tubefilter',['https://www.tubefilter.com/sitemap_index.xml'],r'tubefilter\.com/20\d\d/',None,260),
('passionfruit','advertising','article','Passionfruit',['https://www.passionfru.it/sitemap.xml'],r'passionfru\.it/[a-z0-9-]{10,}',None,260),
('digiday','advertising','article','Digiday',['https://digiday.com/sitemap.xml'],r'digiday\.com/(marketing|media|media-buying|future-of-tv|marketing/agencies|agencies)/',None,300),
('cande','politics','article','Campaigns & Elections',['https://www.campaignsandelections.com/sitemap.xml'],r'campaignsandelections\.com/[a-z0-9-]+/[a-z0-9-]{10,}',None,520),
('tfc','politics','article','Tech for Campaigns',['https://www.techforcampaigns.org/sitemap.xml'],r'techforcampaigns\.org/(results|impact|reports|blog|insights)/',None,120),
]
def get(u,t=25):
    for i in range(3):
        try:
            r=requests.get(u,headers=UA,timeout=t)
            if r.status_code==200: return r
            if r.status_code in (403,404,410): return None
        except Exception: pass
        time.sleep(2+i*3)
    return None
def sitemap_urls(u,depth=0,acc=None):
    acc=acc if acc is not None else []
    r=get(u)
    if not r: return acc
    x=r.text
    locs=re.findall(r'<loc>\s*([^<\s]+)\s*</loc>',x)
    mods=re.findall(r'<lastmod>\s*([^<\s]+)\s*</lastmod>',x)
    if '<sitemapindex' in x and depth<2:
        for l in locs[:60]: sitemap_urls(l.replace('&amp;','&'),depth+1,acc)
    else:
        for i,l in enumerate(locs): acc.append((l.replace('&amp;','&'),mods[i] if i<len(mods) and len(mods)==len(locs) else ''))
    return acc
def pg_urls():
    r=get('https://paulgraham.com/articles.html')
    return [('https://paulgraham.com/'+h,'') for h in dict.fromkeys(re.findall(r'href="([a-z0-9]+\.html)"',r.text)) if h not in('index.html','articles.html','rss.html')]
which=sys.argv[1:] or [s[0] for s in SRC]
os.makedirs('data/raw/articles',exist_ok=True)
for name,v,kind,label,sms,inc,exc,cap in SRC:
    if name not in which: continue
    outf=f'data/raw/articles/{name}.json'
    if os.path.exists(outf): print('skip',name);continue
    if name=='pg': urls=pg_urls()
    else:
        urls=[]
        for s in sms: sitemap_urls(s,0,urls)
    urls=list(dict.fromkeys(urls))
    tot=len(urls)
    urls=[u for u in urls if (not inc or re.search(inc,u[0])) and not (exc and re.search(exc,u[0]))]
    urls.sort(key=lambda u:u[1],reverse=True)
    if len(urls)>cap*1.6:
        # mix: half most recent, half random sample of the rest (keep history)
        head=urls[:int(cap*0.8)];rest=urls[int(cap*0.8):];random.seed(7);urls=head+random.sample(rest,min(len(rest),int(cap*0.8)))
    print(name,'sitemap',tot,'matched',len(urls),flush=True)
    def fetch(u):
        r=get(u[0],20)
        if not r: return None
        try:
            t=trafilatura.extract(r.text,include_comments=False,include_tables=False,favor_precision=True)
            md=trafilatura.extract_metadata(r.text)
        except Exception: return None
        if (not t or len(t)<600) and 'data-page' in r.text:
            try:
                import html as H
                from bs4 import BeautifulSoup
                dp=BeautifulSoup(r.text,'lxml').find(attrs={'data-page':True})['data-page']
                j=json.loads(dp);strs=[]
                def walk(o):
                    if isinstance(o,dict): [walk(v) for v in o.values()]
                    elif isinstance(o,list): [walk(v) for v in o]
                    elif isinstance(o,str) and len(o)>200: strs.append(re.sub('<[^>]+>',' ',H.unescape(o)))
                walk(j);t='\n'.join(sorted(strs,key=len,reverse=True)[:3])
            except Exception: pass
        if not t or len(t)<600:
            try:
                from bs4 import BeautifulSoup
                sp=BeautifulSoup(r.text,'lxml')
                for z in sp(['script','style','nav','footer','header','form']): z.decompose()
                t=sp.get_text('\n',strip=True)
            except Exception: t=None
        if not t or len(t)<600: return None
        title=(md.title if md and md.title else u[0].rstrip('/').split('/')[-1].replace('-',' ')).strip()
        title=re.sub(r'\s*[|\u2013\u2014-]\s*(First Round Review|Y Combinator|NFX|Andreessen Horowitz|a16z|Effie.*|D&AD.*|Think with Google|Tubefilter|Digiday|Passionfruit|Campaigns & Elections|Tech for Campaigns|Win Without Pitching|Agency Management Institute)\s*$','',title)
        date=(md.date if md and md.date else u[1][:10])
        return dict(kind=kind,vertical=v,title=title,url=r.url,text=t[:7000],date=date,src_label=label,src_type='article:'+name)
    res=[]
    with ThreadPoolExecutor(6) as ex:
        for d in ex.map(fetch,urls):
            if d: res.append(d)
            if len(res)>=cap: break
    json.dump(res[:cap],open(outf,'w'))
    print(name,'fetched',len(res[:cap]),flush=True)
