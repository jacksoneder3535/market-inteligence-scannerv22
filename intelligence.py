"""Transparent evidence and retrospective experiments."""
import pandas as pd
import streamlit as st
import re

def evidence(row,docs,trades):
    symbol=str(row['Asset']); stock=row['Market']=='Stock'
    pattern=r'\b'+re.escape(symbol)+r'\b'
    hits=docs[docs.title.str.contains(pattern,regex=True,na=False)] if stock and not docs.empty else docs.iloc[:0]
    buys=trades[(trades.ticker==symbol)&(trades.transaction_code=='P')&(trades.acquired_disposed=='A')] if stock and not trades.empty else trades.iloc[:0]
    if not buys.empty: buys=buys[pd.to_datetime(buys.filing_date,utc=True,errors='coerce')>=pd.Timestamp.now(tz='UTC')-pd.Timedelta(days=30)]
    owners=buys.owner_name.nunique() if not buys.empty else 0
    return hits,buys,owners

def unusual(frame):
    out=[]
    for r in frame.to_dict('records'):
        flags=[]
        for key,threshold,label in [('1d %',5,'Large daily move'),('Relative volume',2,'High relative volume'),('Daily volatility %',5,'Elevated daily volatility'),('Gap %',4,'Opening gap'),('Relative daily %',4,'Benchmark divergence')]:
            v=r.get(key)
            if pd.notna(v) and abs(v)>=threshold: flags.append(f'{label}: {v:.2f}')
        if flags: out.append({'Asset':r['Asset'],'Market':r['Market'],'Evidence':'; '.join(flags),'Data date':r['Data date']})
    return pd.DataFrame(out)

def render(frame,docs,trades):
    st.subheader('Unusual activity and evidence')
    st.dataframe(unusual(frame),hide_index=True)
    if not trades.empty:
        st.write('Reported purchase clusters (last 30 days)')
        t=trades[(trades.transaction_code=='P')&(trades.acquired_disposed=='A')&(pd.to_datetime(trades.filing_date,utc=True,errors='coerce')>=pd.Timestamp.now(tz='UTC')-pd.Timedelta(days=30))]
        st.dataframe(t.groupby('ticker').owner_name.nunique().rename('Distinct owners').reset_index().query('`Distinct owners` >= 2'),hide_index=True)
    if frame.empty:return
    idx=st.selectbox('Evidence report asset',list(range(len(frame))),format_func=lambda i:f"{frame.iloc[i]['Market']} | {frame.iloc[i]['Asset']}")
    r=frame.iloc[idx]; hits,buys,n=evidence(r,docs,trades)
    st.write('Price evidence',r.dropna().to_dict()); st.write(f'Distinct purchasing insiders: {n} (collected filings only)')
    for _,h in hits.head(8).iterrows():
        st.write(h.title); st.caption(f'{h.source} | {h.scope} | {h.seen}'); st.write(h.summary); st.link_button('Source',h.url)
    st.caption('Missing matches are not evidence of absence. Ticker matches may be ambiguous. Positive and negative price changes are descriptive, not forecasts. News claims and financial health require independent verification.')

def historical(close):
    c=close.dropna(); daily=c.pct_change(); weekly=c.pct_change(5); monthly=c.pct_change(21); forward=c.shift(-21)/c-1
    signals={'Recovery':(monthly<=-.1)&(weekly>0)&(daily>0),'Momentum':weekly.between(.00001,.15)&monthly.between(.00001,.30),'Large decline':monthly<=-.15}
    split=int(len(c)*.65); out=[]
    for name,mask in signals.items():
        for label,segment in [('Development',slice(0,max(0,split-21))),('Holdout',slice(split,None))]:
            v=forward.iloc[segment][mask.iloc[segment]].dropna(); out.append({'Signal':name,'Period':label,'Observations':len(v),'Positive %':100*(v>0).mean() if len(v) else None,'Mean forward %':100*v.mean() if len(v) else None})
    return pd.DataFrame(out)
