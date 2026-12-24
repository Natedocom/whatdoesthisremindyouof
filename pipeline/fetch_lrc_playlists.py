"""Fetch Living Room Candidate issue/type playlist pages and map playlist labels to commercials (by video id)."""
import os,re,time,json,urllib.request,html
OUT='data/raw/archives/lrc'
UA='Mozilla/5.0 (compatible; wdtrmo-research/1.0; open-source corpus)'
PLS=[('issue','change'),('issue','civil-rights'),('issue','corruption'),('issue','taxes'),('issue','war'),('issue','welfare'),
     ('type','backfire'),('type','biographical'),('type','children'),('type','commander-in-chief'),('type','documentary'),('type','fear'),('type','real-people')]
res={}
for kind,slug in PLS:
    p=os.path.join(OUT,f'{kind}_{slug}.html')
    if not (os.path.exists(p) and os.path.getsize(p)>5000) or slug in ('change','backfire') and kind=='type' and False:
        s=None
    s=open(p,errors='ignore').read() if os.path.exists(p) else ''
    if 'playlist-content' not in s:
        s=urllib.request.urlopen(urllib.request.Request(f'https://www.livingroomcandidate.org/commercials/{kind}/{slug}',headers={'User-Agent':UA}),timeout=40).read().decode('utf-8','ignore')
        open(p,'w').write(s); time.sleep(1.5)
    seg=s[s.find('id="playlist-content"'):] if 'playlist-content' in s else s
    ids=re.findall(r'data-id="(\d+)"',seg)
    label=re.search(r'(?s)<h2>.*?</h2>',s)
    lab=html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',label.group(0)))).strip() if label else slug
    res[f'{kind}:{slug}']=dict(label=lab,ids=sorted(set(ids)))
    print(kind,slug,lab,len(set(ids)),flush=True)
json.dump(res,open('data/raw/archives/lrc_playlists.json','w'),indent=1)
