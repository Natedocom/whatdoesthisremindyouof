"""Harvest candidate Wikipedia article titles for the corpus, by vertical.
Output: data/raw/wiki_candidates.json  [{title, vertical, kind, via}]"""
import sys,json,re,time
sys.path.insert(0,'pipeline');import wiki
C=[]  # (category, vertical, kind, depth)
CATS=[
# business
('Dot-com bubble','business','company',0),('Y Combinator companies','business','company',0),('Online marketplaces','business','company',1),
('Financial technology companies','business','company',1),('Defunct social networking services','business','company',0),
('Defunct online companies of the United States','business','company',0),('Defunct retail companies of the United States','business','company',0),
('Companies that have filed for Chapter 11 bankruptcy','business','company',0),('Online retailers of the United States','business','company',0),
('Clothing brands of the United States','business','company',0),('Cosmetics brands','business','company',0),('Startup accelerators','business','company',0),
('Corporate scandals','business','case_study',0),('Accounting scandals','business','case_study',0),('Business failures','business','case_study',1),
('Sharing economy','business','company',1),('Online food ordering','business','company',0),('Video hosting','business','company',0),
('Restaurant chains in the United States','business','company',0),('Fast-food chains of the United States','business','company',0),
('Consumer electronics brands','business','company',0),('Special-purpose acquisition companies','business','company',0),
('Business models','business','concept',1),('Marketing strategy','advertising','concept',0),('Brand management','advertising','concept',0),
('Venture capital firms of the United States','business','vc_firm',0),('Private equity firms of the United States','business','vc_firm',0),
('Mergers and acquisitions','business','concept',0),('Business books','business','book',0),('Marketing books','advertising','book',0),
('Strategic management','business','concept',0),('Entrepreneurship','business','concept',0),('Venture capital','business','concept',0),
('Software companies based in the San Francisco Bay Area','business','company',0),('Electric vehicle manufacturers of the United States','business','company',0),
('Video game companies of the United States','business','company',0),('Mobile applications','business','company',0),
('Social media companies of the United States','business','company',0),('Subscription services','business','company',0),
('Health care companies of the United States','business','company',0),('Educational technology companies of the United States','business','company',0),
('Real estate companies of the United States','business','company',0),('Cryptocurrency companies','business','company',0),
('Artificial intelligence companies','business','company',0),('Franchises','business','company',0),('Direct selling companies','business','company',0),
('Theranos','business','case_study',0),('Personal care brands','business','company',0),('Drink companies of the United States','business','company',0),
('Defunct airlines of the United States','business','company',0),('Defunct video game companies','business','company',0),
('Defunct technology companies','business','company',0),('Business process','business','concept',0),('Pricing','business','concept',0),
('Management','business','concept',0),('Growth hacking','advertising','concept',0),('Lean startup','business','concept',0),
# advertising
('Advertising campaigns','advertising','ad_campaign',1),('Advertising agencies of the United States','advertising','agency',0),
('Advertising agencies of the United Kingdom','advertising','agency',0),('Super Bowl commercials','advertising','ad_campaign',0),
('Viral marketing','advertising','ad_campaign',1),('Multi-channel networks','advertising','company',1),('Digital marketing companies of the United States','advertising','agency',0),
('Marketing companies of the United States','advertising','agency',0),('Advertising slogans','advertising','ad_campaign',1),
('Advertising characters','advertising','ad_campaign',0),('Advertising awards','advertising','concept',0),('YouTube','advertising','company',0),
('Advertising','advertising','concept',0),('Types of marketing','advertising','concept',0),('Promotion and marketing communications','advertising','concept',0),
('Public relations','advertising','concept',0),('Public relations companies','advertising','agency',0),('Advertising people','advertising','person',0),
('American advertising executives','advertising','person',0),('Social media influencers','advertising','person',0),('Talent agencies','advertising','agency',1),
('Internet celebrities','advertising','person',0),('Marketing techniques','advertising','concept',0),('Guerrilla marketing','advertising','ad_campaign',0),
('Product placement','advertising','concept',0),('Brands','advertising','concept',0),('Advertising controversies','advertising','ad_campaign',0),
('Advertising and marketing controversies','advertising','ad_campaign',0),('Television commercials','advertising','ad_campaign',1),
('Digital marketing','advertising','concept',0),('Online advertising','advertising','concept',0),('Influencer marketing','advertising','concept',0),
('Creator economy','advertising','concept',0),('Holding companies of the United States','advertising','agency',0),('Market research companies','advertising','agency',0),
# politics
('Political campaign techniques','politics','concept',0),('American political consultants','politics','person',0),('Political consulting firms','politics','agency',1),
('California ballot propositions','politics','ballot',1),('Ballot measures in the United States','politics','ballot',1),('Political campaigns','politics','campaign',1),
('Campaign finance in the United States','politics','concept',0),('Political action committees','politics','concept',1),('Election campaigning','politics','concept',0),
('Political advertising','politics','ad_campaign',0),('American political television advertisements','politics','ad_campaign',0),
('Political slogans','politics','ad_campaign',0),('Grassroots','politics','concept',0),('Community organizing','politics','concept',0),
('Political communication','politics','concept',0),('Voter turnout','politics','concept',0),('Primary elections in the United States','politics','concept',0),
('Political books','politics','book',0),('Books about politics of the United States','politics','book',0),
]
SEARCH=[
('intitle:"presidential campaign"','politics','campaign',600,9000),
('intitle:"Senate election in"','politics','election',2200,45000),
('intitle:"gubernatorial election"','politics','election',3000,40000),
('intitle:"mayoral election"','politics','election',1500,25000),
('intitle:"Proposition" California','politics','ballot',300,8000),
('intitle:"ballot measure"','politics','ballot',100,6000),
('intitle:"recall election"','politics','election',40,8000),
('intitle:"congressional district"  election special','politics','election',300,15000),
('intitle:"(advertisement)"','advertising','ad_campaign',150,4000),
('intitle:"advertising campaign"','advertising','ad_campaign',20,3000),
('intitle:"(advertising agency)"','advertising','agency',150,3000),
('intitle:"(commercial)" advertisement','advertising','ad_campaign',300,4000),
('"multi-channel network" YouTube','advertising','company',170,5000),
('"influencer marketing"','advertising','company',300,6000),
('"creator economy"','advertising','company',300,6000),
('"talent management" YouTubers','advertising','company',60,5000),
('"social media agency"','advertising','agency',100,4000),
('"creative agency" founded','advertising','agency',430,5000),
('"direct-to-consumer" brand founded','business','company',500,7000),
('"software as a service" company founded','business','company',500,15000),
('"unicorn" startup valuation','business','company',500,12000),
('"ceased operations" startup','business','company',500,8000),
('"filed for bankruptcy" startup venture','business','company',500,8000),
('"marketplace" startup founded commission','business','company',300,8000),
('hasrecent:no "venture capitalist" essay','business','concept',0,0),
]
seen={};out=[]
def add(t,v,k,via):
    if t in seen or t.startswith('List of') or t.startswith('Lists of') or t.startswith('Timeline') or t.startswith('Outline of'): return
    seen[t]=1;out.append(dict(title=t,vertical=v,kind=k,via=via))
def crawl(cat,v,k,depth,vis):
    if cat in vis: return
    vis.add(cat)
    try: ms=wiki.members(cat)
    except Exception as e: print('fail',cat,e);return
    for m in ms:
        if m['ns']==0: add(m['title'],v,k,'cat:'+cat)
        elif m['ns']==14 and depth>0: crawl(m['title'][9:],v,k,depth-1,vis)
    time.sleep(0.2)
for cat,v,k,d in CATS:
    n0=len(out);crawl(cat,v,k,d,set());print(cat,len(out)-n0,flush=True)
minlen={}
for q,v,k,lim,ml in SEARCH:
    if lim==0: continue
    n0=len(out);off=0
    while off<lim:
        r=wiki.get(dict(action='query',list='search',srsearch=q,srlimit='500',sroffset=str(off),srprop='size'))
        res=r['query']['search']
        for x in res:
            if x['size']>=ml: 
                t=x['title']
                if v=='politics' and k=='election':
                    m=re.match(r'(\d{4})',t)
                    if not m or int(m.group(1))<1960 or 'United States' not in t and 'mayoral' not in t and 'gubernatorial' not in t: continue
                    if 'gubernatorial' in t and any(z in t for z in ['Guam','Puerto Ric','Nigeria','Philippine','Mexic','Brazil','Japan','Korea','Argentin','Indonesia','Russia']): continue
                add(t,v,k,'search:'+q)
        if 'continue' not in r: break
        off=r['continue']['sroffset']
        time.sleep(0.3)
    print(q,len(out)-n0,flush=True)
json.dump(out,open('data/raw/wiki_candidates.json','w'),indent=0)
print('total',len(out))
