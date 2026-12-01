# India Macro Intelligence — November 2026 cutoff

Streamlit dashboard focused on current market data and institutional flows, with annual macro fundamentals as context. The dashboard cutoff is November 30, 2026; observations after the cutoff are excluded. This cutoff is not a claim that every indicator has a November 2026 publication.

- Daily USD/INR: FRED series DEXINUS, INR per USD.
- Daily FPI and DII net flows: NSE API (provisional; availability and response schema can change).
- Annual macro context: World Bank WDI GDP growth, CPI inflation and total reserves.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```

FX data are cached for 60 minutes, FPI/DII data for 30 minutes. Manual refresh clears caches. Annual macro charts use ascending integer year labels, with no interpolation. FPI/DII flows are provisional and may be revised; if the NSE feed is unavailable, the app reports that and links to official providers instead of substituting values.

Sources: FRED, NSE, World Bank WDI, NSDL and CDSL.
