# India Macro Intelligence — Final corrected build

Dashboard cutoff: November 30, 2026.

- Daily USD/INR from FRED DEXINUS.
- Daily FPI/DII flows attempted from NSE; the feed may be blocked or its schema may change, in which case the app shows an unavailable message and official links.
- Annual GDP growth, inflation and reserves from World Bank WDI.
- Annual charts are oldest-to-newest, with integer year labels and no interpolation.
- API errors are handled per section rather than crashing the whole app.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
