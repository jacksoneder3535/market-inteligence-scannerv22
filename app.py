import declines

import re
import os
import documents
import time
import sqlite3
import hashlib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from streamlit_autorefresh import st_autorefresh

APP_TITLE = "Market Intelligence Scanner"
DB_PATH = os.getenv("MARKET_DB", "market_intelligence.db")
REFRESH_MS = 5 * 60 * 1000

DEFAULT_STOCKS = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'AVGO', 'INTC', 'MU', 'QCOM', 'ARM', 'TSM', 'ASML', 'ORCL', 'CRM', 'PLTR', 'SNOW', 'CRWD', 'PANW', 'NOW', 'ADBE', 'NFLX', 'DIS', 'UBER', 'ABNB', 'SHOP', 'JPM', 'BAC', 'GS', 'V', 'MA', 'BRK-B', 'WMT', 'COST', 'TGT', 'KO', 'PEP', 'MCD', 'XOM', 'CVX', 'COP', 'LLY', 'UNH', 'JNJ', 'ABBV', 'PFE', 'MRK', 'CAT', 'GE', 'RTX', 'BA', 'DE', 'NEE', 'SO', 'F', 'GM']
DEFAULT_CRYPTOS = ['bitcoin', 'ethereum', 'solana', 'ripple', 'dogecoin', 'cardano', 'chainlink', 'avalanche-2', 'polkadot', 'tron', 'binancecoin', 'litecoin', 'bitcoin-cash', 'near', 'sui', 'aptos', 'arbitrum', 'optimism', 'uniswap', 'aave', 'stellar', 'hedera', 'cosmos', 'internet-computer', 'render-token']
STOCK_NAMES = {'AAPL': 'Apple', 'MSFT': 'Microsoft', 'NVDA': 'NVIDIA', 'AMZN': 'Amazon', 'GOOGL': 'Alphabet', 'META': 'Meta Platforms', 'TSLA': 'Tesla', 'AMD': 'Advanced Micro Devices', 'AVGO': 'Broadcom', 'INTC': 'Intel', 'MU': 'Micron', 'QCOM': 'Qualcomm', 'ARM': 'Arm Holdings', 'TSM': 'Taiwan Semiconductor', 'ASML': 'ASML', 'ORCL': 'Oracle', 'CRM': 'Salesforce', 'PLTR': 'Palantir', 'SNOW': 'Snowflake', 'CRWD': 'CrowdStrike', 'PANW': 'Palo Alto Networks', 'NOW': 'ServiceNow', 'ADBE': 'Adobe', 'NFLX': 'Netflix', 'DIS': 'Disney', 'UBER': 'Uber', 'ABNB': 'Airbnb', 'SHOP': 'Shopify', 'JPM': 'JPMorgan', 'BAC': 'Bank of America', 'GS': 'Goldman Sachs', 'V': 'Visa', 'MA': 'Mastercard', 'BRK-B': 'Berkshire Hathaway', 'WMT': 'Walmart', 'COST': 'Costco', 'TGT': 'Target Corporation', 'KO': 'Coca-Cola', 'PEP': 'PepsiCo', 'MCD': "McDonald's", 'XOM': 'Exxon Mobil', 'CVX': 'Chevron', 'COP': 'ConocoPhillips', 'LLY': 'Eli Lilly', 'UNH': 'UnitedHealth', 'JNJ': 'Johnson & Johnson', 'ABBV': 'AbbVie', 'PFE': 'Pfizer', 'MRK': 'Merck', 'CAT': 'Caterpillar', 'GE': 'GE Aerospace', 'RTX': 'RTX Corporation', 'BA': 'Boeing', 'DE': 'Deere', 'NEE': 'NextEra Energy', 'SO': 'Southern Company', 'F': 'Ford Motor', 'GM': 'General Motors'}
COIN_NAMES = {'bitcoin': 'Bitcoin', 'ethereum': 'Ethereum', 'solana': 'Solana', 'ripple': 'XRP', 'dogecoin': 'Dogecoin', 'cardano': 'Cardano', 'chainlink': 'Chainlink', 'avalanche-2': 'Avalanche', 'polkadot': 'Polkadot', 'tron': 'TRON', 'binancecoin': 'BNB', 'litecoin': 'Litecoin', 'bitcoin-cash': 'Bitcoin Cash', 'near': 'NEAR Protocol', 'sui': 'Sui', 'aptos': 'Aptos', 'arbitrum': 'Arbitrum', 'optimism': 'Optimism', 'uniswap': 'Uniswap', 'aave': 'Aave', 'stellar': 'Stellar', 'hedera': 'Hedera', 'cosmos': 'Cosmos', 'internet-computer': 'Internet Computer', 'render-token': 'Render'}
COIN_SYMBOLS = {'bitcoin': 'BTC', 'ethereum': 'ETH', 'solana': 'SOL', 'ripple': 'XRP', 'dogecoin': 'DOGE', 'cardano': 'ADA', 'chainlink': 'LINK', 'avalanche-2': 'AVAX', 'polkadot': 'DOT', 'tron': 'TRX', 'binancecoin': 'BNB', 'litecoin': 'LTC', 'bitcoin-cash': 'BCH', 'near': 'NEAR', 'sui': 'SUI', 'aptos': 'APT', 'arbitrum': 'ARB', 'optimism': 'OP', 'uniswap': 'UNI', 'aave': 'AAVE', 'stellar': 'XLM', 'hedera': 'HBAR', 'cosmos': 'ATOM', 'internet-computer': 'ICP', 'render-token': 'RENDER'}

DEFAULT_STOCKS = list(dict.fromkeys(DEFAULT_STOCKS + ['ADSK', 'ANET', 'APH', 'AMAT', 'LRCX', 'KLAC', 'MRVL', 'NXPI', 'ON', 'TXN', 'IBM', 'DELL', 'HPQ', 'HPE', 'SMCI', 'NET', 'DDOG', 'ZS', 'FTNT', 'OKTA', 'MDB', 'TEAM', 'HUBS', 'INTU', 'PYPL', 'SQ', 'XYZ', 'COIN', 'HOOD', 'RBLX', 'EA', 'TTWO', 'SPOT', 'PINS', 'SNAP', 'ROKU', 'DASH', 'BKNG', 'EXPE', 'MAR', 'HLT', 'SBUX', 'CMG', 'YUM', 'DPZ', 'NKE', 'LULU', 'TJX', 'ROST', 'HD', 'LOW', 'DG', 'DLTR', 'KR', 'CVS', 'CI', 'HUM', 'ELV', 'HCA', 'ISRG', 'ABT', 'MDT', 'SYK', 'BSX', 'TMO', 'DHR', 'GILD', 'AMGN', 'REGN', 'VRTX', 'BMY', 'MRNA', 'BIIB', 'C', 'ABBV', 'SCHW', 'MS', 'BLK', 'AXP', 'USB', 'PNC', 'WFC', 'TFC', 'CME', 'ICE', 'SPGI', 'MCO', 'CBOE', 'AON', 'MMC', 'CB', 'PGR', 'ALL', 'TRV', 'MET', 'PRU', 'SLB', 'HAL', 'EOG', 'OXY', 'MPC', 'VLO', 'PSX', 'KMI', 'WMB', 'LNG', 'FANG', 'NOC', 'LMT', 'GD', 'HON', 'ETN', 'EMR', 'MMM', 'UPS', 'FDX', 'UNP', 'CSX', 'NSC', 'WM', 'RSG']))[:150]
DEFAULT_CRYPTOS += ['monero', 'ethereum-classic', 'filecoin', 'algorand', 'vechain', 'tezos', 'theta-token', 'fantom', 'flow', 'eos', 'maker', 'compound', 'curve-dao-token', 'the-graph', 'injective', 'celestia', 'sei', 'immutable-x', 'gala', 'the-sandbox', 'decentraland', 'quant', 'kaspa', 'pepe', 'shiba-inu']

# RSS feeds are public feeds. Availability and feed formats can change.
RSS_FEEDS = [
    ("Google News - Markets", "https://news.google.com/rss/search?q=stock+market+OR+cryptocurrency+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ("Google News - Federal Reserve / economy", "https://news.google.com/rss/search?q=Federal+Reserve+OR+inflation+OR+interest+rates+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ("Google News - Technology stocks", "https://news.google.com/rss/search?q=NVIDIA+OR+Apple+OR+Microsoft+OR+Amazon+stock+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ("Google News - Crypto", "https://news.google.com/rss/search?q=Bitcoin+OR+Ethereum+OR+crypto+when:1d&hl=en-US&gl=US&ceid=US:en"),
]

POSITIVE_TERMS = {
    "beats", "beat", "growth", "surge", "surges", "record", "approval",
    "approved", "partnership", "launch", "adoption", "upgrade", "profit",
    "profits", "strong", "expansion", "inflow", "bullish", "突破", "rally"
}
NEGATIVE_TERMS = {
    "misses", "miss", "decline", "falls", "fall", "drop", "drops", "lawsuit",
    "investigation", "probe", "hack", "breach", "exploit", "fraud", "loss",
    "losses", "warning", "cuts", "cut", "outflow", "bearish", "bankruptcy",
    "layoff", "layoffs", "recall", "fine", "penalty"
}
CATALYST_TERMS = {
    "earnings", "guidance", "sec filing", "fda", "approval", "partnership",
    "acquisition", "merger", "product launch", "contract", "etf", "upgrade",
    "downgrade", "lawsuit", "hack", "exploit", "regulation", "rate decision",
    "interest rate", "inflation", "share buyback"
}

st.set_page_config(page_title=APP_TITLE, page_icon="📈", layout="wide")
st_autorefresh(interval=REFRESH_MS, key="five_minute_refresh")

def db_connect():
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            article_id TEXT PRIMARY KEY,
            title TEXT,
            link TEXT,
            source TEXT,
            published TEXT,
            summary TEXT,
            sentiment INTEGER,
            catalyst_score INTEGER,
            relevance TEXT,
            first_seen TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scan_log (
            scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
            scanned_at TEXT,
            stocks_count INTEGER,
            crypto_count INTEGER,
            articles_count INTEGER,
            status TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS insider_trades (
            trade_id TEXT PRIMARY KEY,
            ticker TEXT,
            company TEXT,
            filing_date TEXT,
            owner_name TEXT,
            owner_title TEXT,
            transaction_code TEXT,
            transaction_label TEXT,
            shares REAL,
            price_per_share REAL,
            total_value REAL,
            acquired_disposed TEXT,
            ownership_type TEXT,
            filing_url TEXT,
            first_seen TEXT
        )
    """)
    columns={r[1] for r in conn.execute("PRAGMA table_info(insider_trades)")}
    for field,sql_type in [("trade_date","TEXT"),("form_type","TEXT"),("holdings_after","REAL")]:
        if field not in columns:
            try: conn.execute(f"ALTER TABLE insider_trades ADD COLUMN {field} {sql_type}")
            except sqlite3.OperationalError as exc:
                if "duplicate column" not in str(exc).lower(): raise
    conn.commit()
    return conn

def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def parse_date(value):
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except Exception:
        return now_utc()

def analyze_text(title, summary):
    text = f"{title} {summary}".lower()
    words = re.findall(r"[a-zA-Z][a-zA-Z'-]*", text)
    pos = sum(1 for w in words if w in POSITIVE_TERMS)
    neg = sum(1 for w in words if w in NEGATIVE_TERMS)
    sentiment = max(-5, min(5, pos - neg))
    catalysts = sum(1 for term in CATALYST_TERMS if term in text)
    catalyst_score = min(5, catalysts)
    return sentiment, catalyst_score


def summarize_article(title, publisher_summary, max_points=3):
    """Extract key sentences from the publisher-provided RSS excerpt, not the full article."""
    raw = re.sub(r"<[^>]+>", " ", publisher_summary or "")
    raw = re.sub(r"\s+", " ", raw).strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw) if len(s.strip()) >= 35]
    if not sentences:
        return [
            f"Main development: {title.strip()}",
            "The feed did not provide enough article text for a fuller summary.",
            "Open the original source to verify details and context."
        ]
    keywords = (
        " said ", " announced ", " reported ", " expects ", " forecast ",
        " revenue ", " earnings ", " shares ", " approved ", " filed ",
        " according ", " million ", " billion ", " percent ", " plans "
    )
    ranked = sorted(
        enumerate(sentences),
        key=lambda item: (
            sum(1 for k in keywords if k in f" {item[1].lower()} "),
            min(len(item[1]), 240),
            -item[0]
        ),
        reverse=True
    )
    chosen = sorted(i for i, _ in ranked[:max_points])
    return [sentences[i] for i in chosen[:max_points]]


def summarize_insider_filing(rows):
    """Create a concise plain-language summary for the transactions in one Form 4 filing."""
    if not rows:
        return "No transaction rows were parsed from this filing."
    first = rows[0]
    owner = first.get("owner_name", "Reporting owner")
    title = first.get("owner_title", "Insider")
    ticker = first.get("ticker", "")
    date = first.get("filing_date", "")
    details = []
    for row in rows:
        shares, value = row.get("shares"), row.get("total_value")
        share_text = f"{shares:,.0f} shares" if shares is not None else "an unreported share amount"
        value_text = f" (estimated reported value ${value:,.0f})" if value is not None else ""
        details.append(f"{row.get('transaction_label', 'Reported transaction')}: {share_text}{value_text}")
    return f"{owner} ({title}) reported {', '.join(details)} in {ticker}; filing date {date}."


def identify_relevance(title, summary, stock_symbols, coin_ids):
    text = f"{title} {summary}".lower()
    matches = []
    for symbol in stock_symbols:
        name = STOCK_NAMES.get(symbol, "")
        if re.search(rf"\b{re.escape(symbol)}\b", f"{title} {summary}") or (name and name.lower() in text):
            matches.append(symbol)
    for coin_id in coin_ids:
        symbol = COIN_SYMBOLS.get(coin_id, "")
        name = COIN_NAMES.get(coin_id, coin_id)
        if name.lower() in text or (symbol and re.search(rf"\b{re.escape(symbol.lower())}\b", text)):
            matches.append(symbol or coin_id)
    return ", ".join(dict.fromkeys(matches)) if matches else "Market-wide"

@st.cache_data(ttl=180, show_spinner=False)
def fetch_news(stock_symbols, coin_ids):
    items = []
    for source, url in RSS_FEEDS:
        try:
            response = requests.get(url, timeout=12)
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            for entry in feed.entries[:35]:
                title = getattr(entry, "title", "").strip()
                link = getattr(entry, "link", "").strip()
                summary = re.sub(r"<[^>]+>", " ", getattr(entry, "summary", "") or "")
                summary = re.sub(r"\s+", " ", summary).strip()
                if not title or not link:
                    continue
                published = parse_date(getattr(entry, "published", ""))
                sentiment, catalyst = analyze_text(title, summary)
                relevance = identify_relevance(title, summary, stock_symbols, coin_ids)
                aid = hashlib.sha256(link.encode("utf-8")).hexdigest()
                items.append({
                    "article_id": aid, "title": title, "link": link, "source": source,
                    "published": published, "summary": summary[:1200],
                    "sentiment": sentiment, "catalyst_score": catalyst,
                    "relevance": relevance, "first_seen": now_utc()
                })
        except Exception:
            continue
    # Deduplicate across feeds by URL.
    unique = {}
    for item in items:
        unique[item["article_id"]] = item
    return list(unique.values())

def save_articles(conn, articles):
    for a in articles:
        conn.execute("""
            INSERT OR IGNORE INTO articles
            (article_id,title,link,source,published,summary,sentiment,catalyst_score,relevance,first_seen)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            a["article_id"], a["title"], a["link"], a["source"], a["published"],
            a["summary"], a["sentiment"], a["catalyst_score"], a["relevance"], a["first_seen"]
        ))
    conn.commit()

@st.cache_data(ttl=300, show_spinner=False)
def fetch_stock_data(symbols):
    rows = []
    if not symbols:
        return pd.DataFrame()
    try:
        batch = yf.download(list(symbols), period="6mo", interval="1d",
                            auto_adjust=True, group_by="ticker", threads=4,
                            progress=False, timeout=12)
    except Exception:
        return pd.DataFrame()
    for symbol in symbols:
        try:
            hist = batch[symbol] if isinstance(batch.columns, pd.MultiIndex) else batch
            close = hist["Close"].dropna()
            if len(close) < 2:
                continue
            price = float(close.iloc[-1])
            volume = hist["Volume"].dropna()
            sma20 = close.tail(20).mean() if len(close) >= 20 else None
            sma50 = close.tail(50).mean() if len(close) >= 50 else None
            returns = close.pct_change().dropna()
            vol = returns.tail(20).std() * 100 if len(returns) >= 20 else None
            prior_volume = volume.iloc[-21:-1].mean() if len(volume) >= 21 else None
            rows.append({"Ticker": symbol, "Price": price,
                "Daily change %": (price / close.iloc[-2] - 1) * 100,
                "Latest volume": float(volume.iloc[-1]) if len(volume) else None,
                "20-session change %": (price / close.iloc[-21] - 1)*100 if len(close)>=21 else None,
                "50-session change %": (price / close.iloc[-51] - 1)*100 if len(close)>=51 else None,
                "SMA20": sma20, "SMA50": sma50, "Daily volatility %": vol,
                "Relative volume": float(volume.iloc[-1]/prior_volume) if pd.notna(prior_volume) and prior_volume>0 else None,
                "Data date": str(close.index[-1])})
        except Exception:
            continue
    return pd.DataFrame(rows)

def fetch_crypto_data(coin_ids):
    # Shared scanner is the only CoinGecko caller. Avoid duplicate requests.
    rows=st.session_state.get("decline_state",{}).get("rows",{})
    return pd.DataFrame([{"Asset":r.get("Coin name"),"Symbol":r.get("Symbol"),"Price":r.get("Price"),"24h change %":r.get("1d %"),"7d change %":r.get("7d %"),"30d change %":r.get("30d %"),"Data date":r.get("Data date"),"Market cap":r.get("Market cap"),"24h volume":r.get("24h volume")} for (market,asset),r in rows.items() if market=="Crypto" and asset in coin_ids])

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_sec_ticker_map(user_agent):
    """Download SEC's public ticker-to-CIK mapping once per hour."""
    url = "https://www.sec.gov/files/company_tickers.json"
    response = requests.get(url, headers={"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}, timeout=20)
    response.raise_for_status()
    payload = response.json()
    return {
        str(item.get("ticker", "")).upper(): {
            "cik": str(item.get("cik_str", "")).zfill(10),
            "company": item.get("title", "")
        }
        for item in payload.values() if item.get("ticker") and item.get("cik_str")
    }


def xml_value(node, path):
    found = node.find(path)
    if found is None or found.text is None:
        return ""
    return found.text.strip()


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def transaction_description(code, acquired_disposed):
    labels = {
        "P": "Open-market purchase", "S": "Open-market sale",
        "A": "Grant / award", "M": "Option exercise",
        "F": "Tax withholding / payment", "G": "Gift",
        "D": "Disposition to issuer", "C": "Conversion",
        "J": "Other / not classified"
    }
    label = labels.get(code, f"Other transaction ({code or 'code unavailable'})")
    if acquired_disposed == "A":
        return label + " · acquired"
    if acquired_disposed == "D":
        return label + " · disposed"
    return label


def parse_form4_xml(xml_text, ticker, company, filing_date, filing_url, accession, form_type=None):
    """Extract non-derivative transactions from a public Form 4 XML document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    owner_name = xml_value(root, "./reportingOwner/reportingOwnerId/rptOwnerName")
    relationship = root.find("./reportingOwner/reportingOwnerRelationship")
    owner_title = xml_value(relationship, "./officerTitle") if relationship is not None else ""
    is_director = xml_value(relationship, "./isDirector") if relationship is not None else ""
    is_officer = xml_value(relationship, "./isOfficer") if relationship is not None else ""
    if not owner_title:
        if is_officer == "1":
            owner_title = "Officer (title not specified)"
        elif is_director == "1":
            owner_title = "Director"
        else:
            owner_title = "Insider / reporting owner"

    rows = []
    transactions = root.findall(".//nonDerivativeTable/nonDerivativeTransaction")
    for index, tx in enumerate(transactions, start=1):
        code = xml_value(tx, "./transactionCoding/transactionCode")
        acquired_disposed = xml_value(tx, "./transactionAmounts/transactionAcquiredDisposedCode/value")
        shares = as_float(xml_value(tx, "./transactionAmounts/transactionShares/value"))
        price = as_float(xml_value(tx, "./transactionAmounts/transactionPricePerShare/value"))
        security = xml_value(tx, "./securityTitle/value")
        ownership = xml_value(tx, "./ownershipNature/directOrIndirectOwnership/value")
        total_value = shares * price if shares is not None and price is not None else None
        rows.append({
            "trade_id": f"{accession}-{index}", "ticker": ticker, "company": company,
            "form_type": form_type or xml_value(root,"./documentType"), "holdings_after": as_float(xml_value(tx,"./postTransactionAmounts/sharesOwnedFollowingTransaction/value")), "trade_date": xml_value(tx, "./transactionDate/value"), "filing_date": filing_date, "owner_name": owner_name or "Not stated",
            "owner_title": owner_title, "transaction_code": code,
            "transaction_label": transaction_description(code, acquired_disposed),
            "shares": shares, "price_per_share": price, "total_value": total_value,
            "acquired_disposed": acquired_disposed or "Not stated",
            "ownership_type": ownership or "Not stated", "filing_url": filing_url,
            "security": security, "first_seen": now_utc()
        })
    return rows


def fetch_insider_trades(conn, stock_symbols, contact_email):
    """Check recent SEC Form 4 and 4/A filings for the selected stock tickers."""
    if not contact_email or "@" not in contact_email:
        return [], "Add a contact email in the sidebar to enable SEC filing checks."

    user_agent = f"MarketIntelligenceScanner contact {contact_email.strip()}"
    headers = {"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}
    try:
        ticker_map = fetch_sec_ticker_map(user_agent)
    except Exception as exc:
        return [], f"SEC ticker lookup unavailable: {exc}"

    found = []
    errors = []
    for ticker in stock_symbols:
        company_info = ticker_map.get(ticker.upper())
        if not company_info:
            continue
        cik = company_info["cik"]
        company = company_info["company"]
        try:
            submissions_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
            response = requests.get(submissions_url, headers=headers, timeout=20)
            response.raise_for_status()
            recent = response.json().get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            accessions = recent.get("accessionNumber", [])
            dates = recent.get("filingDate", [])
            primary_docs = recent.get("primaryDocument", [])
            # Inspect the most recent filings only; Form 4 filings are normally time-sensitive.
            checked = 0
            for form, accession, filing_date, primary_doc in zip(forms, accessions, dates, primary_docs):
                if form not in ("4", "4/A"):
                    continue
                checked += 1
                if checked > 20:
                    break
                accession_compact = accession.replace("-", "")
                filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_compact}/{accession}-index.html"
                xml_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_compact}/{primary_doc}"
                if conn.execute("SELECT 1 FROM insider_trades WHERE trade_id LIKE ? LIMIT 1",(accession+"-%",)).fetchone():
                    continue
                xml_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_compact}/{primary_doc.split('/')[-1]}"
                xml_response = requests.get(xml_url, headers=headers, timeout=20)
                if not xml_response.ok or "xml" not in xml_response.headers.get("Content-Type", "").lower() and not primary_doc.lower().endswith(".xml"):
                    continue
                found.extend(parse_form4_xml(
                    xml_response.text, ticker.upper(), company, filing_date,
                    filing_url, accession, form
                ))
                # Stay comfortably below SEC's published automated-access rate limit.
                time.sleep(0.12)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
        time.sleep(0.12)

    for trade in found:
        conn.execute("""INSERT OR IGNORE INTO insider_trades
            (trade_id,ticker,company,filing_date,owner_name,owner_title,transaction_code,
             transaction_label,shares,price_per_share,total_value,acquired_disposed,
             ownership_type,filing_url,first_seen,trade_date,holdings_after,form_type)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            trade["trade_id"], trade["ticker"], trade["company"], trade["filing_date"],
            trade["owner_name"], trade["owner_title"], trade["transaction_code"],
            trade["transaction_label"], trade["shares"], trade["price_per_share"],
            trade["total_value"], trade["acquired_disposed"], trade["ownership_type"],
            trade["filing_url"], trade["first_seen"],trade["trade_date"],trade["holdings_after"],trade["form_type"]
        ))
    conn.commit()
    status = "; ".join(errors) if errors else "SEC checks completed."
    return found, status


def load_insider_trades(conn, limit=300):
    return pd.read_sql_query(
        "SELECT * FROM insider_trades ORDER BY filing_date DESC, first_seen DESC LIMIT ?",
        conn, params=(limit,)
    )


def load_articles(conn, limit=250):
    return pd.read_sql_query(
        "SELECT * FROM articles ORDER BY published DESC LIMIT ?", conn, params=(limit,)
    )

def score_label(sentiment, catalyst):
    # A transparent prioritization heuristic, not a return forecast.
    score = int(max(0, min(100, 50 + sentiment * 7 + catalyst * 5)))
    if score >= 75:
        label = "High research priority"
    elif score >= 60:
        label = "Worth reviewing"
    elif score <= 35:
        label = "Risk flag"
    else:
        label = "Monitor"
    return score, label

def run_scan(conn, stock_symbols, coin_ids):
    news = fetch_news(stock_symbols, coin_ids)
    save_articles(conn, news)
    stocks = fetch_stock_data(tuple(stock_symbols))
    crypto = fetch_crypto_data(tuple(coin_ids))
    conn.execute(
        "INSERT INTO scan_log(scanned_at,stocks_count,crypto_count,articles_count,status) VALUES(?,?,?,?,?)",
        (now_utc(), len(stocks), len(crypto), len(news), "OK")
    )
    conn.commit()
    return stocks, crypto, news

st.markdown("""<style>
.block-container {max-width:1280px;padding:2.8rem 2rem 4rem}
[data-testid="stMetric"] {border:1px solid #8393a8;border-radius:8px;padding:12px}
[data-testid="stCaptionContainer"] p {color:#35465b;font-size:0.95rem}
[data-testid="stSidebar"] {border-right:1px solid #8393a8}
:focus-visible {outline:3px solid #005bad !important;outline-offset:2px}
@media(max-width:700px){.block-container{padding:3.4rem 1rem 2rem}}
</style>""",unsafe_allow_html=True)
GROUPS = {'Today': ['Daily shortlist', 'What changed', 'Market briefing', 'Catalyst calendar', 'Forward signals'], 'Markets': ['Opportunities', 'Watchlists', 'Stocks', 'Crypto', 'Declines', 'Trends', 'Unusual activity'], 'Research': ['News', 'Insiders', 'Documents', 'Source lookup', 'Asset research', 'Company profile', 'Price charts', 'Company evidence', 'Search evidence'], 'Trading': ['My portfolio', 'Virtual portfolios', 'High-risk lab', 'Historical signals'], 'Assistant': ['Ask about trades', 'Claude research'], 'Settings': ['System health']}
with st.sidebar:
    st.header("Market Intelligence")
    group=st.selectbox("Workspace",list(GROUPS),key="workspace")
    page=st.radio("Page",GROUPS[group],key="nav_"+group)
st.title(page)
with st.sidebar.expander("Watchlists and API settings"):
    stock_text = st.text_input("Stock tickers (comma-separated)", ",".join(DEFAULT_STOCKS))
    crypto_text = st.text_input("CoinGecko coin IDs (comma-separated)", ",".join(DEFAULT_CRYPTOS))
    sec_email = st.text_input("Contact email for SEC filing requests", placeholder="you@example.com", help="The SEC asks automated applications to identify themselves with a descriptive User-Agent and contact email. This is sent to SEC.gov only.")
    stock_symbols = [x.strip().upper() for x in stock_text.split(",") if x.strip()]
    coin_ids = [x.strip().lower() for x in crypto_text.split(",") if x.strip()]
    insider_symbols = st.multiselect("SEC insider watchlist", stock_symbols, default=stock_symbols[:7], help="Keep this smaller to reduce SEC requests.")
    st.caption("Examples: stocks: AMD, NFLX, JPM. Crypto IDs: bitcoin, ethereum, solana.")
    if st.button("Clear cached market data"):
        fetch_stock_data.clear()
        declines.stock_batch.clear()
        st.success("Market-data cache cleared.")
    st.caption("The dashboard refreshes every 5 minutes while this app is open.")

with st.sidebar.expander("Scan controls"):
    holdings=[k[1] for v in st.session_state.get('paper11',{}).values() for k in v['hold'] if k[0]=='Stock']
    broad = declines.scan(holdings,stock_symbols,coin_ids)
conn = db_connect()
with st.spinner("Scanning market data, recent news, and SEC insider filings…"):
    stocks, crypto, new_articles = run_scan(conn, stock_symbols, coin_ids)
    if not broad.empty:
        bs=broad[broad.Market=="Stock"].rename(columns={"Asset":"Ticker","1d %":"Daily change %","30d %":"20-session change %"})
        bc=broad[broad.Market=="Crypto"].rename(columns={"Coin name":"Asset name","1d %":"24h change %","7d %":"7d change %","30d %":"30d change %"})
        if not bs.empty:
            cols=["Ticker","Price","Daily change %","Latest volume","20-session change %","50-session change %","SMA20","SMA50","Daily volatility %","Relative volume","Data date"]
            stocks=pd.concat([bs.reindex(columns=cols),stocks],ignore_index=True).drop_duplicates("Ticker",keep="last")
            stock_symbols=list(dict.fromkeys(stock_symbols+bs.Ticker.tolist()))
        if not bc.empty:
            for _,r in bc.iterrows():
                COIN_SYMBOLS[r.Asset]=r.Symbol; COIN_NAMES[r.Asset]=r["Asset name"]
            coin_ids=list(dict.fromkeys(coin_ids+bc.Asset.tolist()))
            cols=["Asset name","Symbol","Price","24h change %","7d change %","30d change %","Data date","Market cap","24h volume"]
            crypto=pd.concat([bc.reindex(columns=cols).rename(columns={"Asset name":"Asset"}),crypto],ignore_index=True).drop_duplicates(["Asset","Symbol"],keep="last")
        extra=fetch_news(stock_symbols,coin_ids)
        save_articles(conn,extra)
    key = (tuple(insider_symbols), sec_email)
    last = st.session_state.get("insider_last", (None, 0))
    if last[0] != key or time.time()-last[1] >= 600:
        extra_symbols = sorted(set(stock_symbols)-set(insider_symbols))
        offset = st.session_state.get("insider_rotation",0)
        rotating = [extra_symbols[(offset+i)%len(extra_symbols)] for i in range(min(4,len(extra_symbols)))]
        new_insider_trades, insider_status = fetch_insider_trades(conn, insider_symbols+rotating, sec_email)
        st.session_state["insider_rotation"] = offset+len(rotating)
        insider_status += " Rotating tickers: "+", ".join(rotating)
        st.session_state["insider_last"] = (key, time.time())
        st.session_state["insider_status"] = insider_status
    else:
        new_insider_trades, insider_status = [], st.session_state.get("insider_status","Cached")

@st.cache_data(ttl=300, show_spinner=False)
def refresh_documents(email):
    return documents.scan(email, DB_PATH)
try:
    if not os.getenv("EXTERNAL_SCANNER"):
        refresh_documents(sec_email)
except Exception as exc:
    st.warning(f"Document scan unavailable: {exc}")
try:
    doc_conn = documents.connect(DB_PATH)
    docs = pd.read_sql_query("SELECT id,title,url,source,category,published,seen,scope,summary,score,events FROM documents ORDER BY seen DESC LIMIT 5000", doc_conn)
except (sqlite3.Error, pd.errors.DatabaseError):
    if 'doc_conn' in locals():
        doc_conn.close()
    st.warning("Document database temporarily busy. Other research tools remain available; retry on the next refresh.")
    doc_conn = documents.connect(':memory:')
    docs = pd.read_sql_query("SELECT id,title,url,source,category,published,seen,scope,summary,score,events FROM documents", doc_conn)

scan_time = now_utc()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Stocks tracked", len(stocks))
c2.metric("Crypto assets tracked", len(crypto))
c3.metric("News items this scan", len(new_articles))
c4.metric("Insider transactions", len(new_insider_trades))
st.caption(f"Last scan: {scan_time} • Times shown in UTC")

import daily, catalysts, signals, changes17, opportunities, risk17
collected_trades=load_insider_trades(conn,5000)
boards=signals.observe(broad,pd.Timestamp.now(tz="UTC"))
if page!="Virtual portfolios" and st.session_state.get("experiment_auto") and not broad.empty:
    import paper
    states=st.session_state.get("paper11",{})
    if states and time.time()-min(v["last"] for v in states.values())>=300:
        fresh_docs=docs.loc[pd.to_datetime(docs.seen,utc=True,errors="coerce")>=pd.Timestamp.now(tz="UTC")-pd.Timedelta(days=30)]
        paper.run_experiments(states,broad,fresh_docs,collected_trades)
risk17.mark(broad)
changes17.observe(broad,docs,collected_trades)
if page=="Daily shortlist": daily.render(boards,docs,collected_trades,load_articles(conn,1000))
if page=="Catalyst calendar": catalysts.render(stock_symbols)
if page=="Forward signals": signals.render()
if page=="What changed": changes17.render(broad,docs,collected_trades)
if page=="Opportunities": opportunities.render(broad,docs,collected_trades,sec_email,load_articles(conn,1000))
if page=="Market briefing":
    st.subheader("Market briefing")
    st.caption("Recent public disclosures and web headlines, ranked for research relevance. Not a forecast or trading instruction.")
    from briefing import build_briefing, research_context
    briefing = build_briefing(docs, load_articles(conn, 1000))
    a,b,c=st.columns(3)
    a.metric("Recent items",len(briefing))
    b.metric("Official-source items",sum(x["official"] for x in briefing))
    c.metric("High research priority",sum(x["score"]>=70 for x in briefing))
    left,right=st.columns([2,1])
    with left: query=st.text_input("Search briefing",placeholder="NVIDIA, inflation, earnings…",key="brief_search")
    with right: hours=st.selectbox("Time window",[24,72,168],index=1,format_func=lambda x:f"Last {x} hours")
    only=st.checkbox("Official sources only",key="brief_official")
    cutoff=pd.Timestamp.now(tz="UTC")-pd.Timedelta(hours=hours)
    filtered=[x for x in briefing if x["date"]>=cutoff and (not only or x["official"]) and query.lower() in (x["title"]+" "+x["summary"]+" "+x["category"]).lower()]
    if not filtered: st.info("No matching recent items. Check source health in Documents or widen the time window.")
    report=["# Market briefing",f"Generated: {now_utc()}"]
    for item in filtered[:40]:
        why,checks=research_context(item)
        with st.container(border=True):
            st.caption(f'{item["category"]}  •  {item["source"]}  •  {item["date"].strftime("%Y-%m-%d %H:%M UTC")} ({item["date_type"]})')
            st.markdown("**"+item["title"]+"**")
            st.progress(item["score"]/100,text=f'Research priority: {item["score"]}/100')
            st.write(item["summary"] or "Headline only; open the source for details.")
            st.caption("Evidence coverage: "+item["scope"])
            st.markdown("**Why it matters**")
            st.write(why)
            with st.expander("How to use this information in research"):
                for check in checks: st.write("• "+check)
                st.caption("These are generic verification steps, not conclusions about the specific event.")
            if item["url"].startswith(("https://","http://")): st.link_button("Read original source",item["url"])
        report.append(f'## {item["title"]}\n{item["summary"]}\n\nResearch context: {why}\n\nSource: {item["url"]}')
    st.download_button("Export briefing to Obsidian","\n\n".join(report),"market-briefing.md","text/markdown")
    st.caption("Scores are heuristic. Feed coverage, publication timestamps and source availability vary. Items with unknown publication dates use collection time; they may not be newly published.")

if page=="Watchlists":
    left, right = st.columns(2)
    with left:
        st.subheader("Stock watchlist")
        if stocks.empty:
            st.warning("Stock data is temporarily unavailable. Try again shortly.")
        else:
            display = stocks.copy()
            display["Price"] = display["Price"].map(lambda x: f"${x:,.2f}")
            display["Daily change %"] = display["Daily change %"].map(lambda x: f"{x:+.2f}%")
            st.dataframe(display, use_container_width=True, hide_index=True)
    with right:
        st.subheader("Crypto watchlist")
        if crypto.empty:
            st.warning("Crypto data is temporarily unavailable. The free API may be rate-limiting requests.")
        else:
            display = crypto.copy()
            display["Price"] = display["Price"].map(lambda x: f"${x:,.6g}" if pd.notna(x) else "—")
            for col in ["24h change %", "7d change %"]:
                if col in display:
                    display[col] = display[col].map(lambda x: f"{x:+.2f}%" if pd.notna(x) else "—")
            display["Market cap"] = display["Market cap"].map(lambda x: f"${x:,.0f}" if pd.notna(x) else "—")
            st.dataframe(display, use_container_width=True, hide_index=True)

    st.subheader("Research priorities")
    recent = load_articles(conn, 100)
    if not recent.empty:
        recent["priority"], recent["assessment"] = zip(*recent.apply(
            lambda r: score_label(int(r["sentiment"]), int(r["catalyst_score"])), axis=1
        ))
        ranked = recent.sort_values(["priority", "published"], ascending=[False, False]).head(8)
        for _, row in ranked.iterrows():
            with st.container(border=True):
                st.markdown(f"**[{row['title']}]({row['link']})**")
                st.caption(f"{row['source']} • {row['published']} • Related: {row['relevance']}")
                st.write(f"{row['assessment']} · Priority score {row['priority']}/100 · Sentiment {row['sentiment']:+d}/5 · Catalyst indicators {row['catalyst_score']}/5")
                st.markdown("**Main points from publisher excerpt**")
                for point in summarize_article(row["title"], row["summary"], max_points=2):
                    st.markdown(f"- {point}")
                st.caption("Summary is generated from the RSS headline/excerpt, not the full article.")

if page=="Stocks":
    st.subheader("Stock market data")
    if not stocks.empty:
        st.dataframe(stocks, use_container_width=True, hide_index=True)
        st.caption("Prices and volumes are supplied by Yahoo Finance via yfinance; availability and timing may vary.")
    st.markdown("**Medium-term research checklist**")
    st.write("- Compare revenue, margins, cash flow, debt, and valuation across several quarters.")
    st.write("- Read the company's latest earnings release and SEC filings.")
    st.write("- Check whether a headline changes the long-term business outlook or is only short-term noise.")

if page=="Crypto":
    st.subheader("Cryptocurrency market data")
    if not crypto.empty:
        st.dataframe(crypto, use_container_width=True, hide_index=True)
    st.caption("Crypto market data is supplied by CoinGecko's public API and may be delayed or rate-limited.")
    st.markdown("**Crypto research checklist**")
    st.write("- Review token utility, supply/unlocks, governance, security incidents, and developer/ecosystem activity.")
    st.write("- Distinguish network usage from token price speculation.")
    st.write("- Treat exchange listings, social-media claims, and anonymous rumors as unverified until corroborated.")

if page=="News":
    st.subheader("Recent articles and extracted facts")
    articles = load_articles(conn, 250)
    if articles.empty:
        st.info("No articles have been collected yet.")
    else:
        articles["priority"], articles["assessment"] = zip(*articles.apply(
            lambda r: score_label(int(r["sentiment"]), int(r["catalyst_score"])), axis=1
        ))
        search = st.text_input("Search headlines, summaries, or tickers")
        assessment_filter = st.multiselect(
            "Filter research assessment",
            ["High research priority", "Worth reviewing", "Monitor", "Risk flag"],
            default=["High research priority", "Worth reviewing", "Risk flag"]
        )
        filtered = articles.copy()
        if search:
            mask = (
                filtered["title"].str.contains(search, case=False, na=False) |
                filtered["summary"].str.contains(search, case=False, na=False) |
                filtered["relevance"].str.contains(search, case=False, na=False)
            )
            filtered = filtered[mask]
        if assessment_filter:
            filtered = filtered[filtered["assessment"].isin(assessment_filter)]
        for _, row in filtered.iterrows():
            with st.expander(f"{row['assessment']} · {row['title']}"):
                st.markdown(f"[Open original article]({row['link']})")
                st.caption(f"{row['source']} • Published: {row['published']} • First seen: {row['first_seen']}")
                st.write(f"Related assets: **{row['relevance']}**")
                st.write(f"Sentiment keyword score: **{row['sentiment']:+d}/5**")
                st.write(f"Potential catalyst indicators: **{row['catalyst_score']}/5**")
                st.markdown("**Main points**")
                for point in summarize_article(row["title"], row["summary"], max_points=3):
                    st.markdown(f"- {point}")
                st.caption("This is an extractive summary of the publisher-provided RSS excerpt. Open the original article for full context.")

if page=="Insiders":
    st.subheader("SEC insider transactions")
    st.caption("Tracks Form 4 and Form 4/A filings for the stock tickers in your watchlist. Filing date is not necessarily the exact trade date.")
    if not sec_email or "@" not in sec_email:
        st.warning("Enter a contact email in the sidebar to turn on SEC insider filing checks.")
    else:
        st.caption(insider_status)

    trades = collected_trades.copy()
    if trades.empty:
        st.info("No parsed Form 4 transactions have been collected yet. Check that your watchlist contains U.S.-listed companies and that the SEC contact email is set.")
    else:
        trades["shares"] = pd.to_numeric(trades["shares"], errors="coerce")
        trades["price_per_share"] = pd.to_numeric(trades["price_per_share"], errors="coerce")
        trades["total_value"] = pd.to_numeric(trades["total_value"], errors="coerce")

        st.markdown("### Insider purchase leaderboard")
        st.caption("Ranks companies with multiple distinct reporting owners making reported open-market purchases. This is a research filter, not a buy signal.")
        cutoff = (datetime.now(timezone.utc) - pd.Timedelta(days=30)).date().isoformat()
        recent_trades = trades[trades["filing_date"].astype(str) >= cutoff].copy()
        purchases = recent_trades[
            (recent_trades["transaction_code"].astype(str).str.upper() == "P") &
            (recent_trades["acquired_disposed"].astype(str).str.upper() == "A")
        ].copy()

        from insiders18 import purchase_context
        st.write("Purchase history by reporting owner")
        st.dataframe(purchase_context(trades), hide_index=True)
        st.caption("Regular spacing is a timing observation. Check the original filing for plan details. Amendments appear separately; aggregate counts exclude identified amendments.")
        purchases=purchases.loc[purchases.form_type.fillna("").ne("4/A")]
        if purchases.empty:
            st.info("No qualifying open-market insider purchases were found in the last 30 days for the current watchlist.")
        else:
            leaderboard = purchases.groupby(["ticker", "company"], dropna=False).agg(
                distinct_insiders=("owner_name", "nunique"),
                purchase_transactions=("trade_id", "count"),
                reported_shares=("shares", "sum"),
                reported_value=("total_value", "sum"),
                latest_filing=("filing_date", "max")
            ).reset_index()
            leaderboard = leaderboard.sort_values(
                ["distinct_insiders", "reported_value", "purchase_transactions"],
                ascending=[False, False, False]
            )
            display_leaderboard = leaderboard.copy()
            display_leaderboard["reported_value"] = display_leaderboard["reported_value"].map(
                lambda x: f"${x:,.0f}" if pd.notna(x) else "Not reported"
            )
            display_leaderboard["reported_shares"] = display_leaderboard["reported_shares"].map(
                lambda x: f"{x:,.0f}" if pd.notna(x) else "Not reported"
            )
            st.dataframe(display_leaderboard, use_container_width=True, hide_index=True)

            multi_buyer = leaderboard[leaderboard["distinct_insiders"] >= 2]
            if not multi_buyer.empty:
                st.markdown("**Multiple-insider purchase clusters**")
                for _, item in multi_buyer.iterrows():
                    st.write(
                        f"- **{item['ticker']}**: {int(item['distinct_insiders'])} distinct insiders, "
                        f"{int(item['purchase_transactions'])} reported purchase transactions; "
                        f"latest filing {item['latest_filing']}."
                    )

        st.markdown("### Recent filings and plain-language summaries")
        ticker_filter = st.multiselect("Filter tickers", sorted(trades["ticker"].dropna().unique().tolist()))
        type_filter = st.multiselect(
            "Transaction types",
            sorted(trades["transaction_label"].dropna().unique().tolist())
        )
        filtered_trades = trades.copy()
        if ticker_filter:
            filtered_trades = filtered_trades[filtered_trades["ticker"].isin(ticker_filter)]
        if type_filter:
            filtered_trades = filtered_trades[filtered_trades["transaction_label"].isin(type_filter)]

        for filing_url, filing_rows in filtered_trades.groupby("filing_url", sort=False):
            filing_records = filing_rows.to_dict("records")
            first = filing_records[0]
            with st.expander(f"{first['ticker']} · {first['owner_name']} · filed {first['filing_date']}"):
                st.write(summarize_insider_filing(filing_records))
                st.markdown(f"[Open original SEC filing]({filing_url})")
                for _, trade in filing_rows.iterrows():
                    st.caption(f"Trade date: {trade.get('trade_date') or 'Unavailable'} • Role: {trade['owner_title']}")
                    shares = f"{trade['shares']:,.0f}" if pd.notna(trade["shares"]) else "Not reported"
                    price = f"${trade['price_per_share']:,.2f}" if pd.notna(trade["price_per_share"]) else "Not reported"
                    value = f"${trade['total_value']:,.0f}" if pd.notna(trade["total_value"]) else "Not calculated"
                    st.write(
                        f"- {trade['transaction_label']}: {shares}; "
                        f"price/share {price}; estimated reported value {value}; "
                        f"ownership {trade['ownership_type']}."
                    )

        st.caption(
            "Only code P transactions marked acquired are included in the open-market purchase leaderboard. "
            "Awards, option exercises, gifts, conversions, and tax withholding are excluded. "
            "Reported transaction value is shares × reported price when available and may not equal total proceeds. "
            "Insider transactions can have many explanations and should not be interpreted alone."
        )



if page=="Trends":
    st.subheader("Trading analysis — educational market signals")
    st.caption("Historical observations, not personalized buy/sell recommendations or forecasts. Scores are transparent, unvalidated heuristics. Stocks and crypto use different inputs.")
    def classify(values):
        if any(pd.isna(v) for v in values):
            return "Insufficient data", None
        score = sum(1 if v > 0 else -1 if v < 0 else 0 for v in values)
        return ("Bullish trend" if score >= 2 else "Bearish trend" if score <= -2 else "Mixed trend"), score

    news = load_articles(conn, 250)
    def news_context(symbol):
        if news.empty:
            return 0, None
        dates = pd.to_datetime(news["published"], utc=True, errors="coerce")
        relevant = news[news["relevance"].fillna("").map(lambda x: symbol in x.split(", ")) &
                        (dates >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7))]
        return len(relevant), round(float(relevant["sentiment"].mean()), 2) if len(relevant) else None

    results = []
    for _, r in stocks.iterrows():
        p20, p50 = r["SMA20"], r["SMA50"]
        label, score = classify([r["Price"]-p20 if pd.notna(p20) else None,
                                 p20-p50 if pd.notna(p20) and pd.notna(p50) else None,
                                 r["20-session change %"], r["50-session change %"]])
        n, sentiment = news_context(r["Ticker"])
        results.append({"Asset":r["Ticker"], "Market":"Stock", "Trend":label,
                        "Trend score":score, "Medium-term change %":r["20-session change %"],
                        "Longer change %":r["50-session change %"], "Daily volatility %":r["Daily volatility %"],
                        "Relative volume":r["Relative volume"], "News count":n,
                        "News sentiment":sentiment, "Data date":r["Data date"],
                        "Evidence":f"Price {r['Price']:.2f}; SMA20 {p20}; SMA50 {p50}"})
    for _, r in crypto.iterrows():
        label, score = classify([r["7d change %"],r["30d change %"]])
        n, sentiment = news_context(r["Symbol"])
        results.append({"Asset":r["Symbol"], "Market":"Crypto", "Trend":label,
                        "Trend score":score, "Medium-term change %":r["7d change %"],
                        "Longer change %":r["30d change %"], "News count":n,
                        "News sentiment":sentiment, "Data date":r["Data date"],
                        "Evidence":"7-day and 30-day price direction; no historical volatility or moving averages available"})
    if not results:
        st.warning("No market data available for analysis.")
    else:
        frame = pd.DataFrame(results)
        market = st.selectbox("Asset class", ["Stock","Crypto"])
        view = frame[frame["Market"] == market].copy()
        trend = st.multiselect("Filter trend", ["Bullish trend","Mixed trend","Bearish trend","Insufficient data"])
        if trend:
            view = view[view["Trend"].isin(trend)]
        view = view.sort_values("Asset")
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.download_button("Export analysis CSV", view.to_csv(index=False), "market_analysis.csv", "text/csv")
        st.markdown("**How to interpret the data**")
        st.write("Stocks: one point per positive observation and minus one per negative observation: price vs SMA20, SMA20 vs SMA50, 20-session return, and 50-session return. Range −4 to +4. Crypto: 7-day and 30-day return directions, range −2 to +2. Missing inputs produce no score. News sentiment is a separate keyword measure, not part of the trend score.")
        st.write("High volatility, incomplete daily bars, stale quotes, and unusually high volume can distort signals. Positive historical trends can reverse. These rules have not been backtested.")

if page=="Documents":
    st.subheader("Document intelligence")
    st.caption("Automatic factual extraction from available source text; not an AI-written narrative. Filing downloads are capped per scan. Other sources use feed excerpts.")
    st.metric("Stored documents", doc_conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
    q=st.text_input("Search documents", key="doc_search")
    categories=st.multiselect("Document categories", sorted(docs.category.unique()))
    threshold=st.slider("Minimum research priority",0,100,0)
    view=docs[docs.score>=threshold]
    if categories: view=view[view.category.isin(categories)]
    if q:
        ids=pd.read_sql_query("SELECT id FROM documents WHERE instr(lower(title || ' ' || body),lower(?))>0",doc_conn,params=(q,)).id
        view=view[view.id.isin(ids)]
    st.download_button("Export matching document summaries",view.to_csv(index=False),"documents.csv")
    for _,r in view.sort_values(["score","seen"],ascending=False).head(40).iterrows():
        with st.expander(f"{r.score}/100 · {r.title}"):
            st.caption(f"{r.source} | {r.scope} | Published: {r.published} | Collected: {r.seen}")
            st.write(r.summary)
            st.link_button("Original source",r.url)
    st.subheader("Source health")
    st.dataframe(pd.read_sql_query("SELECT * FROM source_status",doc_conn),hide_index=True)
if page=="Search evidence":
    st.subheader("Free market Q&A")
    st.caption("Rule-based retrieval, not a language model. Answers use available scanner data only.")
    question=st.text_input("Ask about a company, event, volume, or insider activity",key="qa")
    if question:
        words=set(re.findall(r"[a-zA-Z0-9]+",question.lower()))
        stop=set("what which how why is are the a an of about today latest recent show me compare and for in has have with on".split())
        terms=words-stop
        if "volume" in words and not stocks.empty:
            st.dataframe(stocks.sort_values("Relative volume",ascending=False).head(15),hide_index=True)
        elif "insider" in words:
            st.dataframe(load_insider_trades(conn,30),hide_index=True)
        else:
            matched=docs.copy()
            matched["match"]=matched.apply(lambda r:sum(t in (r.title+" "+r.events+" "+r.summary).lower() for t in terms),axis=1)
            matched=matched[matched["match"]>0].sort_values(["match","score"],ascending=False).head(8)
            if matched.empty: st.info("No matching documents. Try a company name or event keyword.")
            for _,r in matched.iterrows():
                st.write(r.title); st.write(r.summary); st.link_button("Read source",r.url)
if page=="Company profile":
    st.subheader("Research alerts and company profiles")
    st.dataframe(docs[docs.score>=75].head(30)[["title","category","score","seen"]],hide_index=True)
    symbol=st.selectbox("Company profile",stock_symbols or ["AAPL"])
    name=STOCK_NAMES.get(symbol,symbol)
    st.dataframe(stocks[stocks.Ticker==symbol] if not stocks.empty else stocks,hide_index=True)
    st.dataframe(docs[docs.title.str.contains(name,case=False,regex=False)|docs.title.str.contains(r"\b"+re.escape(symbol)+r"\b",regex=True)].head(30),hide_index=True)
    st.subheader("Historical trend experiment")
    st.caption("Illustrative historical test, not a trading recommendation. Uses prior-day signals and adjusted daily closes; excludes fees and slippage.")
    if st.button("Run historical test"):
        try:
            close=yf.download(symbol,period="2y",auto_adjust=True,progress=False,timeout=15)["Close"].squeeze().dropna()
            signal=(close.rolling(20).mean()>close.rolling(50).mean()).shift(1).fillna(False).astype(int)
            returns=close.pct_change().fillna(0)
            curve=pd.DataFrame({"Trend exposure":(1+signal*returns).cumprod(),"Continuous exposure":(1+returns).cumprod()}).iloc[50:]
            if len(curve): st.line_chart(curve/curve.iloc[0])
            else: st.info("Not enough historical observations.")
        except Exception as exc: st.warning(str(exc))
    st.subheader("Catalyst calendar — selected company")
    if st.button("Load upcoming earnings dates"):
        try:
            calendar=yf.Ticker(symbol).calendar
            if calendar: st.write(calendar)
            else: st.info("No calendar data returned by provider.")
        except Exception as exc: st.warning(str(exc))
    st.caption("Alerts appear in this dashboard; external push notifications are not configured.")

if page=="Company profile": st.caption(
    "Limitations: Article summaries use publisher-provided RSS headlines/excerpts, not full article text; extraction may omit context. Insider activity is based on parsed SEC Form 4 filings for watchlist tickers and may omit some filings or transaction details. "
    "It does not verify claims, forecast prices, or execute trades. "
    "Use original sources and independent research. Not financial advice."
)

@st.cache_data(ttl=300, show_spinner=False)
def chart_history(ticker, period):
    frame = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False, timeout=15)
    return frame.dropna(subset=["Close"])

if page=="Price charts":
    st.subheader("Interactive market charts")
    st.caption("Historical daily prices from Yahoo Finance. Quotes may be delayed. Moving averages and fitted lines describe past prices, not future performance.")
    kind = st.radio("Market", ["Stocks", "Crypto"], horizontal=True, key="chart_kind")
    if kind == "Stocks":
        choices = stock_symbols or ["AAPL"]
    else:
        choices = sorted(set(COIN_SYMBOLS.get(c, "").upper()+"-USD" for c in coin_ids if COIN_SYMBOLS.get(c)))
        choices = choices or ["BTC-USD"]
    with st.form("chart_controls"):
        ticker = st.selectbox("Asset", choices)
        period = st.selectbox("History", ["1mo","3mo","6mo","1y","2y","5y"], index=3)
        style = st.radio("Chart type", ["Candlestick","Line"], horizontal=True)
        overlays = st.multiselect("Overlays", ["20-day SMA","50-day SMA","200-day SMA","20-day EMA","Linear trend","Bollinger Bands","Rolling VWAP (20)","Support/resistance (20)","Fibonacci levels"], default=["20-day SMA","50-day SMA"])
        show_volume = st.checkbox("Show volume", value=True)
        st.form_submit_button("Update chart")
    try:
        h = chart_history(ticker, period)
        if h.empty:
            st.warning("No history returned for this symbol. Some crypto symbols are not supported by Yahoo Finance.")
        else:
            fig = make_subplots(rows=2 if show_volume else 1, cols=1, shared_xaxes=True,
                                row_heights=[0.75,0.25] if show_volume else [1], vertical_spacing=0.04)
            if style == "Candlestick":
                fig.add_trace(go.Candlestick(x=h.index,open=h.Open,high=h.High,low=h.Low,close=h.Close,name=ticker),row=1,col=1)
            else:
                fig.add_trace(go.Scatter(x=h.index,y=h.Close,name=ticker,mode="lines"),row=1,col=1)
            for n in [20,50,200]:
                if f"{n}-day SMA" in overlays:
                    fig.add_trace(go.Scatter(x=h.index,y=h.Close.rolling(n).mean(),name=f"SMA {n}"),row=1,col=1)
                    if len(h)<n: st.caption(f"Choose a longer history to display SMA {n}.")
            if "20-day EMA" in overlays:
                fig.add_trace(go.Scatter(x=h.index,y=h.Close.ewm(span=20,adjust=False,min_periods=20).mean(),name="EMA 20"),row=1,col=1)
            if "Linear trend" in overlays and len(h)>1:
                x=pd.Series(range(len(h)),dtype=float)
                y=pd.Series(h.Close.to_numpy(),dtype=float)
                slope=x.cov(y)/x.var()
                fit=y.mean()+slope*(x-x.mean())
                fig.add_trace(go.Scatter(x=h.index,y=fit,name="Historical linear fit",line=dict(dash="dash")),row=1,col=1)
            if "Bollinger Bands" in overlays:
                mid=h.Close.rolling(20).mean(); sd=h.Close.rolling(20).std()
                for label,series in [("Upper band",mid+2*sd),("Lower band",mid-2*sd)]:
                    fig.add_trace(go.Scatter(x=h.index,y=series,name=label),row=1,col=1)
            if "Rolling VWAP (20)" in overlays:
                typical=(h.High+h.Low+h.Close)/3
                vwap=(typical*h.Volume).rolling(20).sum()/h.Volume.rolling(20).sum().replace(0,float("nan"))
                fig.add_trace(go.Scatter(x=h.index,y=vwap,name="Daily-bar rolling VWAP approximation"),row=1,col=1)
            if "Support/resistance (20)" in overlays:
                for label,series in [("Prior 20-bar high",h.High.shift().rolling(20).max()),("Prior 20-bar low",h.Low.shift().rolling(20).min())]:
                    fig.add_trace(go.Scatter(x=h.index,y=series,name=label),row=1,col=1)
            if "Fibonacci levels" in overlays:
                low,high=h.Low.min(),h.High.max()
                for ratio in [.236,.382,.5,.618,.786]:
                    fig.add_hline(y=high-ratio*(high-low),annotation_text=f"{ratio:.1%}",row=1,col=1)
            if show_volume:
                fig.add_trace(go.Bar(x=h.index,y=h.Volume,name="Volume"),row=2,col=1)
            fig.update_layout(height=650,hovermode="x unified",dragmode="pan",xaxis_rangeslider_visible=False,legend=dict(orientation="h"))
            fig.update_xaxes(rangeslider_visible=False)
            st.plotly_chart(fig,use_container_width=True,config={"scrollZoom":True,"displaylogo":False,"modeBarButtonsToAdd":["drawline","eraseshape"]})
            st.caption("Zoom, pan, hover, or use the toolbar to draw and erase your own trend lines. Drawings are not saved between refreshes.")
            delta=h.Close.diff()
            gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
            loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
            rsi=100-100/(1+gain/loss.replace(0,float("nan")))
            rsi=rsi.mask((loss==0)&(gain>0),100).mask((loss==0)&(gain==0),50)
            macd=h.Close.ewm(span=12,adjust=False).mean()-h.Close.ewm(span=26,adjust=False).mean()
            tr=pd.concat([h.High-h.Low,(h.High-h.Close.shift()).abs(),(h.Low-h.Close.shift()).abs()],axis=1).max(axis=1)
            st.write("RSI (14)"); st.line_chart(rsi)
            st.write("MACD (12,26,9)"); st.line_chart(pd.DataFrame({"MACD":macd,"Signal":macd.ewm(span=9,adjust=False).mean()}))
            st.write("ATR (14)"); st.line_chart(tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean())
            if st.checkbox("Compare relative performance",key="relative_chart"):
                benchmark=chart_history("SPY" if kind=="Stocks" else "BTC-USD",period)
                pair=pd.concat([h.Close.rename(ticker),benchmark.Close.rename("Benchmark")],axis=1,join="inner").dropna()
                if not pair.empty: st.line_chart(pair/pair.iloc[0]*100)
            st.download_button("Download historical prices",h.to_csv(),f"{ticker}_history.csv","text/csv")
    except Exception as exc:
        st.warning(f"Chart data unavailable: {exc}")

if page=="Company evidence":
    st.subheader("Company research and document evidence")
    symbol6=st.selectbox("Research company",stock_symbols or ["NVDA"],key="research6")
    name6=STOCK_NAMES.get(symbol6,symbol6)
    all_docs=pd.read_sql_query("SELECT * FROM documents ORDER BY seen DESC LIMIT 5000",doc_conn)
    matches=all_docs[all_docs.title.str.contains(r"\b"+re.escape(symbol6)+r"\b",regex=True,na=False)|all_docs.title.str.contains(name6,case=False,regex=False,na=False)]
    st.caption("Company matching is title-based and may miss relevant documents or include ambiguous names.")
    report=[f"# {symbol6} — research notes",f"Collected: {now_utc()}","## Document evidence"]
    for _,r in matches.head(20).iterrows():
        with st.expander(r.title):
            st.caption(f"{r.scope} | {r.source} | {r.published}")
            st.write(r.summary)
            st.link_button("Original document",r.url)
            if st.checkbox("Show collected text",key="body6"+r.id): st.text(r.body[:50000])
        report.append(f"### {r.title}\n{r.summary}\nSource: {r.url}\n")
    st.subheader("Compare collected filings")
    filings=matches[matches.category.isin(["SEC 10-K","SEC 10-Q","SEC 8-K"]) & matches.scope.str.contains("filing",case=False,na=False)]
    if len(filings)>=2:
        ids=filings.id.tolist()
        labels=dict(zip(filings.id,filings.title+" | "+filings.published))
        a=st.selectbox("Earlier filing",ids,index=1,format_func=lambda x:labels[x])
        z=st.selectbox("Later filing",ids,format_func=lambda x:labels[x])
        if a!=z:
            import difflib
            old=filings.loc[filings.id==a,"body"].iloc[0]
            new=filings.loc[filings.id==z,"body"].iloc[0]
            chunks=lambda t:[x.strip() for x in re.split(r"(?<=[.!?])\s+",t) if len(x.strip())>40][:1500]
            delta=list(difflib.unified_diff(chunks(old),chunks(new),n=0))
            st.caption("Text differences only; not verified financial changes or contradictions.")
            st.code("\n".join(delta[:100]) or "No differences detected in compared text.")
    else: st.info("Collect two matching filings to compare them.")
    st.subheader("Insider research")
    trades=pd.read_sql_query("SELECT * FROM insider_trades WHERE ticker=? ORDER BY filing_date DESC",conn,params=(symbol6,))
    if not trades.empty:
        buys=trades[(trades.transaction_code=="P")&(trades.acquired_disposed=="A")].copy()
        buys["date"]=pd.to_datetime(buys.filing_date,errors="coerce")
        recent=buys[buys.date>=pd.Timestamp.now().normalize()-pd.Timedelta(days=30)]
        st.metric("Distinct purchasing insiders in last 30 days (filing dates)",recent.owner_name.nunique())
        st.dataframe(trades,hide_index=True)
        st.write("Earliest observed purchase per owner (not necessarily first-ever)")
        st.dataframe(buys.sort_values("date").drop_duplicates("owner_name"),hide_index=True)
        report.append("## Insider filings\\n"+trades.head(20).to_csv(index=False))
    st.download_button("Export Obsidian Markdown","\n\n".join(report),f"{symbol6}-research.md","text/markdown")
    st.subheader("Historical event study")
    st.caption("Uses first observed collection dates, not assumed publication times. Measures subsequent adjusted close returns versus SPY. Small samples, overlapping events and selection bias limit conclusions.")
    if st.button("Measure historical document events"):
        try:
            prices=yf.Ticker(symbol6).history(period="2y",auto_adjust=True).Close
            bench=yf.Ticker("SPY").history(period="2y",auto_adjust=True).Close
            prices.index=prices.index.tz_localize(None).normalize()
            bench.index=bench.index.tz_localize(None).normalize()
            pair=pd.concat([prices.rename("Asset"),bench.rename("Benchmark")],axis=1,join="inner").dropna()
            results=[]
            for _,r in matches.head(100).iterrows():
                day=pd.to_datetime(r.seen,utc=True,errors="coerce")
                if pd.isna(day): continue
                i=pair.index.searchsorted(day.tz_convert(None).normalize(),side="right")
                for horizon in [1,7,30,90]:
                    if i+horizon>=len(pair): continue
                    ret=(pair.iloc[i+horizon]/pair.iloc[i]-1)*100
                    results.append({"Document":r.title,"Trading sessions":horizon,"Asset return %":ret.Asset,"Benchmark return %":ret.Benchmark,"Difference pp":ret.Asset-ret.Benchmark})
            if results: st.dataframe(pd.DataFrame(results),hide_index=True)
            else: st.info("Not enough elapsed history after collected events yet.")
        except Exception as exc: st.warning(str(exc))

if page=="Declines":
    declines.render(broad)

if page=="Virtual portfolios":
    import paper
    paper.render(broad, docs, load_insider_trades(conn,5000))

import intelligence
if page=="Unusual activity":
    intelligence.render(broad,docs,load_insider_trades(conn,5000))
if page=="Historical signals":
    st.subheader('Historical signal evaluation')
    test_symbol=st.selectbox('Historical test symbol',stock_symbols or ['SPY'],key='test11')
    st.caption('Fixed rules; chronological development and holdout segments, 21-session gap before holdout. Forward returns overlap and exclude costs. No automatic fitting or prediction.')
    if st.button('Evaluate historical signals'):
        try:
            h=chart_history(test_symbol,'5y'); st.dataframe(intelligence.historical(h.Close),hide_index=True)
        except Exception as exc: st.warning(str(exc))
if page=="System health":
    st.subheader('System health')
    state=st.session_state.get('decline_state',{})
    st.write({k:v for k,v in state.items() if k!='rows'})
    gate=declines.crypto_gate()
    st.metric('Crypto cooldown seconds',max(0,int(gate['until']-time.time())))
    if not broad.empty:
        health=broad[['Asset','Market','Checked','Data date']].copy()
        health['Scan age minutes']=(pd.Timestamp.now(tz='UTC')-pd.to_datetime(health.Checked,utc=True,errors='coerce')).dt.total_seconds()/60
        st.dataframe(health,hide_index=True)
    st.dataframe(pd.read_sql_query('SELECT * FROM source_status',doc_conn),hide_index=True)


import portfolio, research14
if page=="My portfolio":
    try:
        portfolio.render(docs, load_articles(conn, 1000))
    except Exception:
        import logging
        logging.exception("Portfolio tab failed")
        st.error("Portfolio temporarily unavailable. Other tabs remain accessible.")
if page=="Asset research":
    try:
        research14.render(broad, docs, load_insider_trades(conn, 5000))
    except Exception:
        import logging
        logging.exception("Research tab failed")
        st.error("Research temporarily unavailable. Other tabs remain accessible.")

import claude_ai
if page=="Claude research":
    try:
        claude_ai.render(docs)
    except Exception:
        import logging
        logging.exception("Claude tab failed")
        st.error("Claude dashboard temporarily unavailable. Check app logs.")

import sources17, risk17
if page=="Source lookup":
    sources17.render(sec_email)
if page=="High-risk lab":
    risk17.render(broad)
if page=="Ask about trades":
    st.header("Ask about trades")
    question = st.text_area("Trading question", placeholder="How does a limit order work when a stock gaps down?", max_chars=1500)
    if question.strip():
        claude_ai.panel("Answer my question",question,"General educational question. Explain concepts with a hypothetical example where appropriate. No current quotes are supplied.","general_trade_"+hashlib.sha256(question.encode()).hexdigest()[:16])
# Release connections after rendering.
doc_conn.close()
conn.close()
