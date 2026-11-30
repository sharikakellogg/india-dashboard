# India Macro Intelligence 🇮🇳

An institutional-style, Streamlit macro dashboard for monitoring India's economic backdrop using live retrieval from the public World Bank Indicators API (annual series).

## Indicators
- **Real GDP growth:** `NY.GDP.MKTP.KD.ZG`
- **Consumer price inflation:** `FP.CPI.TOTL.ZG`
- **Official USD/INR exchange rate:** `PA.NUS.FCRF` (INR per USD)
- **Total foreign exchange reserves:** `FI.RES.TOTL.CD` (current USD; includes gold)
- **Current account balance:** `BN.CAB.XOKA.GD.ZS` (% of GDP)
- **Central government debt:** `GC.DOD.TOTL.GD.ZS` (% of GDP)

## Features
- Institutional-style visual design and investor-oriented layout
- Latest available observation for each series (years may differ)
- 10-, 20-, 30-year or full-history selection
- Interactive time-series charts
- Consolidated CSV download
- Source indicator codes, API links and methodology notes
- Refresh control and one-hour data cache

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud
1. Upload **only these three files** to a GitHub repository: `app.py`, `requirements.txt`, `README.md`.
2. Go to https://share.streamlit.io/ and connect GitHub.
3. Select the repository and `app.py` as the entry point.
4. Deploy.

No API key or scheduled GitHub Actions workflow is required. The app retrieves public source data on app load, caches it for up to 60 minutes, and offers a manual refresh button.

## Sources / limitations
All six indicators are annual World Bank WDI series. Latest observations may not be from the same year, and some series may be unavailable or lagged. The app displays retrieval failures rather than inventing or substituting data. USD/INR is local currency per USD (higher indicates INR depreciation). Reserves are current USD and include gold. Current account is a percentage of GDP. The debt series is the World Bank central-government debt measure, which may differ in definition or coverage from India-specific publications.

This is an informational dashboard, not investment advice.
