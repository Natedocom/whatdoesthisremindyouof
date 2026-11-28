"""Podcast episode metadata from the public Apple iTunes Lookup API.
Stores title, show, date, short description (for derivation only) and the public episode link."""
import requests,json,time,re,html
SHOWS=[
# (id, vertical, cap, section)
(1150510297,'business',200,'founder story'),(1050462261,'business',200,'company history'),(1227971746,'business',150,'founder story'),
(958230465,'business',150,'vc'),(1154105909,'business',100,'vc'),(1469759170,'business',150,'business ideas'),(1141877104,'business',200,'founder biography'),
(1627920305,'business',150,'product & growth'),(1856101070,'business',100,'small business'),(1206165808,'business',150,'bootstrapping'),
(1335814741,'business',150,'business rivalry'),(1008577710,'business',100,'vc'),(1236907421,'business',100,'startup advice'),(842818711,'business',100,'vc'),
(1018988393,'business',100,'exits'),(913805339,'business',150,'startup story'),(1606770839,'business',80,'vc'),(1264193508,'business',60,'bootstrapping'),
(290783428,'business',80,'economics'),
(1616700934,'advertising',100,'marketing'),(961463317,'advertising',150,'marketing books'),(1221256195,'advertising',100,'brand strategy'),
(1219490591,'advertising',150,'agency business'),(1379942034,'advertising',150,'creator economy'),(974213636,'advertising',100,'agency business'),
(1498801064,'advertising',100,'creator economy'),(1288654389,'advertising',100,'advertising industry'),(1336484262,'advertising',100,'marketing leadership'),
(870206013,'advertising',150,'agency business'),(493536367,'advertising',200,'advertising history'),(1113563080,'advertising',100,'branding'),
(1498218033,'advertising',150,'creator economy'),(1599954536,'advertising',80,'B2B marketing'),(1683173188,'advertising',60,'influencer marketing'),
(1537195717,'advertising',47,'influencer marketing'),
(1479487160,'politics',79,'campaign strategy'),(1043593599,'politics',150,'campaign strategy'),(1529515305,'politics',66,'first-time candidates'),
(1467297559,'politics',150,'campaign strategy'),(1770372104,'politics',30,'political consulting'),(1016728030,'politics',88,'campaign strategy'),
(1507191735,'politics',141,'campaign tactics'),(1582638682,'politics',177,'digital campaigning'),(1243705071,'politics',150,'campaign tech'),
(1170179745,'politics',100,'digital campaigning'),(872650549,'politics',100,'digital campaigning'),(1535384390,'politics',40,'campaign strategy'),
(1077418457,'politics',60,'elections analysis'),
]
def clean(s):
    s=html.unescape(re.sub('<[^>]+>',' ',s or ''));s=re.sub(r'https?://\S+','',s);return re.sub(r'\s+',' ',s).strip()
out=[]
for sid,v,cap,sec in SHOWS:
    for t in range(4):
        try:
            r=requests.get('https://itunes.apple.com/lookup',params=dict(id=sid,entity='podcastEpisode',limit=min(cap,200)),timeout=30)
            j=r.json();break
        except Exception as e:
            time.sleep(10)
    res=j.get('results',[])
    show=res[0].get('collectionName') if res else str(sid)
    n=0
    for x in res[1:]:
        if x.get('wrapperType')!='podcastEpisode': continue
        d=clean(x.get('description') or x.get('shortDescription'))
        if len(d)<80: continue
        out.append(dict(kind='podcast',vertical=v,section=sec,show=show,title=x.get('trackName'),date=(x.get('releaseDate') or '')[:10],
            desc=d[:1500],url=x.get('trackViewUrl','').split('?')[0]+'?i=%s'%x.get('trackId') if 'i=' not in x.get('trackViewUrl','') else x.get('trackViewUrl'),
            show_url=x.get('collectionViewUrl','').split('?')[0]))
        n+=1
    print(show,n,flush=True)
    time.sleep(3)
json.dump(out,open('data/raw/podcasts.json','w'))
print('total',len(out))
