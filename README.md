# India Macro Intelligence

Institutional-investor-oriented macro monitor for India built in Streamlit using the public World Bank Indicators API.

## Indicators
- Real GDP growth
- CPI inflation
- Official USD/INR exchange rate (annual)
- Total reserves including gold (USD)
- Current account balance (% GDP)
- Central-government debt (% GDP)

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

Annual observations are used without interpolation. Charts use annual integer labels (no fractional-year ticks or comma formatting). Data are cached for up to one hour and can be manually refreshed. Publication lags and revisions vary by indicator.

Source: World Bank World Development Indicators API. This dashboard is informational and not investment advice.
