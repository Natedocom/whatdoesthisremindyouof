"""Harvest Ad Council campaign pages (our-causes/*) and the Our History timeline. Raw HTML in data/raw/archives/adcouncil/ (gitignored)."""
import os,re,time,json,urllib.request
OUT='data/raw/archives/adcouncil'; os.makedirs(OUT,exist_ok=True)
UA='Mozilla/5.0 (compatible; wdtrmo-research/1.0; open-source corpus)'
def get(url,fn):
    p=os.path.join(OUT,fn)
    if os.path.exists(p) and os.path.getsize(p)>5000: return open(p,encoding='utf-8',errors='ignore').read()
    for i in range(3):
        try:
            s=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=60).read().decode('utf-8','ignore')
            open(p,'w').write(s); time.sleep(1.5); return s
        except Exception as e:
            print('retry',url,e); time.sleep(5)
    return ''
urls=sorted(set(l.strip() for l in open('data/raw/archives/ac_urls.txt') if re.match(r'https://www\.adcouncil\.org/our-causes/[^/]+$',l.strip())))
s=get('https://www.adcouncil.org/our-causes','our_causes.html')
urls=sorted(set(urls)|set(re.findall(r'href="(https://www\.adcouncil\.org/our-causes/[^/"#?]+)"',s)))
print(len(urls))
for u in urls:
    get(u,u.rstrip('/').split('/')[-1]+'.html'); print(u,flush=True)
get('https://www.adcouncil.org/about-us/our-history','our_history.html')
json.dump(urls,open('data/raw/archives/adcouncil_urls.json','w'))
