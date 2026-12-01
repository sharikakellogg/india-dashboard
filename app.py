import streamlit as st
import pandas as pd
import requests
import plotly.graph_objects as go
from datetime import datetime, timezone

st.set_page_config(page_title="India Macro Intelligence | Investor Monitor", page_icon="🇮🇳", layout="wide")

# ---------- Style ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.block-container{padding-top:1.25rem;padding-bottom:2rem;max-width:1480px}
.hero{background:linear-gradient(120deg,#0b1b2b,#16364a 62%,#1b4744);border:1px solid #29465a;border-radius:20px;padding:28px 32px;margin-bottom:18px}
.kicker{color:#9bb9c9;font-size:11px;letter-spacing:.18em;text-transform:uppercase;font-weight:700}
.hero h1{font-family:Manrope,sans-serif;color:#f5f8fb;font-size:32px;margin:6px 0 8px}
.hero p{color:#cad8e3;font-size:14px;max-width:1000px;line-height:1.6;margin:0}
[data-testid="stMetric"]{background:#101d2b;border:1px solid #26394d;border-radius:14px;padding:16px 18px}
[data-testid="stMetricLabel"] p{color:#a9b9ca!important;font-size:12px!important;letter-spacing:.04em;text-transform:uppercase}
[data-testid="stMetricValue"]{color:#f4f7fb!important;font-family:Manrope,sans-serif}
section[data-testid="stSidebar"]{background:#0b1420}
section[data-testid="stSidebar"] *{color:#e5edf5}
.section-title{font-family:Manrope,sans-serif;font-weight:750;color:#1e3347;font-size:22px;margin:16px 0 3px}
.section-sub{color:#667b8e;font-size:13px;margin-bottom:12px}
.note{border-left:3px solid #6a9fb5;padding:10px 14px;background:rgba(105,159,181,.08);border-radius:0 8px 8px 0;color:#52697c;font-size:13px}
.small-muted{color:#718296;font-size:12px}
</style>
""",unsafe_allow_html=True)

INDICATORS={
 "GDP growth":{"code":"NY.GDP.MKTP.KD.ZG","unit":"%","description":"Real GDP growth, annual","group":"Growth & prices","format":".1f","interpretation":"Growth captures expansion in real economic output. It does not, on its own, describe earnings growth or market returns."},
 "Inflation":{"code":"FP.CPI.TOTL.ZG","unit":"%","description":"Consumer price inflation, annual","group":"Growth & prices","format":".1f","interpretation":"Inflation is the annual change in consumer prices and informs purchasing power, policy trade-offs and nominal planning."},
 "USD/INR":{"code":"PA.NUS.FCRF","unit":"INR per USD","description":"Official exchange rate","group":"Currency & external","format":".2f","interpretation":"The annual official exchange rate is expressed as rupees per US dollar. A higher value means a weaker rupee against the dollar."},
 "FX reserves":{"code":"FI.RES.TOTL.CD","unit":"USD bn","description":"Total reserves, including gold","group":"Currency & external","format":".1f","interpretation":"Total reserve assets, including gold, provide a broad buffer indicator. This series is not equivalent to RBI headline foreign-currency reserves excluding gold."},
 "Current account":{"code":"BN.CAB.XOKA.GD.ZS","unit":"% of GDP","description":"Current account balance","group":"Currency & external","format":".1f","interpretation":"The current-account balance as a share of GDP. Negative readings indicate a deficit; interpretation depends on financing and composition."},
 "Government debt":{"code":"GC.DOD.TOTL.GD.ZS","unit":"% of GDP","description":"Central government debt","group":"Fiscal position","format":".1f","interpretation":"The World Bank central-government debt series. Coverage and definitions may differ from India's domestic fiscal publications."}
}
API="https://api.worldbank.org/v2/country/IND/indicator/{code}?format=json&per_page=2000"

@st.cache_data(ttl=3600,show_spinner=False)
def fetch(code):
    r=requests.get(API.format(code=code),timeout=25,headers={"User-Agent":"IndiaMacroMonitor/2.0"})
    r.raise_for_status()
    payload=r.json()
    if not payload or len(payload)<2 or payload[1] is None: raise ValueError("No observations returned.")
    rows=[{"year":int(x["date"]),"value":float(x["value"])} for x in payload[1] if x.get("value") is not None]
    df=pd.DataFrame(rows)
    if df.empty: raise ValueError("No usable observations returned.")
    # Explicitly ensure annual integer years, no interpolation, no duplicates.
    df["year"]=df["year"].astype(int)
    df=df.groupby("year",as_index=False)["value"].mean().sort_values("year")
    return df

@st.cache_data(ttl=3600,show_spinner=False)
def fetch_all():
    data,errors={},{}
    for n,m in INDICATORS.items():
        try:data[n]=fetch(m["code"])
        except Exception as e:errors[n]=str(e)
    return data,errors

def insight(name, last, prev=None):
    v=last.value
    if name=="GDP growth":
        if v>=6: return "Growth momentum is strong by this indicator's historical reading." 
        if v>=3: return "Growth remains positive, but is more moderate than a high-growth reading."
        return "Growth is subdued; assess the cycle and base effects alongside this annual reading."
    if name=="Inflation":
        if v<=4: return "Inflation is relatively low on this reading; policy and price trends still warrant context."
        if v<=6: return "Inflation sits in a moderate range; assess against the policy target and recent momentum."
        return "Inflation is elevated; consider implications for policy, real rates and household purchasing power."
    if name=="USD/INR":
        if prev is not None and v>prev: return "The annual rate has risen versus the prior observation, indicating rupee depreciation on this measure."
        if prev is not None and v<prev: return "The annual rate has fallen versus the prior observation, indicating rupee appreciation on this measure."
        return "Assess the exchange-rate trend alongside inflation differentials, flows and external balances."
    if name=="FX reserves": return "Reserve levels provide a broad external buffer measure; coverage, liquidity and reserve adequacy matter beyond the headline."
    if name=="Current account":
        return "A deficit indicates net current-account outflows; assess its size, composition and financing."
    if name=="Government debt": return "Debt sustainability depends on growth, interest costs, fiscal balance, maturity and currency composition—not this ratio alone."
    return "Consider this series alongside related macro indicators."

# Sidebar for source controls only
with st.sidebar:
    st.markdown("### 🇮🇳 India Macro Intelligence")
    st.caption("Institutional investor country monitor")
    st.divider()
    if st.button("↻ Refresh source data",use_container_width=True):
        fetch.clear();fetch_all.clear();st.rerun()
    st.caption("Data cache: up to 60 minutes. Manual refresh requests a fresh pull.")
    st.divider()
    st.markdown("**Source**")
    st.markdown("[World Bank Indicators API](https://api.worldbank.org/)")
    st.markdown("[India WDI profile](https://data.worldbank.org/country/india)")

st.markdown("""<div class="hero"><div class="kicker">Country monitor · India</div>
<h1>India Macro Intelligence</h1>
<p>Monitor growth, price stability, currency trends, external buffers and fiscal position. Designed as a macro starting point for international investors—not a market forecast or investment recommendation.</p></div>""",unsafe_allow_html=True)

with st.spinner("Loading World Bank annual series..."): data,errors=fetch_all()

# Historical control is deliberately placed in the main content, not hidden in sidebar.
st.markdown('<div class="section-title">Historical coverage</div>',unsafe_allow_html=True)
st.markdown('<div class="section-sub">Choose the history displayed in the charts. Annual observations only; no interpolation.</div>',unsafe_allow_html=True)
window=st.radio("Chart range",["10 years","20 years","30 years","Full history"],horizontal=True,index=2,label_visibility="collapsed")
year_start={"10 years":2014,"20 years":2004,"30 years":1994,"Full history":0}[window]
filtered={n:df[df.year>=year_start].copy() if year_start else df.copy() for n,df in data.items()}

st.markdown('<div class="section-title">Macro snapshot</div>',unsafe_allow_html=True)
st.markdown('<div class="section-sub">Latest available annual observation for each series. Publication years differ across indicators.</div>',unsafe_allow_html=True)
order=["GDP growth","Inflation","USD/INR","FX reserves","Current account","Government debt"]
for names in [order[:3],order[3:]]:
    cols=st.columns(3)
    for c,n in zip(cols,names):
        if n in data and not data[n].empty:
            df=data[n];last=df.iloc[-1];prev=df.iloc[-2].value if len(df)>1 else None
            val=last.value/1e9 if n=="FX reserves" else last.value
            if n=="FX reserves":display=f"${val:,.1f}bn"
            elif n=="USD/INR":display=f"₹{val:,.2f}"
            else:display=f"{val:,.1f}%"
            delta=None
            if prev is not None:
                pv=prev/1e9 if n=="FX reserves" else prev
                delta=f"{val-pv:+.2f} vs prior observation"
            c.metric(n,display,delta=delta,delta_color="off")
            c.caption(f"{int(last.year)} · {INDICATORS[n]['description']}")
        else:c.metric(n,"Unavailable")
if errors:
    with st.expander("Data retrieval status",expanded=False):
        st.warning("Unavailable series are not replaced with fabricated values.")
        for n,e in errors.items():st.write(f"**{n}:** {e}")

st.markdown('<div class="section-title">Macro trends</div>',unsafe_allow_html=True)
st.markdown('<div class="section-sub">Annual observations. Hover for exact values. Axis labels are integer years without decimal or thousands separators.</div>',unsafe_allow_html=True)
specs=[("Growth & prices",["GDP growth","Inflation"]),("Currency & external resilience",["USD/INR","FX reserves","Current account"]),("Fiscal position",["Government debt"])]
for section,names in specs:
    st.markdown(f"**{section}**")
    avail=[n for n in names if n in filtered and not filtered[n].empty]
    cols=st.columns(2) if len(avail)>1 else st.columns(1)
    for i,n in enumerate(avail):
        df=filtered[n].copy()
        if n=="FX reserves":df["value"]=df.value/1e9
        fig=go.Figure()
        fig.add_trace(go.Scatter(x=df.year.astype(str),y=df.value,mode="lines+markers",name=n,line=dict(width=2.6),marker=dict(size=5),hovertemplate="Year: %{x}<br>Value: %{y:.2f}<extra></extra>"))
        fig.update_layout(height=350,margin=dict(l=12,r=12,t=48,b=24),title=dict(text=INDICATORS[n]["description"],font=dict(size=15)),xaxis_title="",yaxis_title=INDICATORS[n]["unit"],hovermode="x",showlegend=False,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans",size=12),xaxis=dict(type="category",tickmode="array",tickvals=df.year.astype(str).tolist(),ticktext=df.year.astype(str).tolist(),showgrid=False,automargin=True),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
        cols[i%len(cols)].plotly_chart(fig,use_container_width=True)
        last=df.iloc[-1];prior=df.iloc[-2].value if len(df)>1 else None
        with cols[i%len(cols)].expander(f"Investor context · {n}",expanded=False):
            st.write(insight(n,last,prior))
            st.caption(INDICATORS[n]["interpretation"])
    if section=="Currency & external resilience":
        st.markdown('<div class="note">USD/INR is quoted as rupees per US dollar; rising values indicate depreciation. Reserves and the current account are complementary indicators, not a complete external-risk assessment.</div>',unsafe_allow_html=True)
    if section=="Fiscal position":
        st.markdown('<div class="note">This is the World Bank central-government debt series. Do not assume it is directly comparable to domestic headline debt metrics without checking definitions and coverage.</div>',unsafe_allow_html=True)

# Summary panel of latest values and preceding observation, useful as a quick analytical scan
st.markdown('<div class="section-title">Change versus prior observation</div>',unsafe_allow_html=True)
rows=[]
for n,df in data.items():
    if len(df)>1:
        latest=df.iloc[-1];prev=df.iloc[-2]
        rows.append({"Indicator":n,"Latest year":int(latest.year),"Latest value":latest.value/1e9 if n=="FX reserves" else latest.value,"Prior year":int(prev.year),"Prior value":prev.value/1e9 if n=="FX reserves" else prev.value,"Change":latest.value-prev.value})
if rows:
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)

st.markdown('<div class="section-title">Download & source documentation</div>',unsafe_allow_html=True)
if data:
    allrows=[]
    for n,df in filtered.items():
        if n in data and not df.empty:
            o=df.copy();o["indicator"]=n;o["unit"]=INDICATORS[n]["unit"];allrows.append(o)
    if allrows:
        out=pd.concat(allrows,ignore_index=True)[["indicator","year","value","unit"]]
        st.download_button("Download selected history (CSV)",out.to_csv(index=False).encode("utf-8"),file_name="india_macro_indicators.csv",mime="text/csv")
with st.expander("Methodology, definitions & source links"):
    st.markdown("**Source:** World Bank World Development Indicators API. Annual observations; no interpolation. Latest observation years differ by series. Values may be revised.")
    for n,m in INDICATORS.items():
        url=f"https://api.worldbank.org/v2/country/IND/indicator/{m['code']}?format=json"
        st.markdown(f"- **{n}** — {m['description']} ({m['unit']}); code `{m['code']}`. [Raw API]({url})")
        st.caption(m["interpretation"])
    st.markdown("**Retrieval time (UTC):** "+datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
st.caption("INDIA MACRO INTELLIGENCE · Public-source data · World Bank WDI · Informational only, not investment advice")
