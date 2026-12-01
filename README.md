# India Macro Monitor
Six indicators: CPI inflation, RBI repo rate, real policy rate (derived), real GDP growth, IIP, USD/INR.

- `fetch_data.py` builds `data/latest.json`. Live pulls: USD/INR (ECB reference rates via Frankfurter) and CPI (MoSPI API, best effort).
- Repo rate, GDP and IIP are release-driven. Add a row to `data/seed.csv` after each official release; every row carries its source URL.
- `.github/workflows/refresh.yml` runs the fetcher on weekdays at 13:30 UTC and commits `data/`. No API keys needed.
- `app.py` only reads `data/`. Deploy on Streamlit Community Cloud.

First run: push to GitHub, run the "refresh-data" workflow manually, open `data/refresh.log`. If CPI shows `stale`, its error lists the API field names; send it and the parser gets a one-line fix.

Local: `pip install -r requirements.txt && python fetch_data.py && streamlit run app.py`
