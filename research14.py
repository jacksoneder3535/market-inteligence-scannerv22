import streamlit as st
import pandas as pd
import intelligence

def render(frame,docs,trades):
    st.header('Investment research')
    st.caption('Educational evidence explorer for virtual research, not personalized recommendations or forecasts.')
    if frame.empty: st.info('Waiting for scanner data.'); return
    market=st.selectbox('Market',['Stock','Crypto'],key='research_market14')
    subset=frame[frame.Market==market]
    if subset.empty: st.info('No market data yet.'); return
    flags=intelligence.unusual(subset)
    st.subheader('Observed unusual activity'); st.dataframe(flags,hide_index=True)
    asset=st.selectbox('Explore an asset',sorted(subset.Asset.unique()),key='research_asset14')
    r=subset[subset.Asset==asset].iloc[0]; hits,buys,n=intelligence.evidence(r,docs,trades)
    st.write('Observed returns and indicators'); st.dataframe(pd.DataFrame([r.dropna().to_dict()]),hide_index=True)
    st.subheader('Evidence and counterpoints')
    for k in ['1d %','7d %','30d %','90d %']:
        v=r.get(k)
        if pd.notna(v): st.write(f'{k}: {v:+.2f}% — historical movement; not evidence of future returns.')
    st.write(f'{n} distinct reported purchasing insiders in collected recent filings. Coverage is incomplete.')
    st.write('Uncertainties: valuation, liquidity, broader market conditions, stale quotes and incomplete source coverage. A price decline alone does not establish value.')
    for _,h in hits.head(10).iterrows():
        st.write(h.title); st.caption(h.summary)
        if str(h.url).startswith(('http://','https://')): st.markdown(f'[Original source]({h.url})')
    if hits.empty: st.info('No matching collected documents; this does not mean no news exists.')

    import claude_ai
    claude_ai.panel("Claude evidence report", "Explain public evidence and counterpoints for "+str(asset), str(r.to_dict())+claude_ai.public_docs(hits), "ai_asset14")
