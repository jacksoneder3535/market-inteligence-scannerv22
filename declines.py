"""Broad market decline screening. Public sources, rotating batches."""
import time
import threading
from email.utils import parsedate_to_datetime
import requests
import pandas as pd
import streamlit as st
import yfinance as yf

@st.cache_data(ttl=86400,show_spinner=False)
def universe():
    symbols=set()
    for file in ("nasdaqlisted.txt","otherlisted.txt"):
        r=requests.get("https://www.nasdaqtrader.com/dynamic/SymDir/"+file,timeout=20)
        r.raise_for_status()
        from io import StringIO
        f=pd.read_csv(StringIO(r.text),sep="|")
        col="Symbol" if file=="nasdaqlisted.txt" else "ACT Symbol"
        f=f[f["Test Issue"]=="N"]
        # Include listed ETFs in the rotating US universe.
        symbols.update(str(x).replace(".","-") for x in f[col].dropna() if str(x).isalnum() or "." in str(x))
    return sorted(symbols)

@st.cache_data(ttl=900,show_spinner=False)
def stock_batch(symbols):
    data=yf.download(symbols,period="6mo",interval="1d",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=12)
    rows=[]
    for ticker in symbols:
        try:
            h=data[ticker] if isinstance(data.columns,pd.MultiIndex) else data
            c=h.Close.dropna()
            if len(c)<2: continue
            row={"Asset":ticker,"Name":ticker,"Market":"Stock","Price":float(c.iloc[-1]),"Data date":str(c.index[-1]),"Checked":pd.Timestamp.now(tz="UTC").isoformat()}
            for days,n in [(1,1),(7,5),(30,21),(90,63)]:
                row[f"{days}d %"]=float((c.iloc[-1]/c.iloc[-n-1]-1)*100) if len(c)>n and c.iloc[-n-1]>0 else None
            v=h.Volume.dropna(); prior=v.iloc[-21:-1].mean()
            row.update({"SMA20":c.tail(20).mean() if len(c)>=20 else None,"SMA50":c.tail(50).mean() if len(c)>=50 else None,"50-session change %":(c.iloc[-1]/c.iloc[-51]-1)*100 if len(c)>50 else None,"Latest volume":v.iloc[-1] if len(v) else None,"Relative volume":v.iloc[-1]/prior if len(v)>20 and prior>0 else None,"Gap %":(h.Open.dropna().iloc[-1]/c.iloc[-2]-1)*100,"Daily volatility %":c.pct_change().tail(20).std()*100})
            rows.append(row)
        except (KeyError,IndexError,TypeError,ValueError): continue
    return rows

@st.cache_resource
def crypto_gate():
    return {"lock": threading.Lock(), "until": 0, "failures": 0, "pages": {}}

class CryptoCooldown(Exception):
    pass

def crypto_batch(page):
    gate=crypto_gate()
    with gate["lock"]:
        now=time.time()
        cached=gate["pages"].get(page)
        if cached and now-cached[0]<900:
            return cached[1]
        if now<gate["until"]:
            raise CryptoCooldown(f"Crypto provider cooling down; retry in {int(gate['until']-now)+1}s. Previous data retained.")
        try:
            rows=_request_crypto(page)
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code!=429: raise
            gate["failures"]+=1
            delay=min(3600,300*2**min(gate["failures"]-1,4))
            retry=exc.response.headers.get("Retry-After", "")
            try: delay=max(delay,float(retry))
            except ValueError:
                try: delay=max(delay,parsedate_to_datetime(retry).timestamp()-time.time())
                except (ValueError,TypeError,OverflowError): pass
            gate["until"]=time.time()+delay
            raise CryptoCooldown(f"CoinGecko rate limit; paused for {int(delay)}s. Previous data retained.") from None
        gate["failures"]=0
        gate["until"]=time.time()+60
        gate["pages"][page]=(time.time(),rows)
        return rows

def _request_crypto(page):
    params={"vs_currency":"usd","order":"market_cap_desc","per_page":250,"price_change_percentage":"24h,7d,30d,90d"}
    if isinstance(page,tuple): params["ids"]=",".join(page)
    else: params["page"]=page
    r=requests.get("https://api.coingecko.com/api/v3/coins/markets",params=params,timeout=20)
    r.raise_for_status()
    rows=[]
    for c in r.json():
        row={"Asset":c["id"],"Name":c["name"]+" ("+c["symbol"].upper()+")","Market":"Crypto","Price":c.get("current_price"),"Data date":c.get("last_updated"),"Checked":pd.Timestamp.now(tz="UTC").isoformat()}
        for days,key in [(1,"24h"),(7,"7d"),(30,"30d"),(90,"90d")]:
            row[f"{days}d %"]=c.get(f"price_change_percentage_{key}_in_currency")
        row.update({"Symbol":c["symbol"].upper(),"Coin name":c["name"],"Market cap":c.get("market_cap"),"24h volume":c.get("total_volume")})
        rows.append(row)
    return rows

def scan(priority=(),watch=(),coins=()):
    st.subheader("Shared market coverage")
    st.caption("US exchange-listed securities and up to 10,000 crypto assets by market cap. Stocks use daily adjusted closes (1/5/21/63 trading sessions); crypto uses calendar-day returns. Not live intraday alerts.")
    enabled=st.checkbox("Enable rotating broad-market scans",value=True,key="decline_enable")
    batch=st.selectbox("Stocks per scan",[50,100,200,300],index=1,key="decline_batch")
    state=st.session_state.setdefault("decline_state",{"cursor":0,"page":1,"rows":{},"last":0,"status":""})
    manual=st.button("Scan next batch",key="decline_manual")
    if manual or (enabled and time.time()-state["last"]>=300):
        state["last"]=time.time()
        errors=[]
        with st.spinner("Checking next stock and crypto batches..."):
            try:
                symbols=universe()
                if not symbols: raise ValueError("Empty stock universe")
                start=state["cursor"]%len(symbols)
                selected=[symbols[(start+i)%len(symbols)] for i in range(min(batch,len(symbols)))]
                leaders=st.session_state.get("priority_candidates",{}).get("Stock",[])
                watch_offset=state.get("watch_offset",0)
                rotating=[watch[(watch_offset+i)%len(watch)] for i in range(min(15,len(watch)))]
                urgent=list(dict.fromkeys(["SPY"]+leaders+list(priority)+rotating))
                state["watch_offset"]=watch_offset+len(rotating)
                selected=list(dict.fromkeys(urgent+selected))
                rows=stock_batch(selected)
                for row in rows: state["rows"][("Stock",row["Asset"])]=row
                state["cursor"]=(start+batch)%len(symbols)
                if len(rows)<len(selected): errors.append(f"Stock coverage: {len(rows)}/{len(selected)} symbols available; missing symbols skipped for this pass.")
                state["universe_size"]=len(symbols)
            except Exception as exc: errors.append("Stock scan: "+str(exc))
            try:
                priority_scan=state.get("priority_crypto",True)
                leaders=st.session_state.get("priority_candidates",{}).get("Crypto",[])
                coin_offset=state.get("coin_offset",0)
                rotation=[coins[(coin_offset+i)%len(coins)] for i in range(min(50,len(coins)))]
                ids=tuple(dict.fromkeys(["bitcoin"]+leaders+rotation))
                rows=crypto_batch(ids if priority_scan else state["page"])
                for row in rows: state["rows"][("Crypto",row["Asset"])]=row
                if priority_scan: state["coin_offset"]=coin_offset+len(rotation)
                else: state["page"]=state["page"]%40+1 if rows else 1
                state["priority_crypto"]=not priority_scan
            except Exception as exc: errors.append("Crypto scan: "+str(exc))
        state["status"]="; ".join(errors) or "Batch completed."
    st.write(state["status"])
    frame=pd.DataFrame(list(state["rows"].values()))
    if not frame.empty:
        spy=frame[(frame.Market=='Stock')&(frame.Asset=='SPY')]
        stamps=pd.to_datetime(frame["Data date"],utc=True,errors="coerce",format="mixed")
        frame["Quote age (days)"]=(pd.Timestamp.now(tz="UTC").floor("D")-stamps.dt.floor("D")).dt.days
        if not spy.empty:
            frame['Relative daily %']=frame['1d %']-spy.iloc[0]['1d %']
            frame.loc[frame.Market!='Stock','Relative daily %']=None
    return frame

def render(frame):
    st.subheader("Market decline scanner")
    if frame.empty:
        st.info("Enable scanning or scan the next batch to populate results.")
        return
    state=st.session_state["decline_state"]
    a,b,c=st.columns(3)
    a.metric("Stock universe",state.get("universe_size","Unknown"))
    b.metric("Stocks with data",int((frame.Market=="Stock").sum()))
    c.metric("Crypto with data",int((frame.Market=="Crypto").sum()))
    st.caption("Coverage accumulates in this browser session; restarting or disconnecting can reset results. Older batches may be stale. No new permanent database.")
    market=st.selectbox("Asset class",["All","Stock","Crypto"],key="decline_market")
    window=st.selectbox("Decline period",[1,7,30,90],format_func=lambda n:f"{n} days",key="decline_window")
    cutoff=st.slider("Minimum decline (%)",1,90,{1:5,7:10,30:15,90:25}[window],key=f"decline_cutoff{window}")
    view=frame.copy()
    if market!="All": view=view[view.Market==market]
    col=f"{window}d %"
    view[col]=pd.to_numeric(view[col],errors="coerce")
    view=view[view[col]<=-cutoff].sort_values(col)
    st.metric("Matching declines",len(view))
    st.dataframe(view,use_container_width=True,hide_index=True)
    st.download_button("Export decline results",view.to_csv(index=False),"declines.csv","text/csv")
    if not view.empty:
        st.bar_chart(view.head(20).set_index("Name")[col])
    st.caption("Research next: verify the quote and date, check earnings or official disclosures, compare with sector/market performance, and consider liquidity, splits and missing data. A decline alone does not establish value or predict recovery.")
