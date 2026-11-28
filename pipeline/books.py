"""Canonical books per topic: Gemini proposes titles, Open Library validates them and supplies the public link.
We store citation + a short derived lesson (no book text)."""
import sys,json,time,requests
sys.path.insert(0,'pipeline');import gem
from concurrent.futures import ThreadPoolExecutor
TOPICS=[('business','startup methodology and lean startup'),('business','founder memoirs and company histories'),('business','business strategy and competition'),
('business','venture capital and fundraising'),('business','investing and capital allocation'),('business','scaling companies and management'),('business','sales and go-to-market'),
('business','product management and design'),('business','pricing and business models'),('business','corporate failures, frauds and scandals'),('business','economic and business history'),
('business','small business, bootstrapping and local business'),('business','franchising, retail and restaurants'),('business','negotiation, persuasion and decision making'),
('business','technology industry histories (Silicon Valley)'),('business','consumer brands and DTC'),('business','marketplaces, platforms and network effects'),('business','creator economy and the business of online creators'),
('advertising','advertising classics and copywriting'),('advertising','brand strategy and positioning'),('advertising','creative briefs, strategy and account planning'),
('advertising','running and growing a creative or marketing agency'),('advertising','pricing and selling professional services'),('advertising','social media, influencer and creator marketing'),
('advertising','viral marketing, word of mouth and memes'),('advertising','public relations and crisis communication'),('advertising','consumer psychology and behavioral economics in marketing'),
('advertising','history of advertising and Madison Avenue'),('advertising','video, storytelling and content marketing'),('advertising','direct response and performance marketing'),
('politics','political campaign management and strategy'),('politics','inside accounts of US presidential campaigns'),('politics','political messaging, framing and rhetoric'),
('politics','grassroots organizing and movements'),('politics','campaign finance and fundraising'),('politics','data, polling and microtargeting in campaigns'),
('politics','digital campaigning and social media in politics'),('politics','running for local office'),('politics','political advertising history')]
SCH={'type':'ARRAY','items':{'type':'OBJECT','properties':{'title':{'type':'STRING'},'author':{'type':'STRING'},'year':{'type':'INTEGER'}},'required':['title','author']}}
def ask(t):
    v,topic=t
    r=gem.gen(f"List 14 influential, real, published books on: {topic}. Include classics and recent standouts. Exact title and main author.",model='gemini-3.5-flash',schema=SCH,temp=0.3) or []
    return [dict(r,vertical=v,topic=topic) for r in r]
with ThreadPoolExecutor(8) as ex: raw=sum(ex.map(ask,TOPICS),[])
print('raw',len(raw));json.dump(raw,open('data/raw/books_raw.json','w'))
seen=set();books=[]
S=requests.Session();S.headers['User-Agent']='whatdoesthisremindyouof.com (nate@talkstreetmedia.com)'
def ol(b):
    for i in range(3):
        try:
            F='key,title,author_name,first_publish_year,subject,cover_i'
            rr=S.get('https://openlibrary.org/search.json',params=dict(title=b['title'],author=b['author'],limit=1,fields=F),timeout=30)
            if rr.status_code!=200: raise Exception(rr.status_code)
            d=rr.json().get('docs') or []
            if not d:
                rr=S.get('https://openlibrary.org/search.json',params=dict(q=b['title']+' '+b['author'].split()[-1],limit=1,fields=F),timeout=30)
                d=rr.json().get('docs') or []
            if not d: return None
            d=d[0];return dict(b,ol_key=d['key'],ol_title=d.get('title'),authors=d.get('author_name',[])[:3],year=d.get('first_publish_year') or b.get('year'),subjects=(d.get('subject') or [])[:15])
        except Exception: time.sleep(5+i*5)
    return None
uniq=[]
for b in raw:
    k=(b['title'].lower().strip(),)
    if k in seen: continue
    seen.add(k);uniq.append(b)
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(ol,uniq):
        if r: books.append(r)
print('validated',len(books))
items=[]
for b in books:
    items.append(dict(kind='book',vertical=b['vertical'],title=f"{b['ol_title']} ({', '.join(b['authors'][:2])}{', '+str(b['year']) if b.get('year') else ''})",
      url='https://openlibrary.org'+b['ol_key'],authors=b['authors'],src_label='Open Library',src_type='book',
      text=f"Book: {b['ol_title']} by {', '.join(b['authors'])}, first published {b.get('year')}. Topic: {b['topic']}. Open Library subjects: {', '.join(b['subjects'])}. Summarize the book's core argument and its most actionable lessons from your knowledge of this well-known book."))
json.dump(items,open('data/raw/books.json','w'));print('items',len(items))
