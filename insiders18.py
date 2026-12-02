import pandas as pd


def purchase_context(trades):
    p=trades.loc[trades.transaction_code.eq("P")&trades.acquired_disposed.eq("A")].copy()
    before=pd.to_numeric(p.holdings_after,errors="coerce")-pd.to_numeric(p.shares,errors="coerce")
    p["Holding increase %"]=100*p.shares/before.where(before.gt(0))
    p["Observed cadence"]="Insufficient history"
    for _,group in p[p.form_type.fillna("").ne("4/A")].groupby(["ticker","owner_name"]):
        dates=pd.to_datetime(group.trade_date,errors="coerce").dropna().drop_duplicates().sort_values()
        gaps=dates.diff().dt.days.dropna().tail(3)
        if len(gaps)==3 and gaps.min()>=5 and gaps.max()-gaps.min()<=4:
            p.loc[group.index,"Observed cadence"]=f"Last 3 intervals: {int(gaps.min())}–{int(gaps.max())} days"
    return p[["ticker","owner_name","owner_title","form_type","total_value","Holding increase %","trade_date","filing_date","Observed cadence","filing_url"]]
