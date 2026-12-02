import pandas as pd
import streamlit as st


def liquidation(price,entry,amount,fee,slip):
    return amount*(price/entry)*(1-slip)*(1-fee)/((1+slip)*(1+fee))


def mark(frame):
    if frame.empty: return
    rows=frame.set_index(["Market","Asset"])
    for e in st.session_state.get("risk_entries",[]):
        key=(e["Market"],e["Asset"])
        if key not in rows.index: continue
        r=rows.loc[key]
        if pd.isna(r.Price) or r.Price<=0: continue
        equity=liquidation(r.Price,e["Entry"],e["Paper USD"],e.get("Fee",0),e.get("Slippage",0))
        peak=max(e.get("Peak",e["Paper USD"]),equity)
        e.update({"Peak":peak,"Worst observed drawdown %":min(e.get("Worst observed drawdown %",0),100*(equity/peak-1)),"Net P/L USD":equity-e["Paper USD"],"Last quote":r["Data date"]})


def render(frame):
    st.header("High-risk paper trading")
    st.caption("Costs apply on entry and assumed exit. Drawdown tracks peak-to-trough liquidation value at observed quotes.")
    if frame.empty: st.info("Waiting for the first market scan.")
    if not frame.empty:
        threshold=st.slider("Minimum absolute daily move (%)",1,50,5)
        floor=st.number_input("Minimum daily dollar volume",min_value=0.,value=1000000.)
        liquidity=pd.to_numeric(frame.get("24h volume",pd.Series(index=frame.index,dtype=float)),errors="coerce").where(frame.Market.eq("Crypto"),frame.Price*pd.to_numeric(frame.get("Latest volume",pd.Series(index=frame.index,dtype=float)),errors="coerce"))
        choices=frame.loc[frame["1d %"].abs().ge(threshold)&frame.Price.gt(0)&liquidity.ge(floor)].copy()
        choices["Daily dollar volume"]=liquidity
        choices=choices.sort_values("1d %",key=lambda s:s.abs(),ascending=False)
        if not choices.empty:
            st.dataframe(choices[["Asset","Market","Price","1d %","Daily dollar volume","Data date"]],hide_index=True)
            idx=st.selectbox("Simulated position",choices.index,format_func=lambda i:f"{choices.at[i,'Asset']} ({choices.at[i,'Market']})")
            row=choices.loc[idx]
            amount=st.number_input("Paper allocation (USD)",1.,1000000.,1000.)
            fee=st.number_input("Fee per side (%)",0.,20.,0.1)/100
            slip=st.number_input("Slippage per side (%)",0.,50.,0.5)/100
            move=st.slider("Price scenario (%)",-100,100,-20)
            st.metric("Scenario P/L after costs",f"${liquidation(1+move/100,1,amount,fee,slip)-amount:,.2f}")
            if st.button("Record a virtual entry"):
                st.session_state.setdefault("risk_entries",[]).append({"Market":row.Market,"Asset":row.Asset,"Entry":row.Price,"Entry quote date":row["Data date"],"Paper USD":amount,"Fee":fee,"Slippage":slip})
                mark(frame)
        else: st.info("No observed assets meet both filters.")
    entries=pd.DataFrame(st.session_state.get("risk_entries",[]))
    if not entries.empty:
        st.dataframe(entries,hide_index=True)
        st.download_button("Export positions",entries.to_csv(index=False),"risk_journal.csv")
