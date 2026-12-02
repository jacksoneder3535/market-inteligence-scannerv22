"""Session-only educational holdings tracker. No brokerage credentials or orders."""
import pandas as pd
import streamlit as st
import yfinance as yf
import re

COLS=['Ticker','Shares','Cost per share']
@st.cache_data(ttl=300,show_spinner=False)
def prices(symbols):
    out={}
    for s in symbols:
        try:
            h=yf.Ticker(s).history(period='5d',auto_adjust=False,timeout=10)
            c=h.Close.dropna()
            if len(c): out[s]=(float(c.iloc[-1]),str(c.index[-1]))
        except Exception: pass
    return out

def render(docs,articles):
    st.header('My portfolio · read-only tracker')
    st.caption('Use fictional holdings or account-owner-approved data. Only use actual holdings on a private deployment. No brokerage login, trading, or permanent storage. Quotes may be delayed.')
    st.download_button('Download holdings CSV template','Ticker,Shares,Cost per share\n', 'holdings_template.csv')
    f=st.file_uploader('Import normalized holdings CSV',type='csv',key='holdings14')
    if f and st.button('Load CSV'):
        try:
            df=pd.read_csv(f)
            if not set(COLS)<=set(df.columns): raise ValueError('Use the template columns. Raw brokerage transaction reports must be reconciled first.')
            st.session_state['holdings14']=df[COLS].head(50)
            st.session_state['holdings_editor14']=st.session_state.get('holdings_editor14',0)+1
        except Exception as e: st.error(str(e))
    base=st.session_state.get('holdings14',pd.DataFrame(columns=COLS))
    base=pd.DataFrame(base).reindex(columns=COLS)
    base['Ticker']=base['Ticker'].fillna('').astype(str)
    for col in COLS[1:]: base[col]=pd.to_numeric(base[col],errors='coerce').astype(float)
    edited=st.data_editor(base,num_rows='dynamic',column_config={'Ticker':st.column_config.TextColumn('Ticker'),'Shares':st.column_config.NumberColumn('Shares'),'Cost per share':st.column_config.NumberColumn('Cost per share')},key='editor14_'+str(st.session_state.get('holdings_editor14',0)),hide_index=True)
    cash=st.number_input('Cash balance (USD)',min_value=0.,value=0.,key='cash14')
    df=pd.DataFrame(edited).reindex(columns=COLS).copy(); df['Ticker']=df['Ticker'].fillna('').astype(str).str.upper().str.strip()
    for c in COLS[1:]: df[c]=pd.to_numeric(df[c],errors='coerce')
    valid=df.Ticker.str.fullmatch(r'[A-Z0-9][A-Z0-9.\-]{0,19}') & df.Shares.gt(0) & df['Cost per share'].ge(0)
    if not valid.all(): st.warning('Invalid or incomplete rows excluded.')
    df=df[valid].head(50).copy()
    st.download_button('Export holdings CSV',df.to_csv(index=False),'holdings.csv')
    if df.empty:
        st.info('Add a holding or import the CSV template to begin.')
        return
    q=prices(tuple(sorted(set(df.Ticker))))
    df['Price']=df.Ticker.map(lambda s:q.get(s,(None,None))[0]); df['Quote date']=df.Ticker.map(lambda s:q.get(s,(None,None))[1]); df['Value']=df.Shares*df.Price; df['Cost']=df.Shares*df['Cost per share']; df['Unrealized P/L']=df.Value-df.Cost
    complete=df.Price.notna().all(); value=float(df.Value.sum()+cash); gain=float(df['Unrealized P/L'].sum())
    a,b,c=st.columns(3); a.metric('Marked value' if complete else 'Partial marked value',f'${value:,.2f}'); b.metric('Unrealized P/L (priced rows)',f'${gain:,.2f}'); c.metric('Cash',f'${cash:,.2f}')
    st.dataframe(df,hide_index=True)
    if not complete: st.warning('Missing prices: totals and allocation are incomplete.')
    allocation=df.groupby('Ticker').Value.sum(min_count=1).dropna(); allocation.loc['Cash']=cash
    if allocation.sum()>0: st.bar_chart(allocation/allocation.sum()*100); st.caption('Allocation by marked value (%)')
    if complete:
        hist=st.session_state.setdefault('portfolio_marks14',[]); signature=(tuple(sorted(zip(df.Ticker,df.Shares,df['Cost per share']))),cash)
        if st.session_state.get('portfolio_signature14')!=signature: hist.clear(); st.session_state['portfolio_signature14']=signature
        now=pd.Timestamp.now(tz='UTC')
        if not hist or now-hist[-1]['Time']>=pd.Timedelta(minutes=5): hist.append({'Time':now,'Portfolio':value})
        st.line_chart(pd.DataFrame(hist).set_index('Time')); st.caption('Observed session marks only; not historical account returns. Changes in holdings reset this chart.')
        states=st.session_state.get('paper11',{}); comparison=[]
        for name,s in states.items():
            eq=s['cash']+sum(h['qty']*h['mark'] for h in s['hold'].values()); comparison.append({'Virtual strategy':name,'Return since virtual start %':(eq/10000-1)*100})
        if comparison: st.dataframe(pd.DataFrame(comparison),hide_index=True); st.caption('Different starting dates and cash flows prevent direct performance comparisons.')
    st.subheader('Related public information')
    symbol=st.selectbox('Holding',sorted(set(df.Ticker)))
    pattern=r'\b'+re.escape(symbol)+r'\b'
    docs=docs.reindex(columns=list(dict.fromkeys([*docs.columns,'title','summary','url'])))
    for frame,urlcol in [(docs,'url'),(articles,'link')]:
        if 'title' not in frame.columns: continue
        for _,r in frame[frame.title.fillna('').astype(str).str.contains(pattern,regex=True,na=False)].head(8).iterrows():
            st.write(r.title); st.caption(str(r.get('summary',''))); url=str(r.get(urlcol,''))
            if url.startswith(('https://','http://')): st.markdown(f'[Source]({url})')
    st.caption('Ticker matching can be ambiguous; verify original sources.')

    import claude_ai
    claude_ai.panel("Claude public news analysis", "Summarize public news and uncertainties for this company, without personalized advice.", claude_ai.public_docs(docs[docs.title.fillna('').astype(str).str.contains(pattern,regex=True,na=False)]), "ai_portfolio_news")
