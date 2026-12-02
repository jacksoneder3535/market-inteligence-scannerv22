"""Medium-term research screen for the rotating stock and crypto universe."""
import pandas as pd


def shortlist(frame, market, now):
    symbols = {"Stock": "SPY", "Crypto": "bitcoin"}
    benchmark = symbols[market]
    rows = frame.loc[frame.Market.eq(market)].copy()
    if rows.empty:
        return rows
    dates = rows["Data date"].map(lambda x: pd.to_datetime(x, utc=True, errors="coerce"))
    rows["Quote date"] = pd.to_datetime(dates, utc=True).dt.floor("D")
    for field in ["Price", "7d %", "30d %"]:
        rows[field] = pd.to_numeric(rows.get(field), errors="coerce").replace([float("inf"), -float("inf")], float("nan"))
    today = now.floor("D")
    age = (today - rows["Quote date"]).dt.days
    rows["Quote age (days)"]=age
    fresh = age.between(0, 4 if market == "Stock" else 1)
    ref = rows.loc[rows.Asset.eq(benchmark) & fresh].dropna(subset=["30d %"])
    rows["vs benchmark (pp)"] = float("nan")
    if not ref.empty:
        anchor = ref.iloc[-1]
        aligned = rows["Quote date"].eq(anchor["Quote date"])
        rows.loc[aligned, "vs benchmark (pp)"] = rows.loc[aligned, "30d %"] - anchor["30d %"]
    eligible = fresh & rows.Price.gt(0) & rows[["7d %", "30d %", "vs benchmark (pp)"]].notna().all(axis=1)
    rows["Stage"] = "Check data"
    rows.loc[eligible, "Stage"] = "Watch"
    leader = eligible & rows["30d %"].gt(0) & rows["vs benchmark (pp)"].gt(0)
    rows.loc[leader, "Stage"] = "Wait for weekly strength"
    rows.loc[leader & rows["7d %"].gt(0), "Stage"] = "Review now"
    order = ["Review now", "Wait for weekly strength", "Watch", "Check data"]
    rows["Stage"] = pd.Categorical(rows.Stage, categories=order, ordered=True)
    return rows.loc[rows.Asset.ne(benchmark)].sort_values(["Stage", "vs benchmark (pp)", "Asset"], ascending=[True, False, True])


def render(frame, docs, trades, email="",articles=None):
    import streamlit as st
    from intelligence import evidence

    st.subheader("Opportunity shortlist")
    st.caption("A medium-term momentum screen using the rotating scan. Each row shows the provider’s quote date. Stock returns cover 5 and 21 trading sessions. Crypto returns cover 7 and 30 calendar days.")
    if frame.empty:
        st.info("Run a broad-market batch in the sidebar to populate the shortlist.")
        return
    market = st.radio("Compare within market", ["Stock", "Crypto"], horizontal=True)
    board = shortlist(frame, market, pd.Timestamp.now(tz="UTC"))
    if board.empty:
        st.info("Waiting for assets in this market.")
        return
    benchmark = "SPY" if market == "Stock" else "Bitcoin"
    st.write(f"Review now requires a positive weekly and monthly return and a monthly return above {benchmark} on the same UTC quote date. A monthly leader with a flat or negative week waits for weekly strength.")
    st.caption("Check data means missing inputs, unmatched benchmark dates, or an old quote. Stock dates can be up to four calendar days old and crypto dates up to one. These rules have no calibrated probability of success.")
    fields = ["Asset", "Stage", "Price", "7d %", "30d %", "vs benchmark (pp)", "Quote date","Quote age (days)"]
    stage = st.selectbox("Filter shortlist", ["All stages"] + list(board.Stage.cat.categories))
    visible = board if stage == "All stages" else board.loc[board.Stage.eq(stage)]
    st.dataframe(visible[fields], hide_index=True)
    st.download_button("Export this shortlist", visible[fields].to_csv(index=False), "opportunities.csv", "text/csv")
    if visible.empty:
        return
    asset = st.selectbox("Inspect a candidate", visible.Asset.tolist())
    row = visible.loc[visible.Asset.eq(asset)].iloc[0]
    fundkey="funds_"+market+asset
    if st.button("Check fundamentals for this candidate"):
        import sources17
        if market=="Stock" and "@" not in email:
            st.info("Add a contact email in the sidebar to retrieve SEC data.")
        else:
            try:
                data,link=sources17.load("Company Facts" if market=="Stock" else "Protocol activity",asset,str(pd.Timestamp.now().date()),email,"")
                st.session_state[fundkey]=(data.to_string(index=False)[:4000],link)
                if data.empty: st.info("No matching fundamentals for this asset.")
                else: st.dataframe(data,hide_index=True)
                st.link_button("View fundamentals source",link)
            except (ValueError,KeyError,TypeError,sources17.requests.RequestException):
                st.warning("Fundamentals unavailable from this provider.")
    hits, buys, owners = evidence(row, docs, trades)
    import daily,claude_ai
    related=daily.relevant(row,docs,articles) if articles is not None else hits
    price_source="https://finance.yahoo.com/quote/"+asset if market=="Stock" else "https://www.coingecko.com/en/coins/"+asset
    payload="Observed price and date: "+str(row.to_dict())+" "+price_source+"\nFundamentals: "+str(st.session_state.get(fundkey,"Not loaded; use Check fundamentals."))+"\nInsider filings: "+buys.head(6).to_json(orient="records")+"\nArticles and disclosures: "+claude_ai.public_docs(related,8)
    claude_ai.panel("Argue against this trade","Challenge the research case for "+asset+". Cite supplied URLs for claims, discuss contrary evidence, and name the one missing fact that could change the conclusion.",payload,"challenge_"+market+asset)
    if market == "Stock":
        st.write(f"{owners} distinct purchasing owners in collected Form 4 filings from the last 30 days. Confirm the identity, transaction and filing date in the original disclosure.")
        if not buys.empty:
            st.dataframe(buys.head(10), hide_index=True)
        for item in hits.head(5).itertuples():
            st.write(item.title)
            if str(item.url).startswith("https://"):
                st.link_button("Open disclosure", item.url)
    else:
        st.write("Check trading liquidity, supply changes and the project's disclosures before interpreting momentum.")
        st.dataframe(row.reindex(["Market cap", "24h volume"]).rename("USD").to_frame())
    st.caption(f"Recheck after the next daily quote. A weekly return at or below zero, a monthly return at or below zero, or loss of the monthly lead over {benchmark} removes Review now status.")
    thesis = st.text_area("Research journal — catalyst, contrary evidence and what would change your view", key=f"thesis_{market}_{asset}")
    entry = visible.loc[visible.Asset.eq(asset), fields].copy()
    entry["Benchmark"] = benchmark
    entry["Recorded UTC"] = pd.Timestamp.now(tz="UTC").isoformat()
    entry["Research notes"] = thesis
    st.download_button("Save dated research entry", entry.to_csv(index=False), "research_entry.csv", "text/csv")
    if st.button("Test this screen on five years of daily prices", key="opportunity_validation"):
        import yfinance as yf
        symbol = asset if market == "Stock" else str(row.get("Symbol", "")).upper() + "-USD"
        reference = "SPY" if market == "Stock" else "BTC-USD"
        try:
            if market == "Crypto":
                st.caption(f"Historical proxy uses Yahoo symbol {symbol}. Crypto symbols can be shared by different projects. Confirm the asset identity.")
            prices = yf.download([symbol, reference], period="5y", interval="1d", auto_adjust=True, progress=False, timeout=12)["Close"]
            stats = historical_check(prices[symbol], prices[reference], market)
        except (KeyError, ValueError, TypeError, OSError) as exc:
            st.info(f"Historical comparison unavailable for {symbol}. {type(exc).__name__}")
        else:
            st.caption("Most recent 35% of aligned price history. Every holding period starts one close after the observation and lasts one month. Windows do not overlap. The all-windows row includes every eligible observation. Prices exclude modeled fees and slippage.")
            st.dataframe(stats, hide_index=True)


def historical_check(asset, benchmark, market):
    weekly, monthly = (5, 21) if market == "Stock" else (7, 30)
    prices = pd.concat([asset.rename("asset"), benchmark.rename("benchmark")], axis=1).dropna().sort_index()
    prices = prices[(prices > 0).all(axis=1)]
    returns = prices.pct_change(monthly)
    passed = (prices.asset.pct_change(weekly) > 0) & (returns.asset > 0) & (returns.asset > returns.benchmark)
    forward = prices.shift(-monthly-1) / prices.shift(-1) - 1
    observations = forward.iloc[max(monthly, int(len(prices)*0.65))::monthly].dropna()
    output = []
    for label, sample in [("All windows", observations), ("Review now", observations.loc[passed.reindex(observations.index)])]:
        output.append({"Sample": label, "Windows": len(sample), "Positive windows %": 100*(sample.asset > 0).mean(), "Mean return %": 100*sample.asset.mean(), "Mean vs benchmark (pp)": 100*(sample.asset-sample.benchmark).mean(), "Worst window %": 100*sample.asset.min()})
    return pd.DataFrame(output)
