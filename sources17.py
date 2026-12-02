"""On-demand source research with explicit identifiers and observation dates."""
from datetime import date, timedelta
import pandas as pd
import requests
import streamlit as st
from claude_ai import setting


def get(url, **kwargs):
    response = requests.get(url, timeout=(5, 15), **kwargs)
    response.raise_for_status()
    return response.json()


def financials(data):
    facts = data.get("facts", {}).get("us-gaap", {})
    fields = {
        "Revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
        "Operating income": ["OperatingIncomeLoss"],
        "Operating cash flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "Long-term debt (noncurrent)": ["LongTermDebtNoncurrent"],
    }
    records = {}
    for label, tags in fields.items():
        for tag in tags:
            for item in sorted(facts.get(tag, {}).get("units", {}).get("USD", []), key=lambda r:r.get("filed",""), reverse=True):
                if item.get("form") not in ("10-K","10-K/A") or not item.get("end"):
                    continue
                end = date.fromisoformat(item["end"])
                if "start" in item and not 350 <= (end-date.fromisoformat(item["start"])).days <= 380:
                    continue
                row = records.setdefault(item["end"], {})
                if label not in row:
                    row[label] = item["val"]
                    row[label+" filed"] = item["filed"]
    frame = pd.DataFrame.from_dict(records, orient="index").sort_index()
    if "Revenue" in frame:
        prev = frame.Revenue.shift()
        gaps = pd.to_datetime(frame.index).to_series().diff().dt.days.to_numpy()
        frame["Revenue growth %"] = (100*(frame.Revenue / prev.where(prev>0)-1)).where((gaps>=350)&(gaps<=380))
        if "Operating income" in frame:
            frame["Operating margin %"] = 100*frame["Operating income"]/frame.Revenue.where(frame.Revenue>0)
    return frame.tail(4).iloc[::-1].rename_axis("Fiscal period end").reset_index()


@st.cache_data(ttl=1800, show_spinner=False)
def load(source, query, vintage, email, _key):
    if source=="Company Facts":
        headers={"User-Agent":"Market Research "+email}
        companies=get("https://www.sec.gov/files/company_tickers.json",headers=headers)
        company=next((c for c in companies.values() if c["ticker"]==query.upper()),None)
        if not company: raise ValueError("No matching SEC ticker.")
        url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(company["cik_str"]):010d}.json'
        return financials(get(url,headers=headers)),url
    if source=="Protocol activity":
        protocols=get("https://api.llama.fi/protocols")
        matches=[p for p in protocols if query.lower() in (p["slug"],str(p.get("gecko_id") or "").lower())]
        rows=[]
        for p in matches[:15]:
            row={k:p.get(k) for k in ["name","slug","gecko_id","symbol","tvl","change_1m"]}
            try:
                fees=get("https://api.llama.fi/summary/fees/"+p["slug"])
                row["Fees 24h USD"]=fees.get("total24h")
            except (requests.RequestException, ValueError):
                row["Fees 24h USD"]=None
            rows.append(row)
        return pd.DataFrame(rows),"https://defillama.com/"
    if source=="Federal contracts":
        url="https://api.usaspending.gov/api/v2/search/spending_by_transaction/"
        fields=["Award ID","Recipient Name","Action Date","Transaction Amount","Awarding Agency","Award Type"]
        payload={"filters":{"recipient_search_text":[query],"award_type_codes":["A","B","C","D"],"time_period":[{"start_date":str(date.today()-timedelta(days=365)),"end_date":str(date.today())}]},"fields":fields,"limit":30,"page":1,"sort":"Action Date","order":"desc"}
        response=requests.post(url,json=payload,timeout=20)
        response.raise_for_status()
        rows=response.json()["results"]
        for r in rows:
            if r.get("generated_internal_id"):
                r["Award link"]="https://www.usaspending.gov/award/"+r["generated_internal_id"]
        return pd.DataFrame(rows).reindex(columns=fields+["Award link"]),"https://www.usaspending.gov/search"
    if source=="Economic history":
        data=get("https://api.stlouisfed.org/fred/series/observations",params={"api_key":_key,"series_id":query,"file_type":"json","realtime_start":vintage,"realtime_end":vintage,"observation_end":vintage,"sort_order":"desc","limit":60})
        return pd.DataFrame(data["observations"]),"https://fred.stlouisfed.org/series/"+query
    url="https://publicreporting.cftc.gov/resource/6dca-aqww.json"
    data=get(url,params={"$where":"upper(market_and_exchange_names) like '%"+query.upper().replace("'","''")+"%'","$order":"report_date_as_yyyy_mm_dd DESC","$limit":160})
    df=pd.DataFrame(data).reindex(columns=["market_and_exchange_names","report_date_as_yyyy_mm_dd","noncomm_positions_long_all","noncomm_positions_short_all","open_interest_all"])
    df["Net noncommercial contracts"]=pd.to_numeric(df.noncomm_positions_long_all)-pd.to_numeric(df.noncomm_positions_short_all)
    df=df.sort_values("report_date_as_yyyy_mm_dd")
    df["Change since previous report"]=df.groupby("market_and_exchange_names")["Net noncommercial contracts"].diff()
    return df.iloc[::-1],"https://publicreporting.cftc.gov/d/6dca-aqww"


def render(email):
    st.header("Research sources")
    defaults={"Company Facts":("SEC ticker","AAPL"),"Protocol activity":("DefiLlama slug or CoinGecko ID","aave"),"Federal contracts":("Recipient legal name","Lockheed Martin"),"Economic history":("FRED series ID","DGS10"),"Futures positioning":("Market name contains","GOLD")}
    source=st.selectbox("Dataset",list(defaults))
    label,default=defaults[source]
    with st.form("source_lookup_"+source):
        query=st.text_input(label,default).strip()
        vintage=st.date_input("As known on",date.today(),max_value=date.today()) if source=="Economic history" else date.today()
        run=st.form_submit_button("Retrieve records")
    if run:
        key=setting("FRED_API_KEY")
        if not query: st.info("Enter an identifier."); return
        if source=="Economic history" and not key: st.info("Add FRED_API_KEY to Streamlit Secrets for economic history."); return
        if source=="Company Facts" and "@" not in email: st.info("Enter your SEC contact email in the sidebar."); return
        try:
            data,url=load(source,query,str(vintage),email,key)
            st.session_state["source_result_"+source]=(query,data,url,pd.Timestamp.now(tz="UTC"))
        except (requests.RequestException,ValueError,KeyError,TypeError):
            st.warning("Provider lookup failed. Check the identifier, access settings and provider availability."); return
    result=st.session_state.get("source_result_"+source)
    if result:
        query,data,url,when=result
        st.caption(f"Last lookup for {query} • {when:%Y-%m-%d %H:%M UTC}")
        if data.empty: st.info("No matching records.")
        else: st.dataframe(data,hide_index=True)
        st.link_button("Open original source",url)
    if source=="Futures positioning": st.caption("Dates shown are position dates. Publication typically follows later. Check the dated CFTC release before using a record in a historical test.")
