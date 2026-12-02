"""Forward observations using the session scanner's own quotes."""
from functools import lru_cache
import numpy as np
import pandas as pd
import pandas_market_calendars as calendars
import streamlit as st
from opportunities import shortlist

KEYS=["Market","Asset","Recorded UTC"]
BASE=KEYS+["Quote date","Entry","Benchmark","Benchmark entry","Reason"]
HORIZONS=["First","Second"]
COLUMNS=BASE+[h+" "+k for h in HORIZONS for k in ["due","return %","benchmark %","excess pp"]]


@lru_cache(maxsize=160)
def targets(day,market):
    date=pd.Timestamp(day)
    if market=="Crypto":
        return [(date+pd.Timedelta(days=n)).date().isoformat() for n in [7,30]]
    days=calendars.get_calendar("NYSE").valid_days(date+pd.Timedelta(days=1),date+pd.Timedelta(days=50))
    return [days[n-1].date().isoformat() for n in [5,20]]


def observe(frame,now):
    log=st.session_state.setdefault("signal_log",[])
    previous=st.session_state.setdefault("signal_stages",{})
    boards={}
    if frame.empty: return boards
    for market,benchmark in [("Stock","SPY"),("Crypto","bitcoin")]:
        board=shortlist(frame,market,now)
        boards[market]=board
        if not board.empty:
            st.session_state.setdefault("priority_candidates",{})[market]=board.loc[board.Stage.eq("Review now"),"Asset"].head(3).tolist()
        ref=frame.loc[frame.Asset.eq(benchmark)&frame.Market.eq(market)]
        if board.empty or ref.empty: continue
        anchor=ref.iloc[-1]
        if not (pd.notna(anchor.Price) and anchor.Price>0): continue
        refday=pd.to_datetime(anchor["Data date"],utc=True,errors="coerce")
        if pd.isna(refday): continue
        refday=refday.date().isoformat()
        ranked=board.set_index("Asset")
        for record in log:
            if record["Market"]!=market or record["Asset"] not in ranked.index: continue
            item=ranked.loc[record["Asset"]]
            if pd.isna(item["Quote date"]) or str(item["Quote date"].date())!=refday or not item.Price>0: continue
            for h in HORIZONS:
                if record[h+" due"]!=refday or pd.notna(record.get(h+" return %")): continue
                a=100*(item.Price/record["Entry"]-1)
                b=100*(anchor.Price/record["Benchmark entry"]-1)
                record.update({h+" return %":a,h+" benchmark %":b,h+" excess pp":a-b})
        for item in board.to_dict("records"):
            key=(market,item["Asset"])
            if item["Stage"]=="Check data": continue
            entering=item["Stage"]=="Review now" and previous.get(key)!="Review now"
            previous[key]=item["Stage"]
            if entering:
                first,second=targets(now.tz_convert("America/New_York").date() if market=="Stock" else now.date(),market)
                log.append(dict(zip(BASE,[market,item["Asset"],now.isoformat(),refday,item["Price"],benchmark,float(anchor.Price),f'Week {item["7d %"]:+.2f}%, month {item["30d %"]:+.2f}%, benchmark lead {item["vs benchmark (pp)"]:+.2f} pp']),**{"First due":first,"Second due":second}))
    return boards


def restore(raw):
    df=pd.read_csv(raw)
    if set(COLUMNS)-set(df.columns): raise ValueError("Missing ledger columns.")
    df=df[COLUMNS].copy()
    if not df.Market.isin(["Stock","Crypto"]).all() or df.Asset.isna().any(): raise ValueError("Invalid asset or market.")
    for col in ["Entry","Benchmark entry"]:
        df[col]=pd.to_numeric(df[col])
        if not (np.isfinite(df[col]) & df[col].gt(0)).all(): raise ValueError("Invalid entry price.")
    pd.to_datetime(df["Recorded UTC"],utc=True)
    for col in ["Quote date","First due","Second due"]: df[col]=pd.to_datetime(df[col],errors="raise").dt.strftime("%Y-%m-%d")
    for col in [c for c in COLUMNS if c.endswith(("%","pp"))]:
        df[col]=pd.to_numeric(df[col])
    return df


def render():
    st.header("Forward signal tracker")
    st.write("Entry uses the observed quote when an asset first qualifies. Follow-ups compare the first observed quote on each due date with its same-date benchmark. Stocks use 5 and 20 NYSE sessions; crypto uses 7 and 30 calendar days. A missed observation stays blank.")
    df=pd.DataFrame(st.session_state.get("signal_log",[])).reindex(columns=COLUMNS)
    st.dataframe(df.iloc[::-1],hide_index=True)
    st.download_button("Export signal history",df.to_csv(index=False),"signals.csv")
    upload=st.file_uploader("Restore signal history",type="csv")
    if upload and st.button("Merge signal history"):
        try: imported=restore(upload)
        except (ValueError,TypeError,OverflowError): st.error("Use a CSV exported from this tracker."); return
        merged=pd.concat([df,imported],ignore_index=True).groupby(KEYS,as_index=False,sort=False).first()
        st.session_state["signal_log"]=merged.to_dict("records")
        st.rerun()
