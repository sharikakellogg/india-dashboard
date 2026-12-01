import streamlit as st
import pandas as pd
import requests
import plotly.graph_objects as go
from datetime import datetime, timezone

st.set_page_config(page_title="India Macro Intelligence", page_icon="🇮🇳", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.block-container{max-width:1480px;padding-top:1.2rem;padding-bottom:2rem}
.hero{background:linear-gradient(120deg,#0b1b2b,#173a50 65%,#22524d);border:1px solid #2a465b;border-radius:18px;padding:27px 30px;margin-bottom:16px}
.kicker{color:#a5c0cf;font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:700}
.hero h1{font-family:Manrope,sans-serif;color:#f7f9fb;font-size:32px;margin:5px 0 8px}
.hero p{color:#c8d7e3;font-size:14px;max-width:1050px;line-height:1.6;margin:0}
[data-testid="stMetric"]{background:#101d2b;border:1px solid #26394d;border-radius:14px;padding:15px 17px}
[data-testid="stMetricLabel"] p{color:#a9b9ca!important;font-size:12px!important;letter-spacing:.04em;text-transform:uppercase}
[data-testid="stMetricValue"]{color:#f4f7fb!important;font-family:Manrope,sans-serif}
section[data-testid="stSidebar"]{background:#0b1420}
section[data-testid="stSidebar"] *{color:#e5edf5}
.note{border-left:3px solid #6a9fb5;padding:10px 14px;background:rgba(105,159,181,.08);border-radius:0 8px 8px 0;color:#52697c;font-size:13px}
</style>
""", unsafe_allow_html=True)

CUTOFF=pd.Timestamp("2026-11-30")
WB={
 "GDP growth":{"code":"NY.GDP.MKTP.KD.ZG","unit":"%","description":"Real GDP growth"},
 "Inflation":{"code":"FP.CPI.TOTL.ZG","unit":"%","description":"Consumer price inflation"},
 "FX reserves":{"code":"FI.RES.TOTL.CD","unit":"USD bn","description":"Total reserves, incl. gold"},
}
WB_API="https://api.worldbank.org/v2/country/IND/indicator/{code}?format=json&per_page=2000"

@st.cache_data(ttl=3600,show_spinner=False)
def fetch_wb(code):
    r=requests.get(WB_API.format(code=code),timeout=25,headers={"User-Agent":"IndiaMacroMonitor/1.0"})
    r.raise_for_status()
    payload=r.json()
    if not payload or len(payload)<2 or payload[1] is None:
        raise ValueError("World Bank returned no observations.")
    records=[{"year":int(item["date"]),"value":float(item["value"])} for item in payload[1] if item.get("value") is not None]
    df=pd.DataFrame(records)
    if df.empty: raise ValueError("No usable observations returned.")
    df=df.groupby("year",as_index=False)["value"].mean().sort_values("year")
    df["year"]=df["year"].astype(int)
    return df[df.year<=CUTOFF.year].copy()

@st.cache_data(ttl=3600,show_spinner=False)
def fetch_fx():
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXINUS"
    r=requests.get(url,timeout=25,headers={"User-Agent":"IndiaMacroMonitor/1.0"})
    r.raise_for_status()
    from io import StringIO
    df=pd.read_csv(StringIO(r.text))
    if df.shape[1]<2: raise ValueError("Unexpected FRED CSV format.")
    df=df.iloc[:,:2].copy()
    df.columns=["date","value"]
    df["date"]=pd.to_datetime(df["date"],errors="coerce")
    df["value"]=pd.to_numeric(df["value"],errors="coerce")
    df=df.dropna().sort_values("date")
    df=df[df.date<=CUTOFF]
    if df.empty: raise ValueError("No daily FX observations available before cutoff.")
    return df

@st.cache_data(ttl=1800,show_spinner=False)
def fetch_flows():
    url="https://www.nseindia.com/api/fiidiiTradeReact"
    s=requests.Session()
    s.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36","Accept":"application/json, text/plain, */*","Accept-Language":"en-US,en;q=0.9","Referer":"https://www.nseindia.com/reports/fii-dii"})
    s.get("https://www.nseindia.com/",timeout=15)
    response=s.get(url,timeout=20)
    response.raise_for_status()
    raw=response.json()
    if isinstance(raw,dict):
        raw=raw.get("data",raw.get("dataArr",raw.get("records",[])))
    if not isinstance(raw,list) or not raw: raise ValueError("NSE returned an empty data set.")
    df=pd.DataFrame(raw)
    # Keep a fail-closed parser: unexpected schema yields a clear unavailable state.
    cols={str(c).lower():c for c in df.columns}
    datecol=next((cols[k] for k in ["date","tradedate","trade_date"] if k in cols),None)
    fpicol=next((cols[k] for k in ["fiinetvalue","fpinetvalue","fpi_net","fii_net","foreignnet"] if k in cols),None)
    diicol=next((cols[k] for k in ["diinetvalue","dii_net","domesticnet"] if k in cols),None)
    if not datecol or not fpicol or not diicol:
        raise ValueError("NSE feed schema changed; unable to safely map the flow fields.")
    out=df[[datecol,fpicol,diicol]].copy()
    out.columns=["date","FPI net","DII net"]
    out["date"]=pd.to_datetime(out["date"],dayfirst=True,errors="coerce")
    for col in ["FPI net","DII net"]:
        out[col]=pd.to_numeric(out[col].astype(str).str.replace(",","",regex=False),errors="coerce")
    out=out.dropna().sort_values("date")
    out=out[out.date<=CUTOFF]
    if out.empty: raise ValueError("No flow observations available before cutoff.")
    return out

def line_chart(df,x,y,title,ytitle,category=False):
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=df[x],y=df[y],mode="lines+markers",line=dict(width=2.6),marker=dict(size=4),hovertemplate=f"{x}: %{{x}}<br>{y}: %{{y:.2f}}<extra></extra>"))
    layout=dict(height=360,margin=dict(l=10,r=10,t=45,b=25),title=dict(text=title,font=dict(size=15)),yaxis_title=ytitle,xaxis_title="",hovermode="x",showlegend=False,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans",size=12),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
    fig.update_layout(**layout)
    if category:
        labels=df[x].astype(str).tolist()
        fig.update_xaxes(type="category",categoryorder="array",categoryarray=labels,tickmode="array",tickvals=labels,ticktext=labels,showgrid=False)
    else: fig.update_xaxes(showgrid=False)
    return fig

with st.sidebar:
    st.markdown("### 🇮🇳 India Macro Intelligence")
    st.caption("Institutional investor country monitor")
    if st.button("↻ Refresh data",use_container_width=True):
        fetch_wb.clear();fetch_fx.clear();fetch_flows.clear();st.rerun()
    st.caption("Cached: FX & annual macro 60 min; flows 30 min.")
    st.divider()
    st.markdown("[World Bank](https://api.worldbank.org/)")
    st.markdown("[FRED](https://fred.stlouisfed.org/)")
    st.markdown("[NSE FPI/DII](https://www.nseindia.com/reports/fii-dii)")

st.markdown("""<div class="hero"><div class="kicker">Country monitor · India</div><h1>India Macro Intelligence</h1><p>Growth, price stability, currency and institutional flows for an international investor. Data cutoff: November 30, 2026. Source publication lags differ by series.</p></div>""",unsafe_allow_html=True)

st.subheader("Currency markets")
try:
    fx=fetch_fx()
    fx_range=st.radio("USD/INR chart history",["3 months","1 year","3 years","Full history"],horizontal=True,index=2,key="fxrange")
    latest_date=fx.date.max()
    start={"3 months":latest_date-pd.DateOffset(months=3),"1 year":latest_date-pd.DateOffset(years=1),"3 years":latest_date-pd.DateOffset(years=3),"Full history":fx.date.min()}[fx_range]
    fv=fx[fx.date>=start].copy()
    latest=fx.iloc[-1];previous=fx.iloc[-2] if len(fx)>1 else latest
    c1,c2,c3=st.columns(3)
    c1.metric("USD / INR",f"₹{latest['value']:.2f}",f"{latest['value']-previous['value']:+.2f} vs prior observation",delta_color="off")
    c2.metric("Latest observation",latest.date.strftime("%d %b %Y"))
    c3.metric("Observations",f"{len(fx):,}")
    st.caption("Daily INR per USD; higher values indicate rupee depreciation. Source: FRED, DEXINUS.")
    st.plotly_chart(line_chart(fv,"date","value","Daily USD/INR · INR per USD","INR per USD"),use_container_width=True)
except Exception as e:
    st.warning(f"FX data unavailable: {e}")
    st.markdown("[Open FRED USD/INR series](https://fred.stlouisfed.org/series/DEXINUS)")

st.subheader("Foreign & domestic institutional flows")
st.caption("Daily cash-market net flows in ₹ crore. NSE figures may be provisional and subject to revision.")
try:
    flows=fetch_flows()
    flow_range=st.radio("Flow chart history",["1 month","3 months","1 year","Full history"],horizontal=True,index=1,key="flowrange")
    flowlatest=flows.date.max()
    start={"1 month":flowlatest-pd.DateOffset(months=1),"3 months":flowlatest-pd.DateOffset(months=3),"1 year":flowlatest-pd.DateOffset(years=1),"Full history":flows.date.min()}[flow_range]
    fview=flows[flows.date>=start].copy()
    last=fview.iloc[-1]
    a,b,c=st.columns(3)
    a.metric("Latest FPI net flow",f"₹{last['FPI net']:,.0f} cr")
    b.metric("Latest DII net flow",f"₹{last['DII net']:,.0f} cr")
    c.metric("Latest date",last.date.strftime("%d %b %Y"))
    fig=go.Figure()
    fig.add_trace(go.Bar(x=fview.date,y=fview["FPI net"],name="FPI net"))
    fig.add_trace(go.Bar(x=fview.date,y=fview["DII net"],name="DII net"))
    fig.update_layout(barmode="group",height=420,margin=dict(l=10,r=10,t=40,b=20),title="Daily FPI & DII net flows",yaxis_title="₹ crore",xaxis_title="",hovermode="x",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans"),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
    st.plotly_chart(fig,use_container_width=True)
    st.download_button("Download flows (CSV)",fview.to_csv(index=False).encode("utf-8"),file_name="india_fpi_dii_daily.csv",mime="text/csv")
except Exception as e:
    st.warning(f"FPI/DII feed unavailable from NSE in this deployment: {e}")
    st.markdown("Use the official [NSE FPI/DII page](https://www.nseindia.com/reports/fii-dii), [NSDL](https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx), or [CDSL](https://www.cdslindia.com/eservices/publications/fiidaily) to check current data. The dashboard does not substitute or fabricate flow values.")

st.subheader("Macro fundamentals · annual context")
st.caption("Annual World Bank series. These data are not real-time and may have publication lags.")
macro={}
for name,meta in WB.items():
    try:macro[name]=fetch_wb(meta["code"])
    except Exception as e:
        st.warning(f"{name} unavailable: {e}")
if macro:
    cols=st.columns(len(macro))
    for col,(name,df) in zip(cols,macro.items()):
        obs=df.iloc[-1]
        value=obs.value/1e9 if name=="FX reserves" else obs.value
        display=f"${value:,.1f} bn" if name=="FX reserves" else f"{value:.1f}%"
        col.metric(name,display)
        col.caption(f"Annual observation · {int(obs.year)}")
    for name,df in macro.items():
        with st.expander(f"{name} historical series",expanded=False):
            range_label=st.radio("History",["10 years","20 years","30 years","Full history"],horizontal=True,key=f"range_{name}")
            yrmin={"10 years":int(df.year.max())-9,"20 years":int(df.year.max())-19,"30 years":int(df.year.max())-29,"Full history":int(df.year.min())}[range_label]
            chartdata=df[df.year>=yrmin].copy()
            if name=="FX reserves":chartdata["value"]=chartdata.value/1e9
            chartdata["year_label"]=chartdata.year.astype(int).astype(str)
            ylabel="USD bn" if name=="FX reserves" else "%"
            st.plotly_chart(line_chart(chartdata,"year_label","value",meta["description"] if False else name,ylabel,True),use_container_width=True)
            st.caption(f"Source code: {WB[name]['code']} · [Raw API](https://api.worldbank.org/v2/country/IND/indicator/{WB[name]['code']}?format=json)")

st.markdown("""<div class="note">Daily FX and FPI/DII flow data are displayed separately from annual World Bank macro indicators. No interpolation is used. Annual year labels are ordered oldest to newest.</div>""",unsafe_allow_html=True)

with st.expander("Sources & methodology"):
    st.markdown("**FX:** FRED DEXINUS, daily INR per US dollar.")
    st.markdown("**FPI/DII:** NSE provisional cash-market flow feed. If the feed is blocked or changes, the dashboard displays an unavailable notice.")
    st.markdown("**Annual macro:** World Bank WDI.")
    st.markdown("**Cutoff:** November 30, 2026; later observations are excluded. This cutoff does not imply all series have a November publication.")
    st.markdown("**Cache:** 60 minutes for FX and annual macro; 30 minutes for FPI/DII. Manual refresh clears caches.")
    st.markdown("**Retrieved (UTC):** "+datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"))
st.caption("INDIA MACRO INTELLIGENCE · Public-source data · Informational only, not investment advice")
