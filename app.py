import streamlit as st
import pandas as pd
import requests
import plotly.graph_objects as go
from datetime import datetime, timezone

st.set_page_config(page_title="India Macro Intelligence",page_icon="🇮🇳",layout="wide")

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
""",unsafe_allow_html=True)

WB={
"GDP growth":{"code":"NY.GDP.MKTP.KD.ZG","unit":"%","description":"Real GDP growth"},
"Inflation":{"code":"FP.CPI.TOTL.ZG","unit":"%","description":"Consumer price inflation"},
"FX reserves":{"code":"FI.RES.TOTL.CD","unit":"USD bn","description":"Total reserves, incl. gold"}
}
WB_API="https://api.worldbank.org/v2/country/IND/indicator/{code}?format=json&per_page=2000"
DATA_CUTOFF=pd.Timestamp("2026-11-30")

@st.cache_data(ttl=3600,show_spinner=False)
def fetch_wb(code):
    r=requests.get(WB_API.format(code=code),timeout=25,headers={"User-Agent":"IndiaMacroMonitor"})
    r.raise_for_status();p=r.json()
    if not p or len(p)<2 or p[1] is None: raise ValueError("No World Bank observations.")
    df=pd.DataFrame([{"year":int(x["date"]),"value":float(x["value"])} for x in p[1] if x.get("value") is not None])
    df=df.groupby("year",as_index=False).mean(numeric_only=True).sort_values("year")
    df["year"]=df.year.astype(int)
    df=df[df.year<=2026]
    return df

# FRED CSV endpoint, daily USD/INR observations. DEXINUS = Indian rupees per US dollar.
@st.cache_data(ttl=3600,show_spinner=False)
def fetch_fx():
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXINUS"
    df=pd.read_csv(url)
    df.columns=["date","value"]
    df["date"]=pd.to_datetime(df.date,errors="coerce")
    df["value"]=pd.to_numeric(df.value,errors="coerce")
    df=df.dropna().sort_values("date")
    df=df[df.date<=DATA_CUTOFF]
    return df

# NSE provisional FPI/FII and DII cash-market trading data.
@st.cache_data(ttl=1800,show_spinner=False)
def fetch_flows():
    url="https://www.nseindia.com/api/fiidiiTradeReact"
    s=requests.Session()
    s.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36","Accept":"application/json, text/plain, */*","Accept-Language":"en-US,en;q=0.9","Referer":"https://www.nseindia.com/reports/fii-dii"})
    s.get("https://www.nseindia.com/",timeout=15)
    r=s.get(url,timeout=20);r.raise_for_status()
    data=r.json()
    if isinstance(data,dict):
        data=data.get("data",data.get("dataArr",data.get("records",[])))
    if not isinstance(data,list) or not data: raise ValueError("NSE returned no flow records.")
    df=pd.DataFrame(data)
    # NSE endpoint field naming has varied; map likely names flexibly.
    def find(candidates):
        for c in candidates:
            if c in df.columns:return c
        lower={str(c).lower():c for c in df.columns}
        for c in candidates:
            if c.lower() in lower:return lower[c.lower()]
        return None
    d=find(["date","tradedate","tradeDate"])
    fnet=find(["fiiNetValue","fpiNetValue","fii_net","fpi_net","foreignNet"])
    dnet=find(["diiNetValue","dii_net","domesticNet"])
    if not d or not fnet or not dnet: raise ValueError("NSE response format changed; field mapping unavailable.")
    out=df[[d,fnet,dnet]].copy();out.columns=["date","FPI net","DII net"]
    out["date"]=pd.to_datetime(out.date,dayfirst=True,errors="coerce")
    for c in ["FPI net","DII net"]:
        out[c]=pd.to_numeric(out[c].astype(str).str.replace(",",""),errors="coerce")
    out=out.dropna().sort_values("date")
    out=out[out.date<=DATA_CUTOFF]
    return out

def chart_line(df,x,y,title,ylabel,ascending_labels=False):
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=df[x],y=df[y],mode="lines",line=dict(width=2.5),marker=dict(size=4),hovertemplate=f"{x}: %{{x}}<br>{y}: %{{y:.2f}}<extra></extra>"))
    fig.update_layout(height=350,margin=dict(l=8,r=8,t=45,b=20),title=dict(text=title,font=dict(size=15)),yaxis_title=ylabel,xaxis_title="",hovermode="x",showlegend=False,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans",size=12),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
    if ascending_labels:
        labels=df[x].astype(str).tolist()
        fig.update_xaxes(type="category",categoryorder="array",categoryarray=labels,tickmode="array",tickvals=labels,ticktext=labels,showgrid=False)
    else: fig.update_xaxes(showgrid=False)
    return fig

with st.sidebar:
    st.markdown("### 🇮🇳 India Macro Intelligence")
    st.caption("Institutional investor country monitor")
    if st.button("↻ Refresh data",use_container_width=True):
        fetch_wb.clear();fetch_fx.clear();fetch_flows.clear();st.rerun()
    st.caption("Automatic refresh: 60 minutes for macro/FX and 30 minutes for flows.")
    st.divider()
    st.markdown("[World Bank](https://api.worldbank.org/)")
    st.markdown("[FRED](https://fred.stlouisfed.org/)")
    st.markdown("[NSE FPI/DII](https://www.nseindia.com/reports/fii-dii)")

st.markdown("""<div class="hero"><div class="kicker">Country monitor · India</div><h1>India Macro Intelligence</h1><p>Track the macro fundamentals, currency and institutional capital flows relevant to an international investor. Data are sourced from public providers; indicators have different publication frequencies and provisionality. Data cutoff: November 30, 2026.</p></div>""",unsafe_allow_html=True)

# Investor-relevant fast data: daily USD/INR and daily flows, plus annual macro context.
st.subheader("Markets & institutional flows")
fx_error=flow_error=wb_errors={}
try: fx=fetch_fx()
except Exception as e: fx=None;fx_error=str(e)
try: flows=fetch_flows()
except Exception as e: flows=None;flow_error=str(e)

range_fx=st.radio("USD/INR history",["3 months","1 year","3 years","Full history"],horizontal=True,index=2,key="fxrange")
if fx is not None and not fx.empty:
    start={"3 months":fx.date.max()-pd.DateOffset(months=3),"1 year":fx.date.max()-pd.DateOffset(years=1),"3 years":fx.date.max()-pd.DateOffset(years=3),"Full history":fx.date.min()}[range_fx]
    fx_view=fx[fx.date>=start].copy()
    latest=fx.iloc[-1];prev=fx.iloc[-2] if len(fx)>1 else latest
    a,b,c=st.columns(3)
    a.metric("USD / INR",f"₹{latest.value:.2f}",f"{latest.value-prev.value:+.2f} vs previous observation",delta_color="off")
    b.metric("Latest FX observation",latest.date.strftime("%d %b %Y"))
    c.metric("Observations loaded",f"{len(fx):,}",caption="Daily FRED series")
    st.plotly_chart(chart_line(fx_view,"date","value","Daily USD/INR · INR per USD","INR per USD"),use_container_width=True)
else:
    st.warning(f"Daily FX data could not be loaded from FRED. {fx_error}")

st.subheader("Foreign and domestic institutional flows")
st.caption("Daily cash-market net investment/trading data; values are ₹ crore. NSE data may be provisional and can be revised.")
if flows is not None and not flows.empty:
    period=st.radio("Flow display",["1 month","3 months","1 year","Full history"],horizontal=True,index=1,key="flowrange")
    cut={"1 month":flows.date.max()-pd.DateOffset(months=1),"3 months":flows.date.max()-pd.DateOffset(months=3),"1 year":flows.date.max()-pd.DateOffset(years=1),"Full history":flows.date.min()}[period]
    fv=flows[flows.date>=cut].copy()
    last=fv.iloc[-1]
    col1,col2,col3=st.columns(3)
    col1.metric("Latest FPI net flow",f"₹{last['FPI net']:,.0f} cr",caption=last.date.strftime("%d %b %Y"))
    col2.metric("Latest DII net flow",f"₹{last['DII net']:,.0f} cr",caption=last.date.strftime("%d %b %Y"))
    col3.metric("Latest trading date",last.date.strftime("%d %b %Y"))
    fig=go.Figure()
    fig.add_trace(go.Bar(x=fv.date,y=fv["FPI net"],name="FPI net"))
    fig.add_trace(go.Bar(x=fv.date,y=fv["DII net"],name="DII net"))
    fig.update_layout(barmode="group",height=420,margin=dict(l=10,r=10,t=40,b=20),title="Daily FPI & DII net flows",yaxis_title="₹ crore",xaxis_title="",hovermode="x",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans"),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
    st.plotly_chart(fig,use_container_width=True)
    st.download_button("Download FPI/DII flows (CSV)",fv.to_csv(index=False).encode(),file_name="india_fpi_dii_daily.csv",mime="text/csv")
else:
    st.warning(f"Daily FPI/DII data could not be retrieved automatically in this deployment. {flow_error}")
    st.markdown("Use the official [NSE FPI/DII page](https://www.nseindia.com/reports/fii-dii), [NSDL](https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx), or [CDSL](https://www.cdslindia.com/eservices/publications/fiidaily) for current data. The dashboard will not fabricate or silently substitute flow values.")

st.subheader("Macro fundamentals · annual context")
st.caption("These series are annual and may lag current market data. They are not intended as real-time indicators.")
wbdata={}
for name,m in WB.items():
    try:wbdata[name]=fetch_wb(m["code"])
    except Exception as e:wb_errors[name]=str(e)
if wbdata:
    kcols=st.columns(len(wbdata))
    for c,(name,df) in zip(kcols,wbdata.items()):
        row=df.iloc[-1]
        val=row.value/1e9 if name=="FX reserves" else row.value
        label=f"${val:,.1f} bn" if name=="FX reserves" else f"{val:.1f}%"
        c.metric(name,label,caption=f"Annual · {int(row.year)}")
    tabs=st.tabs(list(wbdata.keys()))
    for tab,(name,df) in zip(tabs,wbdata.items()):
        with tab:
            yrs=st.radio(f"Range · {name}",["10 years","20 years","30 years","Full history"],horizontal=True,key=f"wb_{name}")
            cutyear={"10 years":df.year.max()-9,"20 years":df.year.max()-19,"30 years":df.year.max()-29,"Full history":df.year.min()}[yrs]
            d=df[df.year>=cutyear].copy()
            if name=="FX reserves":d["value"]=d.value/1e9
            d["year_label"]=d.year.astype(int).astype(str)
            # Explicit ascending categorical order fixes reverse/inverted year labels.
            st.plotly_chart(chart_line(d,"year_label","value",WB[name]["description"],"USD bn" if name=="FX reserves" else "%",True),use_container_width=True)
st.markdown("""<div class="note">Definitions matter: USD/INR is a daily market-data series; FPI and DII are daily cash-market flow data (NSE figures may be provisional); World Bank GDP, inflation and reserves are annual context. The data frequencies are intentionally separated rather than presented as if they were comparable.</div>""",unsafe_allow_html=True)

with st.expander("Sources, methodology & caveats"):
    st.markdown("**Daily USD/INR:** FRED series DEXINUS (Indian rupees per U.S. dollar).")
    st.markdown("**FPI/DII flows:** NSE provisional institutional trading data. Daily values may change after custodial confirmation; use NSDL/CDSL for confirmed/official flow reports.")
    st.markdown("**Annual macro context:** World Bank WDI. Latest available observation may be older than the current calendar year.")
    st.markdown("**Data cutoff:** November 30, 2026; observations after the cutoff are excluded. This does not mean every indicator has a November 2026 observation.\n\n**Refresh:** manual refresh button; data cache is one hour (FX and annual macro) and 30 minutes (flow data).")
    for name,m in WB.items():
        st.markdown(f"- {name}: `{m['code']}` [API](https://api.worldbank.org/v2/country/IND/indicator/{m['code']}?format=json)")
    st.markdown("**Retrieved (UTC):** "+datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"))
st.caption("INDIA MACRO INTELLIGENCE · Public-source data · Informational only, not investment advice")
