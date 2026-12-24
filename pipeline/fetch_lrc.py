"""Harvest The Living Room Candidate (Museum of the Moving Image) presidential campaign commercials.
Saves raw HTML under data/raw/archives/lrc/ (gitignored). Polite: 1 request / 1.5 s."""
import os,re,time,json,urllib.request,html
BASE='https://www.livingroomcandidate.org'
OUT='data/raw/archives/lrc'; os.makedirs(OUT,exist_ok=True)
UA='Mozilla/5.0 (compatible; wdtrmo-research/1.0; open-source corpus)'
def get(path,fn):
    p=os.path.join(OUT,fn)
    if os.path.exists(p) and os.path.getsize(p)>5000: return open(p,encoding='utf-8',errors='ignore').read()
    for i in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(BASE+path,headers={'User-Agent':UA}),timeout=40)
            s=r.read().decode('utf-8','ignore'); open(p,'w').write(s); time.sleep(1.5); return s
        except Exception as e:
            print('retry',path,e); time.sleep(5)
    return ''
years=[1952,1956,1960,1964,1968,1972,1976,1980,1984,1988,1992,1996,2000,2004,2008,2012,2016,2020,2024]
items={}
for y in years:
    s=get(f'/commercials/{y}',f'year_{y}.html')
    for vid,slug,title in re.findall(r'<!--\s*<a href="/commercials/%d/([^"#]+)#(\d+)"[^>]*title="([^"]*)"'%y,s):
        pass
    for slug,vid,title in re.findall(r'<!--\s*<a href="/commercials/%d/([^"#]+)#(\d+)"[^>]*title="([^"]*)"'%y,s):
        items[f'{y}/{slug}']=dict(year=y,slug=slug,vid=vid,title=html.unescape(title))
    print(y,len(items),flush=True)
for k,it in items.items():
    s=get(f"/commercials/{it['year']}/{it['slug']}",f"item_{it['year']}_{it['slug']}.html")
    m=re.search(r'href="#/video/(\d{4})-([a-z]+)-',s)
    it['party_code']=m.group(2) if m else ''
tags={}
for kind in ['type','issue']:
    idx=get('/commercials/type/backfire','type_index.html')
    for t in sorted(set(re.findall(r'href="/commercials/%s/([^"]+)"'%kind,idx))):
        s=get(f'/commercials/{kind}/{t}',f'{kind}_{t}.html')
        links=set(re.findall(r'/commercials/(\d{4})/([a-z0-9\-]+)',s))
        tags[f'{kind}:{t}']=sorted(f'{a}/{b}' for a,b in links)
        print(kind,t,len(links),flush=True)
json.dump(dict(items=items,tags=tags),open('data/raw/archives/lrc_index.json','w'),indent=1)
print('items',len(items))
