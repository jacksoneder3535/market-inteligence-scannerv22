"""Public-source document collector; no paid API required."""
import re, os, sqlite3, hashlib, time, html
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import requests, feedparser
from bs4 import BeautifulSoup

FEEDS = {
 'SEC litigation': 'https://www.sec.gov/enforcement-litigation/litigation-releases/rss',
 'ECB press releases': 'https://www.ecb.europa.eu/rss/press.html',
 'IMF news': 'https://www.imf.org/en/News/RSS',
 'Federal Trade Commission': 'https://www.ftc.gov/feeds/press-release.xml',
 'Decrypt': 'https://decrypt.co/feed',
 'Bitcoin Magazine': 'https://bitcoinmagazine.com/.rss/full/',
 'Exchange listings and delistings': 'https://news.google.com/rss/search?q=crypto+listing+OR+delisting+when:3d&hl=en-US&gl=US&ceid=US:en',
 'Company guidance revisions': 'https://news.google.com/rss/search?q=%22raises+guidance%22+OR+%22cuts+guidance%22+when:3d&hl=en-US&gl=US&ceid=US:en',
 'Economic policy': 'https://www.federalreserve.gov/feeds/press_all.xml',
 'Economic statistics': 'https://www.bls.gov/feed/bls_latest.rss',
 'Drug regulation': 'https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml',
 'Energy': 'https://www.eia.gov/rss/todayinenergy.xml',
 'Securities regulation': 'https://www.sec.gov/news/pressreleases.rss',
 'Company releases': 'https://www.prnewswire.com/rss/news-releases-list.rss',
 'Government contracts': 'https://news.google.com/rss/search?q=government+contract+award+when:1d&hl=en-US&gl=US&ceid=US:en',
 'Patents': 'https://news.google.com/rss/search?q=patent+grant+company+when:1d&hl=en-US&gl=US&ceid=US:en',
 'Earnings': 'https://news.google.com/rss/search?q=earnings+results+guidance+when:1d&hl=en-US&gl=US&ceid=US:en',
 'Crypto projects': 'https://blog.ethereum.org/feed.xml',
 'Crypto news': 'https://www.coindesk.com/arc/outboundfeeds/rss/',
 'Market news': 'https://news.google.com/rss/search?q=stock+market+when:1d&hl=en-US&gl=US&ceid=US:en',
}
FORMS=['8-K','10-K','10-Q','4','SC 13D','SC 13G','6-K','13F-HR','13F-HR/A']
EVENTS={'Earnings':['earnings','revenue','net income','quarterly results'],'Guidance':['guidance','outlook','forecast'],'Contract':['contract','award'],'Acquisition':['acquisition','merger'],'Regulation':['approval','regulation','enforcement'],'Risk':['investigation','lawsuit','recall','breach','bankruptcy'],'Ownership':['beneficial ownership','insider','form 4'],'Monetary policy':['interest rate','inflation','federal reserve'],'Product':['launch','patent','partnership']}

def utc(): return datetime.now(timezone.utc).isoformat()
def connect(path=None):
 c=sqlite3.connect(path or os.getenv('MARKET_DB','market_intelligence.db'),timeout=8,isolation_level=None)
 try:
  c.execute('PRAGMA busy_timeout=8000')
  c.execute('CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY,title TEXT,url TEXT,source TEXT,category TEXT,published TEXT,seen TEXT,scope TEXT,body TEXT,summary TEXT,score INTEGER,events TEXT)')
  c.execute('CREATE TABLE IF NOT EXISTS source_status (source TEXT PRIMARY KEY,checked TEXT,status TEXT,items INTEGER)')
  return c
 except BaseException:
  c.close()
  raise

def clean(x): return re.sub(r'\s+',' ',BeautifulSoup(x or '', 'html.parser').get_text(' ',strip=True)).strip()
def analyze(title,body,category,scope):
 text=(title+' '+body).lower(); tags=[k for k,terms in EVENTS.items() if any(t in text for t in terms)]
 figures=list(dict.fromkeys(re.findall(r'\$\s?\d[\d,.]*(?:\s?(?:million|billion|trillion))?|\b\d+(?:\.\d+)?\s?%',body,re.I)))[:8]
 dates=list(dict.fromkeys(re.findall(r'\b20\d{2}-\d{2}-\d{2}\b',body)))[:4]
 score=min(100,20+min(30,len(tags)*10)+(25 if category.startswith('SEC') else 10)+(15 if scope=='Full filing' else 0)+(10 if figures else 0))
 summary='Topics detected: '+(', '.join(tags) or 'general update')+'. '+('Reported figures (context not verified): '+', '.join(figures)+'. ' if figures else 'No monetary or percentage figures extracted. ')+('Dates found: '+', '.join(dates)+'. ' if dates else '')+'Evidence: '+scope+'. Read the original for meaning, attribution and context.'
 sentences=re.split(r'(?<=[.!?])\\s+',body)
 candidates=[x.strip() for x in sentences if 45<=len(x)<=600]
 ranked=sorted(enumerate(candidates),key=lambda v:(-sum(term in v[1].lower() for terms in EVENTS.values() for term in terms),v[0]))
 selected=sorted(ranked[:3])
 if selected: summary += ' Evidence excerpts: ' + ' | '.join(x for _,x in selected)
 return summary,score,', '.join(tags) or 'General'

def get(url,agent):
 r=requests.get(url,headers={'User-Agent':agent},timeout=(5,12)); r.raise_for_status(); return r

def read_feed(item,agent):
 name,url=item
 try:
  f=feedparser.parse(get(url,agent).content)
  if not f.entries: raise ValueError('No entries returned')
  rows=[]
  for e in f.entries[:60]:
   title=clean(e.get('title','')); link=e.get('link',''); body=clean(e.get('summary',''))
   if not title or not link.startswith(('https://','http://')): continue
   rows.append((title,link,name,name,e.get('published',e.get('updated','')),body,'Feed excerpt' if body else 'Headline only'))
  return name,rows,'OK'
 except Exception as ex: return name,[],str(ex)[:200]

def scan(email='',path=None):
 agent='MarketResearchScanner '+email if '@' in email else 'MarketResearchScanner/4.0'
 sources=list(FEEDS.items())
 if '@' in email:
  sources += [('SEC '+form,'https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&output=atom&count=40&type='+requests.utils.quote(form)) for form in FORMS]
 with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(lambda x:read_feed(x,agent),sources))
 c=connect(path)
 try:
  added=0; budget=12
  for name,rows,status in results:
   c.execute('INSERT OR REPLACE INTO source_status VALUES (?,?,?,?)',(name,utc(),status,len(rows)))
   for title,url,source,category,published,body,scope in rows:
    normalized=re.sub(r'\W+',' ',title.lower()).strip(); ident=hashlib.sha256(normalized.encode()).hexdigest()
    if c.execute('SELECT 1 FROM documents WHERE id=? OR url=?',(ident,url)).fetchone(): continue
    if budget and category.startswith('SEC') and urlparse(url).hostname=='www.sec.gov':
     budget-=1
     try:
      time.sleep(.2); soup=BeautifulSoup(get(url,agent).content,'html.parser')
      from urllib.parse import urljoin
      table=soup.find('table',class_='tableFile'); row=table.find_all('tr')[1] if table else None
      link=row.find('a',href=True) if row else None
      target=urljoin(url,link['href']) if link else ''
      if 'ix?doc=' in target: target='https://www.sec.gov'+target.split('ix?doc=',1)[1]
      if urlparse(target).hostname=='www.sec.gov' and '/Archives/' in target:
       time.sleep(.2); full=clean(get(target,agent).text)
       if len(full)>200: body=full[:250000]; scope='Full filing' if len(full)<=250000 else 'Partial filing (length cap)'
     except Exception: pass
    summary,score,events=analyze(title,body,category,scope)
    c.execute('INSERT OR IGNORE INTO documents VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',(ident,title,url,source,category,published,utc(),scope,body,summary,score,events)); added+=1
   c.commit()
  return added
 finally:
  c.close()
