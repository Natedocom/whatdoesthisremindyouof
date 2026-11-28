import os,json,time,requests,threading
KEY=os.environ['GEMINI_API_KEY']
LOCK=threading.Lock()
USAGE_FILE='data/raw/gemini_usage.jsonl'
def gen(prompt,model='gemini-3.5-flash-lite',schema=None,temp=0.3,tries=6,system=None,max_tokens=8192):
    body={'contents':[{'role':'user','parts':[{'text':prompt}]}],'generationConfig':{'temperature':temp,'maxOutputTokens':max_tokens,'responseMimeType':'application/json'}}
    if schema: body['generationConfig']['responseSchema']=schema
    if system: body['systemInstruction']={'parts':[{'text':system}]}
    if model.startswith('gemini-3'): body['generationConfig']['thinkingConfig']={'thinkingLevel':os.environ.get('THINK','minimal')}
    for i in range(tries):
        try:
            r=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',params={'key':KEY},json=body,timeout=180)
            if r.status_code==200:
                j=r.json();u=j.get('usageMetadata',{})
                with LOCK: open(USAGE_FILE,'a').write(json.dumps({'m':model,'in':u.get('promptTokenCount',0),'out':u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0)})+'\n')
                t=j['candidates'][0]['content']['parts'][0]['text']
                return json.loads(t)
            else:
                if r.status_code in (400,404): print('gemini',r.status_code,r.text[:300],flush=True);return None
                if i>1: print('gemini',r.status_code,r.text[:200],flush=True)
        except Exception as e:
            if i>1: print('gemini exc',str(e)[:200],flush=True)
        time.sleep(min(60,4*(2**i)))
    return None
def embed(texts,model='gemini-embedding-001',dim=768,task='RETRIEVAL_DOCUMENT',tries=6):
    reqs=[{'model':'models/'+model,'content':{'parts':[{'text':t[:8000]}]},'taskType':task,'outputDimensionality':dim} for t in texts]
    for i in range(tries):
        try:
            r=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents',params={'key':KEY},json={'requests':reqs},timeout=120)
            if r.status_code==200:
                with LOCK: open(USAGE_FILE,'a').write(json.dumps({'m':model,'in':sum(len(t)//4 for t in texts),'out':0})+'\n')
                return [e['values'] for e in r.json()['embeddings']]
            print('embed',r.status_code,r.text[:200],flush=True)
        except Exception as e: print('embed exc',e,flush=True)
        time.sleep(min(60,4*(2**i)))
    return None
