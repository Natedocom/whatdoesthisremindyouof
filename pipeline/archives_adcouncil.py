"""Ad Council entries (advertising vertical): current campaign pages on adcouncil.org/our-causes plus historic campaigns from the Ad Council's Our History timeline.
Summaries are written in our own words from the page facts; no creative assets are copied."""
import re,json,html,glob,os

HIST='https://www.adcouncil.org/about-us/our-history'
# (slug/url, title, year, summary, story, industries, gtm, keywords, lessons, outcome)
HISTORIC=[
 ('war-advertising-council','War Advertising Council wartime campaigns (Women in War Jobs, Buy War Bonds, Loose Lips Sink Ships)',1942,
  "After incorporating in 1942, the Ad Council operated as the War Advertising Council and organised the advertising industry behind World War II efforts, producing campaigns such as Women in War Jobs, Buy War Bonds and Loose Lips Sink Ships.",
  "The model pooled donated agency creative work and donated media space for public goals. The Ad Council has since acknowledged that some wartime messages also encouraged suspicion of non-white Americans and foreigners, including demeaning depictions of Japanese people.",
  ['advertising & marketing services','government & public sector'],['paid ads','PR & earned media'],['War Advertising Council','World War II','war bonds','propaganda','public service advertising'],
  ["Donated media and pro-bono agency work can fund public-interest campaigns at national scale.","Wartime messaging that relies on fear of outsiders can cause lasting harm, so review who a campaign casts as the threat."],'mixed'),
 ('smokey-bear','Smokey Bear wildfire prevention campaign',1944,
  "Begun in 1944 amid fears that wartime incendiary attacks could start forest fires, the Cooperative Forest Fire Prevention campaign introduced Smokey Bear, created by Foote, Cone & Belding for the U.S. Forest Service.",
  "Smokey started on posters and stamps and later appeared in radio and TV PSAs, often with celebrities. The Ad Council calls it the longest-running campaign in American history, and BBDO continues to make the PSAs pro bono.",
  ['advertising & marketing services','advocacy & nonprofits'],['celebrity & endorsements','TV & broadcast'],['Smokey Bear','wildfire prevention','PSA','mascot','U.S. Forest Service'],
  ["A memorable character mascot can carry one simple message across decades and many media.","A long-running public campaign can keep working by refreshing executions while keeping the core line stable."],'success'),
 ('red-cross','American Red Cross public service campaigns',1945,
  "From 1945 the Ad Council worked with the American Red Cross for more than 50 years on PSAs that recruited blood donors and volunteers and raised funds.",
  "The Ad Council reports that ads helped recruit 30,000 volunteers in the first month and that two years in, the recruitment campaign raised young adult involvement by 37 percent. A 1972 emergency campaign raised more than $15 million for Hurricane Agnes victims.",
  ['advocacy & nonprofits','health & healthtech'],['TV & broadcast','paid ads'],['American Red Cross','volunteers','blood donation','disaster relief','PSA'],
  ["A clear call to action, such as volunteering or donating blood, makes a public service campaign measurable.","Long partnerships between a cause and its advertising supporters let campaigns build recognition over decades."],'success'),
 ('salk-vaccine','Salk polio vaccine promotion campaign',1958,
  "In 1958 the Ad Council began a campaign promoting the Salk polio vaccine, which it credits with helping reach 80 percent immunisation of the at-risk population.",
  "The campaign is an early example of public service advertising used to drive uptake of a new public health measure.",
  ['health & healthtech','advocacy & nonprofits'],['TV & broadcast','paid ads'],['polio','Salk vaccine','vaccination','public health','PSA'],
  ["Public service advertising can speed adoption of a new health measure when it explains the benefit simply and points people to where to get it."],'success'),
 ('peace-corps','Peace Corps "The Toughest Job You\'ll Ever Love" campaign',1961,
  "Launched in 1961 with agency Young & Rubicam, the campaign promoted President Kennedy's Peace Corps with the slogan The Toughest Job You'll Ever Love.",
  "The ads invited Americans to do public service abroad, often with coupons to clip and mail. The Ad Council reports more than a thousand coupons a week by 1965, and the campaign ran for about 30 years.",
  ['government & public sector','advocacy & nonprofits'],['paid ads','direct mail'],['Peace Corps','recruitment','slogan','Young & Rubicam','volunteering'],
  ["Framing hard work as meaningful can attract committed recruits rather than casual interest.","A built-in response device, like a mail-in coupon, turns awareness into measurable sign-ups."],'success'),
 ('crying-indian','Keep America Beautiful anti-pollution campaign (the "Crying Indian" PSA)',1971,
  "In 1971 an anti-pollution campaign for Keep America Beautiful launched featuring an Indigenous character then called the Crying Indian. It won two Clio Awards, and the Ad Council reports it helped cut littering by 88 percent before the PSA was retired in 1983.",
  "The Ad Council now notes that the actor, known as Iron Eyes Cody, was not of Indigenous heritage, and that the label used for the character is not how it would describe an Indigenous person today.",
  ['advocacy & nonprofits'],['TV & broadcast','celebrity & endorsements'],['Keep America Beautiful','litter','pollution','PSA','environmental advertising'],
  ["An emotional image of harm to nature can shift everyday behaviour such as littering.","Casting and cultural portrayal that seemed acceptable in one era can become a reputational liability later, so audit legacy creative before reviving it."],'mixed'),
 ('uncf','UNCF "A Mind Is a Terrible Thing to Waste" campaign',1972,
  "The first version of the long-running campaign encouraging support for UNCF, A Mind Is a Terrible Thing to Waste, launched in 1972.",
  "The Ad Council reports the campaign raised more than $2.2 billion and helped more than 350,000 minority students graduate from college or beyond. The slogan stayed unchanged for decades and entered everyday speech.",
  ['education & edtech','advocacy & nonprofits'],['TV & broadcast','paid ads'],['UNCF','education','fundraising','slogan','college'],
  ["A slogan that states the cost of not acting can drive donations for decades if it stays consistent."],'success'),
 ('mcgruff','McGruff the Crime Dog crime prevention campaign',1978,
  "McGruff the Crime Dog was created in 1978 to encourage neighbourhood-level crime prevention.",
  "The trench-coated dog mascot fronted PSAs that taught people to lock doors, watch out for neighbours and report crime.",
  ['advocacy & nonprofits','government & public sector'],['TV & broadcast'],['McGruff','crime prevention','mascot','PSA','neighbourhood watch'],
  ["A friendly mascot can make a serious safety topic approachable for families and children."],'success'),
 ('just-say-no','"Just Say No" drug prevention campaign',1982,
  "In 1982 Nancy Reagan asked America to Just Say No to drugs, a phrase that became a widely recognised anti-drug message.",
  "The campaign tied drug prevention to a short refusal phrase aimed especially at young people.",
  ['advocacy & nonprofits','health & healthtech'],['celebrity & endorsements','TV & broadcast'],['Just Say No','drug prevention','Nancy Reagan','slogan','youth'],
  ["A short, repeatable phrase can spread a behaviour message widely, though simple slogans may oversimplify complex problems."],'neutral'),
 ('drunk-driving','Drunk driving prevention: "Friends Don\'t Let Friends Drive Drunk"',1983,
  "A campaign to prevent drunk driving was introduced in 1983, with slogans including Drunk Driving Can Kill a Friendship and Friends Don't Let Friends Drive Drunk.",
  "The Ad Council reports that more than 68 percent of Americans say they have tried to stop someone from driving after drinking. The effort later evolved into Buzzed Driving is Drunk Driving.",
  ['advocacy & nonprofits','health & healthtech'],['TV & broadcast','word of mouth & virality'],['drunk driving','designated driver','Friends Don\'t Let Friends Drive Drunk','PSA','road safety'],
  ["Asking friends to intervene with each other turns an audience into messengers and spreads the behaviour socially.","When a behaviour becomes normal, refresh the message to target the remaining risky behaviour, as Buzzed Driving is Drunk Driving did."],'success'),
 ('crash-dummies','Crash test dummies Vince and Larry seat belt campaign',1985,
  "In 1985, when only 21 percent of Americans buckled their seat belts, the Ad Council introduced Vince and Larry, two wisecracking crash test dummies whose message was to buckle up.",
  "The slapstick pair became popular enough to get action figures. The Ad Council estimates they helped save over 85,000 lives by their retirement in 1999, and reports seat belt use is now about 90 percent.",
  ['advocacy & nonprofits','government & public sector'],['TV & broadcast','PR & earned media'],['Vince and Larry','seat belts','crash test dummies','humour','PSA'],
  ["Humour and likeable characters can deliver a safety message people remember without lecturing.","Showing the consequence of not acting, played for laughs, can change a habitual behaviour over time."],'success'),
 ('aids-condoms','AIDS prevention condom campaign',1988,
  "In 1988, when AIDS was highly stigmatised and information was scarce, an Ad Council campaign encouraged condom use for protection. It was the first time the word condom was used in a commercial.",
  "The campaign broke a media taboo in order to share health information during a public health crisis.",
  ['health & healthtech','advocacy & nonprofits'],['TV & broadcast'],['AIDS','condoms','public health','taboo','PSA'],
  ["Addressing a stigmatised topic directly can be necessary when the public lacks basic information, even if it draws controversy."],'neutral'),
 ('i-am-an-american','"I Am an American" campaign after 9/11',2001,
  "Within days of the September 11 attacks in 2001, the Ad Council led an industry response with I Am an American, showing people of many races and ethnicities saying I am an American.",
  "The spot emphasised the country's diversity at a moment of national shock.",
  ['advocacy & nonprofits'],['TV & broadcast'],['I Am an American','September 11','diversity','unity','PSA'],
  ["A fast, simple message of unity can meet a public need in the days right after a crisis."],'success'),
 ('lets-move','Childhood obesity campaign with Let\'s Move',2009,
  "In 2009 new Ad Council work launched to address childhood obesity as part of First Lady Michelle Obama's Let's Move initiative.",
  "The effort linked public service advertising to a high-profile government initiative on children's health.",
  ['health & healthtech','advocacy & nonprofits'],['partnerships & channels'],['Let\'s Move','childhood obesity','Michelle Obama','public health','PSA'],
  ["Tying a campaign to a visible public initiative can extend its reach through partners and press."],'neutral'),
 ('love-has-no-labels','"Love Has No Labels" acceptance campaign',2015,
  "The Love Has No Labels campaign launched in 2015 to champion acceptance across differences. Its video went viral, was among YouTube's ten most-watched videos that year, and won an Emmy for Outstanding Commercial, the first for a PSA.",
  "The Ad Council reports more than 170 million YouTube views to date. Later work encouraged small acts of love against bias.",
  ['advocacy & nonprofits','social media'],['word of mouth & virality','digital organizing'],['Love Has No Labels','diversity','bias','viral video','Emmy'],
  ["A surprising visual demonstration can make a social message shareable enough to spread on its own.","Designing for online sharing lets a PSA reach audiences beyond donated broadcast slots."],'success'),
 ('seize-the-awkward','"Seize the Awkward" youth suicide prevention campaign',2018,
  "In 2018 the Seize the Awkward campaign launched with the American Foundation for Suicide Prevention and the JED Foundation to encourage young adults to talk with friends about mental health.",
  "It received a Shorty Award for its partnership with Billie Eilish.",
  ['health & healthtech','advocacy & nonprofits'],['influencers & creators','digital organizing'],['Seize the Awkward','suicide prevention','mental health','young adults','Billie Eilish'],
  ["Asking peers to start awkward conversations gives young people a concrete, doable action.","Partnering with artists popular with the target audience helps a sensitive message reach them."],'success'),
 ('covid-response','COVID-19 pandemic response PSAs',2020,
  "In March 2020 the Ad Council, with the White House, CDC, HHS and major media companies, launched a national response to the COVID-19 pandemic to share information on slowing the spread.",
  "Existing campaigns such as Love Has No Labels and Seize the Awkward were adapted to address rising hate and mental health strain.",
  ['health & healthtech','advocacy & nonprofits'],['partnerships & channels','TV & broadcast'],['COVID-19','pandemic','CDC','public health','PSA'],
  ["In a fast-moving crisis, coordinate messengers early and adapt existing campaigns rather than starting from scratch."],'neutral'),
 ('its-up-to-you','"It\'s Up To You" COVID-19 Vaccine Education Initiative',2021,
  "In 2021 the Ad Council and COVID Collaborative, with more than 300 partners, launched the COVID-19 Vaccine Education Initiative, described as the largest communications effort in American history.",
  "It included multiple campaigns for different hesitant communities and featured Dr. Anthony Fauci, four former presidents, thirteen sports leagues and 1,250 influencers, plus local health experts, pharmacists and faith leaders.",
  ['health & healthtech','advocacy & nonprofits'],['influencers & creators','celebrity & endorsements','partnerships & channels'],['COVID-19 vaccine','It\'s Up To You','vaccine confidence','trusted messengers','influencers'],
  ["For a divided audience, use trusted messengers from each community instead of one national voice.","A large coalition of partners can distribute tailored messages at a scale no single organisation could."],'neutral'),
 ('paper-ceiling','"Tear the Paper Ceiling" skills-first hiring campaign',2022,
  "In 2022 the Ad Council, Opportunity@Work and nearly 50 organisations launched Tear the Paper Ceiling to encourage employers to drop degree requirements for workers without a bachelor's degree.",
  "The Ad Council reports that within three years the term was widely adopted, thirty-one states pledged to remove degree requirements for state jobs, and the skills-first hiring movement drew over a million commitments.",
  ['professional services & consulting','advocacy & nonprofits'],['PR & earned media','partnerships & channels'],['Tear the Paper Ceiling','STARs','skills-first hiring','Opportunity@Work','employment'],
  ["Coining a vivid name for an invisible barrier can give a movement language that spreads beyond the campaign."],'success'),
 ('love-your-mind','"Love, Your Mind" mental health campaign',2024,
  "The Love, Your Mind mental health campaign ran a large 2024 effort, Rituals We Share, with 11 professional sports leagues, featuring athletes sharing their mental health rituals.",
  "The campaign frames caring for one's mind as part of everyday relationships and routines.",
  ['health & healthtech','sports'],['celebrity & endorsements','partnerships & channels'],['Love, Your Mind','mental health','athletes','sports leagues','self-care'],
  ["Showing respected role models practising a behaviour normalises it for fans."],'neutral'),
 ('agree-to-agree','"Agree to Agree" gun violence prevention campaign',2025,
  "In 2025 the Ad Council launched Agree to Agree, a campaign on gun violence prevention that builds on areas where Americans already agree, such as keeping children safe.",
  "The campaign aims to spur nonpartisan action by starting from common ground.",
  ['advocacy & nonprofits'],['partnerships & channels','PR & earned media'],['Agree to Agree','gun violence','firearm injury prevention','common ground','nonpartisan'],
  ["On a polarised issue, start from the common ground people already share rather than from the points of conflict."],'neutral'),
]

# current campaign pages: slug -> (title, year, summary, industries, keywords)
CURRENT={
 'acceptance-and-understanding':('"Love Has No Labels" acceptance and understanding campaign',2015,"The Ad Council's Love Has No Labels campaign promotes empathy and understanding across differences, built on the idea that love can connect people and that everyone deserves dignity and respect. Agency: R/GA.",['advocacy & nonprofits'],['Love Has No Labels','diversity','inclusion']),
 'adoption-from-foster-care':('Ad Council teen adoption from foster care campaign',0,"A campaign encouraging adults to consider adopting teenagers from foster care, noting that almost 20,000 young people leave foster care each year without a family. It reassures prospective parents that parenting a teen is a mutual learning experience.",['advocacy & nonprofits'],['foster care','adoption','teens']),
 'adult-mental-health':('"Love, Your Mind" adult mental health campaign',2024,"An adult mental health campaign, Love, Your Mind, that encourages people to care for their minds as they would a close relationship, pointing to resources on emotions, self-care and when to seek help.",['health & healthtech'],['mental health','Love, Your Mind','self-care']),
 'alzheimers-awareness':("Ad Council Alzheimer's early detection campaign",0,"A campaign urging families to recognise early signs of Alzheimer's and other dementias rather than dismiss them as normal aging, since newer treatments work best when started early.",['health & healthtech'],["Alzheimer's",'early detection','dementia','caregivers']),
 'buzzed-driving-prevention':('Ad Council Buzzed Driving Prevention campaign',2005,"The Ad Council's drunk driving prevention work dates to 1983; in 2005 it was refreshed as Buzzed Driving is Drunk Driving. Recent work speaks to young men aged 21 to 34 about what they risk when driving after drinking.",['advocacy & nonprofits','health & healthtech'],['buzzed driving','drunk driving','road safety']),
 'child-car-safety':('Ad Council child car seat safety campaign',0,"A campaign presenting child car safety as an act of love, reminding parents and caregivers to double-check that children ride in the right car seat for their age and size, and directing them to NHTSA resources.",['advocacy & nonprofits'],['car seats','child safety','NHTSA']),
 'disaster-and-crisis-relief':('Ad Council disaster and crisis relief campaigns',0,"Ad Council campaigns that support disaster preparedness and relief, encouraging people to prepare for emergencies and to help affected communities.",['advocacy & nonprofits'],['disaster relief','emergency preparedness']),
 'distracted-driving-prevention':('Ad Council distracted driving prevention campaign',0,"A campaign discouraging phone use and other distractions while driving, aimed at reducing crashes caused by inattention.",['advocacy & nonprofits'],['distracted driving','texting and driving','road safety']),
 'drug-impaired-driving-prevention':('Ad Council drug-impaired driving prevention campaign',0,"A campaign warning drivers about the dangers of driving while impaired by drugs, including cannabis.",['advocacy & nonprofits'],['drug-impaired driving','road safety']),
 'extreme-risk-laws-education':('Ad Council extreme risk laws education campaign',0,"An education campaign explaining extreme risk protection order laws, which allow temporary removal of firearms from someone posing a danger to themselves or others.",['advocacy & nonprofits'],['extreme risk laws','firearm injury prevention']),
 'fatherhood-involvement':('Ad Council fatherhood involvement campaign',0,"A campaign encouraging fathers to be present and involved in their children's lives.",['advocacy & nonprofits'],['fatherhood','dads','parenting']),
 'firearm-injury-prevention-initiative':('Ad Council firearm injury prevention initiative',0,"A multi-campaign initiative on firearm injury prevention, covering issues such as secure storage and youth safety.",['advocacy & nonprofits'],['firearm injury prevention','gun safety']),
 'flu-vaccination':('Ad Council flu vaccination campaign',0,"A campaign encouraging people to get flu vaccines to reduce illness and hospitalisations.",['health & healthtech'],['flu','vaccination','public health']),
 'heatstroke-prevention':('Ad Council child heatstroke prevention campaign',0,"A campaign reminding parents and caregivers never to leave children in cars, to prevent paediatric heatstroke.",['advocacy & nonprofits'],['heatstroke','child safety','hot cars']),
 'high-school-equivalency':('Ad Council high school equivalency campaign',0,"A campaign encouraging adults without a high school diploma to earn a high school equivalency credential.",['education & edtech'],['high school equivalency','adult education']),
 'lung-cancer-screening':('Ad Council lung cancer screening campaign',0,"A campaign encouraging eligible people at high risk to get screened for lung cancer, when early detection can save lives.",['health & healthtech'],['lung cancer','screening','early detection']),
 'maternal-mental-health':('Ad Council maternal mental health campaign',0,"A campaign raising awareness of maternal mental health challenges and encouraging mothers to seek support.",['health & healthtech'],['maternal mental health','postpartum','mothers']),
 'mental-health-initiative':('Ad Council mental health initiative',0,"The Ad Council's multi-year mental health initiative, which includes campaigns for adults, teens and adolescents.",['health & healthtech'],['mental health','initiative']),
 'paths-to-recovery':('Ad Council paths to recovery campaign',0,"A campaign supporting people on paths to recovery from substance use disorders and connecting them with help.",['health & healthtech'],['recovery','substance use','addiction']),
 'project-roadblock':('Ad Council Project Roadblock drunk driving campaign',0,"Project Roadblock is an Ad Council drunk driving prevention effort aimed at changing driving-after-drinking behaviour.",['advocacy & nonprofits'],['Project Roadblock','drunk driving']),
 'secure-firearm-storage':('Ad Council secure firearm storage campaign',0,"A campaign encouraging gun owners to store firearms securely to prevent suicide, accidents and theft.",['advocacy & nonprofits'],['secure storage','firearm safety','suicide prevention']),
 'skills-first-hiring':('"Tear the Paper Ceiling" skills-first hiring campaign',2022,"A campaign encouraging employers to consider skills over degrees when hiring, aimed at workers skilled through alternative routes.",['professional services & consulting'],['skills-first hiring','paper ceiling','STARs']),
 'suicide-prevention':('Ad Council suicide prevention campaign',0,"Ad Council suicide prevention work encouraging people to notice warning signs and reach out, and connecting them to support such as the 988 Lifeline.",['health & healthtech'],['suicide prevention','988','mental health']),
 'supporting-adolescent-mental-health':('Ad Council adolescent mental health campaign',0,"A campaign helping parents and caregivers support the mental health of adolescents.",['health & healthtech'],['adolescent mental health','parents']),
 'teen-mental-health':('Ad Council teen and young adult mental health campaign',0,"A campaign focused on teen and young adult mental health, encouraging peer support and open conversations.",['health & healthtech'],['teen mental health','Seize the Awkward']),
 'type-2-diabetes-prevention':('Ad Council type 2 diabetes prevention campaign',0,"A campaign encouraging people at risk of type 2 diabetes to learn their risk and take preventive steps.",['health & healthtech'],['type 2 diabetes','prevention','prediabetes']),
 'veterans-crisis-prevention':('Ad Council veterans crisis prevention campaign',0,"A campaign encouraging veterans in crisis and those who care about them to seek help, including through the Veterans Crisis Line.",['health & healthtech'],['veterans','crisis line','suicide prevention']),
 'wildfire-prevention':('Smokey Bear wildfire prevention campaign (current)',1944,"The current Smokey Bear wildfire prevention campaign, running for more than 80 years, reminds people that most wildfires are human-caused and preventable.",['advocacy & nonprofits'],['Smokey Bear','wildfire prevention']),
 'youth-firearm-injury-prevention':('"Agree to Agree" youth firearm injury prevention campaign',2025,"The Agree to Agree campaign raises awareness of gun violence as the leading cause of death for U.S. children and teens, building on common ground across groups.",['advocacy & nonprofits'],['Agree to Agree','youth','firearm injury prevention']),
 'youth-vaping':('Ad Council youth vaping prevention campaign',0,"A campaign encouraging parents to talk with their kids about the dangers of e-cigarettes, with PSAs telling parents they are the best people to start that conversation.",['health & healthtech'],['vaping','e-cigarettes','parents','youth']),
}

def build():
    out=[]
    for slug,title,year,summ,story,inds,gtm,kw,lessons,outcome in HISTORIC:
        url=HIST+'#'+slug
        out.append(dict(relevant=True,title=title,kind='ad_campaign',vertical='advertising',is_vc=False,industries=inds,business_models=[],stages=[],gtm=gtm,challenges=['brand & trust'],
            keywords=kw,outcome=outcome,year=year,summary=summ,story=story,lessons=lessons,contrarian='',transferability=4,src_key=url,src_type='archive:adcouncil',
            sources=[{'label':'Ad Council, Our History','url':HIST}],lic='metadata + summary in our own words + link; Ad Council creative (c) Ad Council',archive=dict(source='Ad Council',historic=True)))
    for f in sorted(glob.glob('data/raw/archives/adcouncil/*.html')):
        slug=os.path.basename(f)[:-5]
        if slug not in CURRENT: continue
        title,year,summ,inds,kw=CURRENT[slug]
        s=open(f,errors='ignore').read()
        t=html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<script.*?</script>|<style.*?</style>','',s))))
        sp=re.search(r'Sponsors\s+(.*?)\s+Agencies',t); ag=re.search(r'Agencies\s+(.*?)\s+(Assets|Asset Type)',t)
        story=''
        if sp: story+='Sponsors listed by the Ad Council: '+sp.group(1)[:160]+'. '
        if ag: story+='Agencies listed: '+ag.group(1)[:160]+'.'
        url=f'https://www.adcouncil.org/our-causes/{slug}'
        out.append(dict(relevant=True,title=title,kind='ad_campaign',vertical='advertising',is_vc=False,industries=inds,business_models=[],stages=[],gtm=['TV & broadcast','paid ads'],challenges=['brand & trust'],
            keywords=kw+['Ad Council','PSA','public service advertising'],outcome='neutral',year=year,summary=summ,story=story.strip(),
            lessons=["Public service campaigns work best when they give the audience one specific action and a place to go for help.","Pro-bono agency partnerships let nonprofits run professional campaigns across TV, radio, print and digital."],
            contrarian='',transferability=3,src_key=url,src_type='archive:adcouncil',sources=[{'label':'Ad Council campaign page','url':url}],
            lic='metadata + summary in our own words + link; Ad Council creative (c) Ad Council',archive=dict(source='Ad Council',historic=False)))
    return out

if __name__=='__main__':
    o=build(); print(len(o))
    for e in o: print(e['year'],'|',e['title'],'|',e['story'][:120])
