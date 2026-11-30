import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from datetime import datetime, timezone

st.set_page_config(page_title="India Macro & Capital Flows Monitor", layout="wide")
DATA_DIR=Path(__file__).parent/"data"
st.title("India Macro & Capital Flows Monitor")
st.caption("Growth • Inflation • Monetary policy • INR • Institutional flows")

refresh_file=DATA_DIR/"refresh_metadata.json"
if refresh_file.exists():
    import json
    meta=json.loads(refresh_file.read_text())
    st.caption(f"Last successful pipeline refresh (UTC): {meta.get('last_successful_refresh_utc','Not recorded')}")
else:
    st.warning("Refresh metadata not found yet.")

period=st.selectbox("Historical window",["1 year","3 years","5 years","Maximum"],index=2)
years={"1 year":1,"3 years":3,"5 years":5,"Maximum":1000}[period]
cutoff=pd.Timestamp.now(tz="UTC").tz_localize(None)-pd.DateOffset(years=years)

series_info={
    "gdp_growth":{"title":"Real GDP Growth","unit":"% year-on-year","frequency":"Quarterly","source":"MoSPI / NSO"},
    "cpi_inflation":{"title":"CPI Inflation (Combined)","unit":"% year-on-year","frequency":"Monthly","source":"MoSPI / NSO"},
    "iip_growth":{"title":"Industrial Production (IIP) Growth","unit":"% year-on-year","frequency":"Monthly","source":"MoSPI / NSO"},
    "repo_rate":{"title":"RBI Repo Rate","unit":"%","frequency":"Policy decision","source":"Reserve Bank of India"},
    "usd_inr":{"title":"USD/INR","unit":"INR per USD","frequency":"Daily","source":"FBIL / RBI reference rate (pipeline source disclosed in metadata)"},
    "fx_reserves":{"title":"Foreign Exchange Reserves","unit":"USD billion","frequency":"Weekly","source":"Reserve Bank of India"},
    "fpi_equity":{"title":"FPI/FII Net Equity Flows","unit":"₹ crore","frequency":"Daily (displayed monthly)","source":"NSE FII/DII trading activity"},
    "dii_equity":{"title":"DII Net Equity Flows","unit":"₹ crore","frequency":"Daily (displayed monthly)","source":"NSE FII/DII trading activity"},
}
def load_series(key):
    p=DATA_DIR/f"{key}.csv"
    if not p.exists(): return pd.DataFrame()
    df=pd.read_csv(p)
    if "date" not in df.columns or "value" not in df.columns:return pd.DataFrame()
    df["date"]=pd.to_datetime(df["date"],errors="coerce")
    df["value"]=pd.to_numeric(df["value"],errors="coerce")
    return df.dropna(subset=["date","value"]).sort_values("date")

def show_chart(key):
    info=series_info[key]
    df=load_series(key)
    if df.empty:
        st.warning(f"No observations loaded for {info['title']}. See the source-status and refresh logs.")
        return
    df=df[df.date>=cutoff]
    latest=df.iloc[-1]
    cols=st.columns(3)
    cols[0].metric("Latest observation",f"{latest.value:,.2f} {info['unit']}")
    cols[1].metric("Observation date",latest.date.strftime("%Y-%m-%d"))
    cols[2].metric("Observations",len(df))
    fig=px.line(df,x="date",y="value",title=info["title"],markers=False)
    fig.update_layout(yaxis_title=info["unit"],xaxis_title="",hovermode="x unified")
    st.plotly_chart(fig,use_container_width=True)
    st.caption(f"Frequency: {info['frequency']} | Source: {info['source']}")
    if "source_url" in df.columns and df["source_url"].dropna().astype(str).any():
        st.caption(f"Source URL (recorded in dataset): {df['source_url'].dropna().iloc[-1]}")

tab1,tab2,tab3,tab4=st.tabs(["Growth & Inflation","Policy & Currency","Capital Flows","Data & Verification"])
with tab1:
    for key in ["gdp_growth","cpi_inflation","iip_growth"]: show_chart(key)
with tab2:
    for key in ["repo_rate","usd_inr","fx_reserves"]: show_chart(key)
    st.info("USD/INR is quoted as rupees per US dollar. A higher rate means INR depreciation against USD.")
with tab3:
    fpi=load_series("fpi_equity")
    dii=load_series("dii_equity")
    fx=load_series("usd_inr")
    if not fpi.empty or not dii.empty:
        f=pd.concat([fpi.assign(investor="FPI/FII"),dii.assign(investor="DII")],ignore_index=True)
        f=f[f.date>=cutoff]
        if not f.empty:
            fig=px.bar(f,x="date",y="value",color="investor",barmode="group",title="Monthly net equity flows (₹ crore)")
            fig.update_layout(yaxis_title="₹ crore",xaxis_title="")
            st.plotly_chart(fig,use_container_width=True)
            st.caption("Daily net flows aggregated by calendar month. Positive = net buying; negative = net selling.")
    else:
        st.warning("Flow datasets are not available yet.")
    if not fx.empty:
        fx=fx[fx.date>=cutoff].copy()
        fx["month"]=fx.date.dt.to_period("M").dt.to_timestamp()
        monthly=fx.groupby("month",as_index=False).last()
        fig=px.line(monthly,x="month",y="value",title="USD/INR monthly closing/last available observation")
        fig.update_layout(yaxis_title="INR per USD",xaxis_title="")
        st.plotly_chart(fig,use_container_width=True)
with tab4:
    import json
    status_path=DATA_DIR/"source_status.json"
    if status_path.exists():
        status=json.loads(status_path.read_text())
        st.json(status)
    else: st.write("Source-status file will be created by the refresh pipeline.")
    st.markdown("### Download datasets")
    for key,info in series_info.items():
        p=DATA_DIR/f"{key}.csv"
        if p.exists():
            st.download_button(f"Download {info['title']} CSV",p.read_bytes(),file_name=f"{key}.csv",mime="text/csv",key=key)
    all_files=[(DATA_DIR/f"{k}.csv") for k in series_info if (DATA_DIR/f"{k}.csv").exists()]
    if all_files:
        combined=[]
        for k in series_info:
            df=load_series(k)
            if not df.empty: df=df.assign(series=k,unit=series_info[k]["unit"]);combined.append(df)
        if combined:
            st.download_button("Download combined data",pd.concat(combined,ignore_index=True).to_csv(index=False).encode(),file_name="india_macro_combined.csv",mime="text/csv")
    st.markdown("### Methodology and caveats")
    st.markdown("""
- Series are stored as date/value CSV files. The dashboard never invents missing observations.
- The pipeline records retrieval time separately from each series' latest observation date.
- Source failures are reported; the previous successful dataset is retained.
- FPI and DII flow series are net equity activity, not total portfolio flows.
- Monthly flow charts aggregate daily values by calendar month.
- Sources and data access methods may differ by series; inspect `source_status.json` and the repository README.
""")
