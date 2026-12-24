"""Build Duke University Libraries AdViews entries (advertising vertical) from Internet Archive metadata of the AdViews collection.
AdViews = vintage TV commercials (mostly 1950s-1980s) from the D'Arcy Masius Benton & Bowles archives, Hartman Center, Duke University Libraries.
Spots are grouped by brand/product so one entry describes a campaign run rather than a single spot. Metadata only; no video is copied."""
import json,re,html,collections,urllib.parse

CATS={'Food and Beverage','Health and Beauty','Consumer Goods and Services','Transportation and Travel','Business and Financial Services','Amusement and Entertainment','Automotive'}
IND={'Food and Beverage':['food & beverage','consumer packaged goods'],'Health and Beauty':['beauty & personal care','consumer packaged goods'],
 'Consumer Goods and Services':['consumer packaged goods'],'Transportation and Travel':['travel'],'Business and Financial Services':['banking & financial services'],
 'Amusement and Entertainment':['entertainment & film'],'Automotive':['automotive & mobility']}
# product keyword -> extra industry
PROD=[(r'cigar|tobacco|cigarette',None),(r'\b(beer|ale)\b','food & beverage'),(r'\b(car|cars|motors|automobile|wagon|rambler|volkswagen|fiat|nissan|chevrolet|ford)\b','automotive & mobility'),
 (r'airline|airways|fares','travel'),(r'\b(bank|loan|insurance|savings|cheques|travelers)\b','banking & financial services'),(r'\b(toy|toys|doll|dolls|game|lego|hasbro|mattel)\b','entertainment & film'),
 (r'\b(dog|cat)\s*food|pet\b','consumer packaged goods'),(r'\barmy|air force|recruit','government & public sector'),(r'dental|cancer|health|drug|pill','health & healthtech'),
 (r'restaurant|hardee|mcdonald','restaurants & hospitality')]
NONAD=re.compile(r'^(expert interview|expert$|benton & bowles|d.arcy masius|marketing across borders|andy griffith show|asian$|european$|canadian$|bbcorporate)',re.I)
POL=re.compile(r'party of canada|campaign|dukakis|canadians who care about canada|progressive conservative',re.I)

def norm_key(k):
    k=k.replace('\u2019',"'")
    k=re.sub(r'\s*\(dmbb\w*.*$','',k)
    k=re.sub(r'(19|20)\d\ds?(-\d+s?)?$','',k).strip(' ,')
    k=re.sub(r',\s*circa.*$','',k)
    return k

ALIAS={'att':'AT&T','amf sports equipment':'AMF','aetna insurance':'Aetna','american cancer':'American Cancer Society','american dental':'American Dental Association',
 'american motors':'AMC','american railroads':'Association of American Railroads','avis car rental':'Avis','arthur murray dance studio':'Arthur Murray',
 'arizona bank total banking':'Arizona Bank','barneys new york':'Barneys','chemical':'Chemical Bank','doans':"Doan's Pills",'nyquil':'Vicks','hardees':"Hardee's",
 'crest 50s':'P&G','crest 50s 60s':'P&G','crest 60s':'P&G','crest 60s 70s':'P&G','crest 70s':'P&G','crest 80s':'P&G','carlings':"Carling's Brewery",
 'dance st louis':'Dance St. Louis','cole coleman camping products':'Coleman','pan american airlines':'Pan Am','ef hutton':'E. F. Hutton','marine midland bank':'Marine Midland',
 'colgate palmolive':'Colgate-Palmolive','home savings and loan':'Home Savings And Loan','crum forster':'Crum and Forster Insurance','vicks vaporub':'Vicks: VapoRub'}

def split_bp(k):
    if ':' in k:
        b,p=[x.strip() for x in k.split(':',1)]
    else:
        b,p=k.strip(),''
    return b,p

def canon_brand(b,p):
    key=b.lower().strip()
    if key in ALIAS: return ALIAS[key]
    for pre,name in [('beech nut','Beech-Nut'),('beech-nut','Beech-Nut'),("borden",'Borden'),('canada dry','Canada Dry'),('chemical bank','Chemical Bank'),('ibm','IBM'),
                     ('hardee',"Hardee's"),("hardee's","Hardee's"),('pillsbury','Pillsbury'),("carling's","Carling's Brewery"),('utica club','Utica Club Brewing Company'),
                     ('kentile','Kentile'),('lego','Lego'),('melitta','Melitta'),('nestle','Nestle'),('dental health','Dental Health PSA'),("national children's dental",'Dental Health PSA'),
                     ("children's dental",'Dental Health PSA'),('muscular dystrophy','Muscular Dystrophy Association'),('pepsi','Pepsi'),('marine midland','Marine Midland'),
                     ('united states air force','United States Air Force'),('volkswagen','Volkswagen'),('fiat','Fiat'),('post ','Post'),('vicks','Vicks'),('yardley','Yardley')]:
        if key==pre.strip() or key.startswith(pre): return name
    return b

def era_year(eras):
    ys=[]
    for e in eras:
        m=re.search(r'(1[89]|20)\d\d',e or '')
        if m: ys.append(int(m.group(0)))
    return min(ys) if ys else 0

def era_label(eras):
    ys=sorted(set(int(m.group(0)[:3]+'0') for e in eras for m in [re.search(r'(1[89]|20)\d\d',e or '')] if m))
    if not ys: return ''
    dec=lambda y: f"{y}s"
    return dec(ys[0]) if ys[0]==ys[-1] else f"{dec(ys[0])}-{dec(ys[-1])}"

def build():
    docs=json.load(open('data/raw/archives/ia_adviews.json'))['response']['docs']
    groups=collections.defaultdict(list)
    skipped=collections.Counter()
    for x in docs:
        t=html.unescape(x['title'])
        core=re.sub(r'\s*\(dmbb\w*[^)]*\)?\s*$','',t).strip()
        ym=re.search(r',\s*((?:c\.?\s*)?(?:1[89]|20)\d\d(?:s)?(?:\s*-\s*(?:\d\d)?\d\ds?)?)\s*$',core)
        era=ym.group(1) if ym else ''
        k=norm_key(core[:ym.start()].strip() if ym else core)
        if x['identifier'].startswith(('adviews_','advex')) or not re.search(r'\(dmbb',t): skipped['subcollection_or_interview']+=1; continue
        if not k or NONAD.search(k): skipped['nonad']+=1; continue
        b,p=split_bp(k)
        brand=canon_brand(b,p)
        if not p and b.lower()!=brand.lower(): p=b
        if p and brand and p.lower().startswith(brand.lower()+' '): p=p[len(brand):].strip()
        p=re.sub(r'^(crest)\s+\d.*$','Crest Toothpaste',p)
        pk=re.sub(r'[^a-z0-9]','',(p or '').lower())
        # merge trivial variants (plural / 'instant' kept)
        groups[(brand,pk)].append(dict(id=x['identifier'],era=era,cat=x.get('description') if isinstance(x.get('description'),str) else '',p=p,title=t))
    out=[]
    for (brand,pk),spots in groups.items():
        prods=collections.Counter(s['p'] for s in spots if s['p'])
        prod=prods.most_common(1)[0][0] if prods else ''
        cats=collections.Counter(s['cat'] for s in spots if s['cat'] in CATS)
        cat=cats.most_common(1)[0][0] if cats else ''
        eras=[s['era'] for s in spots]
        el=era_label(eras); yr=era_year(eras)
        n=len(spots)
        ids=sorted(s['id'] for s in spots)
        vertical='politics' if POL.search(brand+' '+prod) else 'advertising'
        name=brand if not prod or prod.lower()==brand.lower() else f"{brand} {prod}"
        if prod and brand.lower() in prod.lower(): name=prod if prod.lower().startswith(brand.lower()) else f"{brand} {prod}"
        kind_word='television commercials'
        title=f"{name}: vintage {kind_word}" + (f", {el}" if el else '') + " (Duke AdViews)"
        if vertical=='politics': title=f"{name}: political TV advertising" + (f", {el}" if el else '') + " (Duke AdViews)"
        summ=f"Duke University Libraries' AdViews archive holds {n} vintage {kind_word if n>1 else 'television commercial'} for {name}"
        summ+= f" from the {el}." if el else "."
        if cat: summ+=f" AdViews category: {cat.lower()}."
        summ+=" The spots come from the D'Arcy Masius Benton & Bowles agency archives at the Hartman Center."
        story=(f"AdViews collects thousands of TV commercials created or gathered by Benton & Bowles and its successor DMB&B, whose clients included Procter & Gamble, General Foods, Post and others. "
               f"This entry groups the {n} AdViews spot{'s' if n>1 else ''} catalogued under {name}, a record of how the brand presented itself on television" + (f" in the {el}." if el else "."))
        notes=[s['cat'] for s in spots if s['cat'] and s['cat'] not in CATS and len(s['cat'])<160 and not s['cat'].startswith('AdViews is')]
        lessons=[]
        if n>=10: lessons.append(f"A long run of TV spots for one product ({n} in this archive) shows how a brand keeps a consistent promise on air while refreshing executions over time.")
        low=(name+' '+cat).lower()
        if 'food and beverage'==cat.lower(): lessons.append("Food and drink commercials of the broadcast era leaned on appetite appeal, jingles and repeated brand names to win supermarket purchases.")
        elif cat.lower()=='health and beauty': lessons.append("Health and beauty TV spots typically dramatised a problem and a product demonstration, a format that still shapes direct-response and social video ads.")
        elif cat.lower()=='automotive': lessons.append("Car advertising of this period sold model-year updates and dealership visits, tying product news to seasonal launch campaigns.")
        elif cat.lower()=='business and financial services': lessons.append("Banks and insurers used friendly, reassuring TV spots to make intangible services feel familiar and local.")
        elif cat.lower()=='transportation and travel': lessons.append("Travel advertisers used TV to show the experience of the trip and to promote fares, pairing aspiration with a concrete offer.")
        elif cat.lower()=='consumer goods and services': lessons.append("Household-goods commercials relied on side-by-side demonstrations and repeated claims, a style often called slice-of-life advertising.")
        elif cat.lower()=='amusement and entertainment': lessons.append("Toy and entertainment commercials were aimed at children during cartoons and used fast cuts and play demonstrations.")
        if re.search(r'cigar|cigarette',low): lessons.append("Vintage cigarette commercials show marketing later restricted by law; treat them as historical evidence, not a model to copy.")
        lessons.append("Compare the era's production style and claims with today's channels before borrowing a tactic; audiences and rules have changed.")
        lessons=lessons[:3]
        inds=['advertising & marketing services']+IND.get(cat,[])
        for rx,ind in PROD:
            if ind and re.search(rx,low) and ind not in inds: inds.append(ind)
        if vertical=='politics': inds=['political campaigns']
        kws=[brand]+([prod] if prod else [])+([cat] if cat else [])+([el] if el else [])+['vintage TV commercial','AdViews','Duke University Libraries']
        url=f"https://archive.org/details/{ids[0]}"
        srcs=[{'label':f"AdViews (Duke University Libraries) via Internet Archive: {name}",'url':url}]
        if n>1: srcs.append({'label':'AdViews collection, Duke University Libraries','url':'https://repository.duke.edu/dc/adviews'})
        out.append(dict(relevant=True,title=title[:200],kind='ad_campaign',vertical=vertical,is_vc=False,industries=inds[:4],business_models=[],stages=[],
            gtm=['TV & broadcast']+(['paid ads'] if vertical=='advertising' else []),challenges=['creative quality'] if n<10 else ['creative quality','retention & churn'][:1],
            keywords=list(dict.fromkeys(kws))[:8],outcome='neutral',year=yr,summary=summ[:400],story=story[:900],lessons=lessons,contrarian='',transferability=3,
            src_key=url,src_type='archive:duke_adviews',sources=srcs,
            lic='metadata + summary in our own words + link; commercials (c) their owners. Credit: AdViews, John W. Hartman Center for Sales, Advertising & Marketing History, David M. Rubenstein Rare Book & Manuscript Library, Duke University Libraries',
            archive=dict(source='Duke AdViews',brand=brand,product=prod,spots=n,ids=ids[:50],era=el,category=cat)))
    return out,skipped

if __name__=='__main__':
    o,sk=build(); print(len(o),sk)
    print(collections.Counter(e['vertical'] for e in o))
    print('spots>=2',sum(1 for e in o if e['archive']['spots']>=2),'>=3',sum(1 for e in o if e['archive']['spots']>=3))
    import random; random.seed(2)
    for e in random.sample(o,30): print(e['archive']['spots'],'|',e['title'],'|',e['industries'],'|',e['year'])
