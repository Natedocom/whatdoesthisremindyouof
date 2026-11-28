"""Fetch a list of URLs (e.g. from Exa searches) and extract text for enrichment. usage: fetch_urls.py IN.json OUT.json"""
import sys,json,requests,trafilatura,re
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
inp=json.load(open(sys.argv[1]))
def f(it):
    if it['url'].lower().endswith('.pdf'): return None
    try:
        r=requests.get(it['url'],headers=UA,timeout=20)
        if r.status_code!=200: return None
        t=trafilatura.extract(r.text) or ''
        if len(t)<500: return None
        return dict(kind='article',vertical=it['vertical'],title=re.sub(r'\s+',' ',it['title'])[:180],url=it['url'].replace('&quot=',''),text=t[:7000],src_label=re.sub(r'^www\.','',it['url'].split('/')[2]),src_type='exa')
    except Exception: return None
with ThreadPoolExecutor(8) as ex: out=[x for x in ex.map(f,inp) if x]
json.dump(out,open(sys.argv[2],'w'));print(len(out),'of',len(inp))
