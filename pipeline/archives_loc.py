"""Build Library of Congress entries from harvested loc.gov Prints & Photographs JSON metadata.
Advertising vertical: printed advertisements, posters, trade cards, labels and advertisement artwork. Politics vertical: political/campaign posters and campaign ephemera.
Metadata + a short factual catalogue description + link only; no images are copied."""
import json,glob,collections,re,html

PHOTO=re.compile(r'negative|photograph|slide|stereograph|transparency')
AD_GENRE=re.compile(r'^(advertisements|trade cards|advertising cards|advertising labels|book & magazine posters|fruit crate labels|tobacco package labels)')
JUNK=re.compile(r'trademark registration|watson (cordage|foundry)|cordage machin|sign on side|painted on exterior|brochure|order booklet|^sign,|lot title|composite of|page of illustrations|^advertisements and product labels|^illustrated broadside announcements|bank notes from',re.I)
POLITICAL=re.compile(r'revolutionary|mao tse|anti-?fascis|antifaschist|nationalsozial|hitler|propaganda|working class|posters by the poster',re.I)
LOT=re.compile(r'^(advertisements (and|for)|advertising and product labels|patent medicine labels|miscellan|trade cards, greeting|posters that advertise|illustrated advertising cards|specimen fractional)',re.I)
PHYS=re.compile(r'^\d+\s+(item|print|drawing|[a-z ]*(print|poster|photograph|drawing|lithograph))|^\(DLC|forms part of|^title (from|devised)',re.I)

def load():
    allr={}
    for f in sorted(glob.glob('data/raw/archives/loc/*.json')):
        try: d=json.load(open(f))
        except Exception: continue
        for r in d.get('results',[]): allr[r['id']]=r
    return list(allr.values())

def clean(s): return re.sub(r'\s+',' ',html.unescape(str(s or ''))).strip()
def genres(r): return [x.lower() for x in ((r.get('item') or {}).get('genre') or [])]
def subj(r): return [x.lower() for x in (r.get('subject') or [])]
def medium(r): return ((r.get('item') or {}).get('medium_brief') or '').lower()
def item_url(r): return (r.get('id') or r.get('url') or '').replace('http://','https://')

def year_of(r):
    vals=[r.get('date') or '']
    c=(r.get('item') or {}).get('created_published_date')
    if c: vals.append(c)
    for v in vals:
        m=re.search(r'(1[5-9]\d\d|20[0-2]\d)',str(v))
        if m: return int(m.group(1))
    return 0

def era(y):
    if not y: return ''
    return 'before 1800' if y<1800 else f"{(y//10)*10}s"

def descs(r):
    return [clean(d) for d in (r.get('description') or []) if clean(d) and not PHYS.match(clean(d))]

def fmt_of(r):
    m=medium(r); g=' '.join(genres(r))
    if 'trade card' in g or 'advertising card' in g: return 'trade card'
    if 'label' in g: return 'product label'
    if 'poster' in m or 'poster' in g: return 'poster'
    if 'drawing' in m or 'watercolor' in m: return 'advertisement artwork'
    if 'broadside' in g: return 'broadside'
    return 'printed advertisement'

IND_RULES=[(r'\b(beer|ale|lager|brew\w*|wine|whisk\w*|liquor|soda|cola|coffee|tea|cereal|bread|flour|biscuit|candy|gum|chocolate|cocoa|food|fruit|orange|pear|milk|cheese|restaurant|sugar|oyster|meat|ham|bouillon)\b','food & beverage'),
 (r'\b(soap|cosmetic\w*|perfume\w*|tooth\w*|dental|razor|hair|beauty|lotion|shaving)\b','beauty & personal care'),
 (r'\b(medicine|medic\w*|pills?|tonic|remedy|drug\w*|pharma\w*|health\w*|syrup|liniment|plaster)\b','health & healthtech'),
 (r'\b(automobile\w*|car|cars|motor|tire\w*|bicycle\w*|motorcycle\w*|vehicle)\b','automotive & mobility'),
 (r'\b(railroad|railway|steamship|airline\w*|travel|tour\w*|hotel|resort|wintersport\w*)\b','travel'),
 (r'\b(insurance|bank|loan|mortgage)\b','banking & financial services'),
 (r'\b(cloth\w*|clothing|shoe\w*|fashion\w*|dress\w*|hat|hats|corset|garter|suit|suits|mackinaw\w*|blanket\w*)\b','fashion & apparel'),
 (r'\b(cigar\w*|cigarette\w*|tobacco|snuff)\b','consumer packaged goods'),
 (r'\b(book|books|magazine\w*|newspaper|periodical\w*|publish\w*|harper|lippincott|journal)\b','media & publishing'),
 (r'\b(toy|toys|game|games|theater|theatre|circus|concert|play|entertainment)\b','entertainment & film'),
 (r'\b(machine\w*|machinery|tool\w*|hardware|manufactur\w*|steel|engine)\b','manufacturing & industrial'),
 (r'\b(farm\w*|seed\w*|agricultur\w*|plow\w*|fertiliz\w*)\b','agriculture')]

def industries_for(text):
    out=[]
    for rx,ind in IND_RULES:
        if re.search(rx,text) and ind not in out: out.append(ind)
    return out[:3]

def advertiser(title,desc):
    for pat in [r'advertisements? (?:for|of)\s+(?:the\s+)?([^,.;:()\[\]]{3,60})', r'trade card[,]? (?:for|advertising)\s+(?:the\s+)?([^,.;:()\[\]]{3,60})',
                r"(?:for|probably for) (\w[\w\s&.'-]{2,40}?) (?:poster or )?advertisement", r'manufactured by\s+([^,.;:()\[\]]{3,60})']:
        m=re.search(pat,desc,re.I) or re.search(pat,title,re.I)
        if m: return m.group(1).strip()
    return ''

def norm_title(t):
    t=clean(t).strip('[](). ')
    return re.sub(r'\s*/\s*$','',t).strip()

def clip(s,n):
    s=s.strip()
    return s if len(s)<=n else s[:n].rsplit(' ',1)[0]+'...'

def rights(r):
    it=r.get('item') or {}
    ra=it.get('rights_advisory') or it.get('rights_information') or ''
    if isinstance(ra,list): ra=' '.join(ra)
    ra=clean(ra)
    if re.search(r'no known restrictions',ra,re.I): return 'No known restrictions on publication (LOC)'
    if re.search(r'may be restricted',ra,re.I): return 'Publication may be restricted (LOC); metadata + link only'
    return 'Rights status not evaluated (LOC); metadata + link only'

def caption(r,desc):
    parts=[d for d in desc if not re.match(r'^(conserved|digitized|gift|purchased)',d,re.I)]
    return clip(parts[0],230) if parts else ''

def build():
    R=load()
    ads=collections.OrderedDict(); pol=collections.OrderedDict()
    stats=collections.Counter()
    for r in R:
        title=norm_title(r.get('title'))
        ds=descs(r); desc=' / '.join(ds)
        g=genres(r); s=subj(r)
        if not title or len(title)<3: stats['no_title']+=1; continue
        isphoto=bool(PHOTO.search(medium(r))) and 'poster' not in medium(r)
        blob=(title+' '+desc).lower()
        polhit=not re.search(r'national.?sozial|nationale sozialismus|hitler|nazi|führer|fuehrer|fascis|mussolini|reich|red army|propaganda|bolschew',blob) and (any(x.startswith('political poster') for x in g+s) or (any(re.match(r'^(broadsides|handbills|campaign insignia|banners)',x) for x in g) and re.search(r'campaign|election|president|vote|candidate|for governor|for mayor',blob)))
        if polhit:
            if isphoto or any(x.startswith(('editorial cartoon','cartoons','drawings')) for x in g): stats['pol_photo_or_cartoon']+=1; continue
            if not any(x.startswith('political poster') for x in g+s) and not re.search(r'campaign|election|candidate|vote|for president|nominee',blob): stats['pol_not_campaign']+=1; continue
            if re.search(r'reward|murderer|emancipation|memorial|post card|magazine for|black lives matter|vacations',blob): stats['pol_not_campaign']+=1; continue
            subjtxt=' '.join(s)+' '+' '.join(g)
            electoral=re.search(r'president|vote|voting|elect|campaign|candidate|nomin|democrat|republican|ballot|party|governor|mayor|congress|senat|for council|register',blob)
            subj_all=' '.join(s)
            electionish=bool(electoral) or 'political campaigns' in subj_all or 'election' in subj_all or bool(re.search(r'campaign|nixon|reagan|harrison|breckenridge|breckinridge|vote',blob+' '+subj_all))
            noncampaign=re.search(r'poster show|exhibition|calendar|migration is beautiful|dia internacional|marxismus|national socialism|jamat al-dawa|death squad|namibia|shark story|siempre es 26|cual es mi futuro|end the sanctions|sağlıca|saglica|proverbs|women.s rights at|political prisoners|freedom fighters',blob+' '+subj_all)
            if not electionish or noncampaign or re.search(r'world war|propaganda',subjtxt) or re.search(r'enlist|\barmy\b|soldiers|guerra|war of',blob):
                stats['pol_not_electoral']+=1; continue
            key=re.sub(r'[^a-z0-9]','',title.lower())[:70]
            if key in pol: pol[key]['dups'].append(r); continue
            pol[key]=dict(r=r,title=title,desc=ds,dups=[]); continue
        if isphoto: stats['photo']+=1; continue
        if any(x.startswith(('editorial cartoon','cartoons')) for x in g): stats['cartoon']+=1; continue
        if not any(AD_GENRE.match(x) for x in g+s): stats['not_ad']+=1; continue
        if JUNK.search(title) or JUNK.search(desc): stats['junk']+=1; continue
        mm=re.match(r'\s*(?:ca\.\s*)?(\d+)\s+(?:\w+\s+)?(items?|prints?|boxes|pieces|volumes)',medium(r))
        if (mm and int(mm.group(1))>2) or LOT.search(title) or re.search(r'photograph of|this is a photo',title,re.I):
            stats['lot_or_photo_of']+=1; continue
        if POLITICAL.search(blob): stats['political_poster']+=1; continue
        f=fmt_of(r)
        if f=='advertisement artwork' and not re.search(r'advertis|poster|calendar|almanac|circular',blob): stats['artwork_not_ad']+=1; continue
        key=re.sub(r'[^a-z0-9]','',title.lower())[:70]
        if key in ads: ads[key]['dups'].append(r); continue
        ads[key]=dict(r=r,title=title,desc=ds,dups=[])
    out=[]
    for key,a in ads.items():
        r=a['r']; title=a['title']; y=year_of(r); f=fmt_of(r); n=1+len(a['dups'])
        adv=advertiser(title,' '.join(a['desc']))
        e_lab=era(y)
        art='an' if f[0] in 'aeiou' else 'a'
        summ=f"{art.capitalize()} {f}" + (f" from the {e_lab}" if e_lab else '') + " held by the Library of Congress"
        if adv and adv.lower() not in title.lower(): summ+=f", for {adv}"
        summ+="."
        if n>1: summ+=f" The Library holds {n} closely related versions under this title."
        cap=caption(r,a['desc'])
        if cap: summ+=f" Catalogue description: {cap.rstrip('.')}."
        creators=[]
        for c in ((r.get('item') or {}).get('contributors') or [])+ [c.get('title') for c in ((r.get('item') or {}).get('creators') or []) if isinstance(c,dict)]:
            c=clean(c)
            if c and c not in creators: creators.append(c)
        story="Library of Congress Prints and Photographs Division catalogue record."
        if creators: story+=" Credited in the record: "+'; '.join(creators[:2])+"."
        story+=" "+rights(r)+"."
        text=(title+' '+' '.join(a['desc'])+' '+' '.join(subj(r))).lower()
        lessons={'trade card':"Trade cards were cheap, collectible giveaways that kept a shop or product in customers' hands and homes long before loyalty apps.",
                 'poster':"Posters had to communicate at a glance from a distance, so bold images and a few words did the work of a long pitch.",
                 'product label':"Labels and packaging doubled as advertising, carrying the brand name and imagery onto the product itself.",
                 'advertisement artwork':"Original advertisement artwork shows how illustrators turned a product into a scene or character before the ad was printed."}.get(f,"Period print advertisements show how brands used illustration, slogans and claims to stand out on crowded pages.")
        L=[lessons]
        if re.search(r'cigar|cigarette|tobacco|patent medicine|\bpills?\b',text): L.append("Historic tobacco and patent-medicine ads made health claims and used imagery that later regulation restricted; treat them as history, not templates.")
        L.append("Note how the era framed the product's benefit, then translate that underlying appeal to today's channels.")
        out.append(dict(relevant=True,title=f"{clip(title,110)} (Library of Congress" + (f", {y}" if y else '') + ")",kind='ad_campaign',vertical='advertising',is_vc=False,
            industries=['advertising & marketing services']+industries_for(text),business_models=[],stages=[],
            gtm=list(dict.fromkeys([{'trade card':'retail distribution','product label':'retail distribution'}.get(f,'paid ads'),'paid ads']))[:3],challenges=['creative quality'],
            keywords=list(dict.fromkeys(([adv] if adv else [])+[f,'Library of Congress']+([e_lab] if e_lab else [])+[x.split('--')[0] for x in subj(r) if x.split('--')[0] not in ('advertisements','color','prints','lithographs','american','posters','united states')][:3]))[:8],
            outcome='neutral',year=y,summary=summ[:450],story=story[:900],lessons=L[:3],contrarian='',transferability=3,
            src_key=item_url(r),src_type='archive:loc',sources=[{'label':'Library of Congress Prints & Photographs','url':item_url(r)}],
            lic=f"metadata + short catalogue description + link; {rights(r)}",archive=dict(source='Library of Congress',format=f,versions=n,raw_title=title)))
    for key,a in pol.items():
        r=a['r']; title=a['title']; y=year_of(r); n=1+len(a['dups'])
        d=' '.join(a['desc'])
        m=re.search(r'[Pp]olitical poster for (.+?) (\d{4}) presidential',d)
        cand=m.group(1).strip() if m else ''
        e_lab=era(y)
        summ="A political campaign poster" + (f" from the {e_lab}" if e_lab else '') + " in the Library of Congress collections" + (f", made for {cand}" if cand else '') + "."
        cap=caption(r,a['desc'])
        if cap: summ+=f" Catalogue description: {cap.rstrip('.')}."
        if n>1: summ+=f" {n} related versions are catalogued under this title."
        out.append(dict(relevant=True,title=f"{clip(title,110)}: campaign poster (Library of Congress" + (f", {y}" if y else '') + ")",kind='ad_campaign',vertical='politics',is_vc=False,industries=['political campaigns'],business_models=[],stages=[],
            gtm=['events & field'],challenges=['name recognition'],keywords=list(dict.fromkeys(([cand] if cand else [])+['campaign poster','political posters','Library of Congress']+([f'{y} election'] if y else [])))[:8],
            outcome='neutral',year=y,summary=summ[:450],story=f"Library of Congress catalogue record for campaign ephemera. {rights(r)}.",
            lessons=["Campaign posters reduce a candidacy to a portrait, a name and a short slogan, a discipline that still applies to yard signs, banners and social graphics.",
                     "Compare how candidates presented themselves visually across eras to see which appeals persist."],
            contrarian='',transferability=3,src_key=item_url(r),src_type='archive:loc',sources=[{'label':'Library of Congress','url':item_url(r)}],
            lic=f"metadata + short catalogue description + link; {rights(r)}",archive=dict(source='Library of Congress',format='political poster',versions=n,candidate=cand,raw_title=title)))
    return out,stats

if __name__=='__main__':
    o,st=build()
    print(len(o),collections.Counter(e['vertical'] for e in o),st)
    print(collections.Counter(e['archive']['format'] for e in o))
    import random; random.seed(5)
    for e in random.sample([e for e in o if e['vertical']=='advertising'],25): print('A',e['title'][:110],'|',e['summary'][:260],'|',e['industries'][1:])
    for e in random.sample([e for e in o if e['vertical']=='politics'],12): print('P',e['title'][:110],'|',e['summary'][:200])
