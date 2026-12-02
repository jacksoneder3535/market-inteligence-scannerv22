"""Educational, virtual-only comparative strategy experiment."""
import math,time,re
import pandas as pd
import streamlit as st
import yfinance as yf

STRATEGIES=['Recovery','Momentum','Fundamental + news','Insider','Catalyst','Combined','Benchmark']
def fresh(): return dict(cash=10000.,hold={},log=[],history=[],last=0,seen={})
def number(x):
    try:
        n=float(x); return n if math.isfinite(n) else None
    except (ValueError,TypeError): return None

@st.cache_data(ttl=86400,show_spinner=False)
def fundamentals(symbol):
    try:
        i=yf.Ticker(symbol).info
        return {k:number(i.get(k)) for k in ['trailingPE','profitMargins','revenueGrowth','freeCashflow','debtToEquity']}
    except Exception: return {}

def assess(r,strategy,docs,financials,trades=None):
    a,b,c=[number(r.get(k)) for k in ['7d %','30d %','1d %']]
    if None in (a,b,c): return None
    evidence=f"Latest daily change {c:+.2f}%; 7-day {a:+.2f}%; 30-day {b:+.2f}%."
    risk='Historical returns do not predict future returns; price gaps and liquidity can affect simulated results.'
    if strategy=='Recovery':
        if not (b<=-10 and a>0 and c>0): return None
        score=min(40,-b)+min(15,a)+min(10,c)
        why='A prior decline of at least 10% is followed by positive weekly and daily changes. This tests stabilization after weakness, not proof of undervaluation.'
        risk+=' The decline may reflect lasting business deterioration; a brief rebound can fail.'
        exit_rule='Weekly return becomes negative or virtual loss reaches 10%.'
    elif strategy=='Momentum':
        if not (0<a<=15 and 0<b<=30 and c>=-3): return None
        score=a+b
        why='Both weekly and monthly trends are positive but within the experiment’s upper limits. This tests continuation while excluding unusually extended moves.'
        risk+=' Momentum may reverse and valuation is not established.'
        exit_rule='Monthly return becomes negative or virtual loss reaches 10%.'
    elif strategy in ('Insider','Catalyst','Combined','Benchmark'):
        from intelligence import evidence as collect
        if strategy=='Benchmark':
            return (1,'Passive virtual SPY benchmark; no selection forecast.') if r['Market']=='Stock' and r['Asset']=='SPY' else None
        hits,buys,owners=collect(r,docs,pd.DataFrame() if trades is None else trades)
        catalyst=hits[hits.events.str.contains('Earnings|Guidance|Contract|Acquisition|Regulation',regex=True,na=False)] if not hits.empty else hits
        if strategy=='Insider' and owners<2:return None
        if strategy=='Catalyst' and catalyst.empty:return None
        if strategy=='Combined' and not (owners>=2 and not catalyst.empty and b<0 and a>0):return None
        score=owners*10+len(catalyst)+max(0,a)
        why=f'{strategy} experiment: {owners} distinct recent reported purchasing owners; {len(catalyst)} matched catalyst documents. Weekly {a:+.2f}%, monthly {b:+.2f}%.'
        evidence+=' '+ ' | '.join(f'{x.title} ({x.url})' for _,x in catalyst.head(3).iterrows())+' '+ ' | '.join(buys.filing_url.dropna().unique()[:3]) if not buys.empty else ' '+ ' | '.join(f'{x.title} ({x.url})' for _,x in catalyst.head(3).iterrows())
        risk+=' Disclosures can lag; catalyst direction is not verified. Missing fundamentals and incomplete source coverage limit interpretation.'
        exit_rule='Monthly return negative or virtual loss reaches 10%.'
    else:
        if r['Market']!='Stock': return None
        f=financials.get(r['Asset'],{}); pe=f.get('trailingPE'); margin=f.get('profitMargins'); growth=f.get('revenueGrowth'); cash=f.get('freeCashflow'); debt=f.get('debtToEquity')
        if None in (pe,margin,growth,cash,debt) or not (0<pe<=25 and margin>0 and growth>0 and cash>0 and 0<=debt<=150): return None
        matches=docs[docs.title.str.contains(r'\b'+re.escape(r['Asset'])+r'\b',case=True,regex=True,na=False)] if not docs.empty else docs
        if matches.empty: return None
        item=matches.iloc[0]
        score=min(25,margin*100)+min(25,growth*100)+(25-pe)
        evidence+=f" Trailing P/E {pe:.2f}; profit margin {margin:.1%}; revenue growth {growth:.1%}; free cash flow ${cash:,.0f}; debt/equity {debt:.1f}% (provider data). Recent matched document: {item.title}. Source: {item.url}."
        why='The company passes fixed profitability, growth, valuation and debt filters and has a recent ticker-matched document. The document is a research catalyst, not evidence of positive sentiment.'
        risk+=' Ratios vary by industry; ticker matches may be ambiguous and provider financials may be delayed. Document content is not independently verified.'
        exit_rule='Monthly return becomes negative or virtual loss reaches 10%; fundamentals are not continuously revalidated.'
    return score, f'{why}\nEvidence: {evidence}\nRisks: {risk}\nExit rule: {exit_rule}\nScore: {score:.2f} (heuristic ranking, not probability).'

def step(state,frame,strategy,docs,financials,now=None,trades=None):
    now=now if now is not None else pd.Timestamp.now(tz='UTC'); quotes={}; candidates=[]
    for r in frame.to_dict('records'):
        price=number(r.get('Price')); date=pd.to_datetime(r.get('Data date'),utc=True,errors='coerce')
        if price is None or price<=0 or pd.isna(date) or date>now or now-date>pd.Timedelta(days=4 if r['Market']=='Stock' else 1): continue
        key=(r['Market'],r['Asset']); quotes[key]=(price,date,r)
        result=assess(r,strategy,docs,financials,trades)
        if result: candidates.append((result[0],key,result[1]))
    def trade(key,side,price,qty,reason,date):
        fee=price*qty*.001; state['cash']+=(-1 if side=='BUY' else 1)*price*qty-fee
        state['log'].append({'Time':now.isoformat(),'Quote date':str(date),'Market':key[0],'Asset':key[1],'Action':side,'Price':price,'Quantity':qty,'Fee':fee,'Reason':reason})
        state['seen'][key]=date
    for key,h in list(state['hold'].items()):
        if key not in quotes: continue
        price,date,r=quotes[key]; h['mark']=price
        if date<=h['date']: continue
        trend=number(r.get('7d %' if strategy=='Recovery' else '30d %')); loss=price/h['entry']-1
        if strategy!='Benchmark' and (loss<=-.10 or (trend is not None and trend<0)):
            trade(key,'SELL',price,h['qty'],f'Exit rule triggered: return since entry {loss:+.2%}; monitored trend {trend}%. This is a simulated rule, not a forecast.',date); del state['hold'][key]
    equity=state['cash']+sum(h['qty']*h['mark'] for h in state['hold'].values())
    for score,key,reason in sorted(candidates,reverse=True):
        if len(state['hold'])>=10 or state['cash']<100: break
        if key in state['hold']: continue
        price,date,r=quotes[key]
        if key in state['seen'] and date<=state['seen'][key]: continue
        budget=min(equity*(1 if strategy=='Benchmark' else .05),state['cash']); qty=budget/(price*1.001)
        if budget<100: continue
        trade(key,'BUY',price,qty,reason,date); state['hold'][key]=dict(qty=qty,mark=price,date=date,entry=price,reason=reason)
    state['review']={'time':now.isoformat(),'quotes':len(quotes),'eligible':len(candidates),'buys':sum(t['Action']=='BUY' and t['Time']==now.isoformat() for t in state['log']),'sells':sum(t['Action']=='SELL' and t['Time']==now.isoformat() for t in state['log'])}
    state['history'].append({'Time':now,'Equity':state['cash']+sum(h['qty']*h['mark'] for h in state['hold'].values())}); state['last']=time.time()

def run_experiments(states,frame,docs,trades):
    # Bound expensive financial requests; only ticker-matched stocks, rotate through them.
    eligible=[]
    if not docs.empty:
        titles=' '.join(docs.title.fillna('').astype(str)); tokens=set(re.findall(r'\b[A-Z][A-Z0-9-]*\b',titles))
        eligible=sorted(set(frame.loc[frame.Market=='Stock','Asset']) & tokens)
    cursor=st.session_state.get('paper10_cursor',0)%max(1,len(eligible)); selected=eligible[cursor:cursor+5]
    st.session_state['paper10_cursor']=cursor+len(selected)
    with st.spinner('Evaluating virtual strategies and up to five company financial records...'):
        financials={s:fundamentals(s) for s in selected}
        for name,state in states.items(): step(state,frame,name,docs,financials,trades=trades)

def render(frame,docs=None,trades=None):
    st.header('Paper trading lab')
    st.caption('Seven independent virtual portfolios · $10,000 starting capital each')
    st.caption('Virtual only. No real orders. Fixed rules, not AI predictions. Simulated fills at observed quotes with 0.1% fees; no spread or slippage. Daily adjusted stock prices and rolling crypto returns differ. Missing quotes retain last marks.')
    docs=pd.DataFrame() if docs is None else docs.copy()
    if not docs.empty: docs=docs[pd.to_datetime(docs.seen,utc=True,errors='coerce')>=pd.Timestamp.now(tz='UTC')-pd.Timedelta(days=30)]
    states=st.session_state.setdefault('paper11',{s:fresh() for s in STRATEGIES})
    auto=st.checkbox('Run all virtual experiments every 5 minutes',value=st.session_state.get('experiment_auto',False),key='paper10_auto')
    st.session_state['experiment_auto']=auto
    run=st.button('Run all experiments now',type='primary')
    with st.expander('Reset portfolios'):
        confirm=st.checkbox('Confirm reset of all virtual balances and history',key='confirm_reset13')
        if st.button('Reset all portfolios',disabled=not confirm):
            states={s:fresh() for s in STRATEGIES}; st.session_state['paper11']=states
    if (run or (auto and time.time()-min(s['last'] for s in states.values())>=300)) and not frame.empty:
        run_experiments(states,frame,docs,trades)
    st.caption('Each starts with $10,000, holds up to 10 positions at 5% equity each (benchmark uses full virtual balance). Financial checks rotate through up to five matched stocks per run; crypto is excluded from the fundamental experiment. No permanent storage.')
    import json
    def pack(state):
        return {**state,'hold':[[list(k),v] for k,v in state['hold'].items()],'seen':[[list(k),v] for k,v in state['seen'].items()]}
    with st.expander('Portfolio backup and restore'):
        st.download_button('Export all virtual portfolios',json.dumps({k:pack(v) for k,v in states.items()},default=str),'portfolios.json')
        upload=st.file_uploader('Import portfolio backup',type=['json'])
        if upload and st.button('Restore backup'):
            try:
                raw=json.loads(upload.getvalue()); restored={}
                for name in STRATEGIES:
                    v=raw[name]; assert number(v['cash']) is not None and v['cash']>=0
                    v['hold']={tuple(k):{**h,'date':pd.Timestamp(h['date'])} for k,h in v['hold']}; v['seen']={tuple(k):pd.Timestamp(t) for k,t in v['seen']}; v['history']=[{**h,'Time':pd.Timestamp(h['Time'])} for h in v['history']]; restored[name]=v
                st.session_state['paper11']=restored; st.rerun()
            except Exception as exc: st.error(f'Invalid backup: {exc}')
    comparison=[]; curves=[]
    for name,state in states.items():
        eq=state['cash']+sum(h['qty']*h['mark'] for h in state['hold'].values()); hist=pd.DataFrame(state['history']); dd=0; vol=None
        if not hist.empty:
            series=hist.set_index('Time').Equity; dd=min(0,(series/series.cummax()-1).min()*100,(series.min()/10000-1)*100); vol=series.pct_change().std()*100; curves.append(series.rename(name))
        comparison.append({'Strategy':name,'Equity':eq,'Return %':(eq/10000-1)*100,'Max drawdown %':dd,'Per-observation volatility %':vol,'Positions':len(state['hold']),'Fees':sum(t['Fee'] for t in state['log'])})
    st.subheader("Strategy comparison")
    st.dataframe(pd.DataFrame(comparison),hide_index=True,use_container_width=True)
    if curves: st.line_chart(pd.concat(curves,axis=1).sort_index().ffill())
    st.caption('Volatility is per observation, not annualized. Cash baseline: $10,000. Market benchmark below uses the same observation period when available.')
    if curves and st.button('Load SPY benchmark'):
        try:
            start=min(x.index.min() for x in curves); h=yf.Ticker('SPY').history(start=start.date(),auto_adjust=True).Close
            if len(h)>1: st.line_chart(h/h.iloc[0]*10000); st.caption('SPY daily adjusted-close benchmark; first available close normalized to $10,000. Intraday timing differs.')
            else: st.info('Not enough benchmark history yet.')
        except Exception as exc: st.warning(str(exc))
    descriptions={
        'Recovery':'Tests whether recent declines followed by positive daily and weekly returns continue recovering.',
        'Momentum':'Tests continuation of positive weekly and monthly trends within fixed limits.',
        'Fundamental + news':'Tests profitability, growth, valuation, debt and matched public documents.',
        'Insider':'Tests clusters of publicly disclosed insider purchases.',
        'Catalyst':'Tests matched corporate event documents; event direction is not independently verified.',
        'Combined':'Tests agreement between insider clusters, matched events and price stabilization.',
        'Benchmark':'Tracks passive simulated SPY exposure rather than selecting individual companies.'}
    st.subheader('Individual strategy dashboards')
    selected=st.selectbox('Select a strategy',STRATEGIES,key='strategy_dashboard13')
    for name in [selected]:
        with st.container(border=True):
            state=states[name]
            equity=state['cash']+sum(h['qty']*h['mark'] for h in state['hold'].values())
            st.subheader(name+' portfolio')
            st.caption(descriptions[name])
            a,b,c,d=st.columns(4)
            a.metric('Virtual equity',f'${equity:,.2f}',f'{(equity/10000-1):+.2%}')
            b.metric('Virtual cash',f"${state['cash']:,.2f}")
            c.metric('Open positions',len(state['hold']))
            d.metric('Total fees',f"${sum(t['Fee'] for t in state['log']):,.2f}")
            st.subheader('Portfolio performance')
            hist=pd.DataFrame(state['history'])
            if not hist.empty:
                hist['Time']=pd.to_datetime(hist.Time,utc=True)
                hist=hist.sort_values('Time').set_index('Time')
                hist['Starting balance']=10000.
                import plotly.graph_objects as go
                fig=go.Figure()
                fig.add_scatter(x=hist.index,y=hist.Equity,name='Virtual equity',mode='lines+markers',line=dict(color='#60a5fa',width=3))
                fig.add_scatter(x=hist.index,y=hist['Starting balance'],name='Starting balance',mode='lines',line=dict(color='#94a3b8',dash='dash'))
                fig.update_layout(template='plotly_white',paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',font_color='#15283c',height=330,margin=dict(l=12,r=12,t=15,b=12),legend=dict(orientation='h',y=1.12),hovermode='x unified',yaxis=dict(tickprefix='$',gridcolor='#becbd7'),xaxis=dict(gridcolor='#becbd7'))
                st.plotly_chart(fig,use_container_width=True,key='equity13'+name)
                st.caption('Virtual equity includes cash and last available marks; the horizontal line is starting capital.')
            else: st.info('Run an experiment to begin recording this portfolio’s graph.')
            st.divider()
            st.subheader('Latest strategy assessment')
            review=state.get('review')
            if review:
                st.write(f"At {review['time']}, the strategy evaluated {review['quotes']} usable quotes. {review['eligible']} met its rules; it recorded {review['buys']} simulated purchases and {review['sells']} sales.")
                if not review['buys']: st.write('No new purchase was recorded. Possible constraints include existing holdings, repeated quotes, cash or position limits; qualifying signals do not guarantee a new transaction.')
            else: st.info('No scan assessment recorded yet (older backups may not contain this information).')
            st.write(f"Current virtual allocation: {(1-state['cash']/equity):.1%} invested." if equity>0 else 'No positive equity.')
            st.caption('Rule-based summary of recorded evidence, not a prediction or independent AI opinion.')
            import claude_ai
            claude_ai.panel('Claude strategy assessment', 'Explain recorded simulated decisions, risks and limitations for '+name, str({'review':review,'recent_virtual_trades':state['log'][-10:]}), 'ai_bot_'+name)
            st.divider()
            st.subheader('Holdings & purchase rationale')
            if not state['hold']: st.info('No open virtual positions.')
            for key,h in state['hold'].items():
                with st.expander(f'{key[1]} ({key[0]}) | virtual price return {(h["mark"]/h["entry"]-1):+.2%}'):
                    st.write(f"Entry ${h['entry']:.4f} | Last mark ${h['mark']:.4f} | Quantity {h['qty']:.6f}")
                    st.write(h['reason'])
                    st.caption('Original entry evidence, not a fresh assessment of the asset.')
            st.divider()
            st.subheader('Transaction history')
            log=pd.DataFrame(state['log'])
            if not log.empty:
                st.dataframe(log.drop(columns=['Reason'],errors='ignore').iloc[::-1],hide_index=True,use_container_width=True)
                st.caption('Latest 20 decisions below; export CSV for the complete history and reasoning.')
                for i,t in enumerate(reversed(state['log'][-20:])):
                    with st.expander(f"{t['Action']} {t['Asset']} — {t['Time']}"):
                        st.write(t['Reason'])
                        st.caption(f"Observed quote: {t['Quote date']} | Virtual fee: ${t['Fee']:.2f}")
            else: st.info('No transactions recorded yet.')
            st.download_button('Export transactions',log.to_csv(index=False),f'{name}-virtual.csv',key='export10'+name)
