"""Builds data/latest.json from (a) live API pulls and (b) data/seed.csv, a log of official releases.
Live: USD/INR (ECB reference rates via Frankfurter), CPI (MoSPI API, best effort).
Manual: repo rate, GDP, IIP are release-driven; add a row to data/seed.csv after each release.
A failed live pull keeps old data, is flagged stale, and never gets a fresh timestamp."""
import json, sys
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
import pandas as pd, requests

OUT, SEED = Path("data/latest.json"), Path("data/seed.csv")
UA = {"User-Agent": "Mozilla/5.0 (IndiaMacroMonitor; academic project)"}

def usdinr():
    """ECB euro foreign exchange reference rates, quoted as INR per 1 USD, daily on working days."""
    out, start, today = [], date(2024, 1, 1), date.today()
    while start <= today:
        end = min(start + timedelta(days=80), today)
        r = requests.get(f"https://api.frankfurter.dev/v1/{start}..{end}", params={"base": "USD", "symbols": "INR"}, headers=UA, timeout=30)
        r.raise_for_status()
        out += [(d, float(v["INR"])) for d, v in r.json()["rates"].items()]
        start = end + timedelta(days=1)
    if not out: raise ValueError("no rates returned")
    return out

def _records(x):
    if isinstance(x, list) and x and isinstance(x[0], dict): return x
    if isinstance(x, dict):
        for v in x.values():
            r = _records(v)
            if r: return r
    return []

def mospi_cpi():
    """All-India combined CPI (base 2024) y/y inflation from api.mospi.gov.in. Schema unverified: on failure the error shows the field names."""
    last = None
    for path in ("/api/cpi/getCPIData", "/api/cpi/getCPIIndex"):
        r = requests.get("https://api.mospi.gov.in" + path, headers=UA, timeout=60, params={
            "base_year": "2024", "series": "Current", "year": "2025,2026", "state_code": "99", "limit": 1000, "Format": "JSON"})
        if r.status_code != 200: last = f"{path}: HTTP {r.status_code}"; continue
        recs = _records(r.json())
        if not recs: last = f"{path}: no records"; continue
        ik = next((k for k in recs[0] if "inflation" in k.lower()), None)
        yk = next((k for k in recs[0] if k.lower() == "year"), None)
        mk = next((k for k in recs[0] if "month" in k.lower() and "code" in k.lower()), None)
        if not (ik and yk and mk): raise ValueError(f"{path}: unexpected fields {list(recs[0])}")
        rows = {}
        for x in recs:
            txt = " ".join(str(v).lower() for k, v in x.items() if any(t in k.lower() for t in ("group", "item", "division", "sector")))
            if x.get(ik) in (None, "", "-") or ("general" not in txt and "all" not in txt and "combined" not in txt): continue
            d = (pd.Timestamp(int(x[yk]), int(x[mk]), 1) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
            rows[d] = float(x[ik])
        if rows: return list(rows.items())
        last = f"{path}: no general-index rows in {list(recs[0])}"
    raise ValueError(last or "no endpoint worked")

SERIES = {
 "cpi": dict(name="CPI inflation", group="Prices and policy", freq="monthly", dp=2, prefix="", suffix="%", mode="live", fn=mospi_cpi,
    unit="% change y/y, All-India combined, base 2024=100", source="MoSPI (NSO) CPI press release / eSankhyiki API", url="https://esankhyiki.mospi.gov.in/",
    note="New series from Jan 2026 (base 2024); not chained to the 2012-base series. Latest print is provisional. Gaps fill when the API pull succeeds."),
 "repo": dict(name="RBI policy repo rate", group="Prices and policy", freq="event-driven", dp=2, prefix="", suffix="%", mode="manual",
    unit="% per annum", source="RBI Monetary Policy Statement", url="https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=63742",
    note="Changes only at MPC meetings. Updated by hand after each decision; earlier meetings can be added to data/seed.csv."),
 "gdp": dict(name="Real GDP growth", group="Activity", freq="quarterly", dp=1, prefix="", suffix="%", mode="manual",
    unit="% change y/y, constant prices (FY = April to March)", source="MoSPI (NSO) quarterly GDP estimates", url="https://www.mospi.gov.in/",
    note="Released about 60 days after quarter end. Updated by hand after each release."),
 "iip": dict(name="Industrial production (IIP)", group="Activity", freq="monthly", dp=1, prefix="", suffix="%", mode="manual",
    unit="% change y/y, General index", source="MoSPI (NSO) IIP release", url="https://www.mospi.gov.in/",
    note="Updated by hand after each release."),
 "usdinr": dict(name="USD/INR", group="Currency", freq="daily", dp=2, prefix="₹", suffix="", mode="live", fn=usdinr,
    unit="INR per 1 USD (direct quote; higher = weaker rupee)", source="ECB euro foreign exchange reference rates via Frankfurter", url="https://api.frankfurter.dev/",
    note="ECB reference rate set around 14:15 CET on working days; not the RBI/FBIL reference rate. Spot-check against FBIL."),
}

def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {"series": {}}
    seed = pd.read_csv(SEED)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    res, ok, live = {}, 0, 0
    for k, m in SERIES.items():
        prev = old["series"].get(k, {})
        obs = dict(prev.get("obs", []))
        s = seed[seed.series == k]
        obs.update({r.date: float(r.value) for r in s.itertuples()})
        status, err, last = "manual", "", (s.checked_on.max() if len(s) else None)
        if m["mode"] == "live":
            live += 1
            try:
                obs.update(dict(m["fn"]())); status, last = "ok", now; ok += 1
            except Exception as e:
                status, err, last = "stale", f"{type(e).__name__}: {e}"[:300], prev.get("last_success_utc")
        o = sorted(obs.items())
        res[k] = {**{x: v for x, v in m.items() if x != "fn"}, "obs": o, "status": status, "error": err,
                  "last_success_utc": last, "latest_obs": o[-1][0] if o else None}
        print(f"{k:7s} {status:6s} latest_obs={res[k]['latest_obs']} value={o[-1][1] if o else None} n={len(o)} {err}")
    OUT.write_text(json.dumps({"refreshed_utc": now if ok else old.get("refreshed_utc"), "live_ok": ok, "live_total": live, "series": res}))
    print(f"refreshed_utc={now} live_ok={ok}/{live}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
