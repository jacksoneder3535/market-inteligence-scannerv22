import re
import pandas as pd
from urllib.parse import urlparse

def build_briefing(docs, articles):
    rows=[]
    for _,r in docs.iterrows():
        rows.append(dict(title=r.title,url=r.url,source=r.source,category=r.category,summary=r.summary,scope=r.scope,published=r.published,seen=r.seen,base=r.score))
    for _,r in articles.iterrows():
        rows.append(dict(title=r.title,url=r.link,source=r.source,category='Market news',summary=r.summary,scope='RSS excerpt',published=r.published,seen=r.first_seen,base=30+8*int(r.catalyst_score)))
    result=[]; seen=set(); now=pd.Timestamp.now(tz='UTC')
    for x in rows:
        x={k:('' if pd.isna(v) else v) for k,v in x.items()}
        date=pd.to_datetime(x['published'],utc=True,errors='coerce'); typ='published'
        if pd.isna(date): date=pd.to_datetime(x['seen'],utc=True,errors='coerce'); typ='collected'
        if pd.isna(date) or date<now-pd.Timedelta(days=7) or date>now+pd.Timedelta(hours=1): continue
        host=urlparse(x['url']).hostname or ''
        official=any(host==d or host.endswith('.'+d) for d in ['sec.gov','federalreserve.gov','bls.gov','fda.gov','eia.gov'])
        score=max(0,min(100,int(x['base'])+(10 if official else 0)+(10 if date>=now-pd.Timedelta(hours=24) and typ=='published' else 0)))
        x.update(date=date,date_type=typ,official=official,score=score);result.append(x)
    unique=[]
    for x in sorted(result,key=lambda x:(x['score'],x['date']),reverse=True):
        key=re.sub(r'\W+',' ',x['title'].lower()).strip()
        if key in seen or x['url'] in seen: continue
        seen.update([key,x['url']]);unique.append(x)
    return unique

def research_context(item):
    t=(item['title']+' '+item['summary']+' '+item['category']).lower()
    rules=[(('earnings','revenue','guidance'),'Earnings and guidance can change expectations for future cash flows.',['Compare reported figures with prior periods and published guidance.','Distinguish recurring results from one-time items.']), (('contract','award','partnership'),'Commercial announcements may affect revenue expectations, depending on actual terms.',['Check whether the agreement is binding and whether value and timing are disclosed.','Compare disclosed amounts with existing revenue.']), (('insider','form 4','ownership','13f'),'Ownership disclosures provide historical context, not proof of future performance.',['Check transaction codes, dates, amendments and whether compensation was involved.','Compare with earlier filings.']), (('inflation','federal reserve','interest rate','monetary'),'Economic releases may affect financing costs and demand.',['Compare the release with previous readings and expectations.','Separate announced policy from commentary.']), (('approval','fda','lawsuit','investigation','regulation'),'Regulatory events may change costs, timelines or business risks.',['Confirm the decision or allegation in the official source.','Check scope, effective dates and unresolved conditions.'])]
    for terms,why,checks in rules:
        if any(term in t for term in terms): return why,checks+['Check whether independent sources corroborate the information and whether the market had already anticipated it.']
    return 'This item may provide context for a company, sector or market; its actual impact is not established.',['Identify the affected companies and verify the original source.','Separate reported facts from opinions and compare with earlier disclosures.']
