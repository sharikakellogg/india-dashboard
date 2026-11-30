import os, json, time
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import requests

ROOT=Path(__file__).parent
DATA=ROOT/"data"
DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc).isoformat()
STATUS={}
HEADERS={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"}

def save(key,df,source,notes=""):
    if df is None or df.empty:
        STATUS[key]={"status":"failed","source":source,"message":notes or "No data returned"}
        return False
    df=df[["date","value"]].copy()
    df["date"]=pd.to_datetime(df.date).dt.strftime("%Y-%m-%d")
    df["value"]=pd.to_numeric(df.value,errors="coerce")
    df=df.dropna().drop_duplicates("date").sort_values("date")
    p=DATA/f"{key}.csv"
    df.to_csv(p,index=False)
    STATUS[key]={"status":"success","source":source,"latest_observation":df.date.iloc[-1],"observations":int(len(df)),"message":notes}
    return True

def fetch_worldbank(indicator,country="IND"):
    url=f"https://api.worldbank.org/v2/country/{country}/indicator/{indicator}?format=json&per_page=2000"
    r=requests.get(url,timeout=30,headers=HEADERS);r.raise_for_status()
    data=r.json()
    if not data or len(data)<2 or not data[1]:return pd.DataFrame()
    rows=[{"date":pd.to_datetime(x["date"],errors="coerce"),"value":x["value"]} for x in data[1] if x.get("value") is not None]
    return pd.DataFrame(rows).dropna().sort_values("date")

def fetch_wb_annual(key,indicator,source):
    try:
        df=fetch_worldbank(indicator)
        save(key,df,source,"World Bank API; annual series. See indicator code in README.")
    except Exception as e: STATUS[key]={"status":"failed","source":source,"message":str(e)}

# World Bank annual indicators are intentionally used as transparent fallbacks for annual
# GDP and CPI series; they are not substitutes for quarterly/monthly national releases.
fetch_wb_annual("gdp_growth","NY.GDP.MKTP.KD.ZG","World Bank API: NY.GDP.MKTP.KD.ZG (annual real GDP growth)")
fetch_wb_annual("cpi_inflation","FP.CPI.TOTL.ZG","World Bank API: FP.CPI.TOTL.ZG (annual CPI inflation)")
# Note the frequency difference from the assignment's preferred quarterly/monthly source.

# Try NSE's public FII/DII endpoint. The response commonly changes or is access-restricted;
# failures are explicit and do not overwrite existing data.
def fetch_nse_flows():
    try:
        sess=requests.Session()
        sess.headers.update(HEADERS)
        sess.get("https://www.nseindia.com/",timeout=20)
        url="https://www.nseindia.com/api/fiidiiTradeData"
        r=sess.get(url,timeout=30);r.raise_for_status()
        data=r.json()
        rows=[]
        for x in data:
            date=x.get("date") or x.get("tradeDate")
            # NSE endpoint field names can change; inspect the source response in logs if needed.
            fpi=x.get(" fiiBuyValue") or x.get("fiiBuyValue") or x.get("fiiBuy")
            fpi_sell=x.get("fiiSellValue") or x.get("fiiSell")
            dii_buy=x.get("diiBuyValue") or x.get("diiBuy")
            dii_sell=x.get("diiSellValue") or x.get("diiSell")
            if date and fpi is not None and fpi_sell is not None:
                rows.append({"date":date,"fpi":float(str(fpi).replace(",",""))-float(str(fpi_sell).replace(",","")),"dii":float(str(dii_buy).replace(",",""))-float(str(dii_sell).replace(",",""))})
        if not rows:raise ValueError("NSE response fields not recognized")
        df=pd.DataFrame(rows);df["date"]=pd.to_datetime(df.date,dayfirst=True,errors="coerce")
        df=df.dropna(subset=["date"]).sort_values("date")
        for col,key in [("fpi","fpi_equity"),("dii","dii_equity")]:
            monthly=df.set_index("date")[col].resample("ME").sum().reset_index()
            save(key,monthly.rename(columns={col:"value"}),"NSE FII/DII API","Monthly aggregate of daily net cash equity flows (₹ crore, as reported).")
    except Exception as e:
        for key in ["fpi_equity","dii_equity"]:
            STATUS[key]={"status":"failed","source":"NSE FII/DII API","message":str(e)}
fetch_nse_flows()

# Yahoo Finance is explicitly a non-primary-source fallback for USD/INR.
# This keeps the chart usable, while README and status disclose the fallback.
try:
    url="https://query1.finance.yahoo.com/v8/finance/chart/INR=X?range=5y&interval=1d"
    r=requests.get(url,timeout=30,headers=HEADERS);r.raise_for_status()
    j=r.json()["chart"]["result"][0]
    df=pd.DataFrame({"date":pd.to_datetime(j["timestamp"],unit="s"),"value":j["indicators"]["quote"][0]["close"]}).dropna()
    save("usd_inr",df,"Yahoo Finance INR=X (fallback, not primary)","Daily INR per USD. Seek FBIL/RBI primary data for manual verification.")
except Exception as e: STATUS["usd_inr"]={"status":"failed","source":"Yahoo Finance fallback","message":str(e)}

# Primary-source RBI series can be manually uploaded/maintained until stable programmatic
# access is established. Do not fabricate data. Repo rate/reserves remain visibly unavailable
# until a source adapter is implemented or a verified CSV is placed in data/.
for key,src in [("repo_rate","RBI policy rate"),("fx_reserves","RBI weekly reserves"),("iip_growth","MoSPI IIP growth")]:
    if not (DATA/f"{key}.csv").exists():
        STATUS[key]={"status":"needs_source_adapter","source":src,"message":"No automatic adapter implemented yet. Add verified observations or implement source adapter; no placeholder values."}

# Validate retained datasets and report their state.
for key in ["gdp_growth","cpi_inflation","iip_growth","repo_rate","usd_inr","fx_reserves","fpi_equity","dii_equity"]:
    p=DATA/f"{key}.csv"
    if p.exists():
        df=pd.read_csv(p)
        if len(df)==0 or not {"date","value"}.issubset(df.columns):
            STATUS[key]={"status":"validation_failed","message":"CSV is empty or missing required columns"}
        else:
            df["date"]=pd.to_datetime(df.date,errors="coerce")
            df["value"]=pd.to_numeric(df.value,errors="coerce")
            if df.date.isna().any() or df.value.isna().any():
                STATUS[key]={"status":"validation_failed","message":"Invalid date or value detected"}
            elif df.date.duplicated().any():
                STATUS[key]={"status":"validation_failed","message":"Duplicate dates detected"}
            else:
                STATUS.setdefault(key,{"status":"retained_file","source":"Existing dataset"})
                STATUS[key]["latest_observation"]=df.date.max().strftime("%Y-%m-%d")
                STATUS[key]["observations"]=int(len(df))
                STATUS[key]["validation"]="passed"

(DATA/"source_status.json").write_text(json.dumps(STATUS,indent=2))
successful=[v for v in STATUS.values() if v.get("validation")=="passed" or v.get("status")=="success"]
meta={"last_successful_refresh_utc":NOW,"successful_series_count":len(successful),"series_status":STATUS}
(DATA/"refresh_metadata.json").write_text(json.dumps(meta,indent=2))
print(json.dumps(meta,indent=2))
