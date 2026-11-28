import requests,sys,json
S=requests.Session();S.headers['User-Agent']='whatdoesthisremindyouof.com corpus builder (open-source; contact via site)'
API='https://en.wikipedia.org/w/api.php'
def info(cat):
    r=S.get(API,params=dict(action='query',prop='categoryinfo',titles='Category:'+cat,format='json')).json()
    p=list(r['query']['pages'].values())[0]
    return p.get('categoryinfo',{})
for c in sys.argv[1:]:
    print(c, info(c))
