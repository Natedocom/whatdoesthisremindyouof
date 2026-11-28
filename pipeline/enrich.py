"""Turn raw source items into structured corpus entries with Gemini (derived summaries + lessons; no full text stored).
usage: python3 pipeline/enrich.py INPUT.json OUTPUT.jsonl [batch] [workers]"""
import sys,json,os,threading
sys.path.insert(0,'pipeline');import gem
from concurrent.futures import ThreadPoolExecutor
V=json.load(open('data/vocab.json'))
inp,outp=sys.argv[1],sys.argv[2]
B=int(sys.argv[3]) if len(sys.argv)>3 else 6
W=int(sys.argv[4]) if len(sys.argv)>4 else 8
MODEL=os.environ.get('ENRICH_MODEL','gemini-3.5-flash-lite')
items=json.load(open(inp))
done=set()
if os.path.exists(outp):
    for l in open(outp):
        try: done.add(json.loads(l)['src_key'])
        except: pass
def key(it): return it.get('url') or it['title']
todo=[it for it in items if key(it) not in done]
print('todo',len(todo),'of',len(items),flush=True)
ENTRY={'type':'OBJECT','properties':{
 'n':{'type':'INTEGER'},'relevant':{'type':'BOOLEAN'},'title':{'type':'STRING'},
 'kind':{'type':'STRING','enum':['company','case_study','concept','book','person','agency','ad_campaign','campaign','election','ballot','vc_firm','essay','podcast','article','framework']},
 'vertical':{'type':'STRING','enum':V['verticals']},'is_vc':{'type':'BOOLEAN'},
 'industries':{'type':'ARRAY','items':{'type':'STRING','enum':V['industries']}},
 'business_models':{'type':'ARRAY','items':{'type':'STRING','enum':V['business_models']}},
 'stages':{'type':'ARRAY','items':{'type':'STRING','enum':V['stages']}},
 'gtm':{'type':'ARRAY','items':{'type':'STRING','enum':V['gtm']}},
 'challenges':{'type':'ARRAY','items':{'type':'STRING','enum':V['challenges']}},
 'keywords':{'type':'ARRAY','items':{'type':'STRING'}},
 'outcome':{'type':'STRING','enum':['success','failure','mixed','ongoing','neutral']},
 'year':{'type':'INTEGER'},
 'summary':{'type':'STRING'},'story':{'type':'STRING'},
 'lessons':{'type':'ARRAY','items':{'type':'STRING'}},
 'contrarian':{'type':'STRING'},'transferability':{'type':'INTEGER'}},
 'required':['n','relevant','title','kind','vertical','is_vc','industries','business_models','stages','gtm','challenges','keywords','outcome','summary','story','lessons','contrarian','transferability']}
SCHEMA={'type':'ARRAY','items':ENTRY}
SYS="""You build entries for an open index that helps founders, VCs, political campaigns and advertising/creator agencies learn from history ("what does this remind you of?").
For each SOURCE ITEM, write an entry in your own words (never copy sentences; paraphrase). Base facts on the source text; you may add widely known, well-established context about famous subjects, but never invent numbers, dates or quotes.
- relevant=false if the item offers no usable story or lesson for founders, investors, campaigns or marketers (e.g. pure trivia, a person's bio with no strategy content, a podcast episode that is a news recap, a list page). Still fill fields briefly.
- vertical: business (companies, startups, VC, books on business), politics (campaigns, elections, ballot measures, political strategy), advertising (ad campaigns, agencies, marketing, PR, brands, creators/influencers, media). is_vc=true for venture capital firms, investor frameworks, fundraising and VC-pattern content.
- tags: choose ONLY from the allowed enums; pick 1-4 per field that genuinely apply (stages = the stages the story covers).
- keywords: 4-8 specific free-text keywords (products, tactics, people, places).
- outcome: success / failure / mixed / ongoing / neutral (concepts, books).
- year: the main year of the story (founding, election or campaign year); 0 if unknown.
- summary: 1-2 sentences saying what it is.
- story: 3-5 sentences on what actually happened, with concrete specifics from the source (numbers, tactics, turning points).
- lessons: 3-4 transferable lessons, each one specific sentence a founder/campaign/agency could act on, tied to this story (not generic platitudes).
- contrarian: one lesson that cuts against conventional wisdom if the story supports it, else "".
- transferability: 1-5, how broadly the lessons apply to other organizations.
Return a JSON array with one object per item, n = the item number."""
lock=threading.Lock()
def run(batch):
    parts=[]
    for i,it in enumerate(batch):
        hint=f"(source type: {it.get('kind','')}; vertical hint: {it.get('vertical','')}{'; show: '+it['show'] if it.get('show') else ''}{'; date: '+it['date'] if it.get('date') else ''})"
        parts.append(f"### SOURCE ITEM {i}: {it['title']} {hint}\n{(it.get('text') or it.get('desc') or '')[:int(os.environ.get('MAXCH','5500'))]}")
    res=gem.gen("\n\n".join(parts),model=MODEL,schema=SCHEMA,system=SYS,temp=0.2)
    if not isinstance(res,list): print('batch failed',flush=True);return 0
    n=0
    with lock, open(outp,'a') as f:
        for r in res:
            k=r.get('n')
            if not isinstance(k,int) or k<0 or k>=len(batch): continue
            it=batch[k]
            r.pop('n',None)
            r['src_key']=key(it);r['src_type']=it.get('src_type') or ('wikipedia' if 'wikipedia.org' in key(it) else it.get('kind'))
            r['sources']=it.get('sources') or [{'label':it.get('src_label') or ('Wikipedia' if 'wikipedia.org' in key(it) else it.get('show','Source')),'url':it['url']}]
            if it.get('show'): r['show']=it['show'];r['date']=it.get('date')
            if it.get('kind')=='podcast': r['kind']='podcast'
            if it.get('authors'): r['authors']=it['authors']
            f.write(json.dumps(r)+'\n');n+=1
    return n
batches=[todo[i:i+B] for i in range(0,len(todo),B)]
tot=0
with ThreadPoolExecutor(W) as ex:
    for i,n in enumerate(ex.map(run,batches)):
        tot+=n
        if i%20==0: print('batch',i,len(batches),'written',tot,flush=True)
print('done',tot)
