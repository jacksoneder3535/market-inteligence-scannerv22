import re
import pandas as pd
import streamlit as st
from catalysts import events


def relevant(row,docs,articles):
    name=row.get("Coin name") if row["Market"]=="Crypto" else row["Asset"]
    name=str(name or row["Asset"])
    pattern=r"(?<!\w)"+re.escape(name)+r"(?!\w)"
    hits=docs.loc[docs.title.str.contains(pattern,case=row["Market"]=="Stock",na=False)].copy()
    news=articles.loc[articles.title.str.contains(pattern,case=row["Market"]=="Stock",na=False)].rename(columns={"link":"url"})
    combined=pd.concat([hits,news]).reindex(columns=["title","published","summary","url","source"])
    combined["date"]=pd.to_datetime(combined.published,utc=True,errors="coerce",format="mixed")
    now=pd.Timestamp.now(tz="UTC")
    return combined[combined.date.between(now-pd.Timedelta(days=30),now)].sort_values("date",ascending=False).drop_duplicates("title")


def render(boards,docs,trades,news):
    st.header("Daily research shortlist")
    st.caption("Up to three per market. Candidates must pass the momentum screen and have a recent matching article, disclosure, or additional activity in trading volume. Selection compares the best 30 momentum candidates per market.")
    prior=st.session_state.get("change_baselines",(None,None,None))[1]
    calendar=events()
    leaders={}
    for market in ["Stock","Crypto"]:
        st.subheader("Stocks" if market=="Stock" else "Crypto")
        board=boards.get(market,pd.DataFrame())
        selected=[]
        if not board.empty:
            for row in board.loc[board.Stage.eq("Review now")].head(30).to_dict("records"):
                hits=relevant(row,docs,news)
                buys=trades[(trades.ticker==row["Asset"])&(trades.transaction_code=="P")&(trades.acquired_disposed=="A")&(trades.filing_date>=str((pd.Timestamp.now()-pd.Timedelta(days=30)).date()))] if market=="Stock" else trades.iloc[:0]
                volume=row.get("Relative volume",0)
                extra=int(not hits.empty)+int(not buys.empty)+int(pd.notna(volume) and volume>=1.5)
                if extra: selected.append((extra,row,hits,buys))
        selected.sort(key=lambda item:(item[0],item[1]["vs benchmark (pp)"]),reverse=True)
        leaders[market]=[x[1]["Asset"] for x in selected[:3]]
        if not selected: st.info("No candidates with enough supporting observations in this scan.")
        for _,r,hits,buys in selected[:3]:
            with st.container(border=True):
                st.markdown(f'### {r["Asset"]}'); st.caption(f'Quote {r["Quote date"]:%Y-%m-%d} · {r["Quote age (days)"]} calendar days old')
                old=prior[0].get((market,r["Asset"])) if prior else None
                if old and old[1]>0: st.write(f'Price change since previous scan: {100*(r["Price"]/old[1]-1):+.2f}%.')
                else: st.caption("First available comparison baseline for this candidate.")
                st.write(f'Monthly return {r["30d %"]:+.1f}%, leading its benchmark by {r["vs benchmark (pp)"]:.1f} points. Weekly return {r["7d %"]:+.1f}%.')
                if not buys.empty: st.write(f"Supporting evidence: {buys.owner_name.nunique()} purchasing owners in collected filings."); st.link_button("Read purchase filing",buys.iloc[0].filing_url)
                elif not hits.empty: st.write("Related coverage: "+hits.iloc[0].title); st.markdown(f'[Read original]({hits.iloc[0].url})')
                else: st.write(f'Volume is {r["Relative volume"]:.1f}× its recent average.')
                risk=hits[hits.title.str.contains("decline|loss|lawsuit|cut|hack|investigation|recall",case=False,na=False)]
                if not risk.empty: st.write("Counterpoint: "+risk.iloc[0].title); st.markdown(f'[Read source]({risk.iloc[0].url})')
                elif r.get("1d %",0)<0: st.write(f'Counterpoint: the latest daily move was {r["1d %"]:.1f}%.')
                else: st.write("Counterpoint: the price and volume evidence alone cannot establish whether the asset is fairly valued.")
                upcoming=calendar[calendar.Asset.isin([r["Asset"],"Market-wide"])]
                if upcoming.empty: st.caption("Next check: next daily quote. No upcoming matching calendar event loaded.")
                else:
                    e=upcoming.iloc[0]; st.markdown(f'Next event: [{e.Event}]({e.Source}) · {e.Date} · {e.Status}')
    st.session_state["priority_candidates"]=leaders
