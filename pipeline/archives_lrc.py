"""Build Living Room Candidate entries (politics vertical) from harvested pages."""
import re,json,html,collections

CAND={1952:('Eisenhower','Stevenson',None),1956:('Eisenhower','Stevenson',None),1960:('Nixon','Kennedy',None),1964:('Goldwater','Johnson',None),
 1968:('Nixon','Humphrey','Wallace'),1972:('Nixon','McGovern',None),1976:('Ford','Carter',None),1980:('Reagan','Carter','Anderson'),
 1984:('Reagan','Mondale',None),1988:('Bush','Dukakis',None),1992:('Bush','Clinton','Perot'),1996:('Dole','Clinton',None),
 2000:('Bush','Gore',None),2004:('Bush','Kerry',None),2008:('McCain','Obama',None),2012:('Romney','Obama',None),
 2016:('Trump','Clinton',None),2020:('Trump','Biden',None),2024:('Trump','Harris',None)}
PARTY={'r':'Republican','d':'Democratic','i':'independent'}
RELTAG={ # LRC related-commercial topic -> (facet, vocab tag) or keyword
 'fear':('ch','negative campaigning'),'attack ad':('ch','negative campaigning'),'backfire':('ch','crisis & reputation'),
 'biography':('kw','candidate biography'),'jingle':('kw','campaign jingle'),'animation':('kw','animated ad'),'satire':('kw','satirical ad'),
 'questions from real people':('kw','vox pop interviews'),'man on the street':('kw','man on the street'),'real people - grievances of':('kw','real people testimonials'),
 'endorsement [celebrity]':('gtm','celebrity & endorsements'),'endorsement [real people]':('kw','real people endorsements'),'endorsement [politician]':('kw','politician endorsements'),
 'Spanish-language ads':('kw','Spanish-language advertising'),'children':('kw','children in political ads'),'documentary':('kw','documentary style'),
 'dramatization':('kw','dramatization'),'news footage':('kw','news footage'),'debate footage':('kw','debate footage'),
 'economy [bad]':('kw','economy'),'economy [good]':('kw','economy'),'tax cuts [other]':('kw','taxes'),'tax cuts [for middle class]':('kw','taxes'),
 'budget':('kw','federal budget'),'military strength':('kw','national security'),"candidate's military service record":('kw','military service record'),
 'Vietnam War':('kw','Vietnam War'),'diplomacy':('kw','foreign policy'),'corruption':('kw','corruption'),'flip-flop':('kw','flip-flop attacks'),
 'commander-in-chief':('kw','commander in chief'),'health care':('kw','health care'),'civil rights':('kw','civil rights'),'crime prevention':('kw','crime'),
 'campaigns - representation of as positive or negative':('kw','positive vs negative tone'),'incumbent accomplishments':('kw','incumbent record'),
}
PLAY={'Issue Change':'change election message','Issue Civil Rights':'civil rights','Issue Corruption':'corruption','Issue Taxes':'taxes','Issue War':'war and peace','Issue Welfare':'welfare',
 'Type of Commercial Backfire':'backfire','Type of Commercial Biographical':'candidate biography','Type of Commercial Children':'children in political ads',
 'Type of Commercial Commander in Chief':'commander in chief','Type of Commercial Documentary':'documentary style','Type of Commercial Fear':'fear appeal','Type of Commercial Real People':'real people testimonials'}

def clean(s): return html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',s))).strip()

def build():
    idx=json.load(open('data/raw/archives/lrc_index.json'))['items']
    rel=json.load(open('data/raw/archives/lrc_reltags.json'))
    pls=json.load(open('data/raw/archives/lrc_playlists.json'))
    vid_play=collections.defaultdict(set)
    for k,v in pls.items():
        for i in v['ids']: vid_play[i].add(PLAY.get(v['label'],v['label']))
    out=[]
    for k,it in sorted(idx.items()):
        y=it['year']; s=open(f"data/raw/archives/lrc/item_{y}_{it['slug']}.html",errors='ignore').read()
        m=re.search(r'<source src="/video/\d{4}-([a-z]+)-',s); side=m.group(1) if m else ''
        rep,dem,ind=CAND[y]
        cand={'r':rep,'d':dem,'i':ind}.get(side) or ''
        opp = dem if side=='r' else rep
        c=re.search(r'(?s)<div id="credit-text".*?(?=From Museum)',s)
        ct=clean(c.group(0)) if c else ''
        sponsor=''; maker=''; air=''
        title=it['title'].strip().strip('"“”').strip()
        body=ct.replace('close Credits','').strip()
        m2=re.search(r'^(.*?),\s*%d\b'%y, body)
        if m2:
            head=m2.group(1)
            parts=[x.strip() for x in head.split(',')]
            sponsor=parts[-1]
            if sponsor.rstrip('.').lower() in ('inc','llc') and len(parts)>=3: sponsor=parts[-2]+', '+sponsor
            sponsor=sponsor.strip(' "')
        m3=re.search(r'Maker:\s*(.*?)(?=\s+(?:Original air date|Video courtesy|From Museum)|$)',body)
        if m3: maker=m3.group(1).strip(' .')
        m4=re.search(r'Original air date:\s*([\d/]+)',body)
        if m4: air=m4.group(1)
        tags=sorted(rel.get(k,[])); ptag=sorted(vid_play.get(it['vid'],[]))
        topics=[t for t in tags if not re.search(r'\[|negative|positive|representation',t)]
        kws=[]; ch=[]; gtm=[]
        for t in tags+ptag:
            f=RELTAG.get(t)
            if f:
                (kws if f[0]=='kw' else ch if f[0]=='ch' else gtm).append(f[1])
            elif t in PLAY.values():
                kws.append(t)
            else:
                kws.append(re.sub(r'\s*\[[^\]]*\]?','',t).replace('(','').replace(')','').replace('"','').strip())
        web='(web)' in title.lower() or 'web' in it['slug'].split('-')
        party=PARTY.get(side,'')
        url=f"https://www.livingroomcandidate.org/commercials/{y}/{it['slug']}"
        who=f"{cand} ({party})" if cand and party!='independent' else (f"{cand} (independent)" if cand else sponsor or 'a campaign')
        fmt='web video ad' if web else 'television commercial'
        summ=f"\"{title}\" is a {y} presidential campaign {fmt} for {who}"
        if sponsor and cand and cand.lower() not in sponsor.lower(): summ+=f", sponsored by {sponsor}"
        summ+=f", in the race against {opp}" + (f" and {ind}" if ind and side!='i' else '') + "."
        if maker: summ+=f" Credited maker: {maker}."
        allt=list(dict.fromkeys(topics+[p for p in ptag]))
        if allt: summ+=f" The Living Room Candidate groups it under: {', '.join(allt[:5])}."
        story_bits=[]
        if air: story_bits.append(f"Original air date recorded by the archive: {air}.")
        story_bits.append(f"Catalogued by the Museum of the Moving Image in The Living Room Candidate, which has collected presidential campaign commercials from 1952 onward.")
        if maker and re.search(r'\b(DDB|BBDO|Ted Bates|Ogilvy|Leo Burnett|Young & Rubicam|Doyle|McCann|Benton)',maker): story_bits.append("Made by a Madison Avenue agency team, an example of commercial advertising craft applied to electoral politics.")
        # lessons
        lessons=[]
        tl=' '.join(allt).lower()
        if side=='i': lessons.append("Independent and third-party candidates use ads to present themselves as an alternative to both major parties, so contrast messaging matters more than party cues.")
        if re.search(r'fear|attack|negative',tl) or re.search(r'\b(risk|danger|threat|wrong|fail)',title.lower()):
            lessons.append("Fear and attack spots can move voters, but they carry backfire risk if viewers see them as unfair; pair contrast with a positive reason to vote for you.")
        if re.search(r'biograph|military service',tl): lessons.append("Biographical ads build trust by telling the candidate's personal story before asking for the vote, which helps most when the candidate is less well known.")
        if re.search(r'jingle|animation|satir',tl): lessons.append("Jingles, animation and satire make a political message memorable and repeatable, especially in short spots.")
        if re.search(r'real people|man on the street|vox pop|endorsement',tl): lessons.append("Real-person testimonials and endorsements lend credibility that a candidate speaking about themselves cannot.")
        if web or y>=2008: lessons.append("Online and web-only ads let campaigns target narrower audiences and test messages cheaply before buying broadcast time.")
        if re.search(r'econom|tax|cost of living|jobs|budget',tl): lessons.append("Pocketbook issues like prices, taxes and jobs are durable themes in presidential advertising across decades.")
        if re.search(r'spanish',tl): lessons.append("Spanish-language ads reach voters in their own language rather than assuming translated English spots will do the job.")
        if not lessons: lessons.append("Short presidential spots work best when they repeat one clear message about the candidate or the opponent.")
        lessons.append("Study how earlier campaigns framed the same issue to see which appeals have lasted and which dated badly.")
        lessons=lessons[:3]
        kw=list(dict.fromkeys([cand, sponsor, f"{y} presidential election", party+' presidential campaign' if party else '', 'political advertising', 'campaign commercials']+[x for x in kws if x]))
        kw=[x for x in kw if x][:8]
        challenges=list(dict.fromkeys(['message discipline']+ch))[:4]
        gtms=list(dict.fromkeys((['digital organizing'] if web else ['TV & broadcast'])+gtm))[:4]
        out.append(dict(relevant=True,title=f"\"{title}\": {cand or sponsor} {y} presidential campaign ad (Living Room Candidate)",kind='ad_campaign',vertical='politics',is_vc=False,
            industries=['political campaigns'],business_models=[],stages=[],gtm=gtms,challenges=challenges,keywords=kw,outcome='neutral',year=y,
            summary=summ[:400],story=' '.join(story_bits)[:900],lessons=lessons,contrarian='',transferability=3,
            src_key=url,src_type='archive:lrc',sources=[{'label':'The Living Room Candidate (Museum of the Moving Image)','url':url}],
            lic='metadata + summary in our own words + link; ad footage and transcripts (c) their owners / Museum of the Moving Image',
            archive=dict(source='The Living Room Candidate',candidate=cand,party=party,sponsor=sponsor,maker=maker,topics=allt)))
    return out

if __name__=='__main__':
    o=build(); print(len(o))
    for e in o[:3]+o[200:202]+o[-2:]: print(json.dumps(e,ensure_ascii=False)[:1200])
    print(collections.Counter(e['archive']['candidate'] for e in o))
    print('no sponsor',sum(1 for e in o if not e['archive']['sponsor']))
