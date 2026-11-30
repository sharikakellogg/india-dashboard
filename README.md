# India Macro & Capital Flows Monitor

Streamlit dashboard to monitor India's macroeconomic indicators, INR and institutional equity flows.

## Run locally
```bash
pip install -r requirements.txt
python data_fetcher.py
streamlit run app.py
```

## Deploy
Deploy this repository on Streamlit Community Cloud. Select `app.py` as the main file.

## Automation
GitHub Actions runs on weekdays at 02:30 UTC and can also be triggered manually from the Actions tab. Enable Actions and permit workflow commits if prompted.

## Series and sources
- **GDP growth:** World Bank API `NY.GDP.MKTP.KD.ZG` (annual real GDP growth, fallback series; not quarterly MoSPI data).
- **Inflation:** World Bank API `FP.CPI.TOTL.ZG` (annual CPI inflation; not monthly MoSPI CPI Combined).
- **IIP growth:** Intended primary source MoSPI; adapter not implemented.
- **Repo rate:** Intended primary source RBI; adapter not implemented.
- **USD/INR:** Yahoo Finance `INR=X` fallback (not primary source). Verify against FBIL/RBI reference rate.
- **FX reserves:** Intended RBI primary source; adapter not implemented.
- **FPI/FII and DII flows:** NSE FII/DII endpoint, subject to endpoint availability and schema changes; monthly aggregation of reported daily cash-market net flows.

This first version is a functional scaffold, not a claim that all eight primary-source adapters have been implemented. `source_status.json` flags source availability. Do not present the missing or fallback series as verified primary-source data.

## Verification for coursework
1. Trigger the GitHub Action manually.
2. Review its logs and the committed data files.
3. In the dashboard's Data & Verification tab, inspect status and latest observation dates.
4. Independently verify at least one value per series from the original provider.
5. Capture screenshots of the Action run, dashboard and source checks.
6. Record the successful pipeline refresh timestamp separately from the observation dates.

## Data conventions
- USD/INR is INR per USD; a higher value implies INR depreciation.
- FPI and DII are net cash-equity flows in ₹ crore, displayed as calendar-month totals.
- No missing values are fabricated or interpolated.
