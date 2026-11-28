"""Fallback enrichment through the Anthropic Message Batches API (used when Gemini credits ran out).
Same prompt and schema as enrich.py. usage: enrich_claude_batch.py submit ITEMS.json TAG | collect TAG OUT.jsonl"""
import sys,json,os,time,requests
sys.argv+=['']*3
V=json.load(open('data/vocab.json'))
KEY=os.environ['ANTHROPIC_API_KEY'];H={'x-api-key':KEY,'anthropic-version':'2023-06-01','content-type':'application/json'}
MODEL=os.environ.get('CLAUDE_MODEL','claude-haiku-4-5-20251001')
src=open('pipeline/enrich.py').read()
SYS=src.split('SYS="""')[1].split('"""')[0]
def S(t,**k): return dict(type=t,**k)
ENTRY=S('object',properties={'n':S('integer'),'relevant':S('boolean'),'title':S('string'),
 'kind':S('string',enum=['company','case_study','concept','book','person','agency','ad_campaign','campaign','election','ballot','vc_firm','essay','podcast','article','framework']),
 'vertical':S('string',enum=V['verticals']),'is_vc':S('boolean'),
 'industries':S('array',items=S('string',enum=V['industries'])),'business_models':S('array',items=S('string',enum=V['business_models'])),
 'stages':S('array',items=S('string',enum=V['stages'])),'gtm':S('array',items=S('string',enum=V['gtm'])),'challenges':S('array',items=S('string',enum=V['challenges'])),
 'keywords':S('array',items=S('string')),'outcome':S('string',enum=['success','failure','mixed','ongoing','neutral']),'year':S('integer'),
 'summary':S('string'),'story':S('string'),'lessons':S('array',items=S('string')),'contrarian':S('string'),'transferability':S('integer')},
 required=['n','relevant','title','kind','vertical','is_vc','industries','business_models','stages','gtm','challenges','keywords','outcome','summary','story','lessons','contrarian','transferability'])
TOOL={'name':'save_entries','description':'Save one structured entry per source item.','input_schema':S('object',properties={'entries':S('array',items=ENTRY)},required=['entries'])}
def key(it): return it.get('url') or it['title']
def prompt(batch):
    parts=[]
    for i,it in enumerate(batch):
        hint=f"(source type: {it.get('kind','')}; vertical hint: {it.get('vertical','')}{'; date: '+it['date'] if it.get('date') else ''})"
        parts.append(f"### SOURCE ITEM {i}: {it['title']} {hint}\n{(it.get('text') or it.get('desc') or '')[:3500]}")
    return "\n\n".join(parts)+"\n\nCall save_entries with one entry per item (n = item number)."
mode,a,b=sys.argv[1],sys.argv[2],sys.argv[3]
os.makedirs('data/raw/claude',exist_ok=True)
if mode=='submit':
    items=json.load(open(a));tag=b;B=6
    batches=[items[i:i+B] for i in range(0,len(items),B)]
    json.dump(batches,open(f'data/raw/claude/{tag}_batches.json','w'))
    reqs=[{'custom_id':f'{tag}-{i}','params':{'model':MODEL,'max_tokens':6000,'system':SYS,'tools':[TOOL],'tool_choice':{'type':'tool','name':'save_entries'},
           'messages':[{'role':'user','content':prompt(bt)}]}} for i,bt in enumerate(batches)]
    r=requests.post('https://api.anthropic.com/v1/messages/batches',headers=H,json={'requests':reqs},timeout=300)
    print(r.status_code,r.text[:400]);j=r.json()
    open(f'data/raw/claude/{tag}_id.txt','w').write(j['id'])
elif mode=='status':
    bid=open(f'data/raw/claude/{a}_id.txt').read().strip()
    j=requests.get(f'https://api.anthropic.com/v1/messages/batches/{bid}',headers=H).json();print(j.get('processing_status'),j.get('request_counts'))
elif mode=='collect':
    tag,outp=a,b
    bid=open(f'data/raw/claude/{tag}_id.txt').read().strip()
    j=requests.get(f'https://api.anthropic.com/v1/messages/batches/{bid}',headers=H).json()
    if j.get('processing_status')!='ended': print('not ended',j.get('request_counts'));sys.exit(1)
    batches=json.load(open(f'data/raw/claude/{tag}_batches.json'))
    r=requests.get(j['results_url'],headers=H,timeout=600)
    n=0;tin=tout=0
    with open(outp,'a') as f, open('data/raw/claude_usage.jsonl','a') as uf:
        for line in r.text.splitlines():
            x=json.loads(line);i=int(x['custom_id'].rsplit('-',1)[1]);batch=batches[i]
            if x['result']['type']!='succeeded': continue
            msg=x['result']['message'];u=msg.get('usage',{});tin+=u.get('input_tokens',0);tout+=u.get('output_tokens',0)
            for c in msg['content']:
                if c.get('type')!='tool_use': continue
                for e in c['input'].get('entries',[]):
                    k=e.get('n')
                    if not isinstance(k,int) or k<0 or k>=len(batch): continue
                    it=batch[k];e.pop('n',None)
                    e['src_key']=key(it);e['src_type']=it.get('src_type') or ('wikipedia' if 'wikipedia.org' in key(it) else it.get('kind'))
                    e['sources']=it.get('sources') or [{'label':it.get('src_label') or ('Wikipedia' if 'wikipedia.org' in key(it) else 'Source'),'url':it['url']}]
                    if it.get('kind')=='podcast': e['kind']='podcast'
                    e['_llm']='claude-haiku'
                    f.write(json.dumps(e)+'\n');n+=1
        uf.write(json.dumps({'tag':tag,'in':tin,'out':tout})+'\n')
    print('written',n,'tokens in',tin,'out',tout,'cost~',round(tin*0.5e-6+tout*2.5e-6,2))
