"""Post-process data/enriched/archives.jsonl: richer era, brand, category and tactic tags, and summaries that
name what the ad is for (in our own words / catalogue wording). Idempotent: always starts from the builders' output
via build_archives.py, so run it right after build_archives.py. Derived data, CC BY 4.0."""
import json,re,sys
P='data/enriched/archives.jsonl'
rows=[json.loads(l) for l in open(P)]

def era(y):
    if not y: return ''
    return 'before 1800' if y<1800 else f"{(y//10)*10}s"
def add(lst,items,cap):
    for x in items:
        if x and x not in lst: lst.append(x)
    return lst[:cap]
def has(rx,t): return re.search(rx,t,re.I)

IND=[(r'\b(beer|ale|lager|brew\w*|wine|whisk\w*|liquor|soda|cola|coffee|tea|cereal|bread|flour|biscuit|candy|gum|chocolate|cocoa|food|fruit|orange|milk|cheese|restaurant|sugar|meat|ham|snack|cracker|juice|soup|ketchup|mayonnaise|margarine|cook\w*)\b','food & beverage'),
 (r'\b(soap|cosmetic\w*|perfume\w*|tooth\w*|dental|razor|hair|beauty|lotion|shaving|mouthwash|deodorant|shampoo)\b','beauty & personal care'),
 (r'\b(medicine|medic\w*|pills?|tonic|remedy|drug\w*|pharma\w*|health\w*|syrup|liniment|aspirin|vitamin\w*|hospital)\b','health & healthtech'),
 (r'\b(automobile\w*|car|cars|motor|tire\w*|bicycle\w*|motorcycle\w*|vehicle|truck\w*)\b','automotive & mobility'),
 (r'\b(railroad|railway|steamship|airline\w*|travel|tour\w*|hotel|resort|vacation)\b','travel'),
 (r'\b(insurance|bank|loan|mortgage|savings)\b','banking & financial services'),
 (r'\b(cloth\w*|clothing|shoe\w*|fashion\w*|dress\w*|hat|hats|suit|suits|jeans|apparel)\b','fashion & apparel'),
 (r'\b(cigar\w*|cigarette\w*|tobacco|snuff|detergent|cleaner|household|soap powder)\b','consumer packaged goods'),
 (r'\b(book|books|magazine\w*|newspaper|periodical\w*|publish\w*|journal)\b','media & publishing'),
 (r'\b(toy|toys|game|games|theater|theatre|circus|concert|movie|film)\b','entertainment & film'),
 (r'\b(computer\w*|radio|television|electronics|phone|camera)\b','hardware & consumer electronics'),
 (r'\b(gas|oil|electric\w*|energy|fuel|petroleum)\b','energy & climate'),
 (r'\b(army|navy|military|war bonds|recruit\w*)\b','security & defense')]
def inds_for(t):
    return [i for rx,i in IND if has(rx,t)]

# tactic -> (keyword label, gtm tag or None, challenge tag or None)
TACTICS=[
 (r'jingles?|singing|song', 'jingle', None, None),
 (r'animation|animated|cartoon', 'animated ad', None, None),
 (r'humor|humour|comed|satir|parody', 'humor', None, None),
 (r'endorsement|celebrity|testimonial', 'celebrity endorsement', 'celebrity & endorsements', None),
 (r'man on the street|real people|vox pop', 'real people testimonials', None, None),
 (r'negative|attack|contrast|gubernatorial record - negative', 'attack ad', None, 'negative campaigning'),
 (r'biography|candidate biography|the man', 'candidate biography ad', None, 'name recognition'),
 (r'incumbent record|accomplishments', 'incumbent record ad', None, None),
 (r'documentary', 'documentary style', None, None),
 (r'fear|daisy|threat', 'fear appeal', None, None),
 (r'debate', 'debate clip ad', None, None),
 (r'family|children|kids', 'family appeal', None, None),
 (r'demonstar|demonstration|demo\b', 'product demonstration', None, None),
]
stats={}
for e in rows:
    s=e['src_type']; t=e['title']; y=e.get('year') or 0; er=era(y)
    blob=' '.join([t,e['summary'],e.get('story',''),' '.join(e['keywords'])])
    kw=e['keywords']; gtm=e['gtm']; ch=e['challenges']; ind=e['industries']
    tactics=[]
    for rx,lab,g,c in TACTICS:
        if has(rx,blob) and not (lab=='attack ad' and e['vertical']!='politics'):
            tactics.append(lab)
            if g: add(gtm,[g],5)
            if c: add(ch,[c],5)
    if s=='archive:loc':
        core=re.sub(r'\s*(\(Library of Congress.*?\)|: campaign poster \(Library of Congress.*?\))\s*$','',t).strip(' .:')
        fmt=next((k for k in kw if k in ('poster','trade card','product label','printed advertisement','advertisement artwork','broadside','campaign poster')),'printed advertisement')
        pol=e['vertical']=='politics'
        if pol:
            add(gtm,['paid ads','events & field'],5); add(ch,['name recognition','message discipline'],5)
            add(ind,['political campaigns'],5)
            if has(r'register|turnout|vote',blob): add(ch,['voter turnout'],5)
            tactics.append('campaign poster')
            if core.lower() not in e['summary'].lower():
                e['summary']=(f'Political campaign poster "{core[:120]}"' + (f' from the {er}' if er else '') + ' in the Library of Congress collections. ' + e['summary'])[:400]
        else:
            add(gtm,['paid ads'],5); add(ch,['creative quality','brand & trust'] if has(r'brand|trade ?mark',blob) else ['creative quality'],5)
            add(ind,[i for i in inds_for(core+' '+' '.join(kw)) if i not in ind],5)
            tactics.append({'trade card':'trade card advertising','product label':'product label & packaging','poster':'poster advertising','broadside':'broadside advertising','advertisement artwork':'illustrated advertisement'}.get(fmt,'print advertising'))
            if fmt=='product label': add(gtm,['retail distribution'],5)
            if core.lower() not in e['summary'].lower():
                e['summary']=(f'{fmt[0].upper()+fmt[1:]}' + (f' from the {er}' if er else '') + f' in the Library of Congress collections: "{core[:140]}". ' + e['summary'])[:400]
        if not pol: add(kw,['vintage advertising'],8)
    elif s=='archive:duke_adviews':
        tactics.append('TV commercial')
        add(gtm,['TV & broadcast'],5)
        name=t.split(': vintage')[0]
        add(ind,[i for i in inds_for(name+' '+' '.join(kw)) if i not in ind],5)
        if e['vertical']=='advertising': add(ch,['brand & trust'],5)
    elif s=='archive:lrc':
        tactics.append('presidential campaign ad')
        add(ch,['name recognition'],5)
        add(gtm,['paid ads'],5)
        if y>=2008: add(gtm,['digital organizing'] if 'digital organizing' in gtm else [],5)
    elif s=='archive:adcouncil':
        tactics.append('public service advertising')
        add(ind,['advocacy & nonprofits'],5); add(ch,['brand & trust'],5)
        add(gtm,['PR & earned media'],5)
    if er and not any(k.startswith(str(y)) for k in kw): add(kw,[er],8)
    add(kw,tactics,8)
    # era tag must survive the 8-keyword cap: keep it by replacing the tail if needed
    if er and not any(k.startswith(er) or k.startswith(str(y)) for k in e['keywords']):
        e['keywords']=e['keywords'][:7]+[er]
    e['keywords']=e['keywords'][:8]
    stats[s]=stats.get(s,0)+1
with open(P,'w') as f:
    for e in rows: f.write(json.dumps(e,ensure_ascii=False)+'\n')
print('tagged',len(rows),stats)
