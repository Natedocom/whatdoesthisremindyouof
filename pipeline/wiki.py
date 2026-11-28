import requests,time,json
S=requests.Session();S.headers['User-Agent']='whatdoesthisremindyouof.com corpus builder (open-source research project; nate@talkstreetmedia.com)'
API='https://en.wikipedia.org/w/api.php'
def get(params,tries=10):
    params=dict(params);params.setdefault('format','json');params.setdefault('formatversion','2')
    for i in range(tries):
        try:
            r=S.get(API,params=params,timeout=30)
            if r.status_code==200:
                return r.json()
            if i>2: print('wiki status',r.status_code,r.headers.get('retry-after'),flush=True)
        except Exception as e:
            pass
        time.sleep(min(60,3*(2**i)))
    raise RuntimeError('wiki fail %s'%params)
def catinfo(cat):
    r=get(dict(action='query',prop='categoryinfo',titles='Category:'+cat))
    return r['query']['pages'][0].get('categoryinfo',{})
def members(cat,ns='0|14'):
    out=[];cont={}
    while True:
        r=get(dict(action='query',list='categorymembers',cmtitle='Category:'+cat,cmlimit='500',cmnamespace=ns,**cont))
        out+=r['query']['categorymembers']
        if 'continue' in r: cont={'cmcontinue':r['continue']['cmcontinue']}
        else: break
    return out
def links(title):
    out=[];cont={}
    while True:
        r=get(dict(action='query',prop='links',titles=title,plnamespace='0',pllimit='500',**cont))
        for p in r['query']['pages']: out+= [l['title'] for l in p.get('links',[])]
        if 'continue' in r: cont={'plcontinue':r['continue']['plcontinue']}
        else: break
    return out
def pageinfo(titles):
    res={}
    for i in range(0,len(titles),50):
        r=get(dict(action='query',prop='info|pageprops',titles='|'.join(titles[i:i+50]),redirects='1',ppprop='disambiguation'))
        for p in r['query']['pages']:
            if 'missing' in p: continue
            res[p['title']]=dict(length=p.get('length',0),disamb='pageprops' in p and 'disambiguation' in p['pageprops'],pageid=p.get('pageid'))
        time.sleep(0.2)
    return res
def extract(title):
    r=get(dict(action='query',prop='extracts|info',explaintext='1',exsectionformat='plain',titles=title,redirects='1',inprop='url'))
    p=r['query']['pages'][0]
    return dict(title=p.get('title'),text=p.get('extract',''),url=p.get('fullurl') or ('https://en.wikipedia.org/wiki/'+p.get('title','').replace(' ','_')))
