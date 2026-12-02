from datetime import date
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from icalendar import Calendar

BLS="https://www.bls.gov/schedule/news_release/bls.ics"
ARB="https://docs.arbitrum.foundation/token-supply"


@st.cache_data(ttl=21600,show_spinner=False)
def releases():
    response=requests.get(BLS,timeout=10)
    response.raise_for_status()
    events=[]
    for event in Calendar.from_ical(response.content).walk("VEVENT"):
        stamp=event.decoded("dtstart")
        events.append(dict(Date=str(stamp)[:10],Asset="Market-wide",Event=str(event.get("summary")),Status="Official schedule",Source=BLS))
    return events


def events():
    unlocks=[dict(Date=str(d.date()),Asset="arbitrum",Event="Team and investor monthly unlock",Status="Published vesting schedule",Source=ARB) for d in pd.date_range("2024-03-01","2027-03-01",freq="MS")+pd.Timedelta(days=15)]
    all_rows=unlocks+st.session_state.get("release_dates",[])+st.session_state.get("company_dates",[])
    return pd.DataFrame(all_rows).drop_duplicates().query("Date >= @today",local_dict={"today":str(date.today())}).sort_values("Date")


def render(symbols):
    st.header("Catalyst calendar")
    if st.button("Refresh economic releases"):
        try: st.session_state["release_dates"]=releases()
        except (ValueError,requests.RequestException): st.warning("BLS calendar unavailable. Previously loaded dates remain visible.")
    ticker=st.selectbox("Earnings ticker",symbols or ["AAPL"])
    if st.button("Fetch earnings estimate"):
        try:
            dates=yf.Ticker(ticker).calendar.get("Earnings Date",[])
            new=[dict(Date=str(d)[:10],Asset=ticker,Event="Earnings window endpoint" if len(dates)>1 else "Earnings",Status="Provider estimate",Source=f"https://finance.yahoo.com/quote/{ticker}/calendar/") for d in dates]
            if new: st.session_state["company_dates"]=[r for r in st.session_state.get("company_dates",[]) if not (r["Asset"]==ticker and r["Status"]=="Provider estimate")]+new
            else: st.info("No upcoming earnings estimate returned.")
        except Exception: st.warning("Earnings provider unavailable.")
    with st.expander("Add an issuer-confirmed earnings date or token unlock"):
        with st.form("announcement"):
            asset=st.text_input("Ticker or CoinGecko ID")
            kind=st.selectbox("Announcement",["Earnings","Token unlock"])
            day=st.date_input("Announced date",min_value=date.today())
            link=st.text_input("Original issuer announcement URL")
            checked=st.checkbox("I checked this date against the original announcement")
            if st.form_submit_button("Add confirmed event"):
                if checked and asset.strip() and link.startswith("https://"):
                    st.session_state.setdefault("company_dates",[]).append(dict(Date=str(day),Asset=asset.strip(),Event=kind,Status="User-confirmed",Source=link))
                else: st.warning("Enter the asset and HTTPS source, then confirm the date.")
    st.dataframe(events(),hide_index=True,column_config={"Source":st.column_config.LinkColumn("Source")})
