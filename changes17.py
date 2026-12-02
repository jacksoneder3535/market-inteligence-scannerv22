"""Session-local comparison of completed scan data."""
import pandas as pd
import streamlit as st


def observe(frame, docs, trades):
    doc_ids=set(docs.get("id",[]))
    trade_ids=set(trades.get("trade_id",[]))
    quotes={} if frame.empty else {(r["Market"],r["Asset"]):(r["Data date"],r["Price"]) for r in frame.to_dict("records") if pd.notna(r.get("Price"))}
    snapshot=(quotes,doc_ids,trade_ids)
    sequence=(st.session_state.get("decline_state",{}).get("last"),st.session_state.get("insider_last",(None,0))[1])
    state=st.session_state.get("change_baselines")
    if state is None:
        prior=None
    elif sequence==state[0]:
        prior=state[1]
    else:
        prior=state[2]
    st.session_state["change_baselines"]=(sequence,prior,snapshot)


def render(frame,docs,trades):
    _,prior,(quotes,doc_ids,trade_ids)=st.session_state["change_baselines"]
    if prior is None:
        st.info("Baseline recorded. The next scan will show changes."); return
    old,old_docs,old_trades=prior
    moves=[]
    for key,(stamp,price) in quotes.items():
        if key in old and old[key][1]>0 and price!=old[key][1]:
            moves.append({"Asset":key[1],"Market":key[0],"Previous price":old[key][1],"Latest price":price,"Change %":100*(price/old[key][1]-1),"Quote date":stamp})
    st.write(f"{len(quotes.keys()-old.keys())} newly covered assets • {len(moves)} changed quotes • {len(doc_ids-old_docs)} newly collected documents • {len(trade_ids-old_trades)} newly collected insider transactions")
    if moves:
        changes=pd.DataFrame(moves).sort_values("Change %",key=lambda col:col.abs(),ascending=False)
        st.dataframe(changes,hide_index=True)
    if doc_ids-old_docs:
        st.dataframe(docs.loc[docs.id.isin(doc_ids-old_docs),["title","source","published","url"]],hide_index=True)
    if trade_ids-old_trades:
        st.dataframe(trades.loc[trades.trade_id.isin(trade_ids-old_trades),["ticker","owner_name","owner_title","transaction_label","total_value","trade_date","filing_date","filing_url"]],hide_index=True)
