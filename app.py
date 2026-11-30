import streamlit as st
import pandas as pd
import requests
import plotly.graph_objects as go
from datetime import datetime, timezone

st.set_page_config(page_title="India Macro Intelligence | LP Monitor", page_icon="🇮🇳", layout="wide")

# ---------- Visual system ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.block-container {padding-top:1.7rem;padding-bottom:2.4rem;max-width:1440px;}
[data-testid="stMetric"] {background:#101d2b;border:1px solid #26394d;border-radius:14px;padding:18px 20px;}
[data-testid="stMetricLabel"] p {color:#a9b9ca !important;font-size:13px !important;letter-spacing:.04em;text-transform:uppercase;}
[data-testid="stMetricValue"] {color:#f4f7fb !important;font-family:Manrope,sans-serif;}
[data-testid="stMetricDelta"] {font-size:12px;}
section[data-testid="stSidebar"] {background:#0b1420;}
section[data-testid="stSidebar"] * {color:#e5edf5;}
.hero {background:linear-gradient(120deg,#102438 0%,#16364a 50%,#173c3b 100%);border:1px solid #27465a;border-radius:20px;padding:30px 34px;margin:0 0 22px 0;}
.hero-kicker {font-size:12px;letter-spacing:.17em;text-transform:uppercase;color:#91b6c8;font-weight:700;}
.hero-title {font-family:Manrope,sans-serif;font-size:34px;font-weight:800;color:#f5f8fb;line-height:1.2;margin-top:8px;}
.hero-sub {color:#c5d3df;font-size:15px;max-width:900px;margin-top:10px;line-height:1.65;}
.section-title {font-family:Manrope,sans-serif;font-weight:700;color:#1e3347;font-size:23px;margin:18px 0 4px 0;}
.section-sub {color:#667b8e;font-size:13px;margin-bottom:14px;}
.note {border-left:3px solid #6a9fb5;padding:10px 14px;background:rgba(105,159,181,.08);border-radius:0 8px 8px 0;color:#52697c;font-size:13px;}
.small-muted {color:#718296;font-size:12px;}
hr {margin:1.2rem 0;}
</style>
""", unsafe_allow_html=True)

INDICATORS = {
    "GDP growth": {"code":"NY.GDP.MKTP.KD.ZG", "unit":"%", "description":"Real GDP growth, annual", "group":"Growth & prices", "format":".1f"},
    "Inflation": {"code":"FP.CPI.TOTL.ZG", "unit":"%", "description":"Consumer price inflation, annual", "group":"Growth & prices", "format":".1f"},
    "USD/INR": {"code":"PA.NUS.FCRF", "unit":"INR per USD", "description":"Official exchange rate", "group":"Currency & external", "format":".2f"},
    "FX reserves": {"code":"FI.RES.TOTL.CD", "unit":"USD bn", "description":"Total reserves, including gold", "group":"Currency & external", "format":".1f"},
    "Current account": {"code":"BN.CAB.XOKA.GD.ZS", "unit":"% of GDP", "description":"Current account balance", "group":"Currency & external", "format":".1f"},
    "Government debt": {"code":"GC.DOD.TOTL.GD.ZS", "unit":"% of GDP", "description":"Central government debt", "group":"Fiscal position", "format":".1f"},
}
API = "https://api.worldbank.org/v2/country/IND/indicator/{code}?format=json&per_page=2000"

@st.cache_data(ttl=3600, show_spinner=False)
def fetch(code):
    response = requests.get(API.format(code=code), timeout=25, headers={"User-Agent":"IndiaMacroMonitor/1.0"})
    response.raise_for_status()
    payload = response.json()
    if not payload or len(payload)<2 or payload[1] is None:
        raise ValueError("The source returned no observations.")
    rows = [{"year":int(x["date"]),"value":float(x["value"])} for x in payload[1] if x.get("value") is not None]
    df = pd.DataFrame(rows).sort_values("year")
    if df.empty: raise ValueError("No usable observations returned.")
    return df

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_all():
    data, errors = {}, {}
    for name, meta in INDICATORS.items():
        try: data[name] = fetch(meta["code"])
        except Exception as e: errors[name] = str(e)
    return data, errors

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### 🇮🇳 India Macro Intelligence")
    st.caption("Investor-oriented macro monitor")
    st.divider()
    window = st.selectbox("Historical view", ["10 years","20 years","30 years","Full series"], index=2)
    year_start = {"10 years":2014,"20 years":2004,"30 years":1994,"Full series":0}[window]
    if st.button("↻ Refresh source data", use_container_width=True):
        fetch.clear(); fetch_all.clear(); st.rerun()
    st.caption("Source data cached for up to 60 minutes. Refresh to request a new pull.")
    st.divider()
    st.markdown("**Data provider**")
    st.markdown("[World Bank Indicators API](https://api.worldbank.org/)")
    st.markdown("[India country profile](https://data.worldbank.org/country/india)")

# ---------- Header ----------
st.markdown("""
<div class="hero">
  <div class="hero-kicker">Country monitor · India</div>
  <div class="hero-title">India Macro Intelligence</div>
  <div class="hero-sub">A data-led view of India's growth, price stability, currency, external balance and sovereign fiscal position — designed as a starting point for international investors assessing the macro environment.</div>
</div>
""", unsafe_allow_html=True)

with st.spinner("Loading public macroeconomic series from the World Bank..."):
    data, errors = fetch_all()

# Period filter, without dropping latest-observation KPI values
filtered = {name: df[df.year>=year_start].copy() if year_start else df.copy() for name,df in data.items()}

# KPI cards, grouped in a logical order
st.markdown('<div class="section-title">Macro snapshot</div>', unsafe_allow_html=True)
st.markdown('<div class="section-sub">Latest observation available in each source series. Indicators may have different reporting years.</div>', unsafe_allow_html=True)
metric_order=["GDP growth","Inflation","USD/INR","FX reserves","Current account","Government debt"]
for row_names in [metric_order[:3], metric_order[3:]]:
    cols=st.columns(3)
    for col,name in zip(cols,row_names):
        if name in data and not data[name].empty:
            df=data[name]; last=df.iloc[-1]; value=last.value/1e9 if name=="FX reserves" else last.value
            unit=INDICATORS[name]["unit"]
            if name=="FX reserves": display=f"${value:,.1f} bn"
            elif name=="USD/INR": display=f"₹{value:,.2f}"
            else: display=f"{value:,.1f}%"
            prev=df.iloc[-2].value if len(df)>1 else None
            prev=prev/1e9 if name=="FX reserves" and prev is not None else prev
            delta=None
            if prev is not None:
                delta_value=value-prev
                delta=f"{delta_value:+.2f} vs prior observation"
            col.metric(name,display,delta=delta,delta_color="off")
            col.caption(f"{int(last.year)} · {INDICATORS[name]['description']}")
        else:
            col.metric(name,"Unavailable")
            col.caption(errors.get(name,"No observations returned"))

# Simple data availability overview
if errors:
    with st.expander("Data retrieval status / unavailable series", expanded=False):
        st.warning("Some indicators could not be retrieved during this session. The dashboard does not substitute or fabricate values.")
        for k,e in errors.items(): st.write(f"**{k}:** {e}")

# Charts and commentary labels
st.markdown('<div class="section-title">Macro trends</div>', unsafe_allow_html=True)
st.markdown('<div class="section-sub">Annual series. Select the historical window in the sidebar. Hover over chart points for exact observations.</div>', unsafe_allow_html=True)

chart_specs = [
    ("Growth & prices", ["GDP growth","Inflation"]),
    ("Currency & external resilience", ["USD/INR","FX reserves","Current account"]),
    ("Fiscal position", ["Government debt"]),
]

for section, names in chart_specs:
    st.markdown(f"**{section}**")
    available=[n for n in names if n in filtered and not filtered[n].empty]
    if not available:
        st.info("No series available for this section."); continue
    chartcols=st.columns(2) if len(available)>1 else st.columns(1)
    for i,name in enumerate(available):
        df=filtered[name].copy()
        if name=="FX reserves": df["value"]=df.value/1e9
        ylabel=INDICATORS[name]["unit"]
        title=INDICATORS[name]["description"]
        fig=go.Figure()
        fig.add_trace(go.Scatter(x=df.year,y=df.value,mode="lines+markers",name=name,line=dict(width=2.8),marker=dict(size=5),hovertemplate="Year: %{x}<br>Value: %{y:.2f}<extra></extra>"))
        fig.update_layout(height=330,margin=dict(l=10,r=15,t=40,b=20),title=dict(text=title,font=dict(size=15)),xaxis_title="",yaxis_title=ylabel,hovermode="x",showlegend=False,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans",size=12),xaxis=dict(showgrid=False),yaxis=dict(gridcolor="rgba(120,140,160,.18)"))
        chartcols[i%len(chartcols)].plotly_chart(fig,use_container_width=True)
    if section=="Currency & external resilience":
        st.markdown('<div class="note">A rising USD/INR series indicates that more rupees are required to buy one US dollar — i.e., INR depreciation. Reserve levels and current-account balance provide complementary, but not exhaustive, views of external resilience.</div>',unsafe_allow_html=True)
    elif section=="Growth & prices":
        st.markdown('<div class="note">Growth and inflation are shown together as core macro outcomes; neither chart alone is a comprehensive assessment of economic quality or investor risk.</div>',unsafe_allow_html=True)
    elif section=="Fiscal position":
        st.markdown('<div class="note">The government-debt indicator is sourced from the World Bank’s central-government series. Definitions and reporting coverage may differ from India-specific fiscal publications.</div>',unsafe_allow_html=True)

# Download consolidated dataset
st.divider()
st.markdown('<div class="section-title">Download & source documentation</div>', unsafe_allow_html=True)
if data:
    combined=[]
    for name,df in filtered.items():
        if name in data and not df.empty:
            out=df.copy();out["indicator"]=name;out["unit"]=INDICATORS[name]["unit"];combined.append(out)
    if combined:
        all_df=pd.concat(combined,ignore_index=True)[["indicator","year","value","unit"]]
        st.download_button("Download selected history (CSV)",all_df.to_csv(index=False).encode("utf-8"),file_name="india_macro_indicators.csv",mime="text/csv")

with st.expander("Methodology, definitions & source links"):
    st.markdown("**Provider:** World Bank World Development Indicators (WDI), accessed through the public API. Annual frequency for all selected indicators. Latest observation years can differ.")
    for name,meta in INDICATORS.items():
        url=f"https://api.worldbank.org/v2/country/IND/indicator/{meta['code']}?format=json"
        st.markdown(f"- **{name}** — {meta['description']} ({meta['unit']}). Indicator code: `{meta['code']}`. [API source]({url})")
    st.markdown("**Interpretation notes**")
    st.markdown("- USD/INR is expressed as local currency per US dollar; a higher value generally reflects rupee depreciation.")
    st.markdown("- FX reserves are in current US dollars and include gold in the World Bank series.")
    st.markdown("- Current account is expressed as a share of GDP; negative values represent a deficit.")
    st.markdown("- Data are subject to revisions and source release lags. This dashboard is informational and not investment advice.")
    st.markdown("**Retrieval time (UTC):** "+datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))

st.caption("INDIA MACRO INTELLIGENCE  ·  Public-source macro data  ·  World Bank WDI  ·  Not investment advice")
