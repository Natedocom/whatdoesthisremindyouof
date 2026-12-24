"""Fill site/open.html from pipeline/open_template.html + data/corpus_stats.json."""
import json
st=json.load(open('data/corpus_stats.json'));bs=st['by_source']
LABEL={'wikipedia':('Wikipedia','https://en.wikipedia.org','Company, campaign, ad and agency histories (lead + derived lessons)'),
 'podcast':('Podcast episodes (48 shows via Apple Podcasts)','https://podcasts.apple.com','Episode citation + derived lessons'),
 'book':('Books (validated on Open Library)','https://openlibrary.org','Citation + derived lessons'),
 'fec':('OpenFEC','https://www.fec.gov/data/','Presidential fundraising facts'),
 'article:pg':('Paul Graham essays','https://paulgraham.com/articles.html','Citation + derived lessons'),
 'article:firstround':('First Round Review','https://review.firstround.com','Citation + derived lessons'),
 'article:yc':('Y Combinator library','https://www.ycombinator.com/library','Citation + derived lessons'),
 'article:nfx':('NFX','https://www.nfx.com/library','Citation + derived lessons'),
 'article:a16z':('a16z','https://a16z.com','Citation + derived lessons'),
 'article:dandad':('D&amp;AD Awards','https://www.dandad.org','Campaign case citation + lessons'),
 'article:effie':('Effie','https://www.effie.org','Effectiveness case citation + lessons'),
 'article:cande':('Campaigns &amp; Elections','https://campaignsandelections.com','Citation + derived lessons'),
 'article:ami':('Campaign / AMI','https://www.campaignlive.com','Citation + derived lessons'),
 'article:digiday':('Digiday','https://digiday.com','Citation + derived lessons'),
 'article:tubefilter':('Tubefilter','https://www.tubefilter.com','Creator-economy citation + lessons'),
 'article:passionfruit':('Passionfruit','https://passionfru.it','Creator-economy citation + lessons'),
 'article:twg':('Think with Google','https://www.thinkwithgoogle.com','Case-study citation + lessons'),
 'article:tfc':('Tech for Campaigns','https://www.techforcampaigns.org','Citation + derived lessons'),
 'archive:lrc':('The Living Room Candidate (Museum of the Moving Image)','https://www.livingroomcandidate.org','Presidential campaign ad metadata + summary in our own words + link'),
 'archive:duke_adviews':("Duke AdViews vintage TV commercials (via Internet Archive)",'https://archive.org/details/adviews','Ad metadata grouped by brand/product + summary in our own words + link'),
 'archive:loc':('Library of Congress Prints &amp; Photographs','https://www.loc.gov/pictures/','Catalogue metadata + short description + link'),
 'archive:adcouncil':('Ad Council campaigns','https://www.adcouncil.org/about-us/our-history','Campaign metadata + summary in our own words + link'),
 'exa':('Web search (Exa) — street-interview &amp; UGC ad sources','https://exa.ai','Citation + derived lessons')}
rows=[]
for k,n in sorted(bs.items(),key=lambda x:-x[1]):
    lab,url,keep=LABEL.get(k,(k,'#','Citation + summary'))
    a=f'<a href="{url}" target="_blank" rel="noopener">{lab}</a>' if url!='#' else lab
    rows.append(f'      <tr><td>{a}</td><td>{n:,}</td><td>{keep}</td></tr>')
bv=st['by_vertical']
t=open('pipeline/open_template.html').read()
t=t.replace('{N}',f"{st['n']:,}").replace('{BIZ}',f"{bv.get('business',0):,}").replace('{POL}',f"{bv.get('politics',0):,}").replace('{ADV}',f"{bv.get('advertising',0):,}").replace('{LLM}',f"{st['n']-st['extractive']:,}").replace('{ROWS}','\n'.join(rows))
open('site/open.html','w').write(t)
s=open('site/index.html').read()
import re
s=re.sub(r'<span>[\d,]+ sourced entries','<span>'+f"{st['n']:,}"+' sourced entries',s);open('site/index.html','w').write(s)
print('ok',st['n'])
