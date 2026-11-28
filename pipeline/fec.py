"""Presidential fundraising facts from the public OpenFEC API (public domain US government data)."""
import requests,json,time
K='DEMO_KEY';B='https://api.open.fec.gov/v1'
def get(path,**p):
    for i in range(5):
        r=requests.get(B+path,params=dict(api_key=K,per_page=100,**p),timeout=40)
        if r.status_code==200: return r.json()
        time.sleep(20)
    return {'results':[]}
items=[]
SIZES={0:'$200 and under',200:'$200.01-$499',500:'$500-$999',1000:'$1,000-$1,999',2000:'$2,000 and over'}
for y in [2008,2012,2016,2020,2024]:
    fs=[r for r in get('/presidential/financial_summary/',election_year=y,sort='-net_receipts')['results'] if r['candidate_id'] and not r['candidate_id'].startswith('P0000000')][:14]
    bysize={}
    for page in (1,2,3):
        res=get('/presidential/contributions/by_size/',election_year=y,page=page)['results']
        for r in res: bysize.setdefault(r['candidate_id'],{})[r['size']]=r['contribution_receipt_amount']
        if len(res)<100: break
    for r in fs:
        cid=r['candidate_id'];sz=bysize.get(cid,{});tot=sum(sz.values()) or 1
        small=sz.get(0,0)/tot*100
        txt=(f"FEC data, {y} presidential election cycle. Candidate: {r['candidate_name']} ({r.get('candidate_party_affiliation')}). Net receipts ${r['net_receipts']:,.0f}; individual contributions ${r['individual_contributions_less_refunds']:,.0f}; "
             f"PAC contributions ${r['pac_contributions_less_refunds']:,.0f}; candidate self-funding ${r['candidate_contributions_less_repayments']:,.0f}; transfers from affiliated committees ${r['transfers_from_affiliated_committees']:,.0f}; "
             f"operating expenditures ${r['operating_expenditures']:,.0f}; cash on hand at end ${r['cash_on_hand_end']:,.0f}; debts ${r['debts_owed_by_committee']:,.0f}. "
             f"Itemized+unitemized individual contributions by size: "+'; '.join(f"{SIZES.get(k,k)}: ${v:,.0f}" for k,v in sorted(sz.items()))+f". Share from donors giving $200 or less: {small:.0f}%. "
             "Write the entry about this candidate's fundraising model and what it teaches campaigns (use well-known context about how the campaign ended).")
        items.append(dict(kind='campaign',vertical='politics',title=f"{r['candidate_name'].title()} {y} fundraising (FEC data)",url=f"https://www.fec.gov/data/candidate/{cid}/?cycle={y}",
                          src_label='FEC',src_type='fec',text=txt))
    print(y,len(fs),flush=True);time.sleep(5)
json.dump(items,open('data/raw/fec.json','w'));print('items',len(items))
