import json, pathlib
import pandas as pd, plotly.graph_objects as go, streamlit as st

st.set_page_config(page_title="India Macro Monitor", page_icon="🇮🇳", layout="wide")
INK, MUTE, BLUE, AMBER, RED, GREEN = "#12263a", "#6b7c8d", "#2f7fa3", "#d98f2b", "#c4473a", "#2e8b6a"
st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Manrope:wght@700;800&display=swap');
html,body,[class*="css"]{{font-family:Inter,sans-serif}}
.block-container{{max-width:1320px;padding-top:1rem}}
.hero{{background:linear-gradient(120deg,#0b1b2b,#16364a 62%,#1b4744);border-radius:20px;padding:30px 34px;margin-bottom:14px}}
.kick{{color:#9bb9c9;font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:600}}
.hero h1{{font-family:Manrope;color:#fff;font-size:32px;margin:6px 0 10px}}
.hero p{{color:#dbe6ee;font-size:16px;line-height:1.55;margin:0;max-width:980px}}
.fresh{{display:flex;gap:26px;flex-wrap:wrap;background:#f3f7fa;border:1px solid #dde6ed;border-radius:12px;padding:10px 16px;margin-bottom:12px;color:#33485b;font-size:13px}}
.card{{background:#fff;border:1px solid #dde6ed;border-radius:14px;padding:16px 18px;height:100%}}
.card h4{{font-family:Manrope;margin:0 0 6px;font-size:15px;color:{INK}}}
.card p{{margin:6px 0 0;font-size:13.5px;line-height:1.5;color:#33485b}}
.chip{{display:inline-block;font-size:11px;font-weight:600;padding:2px 9px;border-radius:99px;color:#fff;margin-left:6px;vertical-align:middle}}
[data-testid="stMetric"]{{background:#fff;border:1px solid #dde6ed;border-radius:12px;padding:12px 14px}}
[data-testid="stMetricValue"]{{font-family:Manrope;color:{INK}}}
.h{{font-family:Manrope;font-size:20px;color:{INK};margin:18px 0 2px}}
.meta{{color:{MUTE};font-size:12px;margin:-6px 0 12px;line-height:1.5}}
</style>""", unsafe_allow_html=True)

p = pathlib.Path("data/latest.json")
if not p.exists(): st.error("data/latest.json missing. Run `python fetch_data.py`."); st.stop()
D = json.loads(p.read_text()); S = D["series"]

def frame(k):
    d = pd.DataFrame(S[k]["obs"], columns=["date", "value"]); d["date"] = pd.to_datetime(d["date"]); return d
def last(k):
    d = frame(k); return d.iloc[-1] if len(d) else None
def quarter(ts):
    q = {3: "Q4", 6: "Q1", 9: "Q2", 12: "Q3"}[ts.month]; fy = ts.year if ts.month == 3 else ts.year + 1
    return f"{q} FY{str(fy)[2:]}"
def when(k, ts):
    f = S[k]["freq"]
    return quarter(ts) if f == "quarterly" else (f"{ts:%b %Y}" if f == "monthly" else f"{ts:%d %b %Y}")
def fmt(v, k): m = S[k]; return f"{m['prefix']}{v:,.{m['dp']}f}{m['suffix']}"
def chip(t, c): return f'<span class="chip" style="background:{c}">{t}</span>'
def base(fig, h=330, title=""):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=44, b=8), title=dict(text=title, font=dict(size=15, family="Manrope", color=INK)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter", size=12), showlegend=False, hovermode="x")
    fig.update_xaxes(showgrid=False); fig.update_yaxes(gridcolor="rgba(120,140,160,.18)", zeroline=False); return fig
def meta(k):
    m, l = S[k], last(k)
    tag = {"ok": "Live", "manual": "Updated from official release", "stale": "LIVE PULL FAILED, showing last stored data"}[m["status"]]
    st.markdown(f'<div class="meta"><b>{tag}</b> · {m["unit"]} · {m["freq"].capitalize()} · Latest: {when(k, l.date) if l is not None else "n/a"} · '
                f'<a href="{m["url"]}">{m["source"]}</a><br>{m["note"]}{" · Error: " + m["error"] if m["status"] == "stale" and m["error"] else ""}</div>', unsafe_allow_html=True)

cpi, repo, gdp, iip, fx = (last(k) for k in ("cpi", "repo", "gdp", "iip", "usdinr"))
real = repo.value - cpi.value if (repo is not None and cpi is not None) else None

# ---------- Hero and headline ----------
if cpi is not None and repo is not None and gdp is not None:
    infl = "above the RBI's 6% tolerance ceiling" if cpi.value > 6 else ("inside the RBI's 2-6% band" if cpi.value >= 2 else "below the RBI's 2-6% band")
    head = (f"India is growing fast ({gdp.value:.1f}% in {quarter(gdp.date)}) but inflation is {cpi.value:.2f}%, {infl}. "
            f"With the repo rate at {repo.value:.2f}%, the real policy rate is {real:+.2f} points.")
else: head = "Growth, inflation, policy and the rupee in one view."
st.markdown(f'<div class="hero"><div class="kick">Country monitor · India · as of {pd.Timestamp.now():%d %B %Y}</div><h1>India Macro Monitor</h1><p>{head}</p></div>', unsafe_allow_html=True)
st.markdown(f'<div class="fresh"><span>Last successful live refresh (UTC): <b>{D.get("refreshed_utc") or "never"}</b></span>'
            f'<span>Live series healthy: <b>{D.get("live_ok", 0)}/{D.get("live_total", 0)}</b></span>'
            f'<span>Refresh time is when the pipeline last ran. Each chart shows its own latest observation date.</span></div>', unsafe_allow_html=True)

# ---------- The read ----------
c1, c2, c3 = st.columns(3)
if cpi is not None:
    col, tag = (RED, "Above ceiling") if cpi.value > 6 else ((AMBER, "Above target") if cpi.value > 4 else (GREEN, "At or below target"))
    c1.markdown(f'<div class="card"><h4>Inflation {chip(tag, col)}</h4><p>CPI is {cpi.value:.2f}% in {when("cpi", cpi.date)}. The RBI targets 4% with a 2-6% tolerance band. '
                f'Food and fuel are driving it, and the RBI has said rate cuts are off the table.</p></div>', unsafe_allow_html=True)
if repo is not None and real is not None:
    col, tag = (RED, "Negative real rate") if real < 0 else (GREEN, "Positive real rate")
    c2.markdown(f'<div class="card"><h4>Policy {chip(tag, col)}</h4><p>Repo rate {repo.value:.2f}% minus CPI {cpi.value:.2f}% gives a real rate of {real:+.2f} points. '
                f'A negative real rate means policy is still loose against inflation. The next MPC meeting is 2 to 4 December 2026.</p></div>', unsafe_allow_html=True)
iip_txt = f", and industrial output rose {iip.value:.1f}% in {when('iip', iip.date)}" if iip is not None else ""
if gdp is not None:
    c3.markdown(f'<div class="card"><h4>Growth {chip("Strong", GREEN) if gdp.value >= 7 else chip("Moderate", AMBER)}</h4><p>GDP grew {gdp.value:.1f}% y/y in {quarter(gdp.date)}'
                f'{iip_txt}. '
                f'The RBI projects about 7.1% for FY27, so growth is running ahead of its forecast.</p></div>', unsafe_allow_html=True)

# ---------- KPI tiles ----------
st.markdown("")
tiles = st.columns(6)
def tile(col, k, label=None, delta=None):
    l = last(k)
    if l is None: col.metric(label or S[k]["name"], "No data"); return
    col.metric(label or S[k]["name"], fmt(l.value, k), delta=delta); col.caption(f"{when(k, l.date)} · {S[k]['freq']}")
d = frame("cpi"); tile(tiles[0], "cpi", delta=f"{cpi.value - d.iloc[-2].value:+.2f} pp vs prior month" if len(d) > 1 else None)
tile(tiles[1], "repo", delta=f"{repo.value - frame('repo').iloc[-2].value:+.2f} pp at last decision" if len(frame("repo")) > 1 else None)
if real is not None: tiles[2].metric("Real policy rate", f"{real:+.2f} pp"); tiles[2].caption("Repo minus latest CPI · derived")
tile(tiles[3], "gdp"); tile(tiles[4], "iip")
f = frame("usdinr"); ch = None
if len(f) > 21: ch = f"{(f.iloc[-1].value / f.iloc[-22].value - 1) * 100:+.1f}% vs ~1 month ago"
tile(tiles[5], "usdinr", delta=ch)

tab1, tab2, tab3, tab4 = st.tabs(["Charts", "What to watch and do", "Sources and verification", "Methodology"])

with tab1:
    a, b = st.columns(2)
    with a:
        d = frame("cpi"); fig = go.Figure()
        fig.add_hrect(y0=2, y1=6, fillcolor=BLUE, opacity=.08, line_width=0)
        fig.add_hline(y=4, line_dash="dot", line_color=MUTE, annotation_text="RBI target 4%", annotation_position="bottom right")
        fig.add_scatter(x=d.date, y=d.value, mode="lines+markers", line=dict(color=RED, width=3), marker=dict(size=7), hovertemplate="%{x|%b %Y}: %{y:.2f}%<extra></extra>")
        fig.update_xaxes(tickformat="%b %Y"); fig.update_yaxes(ticksuffix="%")
        st.plotly_chart(base(fig, title="CPI inflation vs the RBI band (shaded 2-6%)"), width="stretch"); meta("cpi")
    with b:
        d = frame("repo"); fig = go.Figure()
        fig.add_scatter(x=list(d.date) + [pd.Timestamp.now().normalize()], y=list(d.value) + [d.value.iloc[-1]], mode="lines+markers", line=dict(color=BLUE, width=3, shape="hv"), marker=dict(size=7),
                        hovertemplate="%{x|%d %b %Y}: %{y:.2f}%<extra></extra>")
        fig.update_xaxes(tickformat="%d %b %Y"); fig.update_yaxes(ticksuffix="%", range=[min(d.value) - .5, max(d.value) + .5])
        st.plotly_chart(base(fig, title="RBI repo rate (step line)"), width="stretch"); meta("repo")
    a, b = st.columns(2)
    with a:
        d = frame("gdp"); lab = [quarter(x) for x in d.date]
        fig = go.Figure(go.Bar(x=lab, y=d.value, marker_color=BLUE, text=[f"{v:.1f}%" for v in d.value], textposition="outside", hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
        fig.update_yaxes(ticksuffix="%", range=[0, max(d.value) * 1.25])
        st.plotly_chart(base(fig, title="Real GDP growth, y/y"), width="stretch"); meta("gdp")
    with b:
        d = frame("iip"); lab = [f"{x:%b %Y}" for x in d.date]
        fig = go.Figure(go.Bar(x=lab, y=d.value, marker_color=GREEN, text=[f"{v:.1f}%" for v in d.value], textposition="outside"))
        fig.update_yaxes(ticksuffix="%", range=[0, max(d.value) * 1.25])
        st.plotly_chart(base(fig, title="Industrial production (IIP), y/y"), width="stretch"); meta("iip")
    f = frame("usdinr")
    if len(f):
        fig = go.Figure(go.Scatter(x=f.date, y=f.value, mode="lines", line=dict(color=INK, width=2.2), hovertemplate="%{x|%d %b %Y}: ₹%{y:.2f}<extra></extra>"))
        fig.update_xaxes(tickformat="%b %Y", rangeselector=dict(buttons=[dict(count=3, label="3M", step="month", stepmode="backward"), dict(count=1, label="1Y", step="year", stepmode="backward"), dict(step="all", label="Max")]))
        fig.update_yaxes(tickprefix="₹")
        st.plotly_chart(base(fig, 340, "USD/INR: rupees per US dollar (up = weaker rupee)"), width="stretch")
    else: st.warning("USD/INR has no stored data yet. Run the refresh workflow once.")
    meta("usdinr")

with tab2:
    st.markdown('<div class="h">Dates that move these numbers</div>', unsafe_allow_html=True)
    st.dataframe(pd.DataFrame([
        {"Date": "2 to 4 Dec 2026", "Event": "RBI Monetary Policy Committee meeting", "Why it matters": "Another hike, or a pause, sets loan and deposit rates and the rupee's direction"},
        {"Date": "14 Dec 2026", "Event": "November CPI (MoSPI)", "Why it matters": "Shows whether inflation keeps rising after 6.09% in October"},
        {"Date": "7 Jan 2027", "Event": "First advance GDP estimate for FY27", "Why it matters": "Official full-year growth call"}]), hide_index=True, width="stretch")
    a, b = st.columns(2)
    a.markdown('<div class="card"><h4>If you are studying this</h4><p><b>1.</b> Compare CPI to the shaded 2-6% band: it is the RBI\'s mandate.<br>'
               '<b>2.</b> Read the real policy rate: with inflation above the repo rate, policy is accommodative on paper.<br>'
               '<b>3.</b> Note the series break: CPI moved to a 2024 base in January 2026, so earlier years are not directly comparable.<br>'
               '<b>4.</b> Open Sources and verification to see every number traced to an official release.</p></div>', unsafe_allow_html=True)
    b.markdown('<div class="card"><h4>If you invest or borrow in India</h4><p><b>Loans:</b> a repo hike raises floating-rate loan EMIs.<br>'
               '<b>Deposits and bonds:</b> new fixed deposits tend to pay more after hikes; existing bond prices tend to fall.<br>'
               '<b>Rupee:</b> a weaker rupee raises the cost of imports and foreign education, and cuts returns for foreign investors.<br>'
               '<b>Next step:</b> check the 2 to 4 December decision before changing any rate-sensitive position.<br>'
               '<span style="color:#6b7c8d">Educational context only. Not investment advice.</span></p></div>', unsafe_allow_html=True)

with tab3:
    sd = pd.read_csv("data/seed.csv") if pathlib.Path("data/seed.csv").exists() else pd.DataFrame()
    st.markdown('<div class="h">Every manually logged figure, with its source</div>', unsafe_allow_html=True)
    st.dataframe(sd, hide_index=True, width="stretch", column_config={"source_url": st.column_config.LinkColumn("source")})
    st.markdown('<div class="h">Data health</div>', unsafe_allow_html=True)
    st.dataframe(pd.DataFrame([{"Series": m["name"], "Mode": m["mode"], "Frequency": m["freq"], "Latest observation": when(k, last(k).date) if last(k) is not None else "n/a",
        "Last live pull or check (UTC)": m["last_success_utc"] or "never", "Status": m["status"]} for k, m in S.items()]), hide_index=True, width="stretch")
    st.caption("Spot-check one USD/INR day against the ECB reference-rate page and log it in data/verification.csv.")

with tab4:
    st.markdown("""**Transformations.** Real policy rate = repo rate minus latest CPI y/y (percentage points). Quarter labels follow the Indian fiscal year (April to March), so Jul-Sep 2026 is Q2 FY27.
**Exchange rate.** Rupees per one US dollar (direct quote). A higher number means a weaker rupee. ECB reference rates are not the RBI/FBIL rate.
**Refresh.** A scheduled GitHub Action pulls live series on weekdays. Release-driven series (repo, GDP, IIP) are logged from official releases in data/seed.csv. A failed live pull never updates its timestamp.
**Limits.** CPI is on a new 2024 base from January 2026, so only about ten months of y/y history exist. Latest CPI and IIP are provisional and get revised.""")
st.caption("Informational only; not investment advice.")
