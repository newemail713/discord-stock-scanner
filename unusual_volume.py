#!/usr/bin/env python3
"""StratNinja_UnusualVolume (Position Trading Pro) - Institutional Flow -> Discord webhook.

Upgrades included:
1. Clean Discord Embed Cards per stock (eliminates RTL/LTR text collision and messy lines).
2. Updated 1,025-ticker institutional universe (includes SPCX, GOOG, TSM, ARM, HOOD, RKLB, etc.).
3. Noise filter on 'Above Average' (1.5x - 2.0x): requires BOTH SMA200 trend AND 20D breakout.
4. Episodic Pivot / Gap Guard (> 12% daily move): flags extreme gap days to wait for EMA10 pullback.
5. Full Technical Trade Card per ticker: Position Stop, ATR(14), RSI(14), CCI(20), 150 SMA, and Trail.
"""
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1579631181119496263/RIGZByNLz3S-QMx3kCxY0oSXBiU2WZARfqaMMvT6sgE4gFIgtQ5HRFrpw5xTsAxMDqL5"
BOT_NAME = "StratNinja_UnusualVolume"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
AVG_VOL_LEN = 20
MIN_MOVE_PCT = 1.2
EXTREME_GAP_PCT = 12.0
CLOSE_STRENGTH = 0.55
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

TIERS = [
    ("Extreme", "🚨", "Extreme Volume (≥ 3.0x)"),
    ("High", "🔥", "High Volume (2.0x – 3.0x)"),
    ("Above", "⚡", "Above Average (1.5x – 2.0x · פריצה + מגמה)"),
]

SIDES = {
    "LONG": ("🟢", 0x2ECC71, "📈 **איסוף מוסדי (פוזישן לונג)** = ווליום חריג + סגירה ירוקה חזקה"),
    "SHORT": ("🔴", 0xE74C3C, "📉 **פיזור מוסדי (פוזישן שורט)** = ווליום חריג + סגירה אדומה חלשה"),
}

TICKERS = [
    "A", "AA", "AAL", "AAOI", "AAON", "AAPL", "ABBV", "ABNB", "ABT", "ACGL",
    "ACHR", "ACI", "ACM", "ACN", "ADBE", "ADC", "ADI", "ADM", "ADP", "ADSK",
    "ADT", "AEE", "AEIS", "AEP", "AFG", "AFL", "AFRM", "AGCO", "AGNC", "AGO",
    "AHR", "AIG", "AIT", "AIZ", "AJG", "AKAM", "ALAB", "ALB", "ALGM", "ALGN",
    "ALK", "ALL", "ALLE", "ALLY", "ALM", "ALNY", "ALSN", "AM", "AMAT", "AMCR",
    "AMD", "AME", "AMG", "AMGN", "AMH", "AMKR", "AMP", "AMT", "AMTM", "AMZN",
    "AN", "ANET", "ANT", "AON", "AOS", "APA", "APD", "APG", "APH", "APLD",
    "APO", "APP", "APPF", "APTV", "AR", "ARE", "ARES", "ARM", "ARMK", "ARW",
    "ARWR", "AS", "ASML", "ASND", "ASTS", "ATI", "ATO", "ATR", "AU", "AUGO",
    "AUR", "AVAV", "AVB", "AVGO", "AVT", "AVTR", "AVY", "AWI", "AWK", "AXON",
    "AXP", "AXS", "AXSM", "AXTA", "AYI", "AZN", "AZO", "BA", "BABA", "BAC",
    "BAH", "BALL", "BAM", "BAX", "BBIO", "BBWI", "BBY", "BC", "BDX", "BE",
    "BEN", "BEPC", "BF.B", "BFAM", "BG", "BHF", "BIDU", "BIIB", "BILL", "BIO",
    "BIRK", "BJ", "BKNG", "BKR", "BLDR", "BLK", "BLSH", "BMNR", "BMRN", "BMY",
    "BNY", "BOKF", "BR", "BRK.B", "BRKR", "BRO", "BROS", "BRX", "BSX", "BSY",
    "BURL", "BWA", "BWXT", "BX", "BXP", "BYD", "C", "CACC", "CACI", "CAG",
    "CAH", "CAI", "CAR", "CARR", "CART", "CASY", "CAT", "CAVA", "CB", "CBC",
    "CBOE", "CBRE", "CBSH", "CCC", "CCI", "CCJ", "CCK", "CCL", "CDE", "CDNS",
    "CDW", "CE", "CEG", "CELH", "CF", "CFG", "CFR", "CG", "CGNX", "CHD",
    "CHDN", "CHE", "CHH", "CHRD", "CHRW", "CHTR", "CHWY", "CHYM", "CI", "CIEN",
    "CINF", "CL", "CLF", "CLH", "CLSK", "CLX", "CMCSA", "CME", "CMG", "CMI",
    "CMS", "CNA", "CNC", "CNH", "CNM", "CNP", "COF", "COHR", "COIN", "COKE",
    "COLB", "COLD", "COLM", "COO", "COP", "COR", "CORT", "COST", "CPAY", "CPB",
    "CPNG", "CPRT", "CPT", "CR", "CRBG", "CRCL", "CRDO", "CRH", "CRL", "CRM",
    "CROX", "CRS", "CRUS", "CRWD", "CRWV", "CSCO", "CSGP", "CSL", "CSX", "CTAS",
    "CTSH", "CTVA", "CUBE", "CUZ", "CVNA", "CVS", "CVX", "CW", "CWEN", "CZR",
    "D", "DAL", "DAR", "DASH", "DBX", "DCI", "DD", "DDOG", "DDS", "DE",
    "DECK", "DELL", "DG", "DHI", "DHR", "DINO", "DIS", "DKNG", "DKS", "DLB",
    "DLR", "DLTR", "DOC", "DOCN", "DOCS", "DOCU", "DOV", "DOW", "DOX", "DPC",
    "DPZ", "DRI", "DRS", "DT", "DTE", "DTM", "DUK", "DUOL", "DVA", "DVN",
    "DXCM", "DY", "EBAY", "ECG", "ECHO", "ECL", "ED", "EEFT", "EFX", "EG",
    "EGP", "EHC", "EIX", "EL", "ELAN", "ELF", "ELS", "ELV", "EME", "EMN",
    "EMR", "ENPH", "ENSG", "ENTG", "EOG", "EPAM", "EPR", "EQH", "EQIX", "EQR",
    "EQT", "ES", "ESAB", "ESI", "ESS", "ESTC", "ETN", "ETR", "ETSY", "EVR",
    "EVRG", "EW", "EWBC", "EXC", "EXE", "EXEL", "EXLS", "EXP", "EXPD", "EXPE",
    "EXR", "F", "FAF", "FANG", "FAST", "FBIN", "FCN", "FCNCA", "FCX", "FDS",
    "FDX", "FDXF", "FE", "FERG", "FFIV", "FHB", "FHN", "FICO", "FIG", "FIGR",
    "FIS", "FISV", "FITB", "FIVE", "FIX", "FLEX", "FLS", "FLUT", "FN", "FNB",
    "FND", "FNF", "FORM", "FOXA", "FPS", "FR", "FRHC", "FRMI", "FRPT", "FRT",
    "FRVO", "FSLR", "FTAI", "FTNT", "FTV", "FWONA", "G", "GAP", "GD", "GDDY",
    "GE", "GEHC", "GEN", "GEV", "GFL", "GFS", "GGG", "GH", "GILD", "GIS",
    "GL", "GLPI", "GLW", "GLXY", "GM", "GME", "GMED", "GNRC", "GNTX", "GOOG",
    "GOOGL", "GPC", "GPK", "GPN", "GRAB", "GRMN", "GS", "GSAT", "GTES", "GTLB",
    "GWRE", "GXO", "H", "HAL", "HALO", "HAS", "HAYW", "HBAN", "HCA", "HD",
    "HEI", "HHH", "HIG", "HII", "HIMS", "HL", "HLI", "HLNE", "HLT", "HOLX",
    "HON", "HONA", "HOOD", "HPE", "HPQ", "HR", "HRB", "HRL", "HST", "HSY",
    "HUBB", "HUBS", "HUM", "HWM", "HXL", "IBKR", "IBM", "ICE", "IDA", "IDXX",
    "IESC", "IEX", "IFF", "ILMN", "INCY", "INGM", "INGR", "INIO", "INSM", "INTC",
    "INTU", "INVH", "IONQ", "IONS", "IP", "IPGP", "IQV", "IR", "IRDM", "IREN",
    "IRM", "ISRG", "IT", "ITT", "ITW", "IVZ", "J", "JAN", "JAZZ", "JBHT",
    "JBL", "JBS", "JCI", "JD", "JEF", "JHX", "JKHY", "JLL", "JMKE", "JNJ",
    "JOBY", "JPM", "KBR", "KD", "KDP", "KEX", "KEY", "KEYS", "KHC", "KIM",
    "KKR", "KLAC", "KMB", "KMI", "KMX", "KNSL", "KNX", "KO", "KR", "KRC",
    "KRMN", "KTOS", "KVUE", "KVYO", "L", "LAD", "LAMR", "LAZ", "LBRDA", "LBTYA",
    "LDOS", "LEA", "LECO", "LEN", "LFUS", "LH", "LHX", "LI", "LII", "LIN",
    "LINE", "LITE", "LKQ", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOAR",
    "LOPE", "LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW",
    "LYB", "LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MARA", "MAS",
    "MAT", "MBGL", "MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ",
    "MDT", "MDU", "MEDP", "MELI", "MET", "META", "MFP", "MGM", "MHK", "MIDD",
    "MKC", "MKL", "MKSI", "MKTX", "MLM", "MMM", "MNST", "MO", "MOD", "MOH",
    "MORN", "MOS", "MP", "MPC", "MPT", "MPWR", "MRK", "MRNA", "MRP", "MRSH",
    "MRVL", "MS", "MSA", "MSFT", "MSI", "MSM", "MSTR", "MTB", "MTCH", "MTD",
    "MTDR", "MTG", "MTSI", "MTZ", "MU", "NBIS", "NBIX", "NCLH", "NDAQ", "NDSN",
    "NEE", "NEM", "NET", "NEU", "NFG", "NFLX", "NI", "NIO", "NKE", "NLY",
    "NOC", "NOW", "NRG", "NSC", "NTAP", "NTRA", "NTRS", "NU", "NUE", "NVDA",
    "NVO", "NVR", "NVS", "NVST", "NWL", "NXPI", "NYT", "O", "OC", "ODFL",
    "OGE", "OGN", "OHI", "OKE", "OKLO", "OKTA", "OLED", "OLLI", "OLN", "OMC",
    "OMF", "ON", "ONB", "ONTO", "ORCL", "ORI", "ORLY", "OSK", "OTIS", "OVV",
    "OWL", "OXY", "OZK", "P", "PAG", "PANW", "PATH", "PAYC", "PAYX", "PB",
    "PBF", "PCAR", "PCG", "PCOR", "PCTY", "PDD", "PEG", "PEGA", "PEN", "PENN",
    "PEP", "PFE", "PFG", "PFGC", "PG", "PGR", "PH", "PHM", "PII", "PINC",
    "PINS", "PKG", "PLAB", "PLD", "PLNT", "PLTR", "PM", "PNC", "PNFP", "PNR",
    "PNW", "PODD", "POOL", "POST", "PPC", "PPG", "PPL", "PR", "PRGO", "PRI",
    "PRU", "PSA", "PSN", "PSX", "PTC", "PTEN", "PWR", "PYPL", "QCOM", "QDEL",
    "QGEN", "QRVO", "QS", "QSR", "R", "RACE", "RARE", "RBA", "RBC", "RBLX",
    "RCL", "RDDT", "RDN", "REG", "REGN", "REXR", "RF", "RGA", "RGEN", "RH",
    "RHI", "RHP", "RIG", "RIOT", "RIVN", "RJF", "RKLB", "RL", "RLI", "RMD",
    "RNG", "RNR", "ROIV", "ROK", "ROKU", "ROL", "ROP", "ROST", "RPM", "RRC",
    "RRX", "RS", "RSG", "RTX", "RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC",
    "SAM", "SAP", "SARO", "SBAC", "SBUX", "SCCO", "SCHL", "SCHW", "SCI", "SE",
    "SEB", "SEIC", "SF", "SFM", "SGI", "SHC", "SHEL", "SHOP", "SHW", "SIRI",
    "SITE", "SJM", "SLB", "SLG", "SLGN", "SLM", "SM", "SMCI", "SMG", "SNA",
    "SNDR", "SNOW", "SNPS", "SNX", "SNY", "SO", "SOFI", "SON", "SONY", "SOUN",
    "SPCX", "SPG", "SPGI", "SPOT", "SPSC", "SR", "SRE", "SRPT", "SSB", "SSD",
    "SSNC", "ST", "STAG", "STE", "STLA", "STLD", "STM", "STT", "STWD", "STX",
    "STZ", "SUI", "SUN", "SW", "SWK", "SWKS", "SYF", "SYK", "SYY", "T",
    "TAP", "TDC", "TDG", "TDY", "TEAM", "TECH", "TEL", "TEM", "TER", "TFC",
    "TFX", "TGT", "THC", "THG", "THO", "TIGO", "TJX", "TKO", "TKR", "TLN",
    "TM", "TMO", "TMUS", "TNL", "TOST", "TPG", "TPL", "TPR", "TREX", "TRGP",
    "TRMB", "TRN", "TRNO", "TROW", "TRU", "TRV", "TSCO", "TSLA", "TSM", "TSN",
    "TT", "TTD", "TTEK", "TTWO", "TW", "TWLO", "TXN", "TXRH", "TXT", "TYL",
    "U", "UAL", "UBER", "UDR", "UE", "UEC", "UHAL", "UHS", "UI", "UL",
    "ULTA", "UNH", "UNM", "UNP", "UPS", "UPST", "URI", "USB", "USFD", "UTHR",
    "V", "VAC", "VAL", "VEEV", "VFC", "VICI", "VIK", "VIRT", "VLO", "VMC",
    "VMI", "VNO", "VNOM", "VNT", "VOYA", "VRSK", "VRSN", "VRT", "VRTX", "VST",
    "VTR", "VTRS", "VVV", "VZ", "W", "WAB", "WAL", "WAT", "WBD", "WBS",
    "WCC", "WCN", "WDAY", "WDC", "WEC", "WELL", "WEN", "WERN", "WEX", "WFC",
    "WFG", "WFRD", "WH", "WHR", "WING", "WK", "WLK", "WM", "WMB", "WMS",
    "WMT", "WOLF", "WOOF", "WPC", "WRB", "WSC", "WSM", "WSO", "WST", "WTFC",
    "WTM", "WTRG", "WTS", "WTW", "WU", "WWD", "WY", "WYNN", "XEL", "XOM",
    "XPEV", "XPO", "XRAY", "XYL", "XYZ", "YETI", "YUM", "Z", "ZBH", "ZBRA",
    "ZION", "ZM", "ZS", "ZTS", "ZWS",
]


# ---- data & indicators ------------------------------------------------------
def yahoo(t):
    return t.replace(".", "-")


def download(tickers, interval, period, chunk=100):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")
        frames.append(yf.download(part, period=period, interval=interval, group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def get(data, sym):
    try:
        return data[sym].dropna()
    except KeyError:
        return None


def calc_indicators(df):
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low),
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr14 = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])

    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    rsi14 = float((100 - (100 / (1 + rs))).iloc[-1])

    tp = (high + low + close) / 3.0
    sma_tp = tp.rolling(20).mean()
    mad_tp = tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad_tp.replace(0, np.nan))).iloc[-1])

    ema10 = float(close.ewm(span=10, adjust=False).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None

    return {
        "atr": atr14,
        "rsi": rsi14,
        "cci": cci20,
        "ema10": ema10,
        "sma50": sma50,
        "sma150": sma150,
    }


def fetch_mcap(tickers):
    results = {}

    def worker(t):
        mcap = None
        try:
            tk = yf.Ticker(yahoo(t))
            fi = getattr(tk, "fast_info", None)
            if fi:
                mcap = fi.get("marketCap") or fi.get("market_cap")
            if not mcap:
                info = tk.info or {}
                mcap = info.get("marketCap")
        except Exception:
            pass
        return t, mcap

    with ThreadPoolExecutor(max_workers=6) as ex:
        for t, mcap in ex.map(worker, tickers):
            results[t] = mcap
    return results


def volume_hebrew_tip(r):
    """Pure Hebrew tip with zero English brackets/symbols to keep RTL clean."""
    side = r["side"]

    if side == "LONG":
        if r["is_ep_gap"]:
            return "זינוק חד במיוחד ביום אחד — אל תרדוף בפתיחה, עדיף להמתין לתיקון רגוע לממוצע 10 לפני כניסת פוזישן."
        return "איסוף מוסדי איכותי בווליום חריג — כניסה בפריצת הטריגר וניהול פוזישן נגרר לאורך ממוצע 50."
    else:
        if r["is_ep_gap"]:
            return "צניחה חדה במיוחד ביום אחד — אל תרדוף למטה, עדיף להמתין לתיקון עולה קל לממוצע 10 לפני שורט."
        return "פיזור מוסדי ברור בווליום חריג — כניסה מתחת לטריגר וניהול פוזישן נגרר לאורך ממוצע 50."


# ---- scan -------------------------------------------------------------------
def classify(df):
    if len(df) < AVG_VOL_LEN + 2:
        return None
    cur, prev = df.iloc[-1], df.iloc[-2]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    avg_vol = float(df.Volume.iloc[-(AVG_VOL_LEN + 1):-1].mean())
    if avg_vol <= 0:
        return None
    vol_ratio = float(cur.Volume) / avg_vol
    if vol_ratio < 1.5:
        return None

    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return None
    c_pos = (price - float(cur.Low)) / rng
    chg_pct = (price / float(prev.Close) - 1) * 100

    if abs(chg_pct) < MIN_MOVE_PCT:
        return None

    if cur.Close > cur.Open and chg_pct >= MIN_MOVE_PCT and c_pos >= CLOSE_STRENGTH:
        side = "LONG"
    elif cur.Close < cur.Open and chg_pct <= -MIN_MOVE_PCT and c_pos <= (1 - CLOSE_STRENGTH):
        side = "SHORT"
    else:
        return None

    if vol_ratio >= 3.0:
        tier = "Extreme"
    elif vol_ratio >= 2.0:
        tier = "High"
    else:
        tier = "Above"

    prev_20 = df.iloc[-(AVG_VOL_LEN + 1):-1]
    is_brk = (price > float(prev_20.High.max())) if side == "LONG" else (price < float(prev_20.Low.min()))
    with_trend = False
    if len(df) >= 200:
        sma200 = float(df.Close.iloc[-200:].mean())
        with_trend = (price > sma200) if side == "LONG" else (price < sma200)

    if tier == "Above" and not (is_brk and with_trend):
        return None

    ind = calc_indicators(df)
    atr_pad = ind["atr"] if pd.notna(ind["atr"]) else (price * 0.02)
    if side == "LONG":
        trig = float(cur.High)
        stop = min(float(cur.Low), trig - 1.5 * atr_pad)
    else:
        trig = float(cur.Low)
        stop = max(float(cur.High), trig + 1.5 * atr_pad)

    return {
        "side": side,
        "tier": tier,
        "price": price,
        "chg": chg_pct,
        "vol_ratio": vol_ratio,
        "is_brk": is_brk,
        "with_trend": with_trend,
        "is_ep_gap": abs(chg_pct) >= EXTREME_GAP_PCT,
        "trig": trig,
        "stop": stop,
        "atr": ind["atr"],
        "rsi": ind["rsi"],
        "cci": ind["cci"],
        "ema10": ind["ema10"],
        "sma50": ind["sma50"],
        "sma150": ind["sma150"],
    }


def scan():
    data = download(TICKERS, "1d", "1y")
    raw_hits = []
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < AVG_VOL_LEN + 5:
            continue
        scanned += 1
        res = classify(df)
        if res:
            res["t"] = t
            raw_hits.append(res)

    found = {s: {t: [] for t, _, _ in TIERS} for s in SIDES}
    if not raw_hits:
        return found, scanned

    mcaps = fetch_mcap(sorted({r["t"] for r in raw_hits}))
    for r in raw_hits:
        mcap = mcaps.get(r["t"])
        if mcap is not None and mcap < MIN_MCAP:
            continue
        r["mcap"] = mcap
        r["mcap_missing"] = (mcap is None)
        found[r["side"]][r["tier"]].append(r)

    for side in found:
        for tier in found[side]:
            found[side][tier].sort(
                key=lambda r: (not r["is_ep_gap"], r["is_brk"], r["with_trend"], r["vol_ratio"]),
                reverse=True,
            )
    return found, scanned


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = BOT_NAME
    if os.environ.get("DRY_RUN"):
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def build_stock_embed(r, color):
    side = r["side"]
    risk = abs(r["trig"] - r["stop"])
    risk_pct = (risk / r["trig"] * 100) if r["trig"] > 0 else 0.0

    mcap_str = f"${r['mcap'] / 1e9:.1f}B" if not r["mcap_missing"] else "Check MCap"
    mode_badge = "Episodic Pivot (Wait Pullback)" if r["is_ep_gap"] else "Clean Breakout"
    brk_badge = "20D Breakout" if r["is_brk"] else "High Volume"

    atr_str = f"${r['atr']:.2f} ({r['atr'] / r['price'] * 100:.1f}%)" if pd.notna(r["atr"]) else "N/A"
    rsi_str = f"{r['rsi']:.0f}" if pd.notna(r["rsi"]) else "N/A"
    cci_str = f"{r['cci']:.0f}" if pd.notna(r["cci"]) else "N/A"

    if r["sma150"] is not None:
        rel_150 = "Above 150SMA" if r["price"] > r["sma150"] else "Below 150SMA"
        sma150_str = f"{rel_150} (${r['sma150']:.2f})"
    else:
        sma150_str = "150SMA N/A"

    trail_str = f"SMA50 ${r['sma50']:.2f}" if r["sma50"] else f"EMA10 ${r['ema10']:.2f}"

    if side == "LONG":
        tp1 = r["trig"] + 2.0 * risk
        tp2 = r["trig"] + 4.0 * risk
        setup_line = f"Trig > ${r['trig']:.2f}  |  Pos Stop < ${r['stop']:.2f}  |  Risk ${risk:.2f} ({risk_pct:.1f}%)"
    else:
        tp1 = max(r["trig"] - 2.0 * risk, 0.01)
        tp2 = max(r["trig"] - 4.0 * risk, 0.01)
        setup_line = f"Trig < ${r['trig']:.2f}  |  Pos Stop > ${r['stop']:.2f}  |  Risk ${risk:.2f} ({risk_pct:.1f}%)"

    targets_line = f"TP1 (2R): ${tp1:.2f}  |  TP2 (4R): ${tp2:.2f}  |  Trail: {trail_str}  |  EMA10: ${r['ema10']:.2f}"
    ind_line = f"ATR: {atr_str} | RSI: {rsi_str} | CCI: {cci_str} | {sma150_str}"

    desc_lines = [
        f"**Price:** `${r['price']:,.2f}` (`{r['chg']:+.1f}%`)  |  **Vol:** `{r['vol_ratio']:.1f}x`  |  `{brk_badge}`",
        f"**Setup:** `{setup_line}`",
        f"**Targets:** `{targets_line}`",
        f"**Indicators:** `{ind_line}`",
        f"💡 {volume_hebrew_tip(r)}",
    ]
    if r["mcap_missing"]:
        desc_lines.append("⚠️ נדרשת בדיקה ידנית של שווי השוק")

    return {
        "title": f"{side} | {r['t']}  •  Vol {r['vol_ratio']:.1f}x  •  {mode_badge}  •  MCap {mcap_str}",
        "description": NL.join(desc_lines),
        "color": color,
    }


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl = sum(len(v) for v in found["LONG"].values())
    ns = sum(len(v) for v in found["SHORT"].values())

    desc_lines = [
        f"📅 {now:%d-%m-%Y %H:%M} IL  |  נסרקו: **{scanned}** (`> $4B`)",
        f"🟢 איסוף (לונג): **{nl}**  |  🔴 פיזור (שורט): **{ns}**",
        "🚨 Extreme ≥ 3.0x | 🔥 High 2.0x–3.0x | ⚡ Above 1.5x–2.0x (פריצה + מגמה)",
    ]
    post({"embeds": [{
        "title": "📊 Unusual Volume — Institutional Position Pro",
        "description": NL.join(desc_lines),
        "color": 0x3498DB,
        "footer": {"text": "StratNinja • Clean Position Cards"},
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
    }]})

    for side, (dot, color, explain) in SIDES.items():
        for tier, emoji, heading in TIERS:
            rows = found[side][tier]
            if not rows:
                continue
            paste = ",".join(r["t"] for r in rows[:150])
            post({"content": f"━━━━━━━━━━━━━━━━━━━━━━{NL}{dot} {emoji} **{heading} — {side} ({len(rows)})**{NL}{explain}{NL}```{paste}```"})

            for i in range(0, len(rows), 5):
                embeds_batch = [build_stock_embed(r, color) for r in rows[i:i + 5]]
                post({"embeds": embeds_batch})


if __name__ == "__main__":
    main()
