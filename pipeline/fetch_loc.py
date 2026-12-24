"""Harvest Library of Congress Prints & Photographs metadata (loc.gov JSON API) for advertising and political campaign items.
Raw JSON pages saved under data/raw/archives/loc/ (gitignored). Polite: ~3 s between requests."""
import os,re,time,json,urllib.request,urllib.parse,sys
OUT='data/raw/archives/loc'; os.makedirs(OUT,exist_ok=True)
UA='Mozilla/5.0 (compatible; wdtrmo-research/1.0; open-source corpus)'
QUERIES={
 'adv_advertisement':'advertisement',
 'adv_trade_cards':'trade cards',
 'adv_posters':'advertising posters',
 'pol_campaign':'presidential campaign',
 'pol_election_poster':'election poster',
 'pol_campaign_poster':'campaign poster',
 'pol_political_poster':'political poster',
 'psa_war_posters':'war posters',
}
def get(url,fn):
    p=os.path.join(OUT,fn)
    if os.path.exists(p) and os.path.getsize(p)>1000:
        try: return json.load(open(p))
        except: pass
    for i in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=120)
            s=r.read().decode('utf-8','ignore'); d=json.loads(s); open(p,'w').write(s); time.sleep(3); return d
        except Exception as e:
            print('retry',url,e,flush=True); time.sleep(10*(i+1))
    return None
for key,q in QUERIES.items():
    sp=1; total=None
    while True:
        url='https://www.loc.gov/photos/?fo=json&c=150&sp=%d&q=%s&fa=online-format:image'%(sp,urllib.parse.quote(q))
        d=get(url,f'{key}_{sp}.json')
        if not d: break
        pg=d.get('pagination',{}); total=pg.get('of')
        n=len(d.get('results',[]))
        print(key,sp,n,total,flush=True)
        if not pg.get('next') or n==0 or sp>=14 or (total and total>3000 and sp>=4): break
        sp+=1
print('done')
