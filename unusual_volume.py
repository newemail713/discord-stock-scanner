#!/usr/bin/env python3
"""StratNinja_UnusualVolume (Position Trading Pro) - Institutional Flow -> Discord webhook.

Upgrades for Position Trading (Weeks to Months):
1. Noise filter on 'Above Average' (1.5x - 2.0x): requires BOTH SMA200 trend alignment
   AND a 20-day High/Low breakout so only genuine institutional accumulation/distribution passes.
2. Episodic Pivot / Gap Guard (> 12% daily move): flags extreme gap days (like +28% on earnings)
   to avoid chasing Day-2 profit taking and wait for a pullback to EMA10.
3. Market Cap filter (>= $4B) checked ONLY on candidates, with manual review fallback.
4. Full Technical Trade Card per ticker: Position Stop (1.5x ATR / bar low), ATR(14),
   RSI(14), CCI(20), 150 SMA status, and Position Take-Profit Guidance (2R, 4R, 50 SMA trail).
5. Clean string construction (SEP = chr(10)) & safe Discord chunking.

pip install yfinance pandas numpy requests tzdata
1. python unusual_volume.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python unusual_volume.py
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
SEP = chr(10)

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
    "LONG": ("🟢", 0x57F287, "📈 **איסוף מוסדי (פוזישן לונג)** = ווליום חריג + סגירה ירוקה חזקה"),
    "SHORT": ("🔴", 0xED4245, "📉 **פיזור מוסדי (פוזישן שורט)** = ווליום חריג + סגירה אדומה חלשה"),
}

TICKERS = [
    "A", "AA", "AAL", "AAOI", "AAON", "AAPL", "ABBV", "ABNB", "ABT", "ACGL",
    "ACI", "ACM", "ACN", "ADBE", "ADC", "ADI", "ADM", "ADP", "ADSK", "ADT",
    "AEE", "AEIS", "AEP", "AFG", "AFL", "AFRM", "AGCO", "AGNC", "AGO", "AHR",
    "AIG", "AIT", "AIZ", "AJG", "AKAM", "ALAB", "ALB", "ALGM", "ALGN", "ALK",
    "ALL", "ALLE", "ALLY", "ALM", "ALNY", "ALSN", "AM", "AMAT", "AMCR", "AMD",
    "AME", "AMG", "AMGN", "AMH", "AMKR", "AMP", "AMT", "AMTM", "AMZN", "AN",
    "ANET", "ANT", "AON", "AOS", "APA", "APD", "APG", "APH", "APLD", "APO",
    "APP", "APPF", "APTV", "AR", "ARE", "ARES", "ARMK", "ARW", "ARWR", "AS",
    "ASND", "ASTS", "ATI", "ATO", "ATR", "AU", "AUGO", "AUR", "AVAV", "AVGO",
    "AVT", "AVTR", "AVY", "AWI", "AWK", "AXON", "AXP", "AXS", "AXSM", "AXTA",
    "AYI", "AZO", "BA", "BAC", "BAH", "BALL", "BAM", "BAX", "BBIO", "BBWI",
    "BBY", "BC", "BDX", "BE", "BEN", "BEPC", "BF.A", "BF.B", "BFAM", "BG",
    "BHF", "BIIB", "BILL", "BIO", "BIRK", "BJ", "BKNG", "BKR", "BLDR", "BLK",
    "BLSH", "BMNR", "BMRN", "BMY", "BNY", "BOKF", "BR", "BRK.B", "BRKR", "BRO",
    "BROS", "BRX", "BSX", "BSY", "BURL", "BWA", "BWXT", "BX", "BXP", "BYD",
    "C", "CACC", "CACI", "CAG", "CAH", "CAI", "CAR", "CARR", "CART", "CASY",
    "CAT", "CAVA", "CB", "CBC", "CBOE", "CBRE", "CBSH", "CCC", "CCI", "CCK",
    "CCL", "CDE", "CDNS", "CDW", "CE", "CEG", "CELH", "CF", "CFG", "CFR",
    "CG", "CGNX", "CHD", "CHDN", "CHE", "CHH", "CHRD", "CHRW", "CHTR", "CHWY",
    "CHYM", "CI", "CIEN", "CINF", "CL", "CLF", "CLH", "CLX", "CMCSA", "CME",
    "CMG", "CMI", "CMS", "CNA", "CNC", "CNH", "CNM", "CNP", "COF", "COHR",
    "COIN", "COKE", "COLB", "COLD", "COLM", "COO", "COP", "COR", "CORT", "COST",
    "CPAY", "CPB", "CPNG", "CPRT", "CPT", "CR", "CRBG", "CRCL", "CRDO", "CRH",
    "CRL", "CROX", "CRS", "CRUS", "CRWD", "CRWV", "CSCO", "CSGP", "CSL", "CSX",
    "CTAS", "CTSH", "CTVA", "CUBE", "CUZ", "CVNA", "CVS", "CVX", "CW", "CWEN",
    "CZR", "D", "DAL", "DAR", "DASH", "DBX", "DCI", "DD", "DDOG", "DDS",
    "DE", "DECK", "DELL", "DG", "DHI", "DHR", "DINO", "DKNG", "DKS", "DLB",
    "DLR", "DLTR", "DOC", "DOCN", "DOCS", "DOCU", "DOV", "DOW", "DOX", "DPC",
    "DPZ", "DRI", "DRS", "DT", "DTE", "DTM", "DUK", "DUOL", "DVA", "DVN",
    "DXCM", "DY", "EBAY", "ECG", "ECHO", "ECL", "ED", "EEFT", "EFX", "EG",
    "EGP", "EHC", "EIX", "EL", "ELAN", "ELF", "ELS", "ELV", "EME", "EMN",
    "EMR", "ENPH", "ENSG", "ENTG", "EOG", "EPAM", "EPR", "EQH", "EQIX", "EQT",
    "ES", "ESAB", "ESI", "ESS", "ESTC", "ETN", "ETR", "ETSY", "EVR", "EVRG",
    "EW", "EWBC", "EXC", "EXE", "EXEL", "EXLS", "EXP", "EXPD", "EXPE", "EXR",
    "F", "FAF", "FANG", "FAST", "FBIN", "FCN", "FCNCA", "FCX", "FDS", "FDX",
    "FDXF", "FE", "FERG", "FFIV", "FHB", "FHN", "FICO", "FIG", "FIGR", "FIS",
    "FISV", "FITB", "FIVE", "FIX", "FLEX", "FLS", "FLUT", "FN", "FNB", "FND",
    "FNF", "FORM", "FOX", "FOXA", "FPS", "FR", "FRHC", "FRMI", "FRPT", "FRT",
    "FRVO", "FSLR", "FTAI", "FTNT", "FTV", "FWONA", "FWONK", "G", "GAP", "GD",
    "GDDY", "GE", "GEHC", "GEN", "GEV", "GFL", "GFS", "GGG", "GH", "GILD",
    "GIS", "GL", "GLPI", "GLW", "GLXY", "GM", "GME", "GMED", "GNRC", "GNTX",
    "GOOG", "GOOGL", "GPC", "GPK", "GPN", "GRMN", "GS", "GSAT", "GTES", "GTLB",
    "GWRE", "GXO", "H", "HAL", "HALO", "HAS", "HAYW", "HBAN", "HCA", "HD",
    "HEI", "HEI.A", "HHH", "HIG", "HII", "HL", "HLI", "HLNE", "HLT", "HON",
    "HONA", "HPE", "HPQ", "HR", "HRB", "HRL", "HST", "HSY", "HUBB", "HUBS",
    "HUM", "HWM", "HXL", "IBKR", "IBM", "ICE", "IDA", "IDXX", "IESC", "IEX",
    "IFF", "ILMN", "INCY", "INGM", "INGR", "INIO", "INSM", "INTC", "INTU", "INVH",
    "IONQ", "IONS", "IP", "IPGP", "IQV", "IR", "IRDM", "IREN", "IRM", "ISRG",
    "IT", "ITT", "ITW", "IVZ", "J", "JAN", "JAZZ", "JBHT", "JBL", "JBS",
    "JCI", "JEF", "JHX", "JKHY", "JLL", "JMKE", "JNJ", "JPM", "KBR", "KD",
    "KDP", "KEX", "KEY", "KEYS", "KHC", "KIM", "KKR", "KLAC", "KMB", "KMI",
    "KMX", "KNSL", "KNX", "KO", "KR", "KRC", "KRMN", "KTOS", "KVUE", "KVYO",
    "L", "LAD", "LAMR", "LAZ", "LBRDA", "LBRDK", "LBTYA", "LBTYK", "LDOS", "LEA",
    "LECO", "LEN", "LEN.B", "LFUS", "LH", "LHX", "LII", "LIN", "LINE", "LITE",
    "LKQ", "LLY", "LLYVA", "LLYVK", "LMT", "LNC", "LNG", "LNT", "LOAR", "LOPE",
    "LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW", "LYB",
    "LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MAS", "MAT", "MBGL",
    "MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ", "MDT", "MDU",
    "MEDP", "MET", "META", "MFP", "MGM", "MHK", "MIDD", "MKC", "MKL", "MKSI",
    "MKTX", "MLM", "MMM", "MNST", "MO", "MOD", "MOH", "MORN", "MOS", "MP",
    "MPC", "MPT", "MPWR", "MRK", "MRNA", "MRP", "MRSH", "MRVL", "MS", "MSA",
    "MSFT", "MSI", "MSM", "MSTR", "MTB", "MTCH", "MTD", "MTDR", "MTG", "MTSI",
    "MTZ", "MU", "NBIX", "NCLH", "NDAQ", "NDSN", "NEE", "NEM", "NET", "NEU",
    "NFG", "NFLX", "NI", "NKE", "NLY", "NOC", "NRG", "NSC", "NTRA", "NTRS",
    "NUE", "NVDA", "NVR", "NVST", "NWL", "NXPI", "NYT", "O", "OC", "ODFL",
    "OGE", "OGN", "OHI", "OKE", "OKTA", "OLED", "OLLI", "OLN", "OMC", "OMF",
    "ON", "ONB", "ONTO", "ORCL", "ORI", "ORLY", "OSK", "OTIS", "OVV", "OWL",
    "OXY", "OZK", "P", "PAG", "PANW", "PATH", "PAYC", "PAYX", "PB", "PBF",
    "PCAR", "PCG", "PCOR", "PCTY", "PEG", "PEGA", "PEN", "PENN", "PEP", "PFE",
    "PFG", "PFGC", "PG", "PGR", "PH", "PHM", "PII", "PINC", "PINS", "PKG",
    "PLAB", "PLD", "PLNT", "PLTR", "PM", "PNC", "PNFP", "PNR", "PNW", "PODD",
    "POOL", "POST", "PPC", "PPG", "PPL", "PR", "PRGO", "PRI", "PRU", "PSA",
    "PSN", "PSX", "PTC", "PTEN", "PWR", "PYPL", "QCOM", "QDEL", "QGEN", "QRVO",
    "QS", "QSR", "R", "RACE", "RARE", "RBA", "RBC", "RBLX", "RCL", "RDDT",
    "RDN", "REG", "REGN", "REXR", "RF", "RGA", "RGEN", "RH", "RHI", "RHP",
    "RIG", "RIVN", "RJF", "RK", "RL", "RLI", "RMD", "RNG", "RNR", "ROIV",
    "ROK", "ROKU", "ROL", "ROP", "ROST", "RPM", "RRC", "RRX", "RS", "RSG",
    "RTX", "RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC", "SAM", "SARO", "SBAC",
    "SBUX", "SCCO", "SCHL", "SCHW", "SCI", "SEB", "SEE", "SEIC", "SF", "SFM",
    "SGI", "SHC", "SHEL", "SHW", "SIRI", "SITE", "SJM", "SKX", "SLB", "SLG",
    "SLGN", "SLM", "SM", "SMCI", "SMG", "SNA", "SNDR", "SNOW", "SNPS", "SNV",
    "SNX", "SO", "SOFI", "SON", "SPCX", "SPG", "SPGI", "SPOT", "SPR", "SPSC",
    "SR", "SRC", "SRPT", "SSB", "SSD", "SSNC", "ST", "STAG", "STE", "STLA",
    "STLD", "STM", "STT", "STWD", "STX", "STZ", "SUI", "SUN", "SW", "SWK",
    "SWKS", "SYF", "SYK", "SYY", "T", "TAP", "TDC", "TDG", "TDY", "TEAM",
    "TECH", "TEL", "TEM", "TER", "TFC", "TFX", "TGT", "THC", "THG", "THO",
    "TIGO", "TKO", "TKR", "TLN", "TMHC", "TMO", "TMUS", "TNL", "TOST", "TPG",
    "TPL", "TPR", "TPX", "TREX", "TRGP", "TRMB", "TRN", "TRNO", "TROW", "TRU",
    "TRV", "TSCO", "TSLA", "TSN", "TT", "TTD", "TTEK", "TTWO", "TW", "TWLO",
    "TXN", "TXRH", "TXT", "TYL", "U", "UAL", "UBER", "UDR", "UE", "UHAL",
    "UHAL.B", "UHS", "UI", "UL", "ULTA", "UNH", "UNM", "UNP", "UPS", "URI",
    "USB", "USFD", "UTHR", "V", "VAC", "VAL", "VEEV", "VFC", "VICI", "VIK",
    "VIRT", "VLO", "VMC", "VMI", "VNO", "VNOM", "VNT", "VOYA", "VRSK", "VRSN",
    "VRT", "VRTX", "VSCO", "VST", "VTR", "VTRS", "VVV", "VZ", "W", "WAB",
    "WAL", "WAT", "WBA", "WBD", "WBS", "WCC", "WCN", "WDAY", "WDC", "WEC",
    "WELL", "WEN", "WERN", "WEX", "WFC", "WFG", "WFRD", "WH", "WHR", "WING",
    "WK", "WLK", "WM", "WMB", "WMS", "WMT", "WOLF", "WOOF", "WPC", "WRB",
    "WSC", "WSM", "WSO", "WST", "WTFC", "WTM", "WTRG", "WTS", "WTW", "WU",
    "WWD", "WY", "WYNN", "XEL", "XOM", "XPO", "XRAY", "XYL", "XYZ", "YETI",
    "YUM", "Z", "ZBH", "ZBRA", "ZG", "ZION", "ZM", "ZS", "ZTS", "ZWS",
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


def position_tp_guidance(r):
    side = r["side"]
    trig = r["trig"]
    stop = r["stop"]
    atr = r["atr"]
    sma50 = r["sma50"]
    risk = abs(trig - stop)

    notes = []
    if side == "LONG":
        tp1 = trig + 2.0 * risk
        tp2 = trig + 4.0 * risk
        trail_ref = f"SMA50 (`${sma50:.2f}`)" if sma50 else f"EMA10 (`${r['ema10']:.2f}`)"
        notes.append(f"פוזישן: יעד 1 (2R): `${tp1:.2f}` | יעד 2 (4R): `${tp2:.2f}` | נגרר: {trail_ref}")
        if r["is_ep_gap"]:
            notes.append(f"⚠️ זינוק חריג (+{r['chg']:.1f}%) -> אל תרדוף ב-Day 2! המתן לתיקון 2-4 ימים ל-EMA10 (`${r['ema10']:.2f}`)")
    else:
        tp1 = trig - 2.0 * risk
        tp2 = trig - 4.0 * risk
        trail_ref = f"SMA50 (`${sma50:.2f}`)" if sma50 else f"EMA10 (`${r['ema10']:.2f}`)"
        notes.append(f"פוזישן: יעד 1 (2R): `${tp1:.2f}` | יעד 2 (4R): `${tp2:.2f}` | נגרר: {trail_ref}")
        if r["is_ep_gap"]:
            notes.append(f"⚠️ צניחה חריגה ({r['chg']:.1f}%) -> אל תרדוף! המתן לריבאונד ל-EMA10 (`${r['ema10']:.2f}`)")

    if pd.notna(atr) and atr > 0:
        notes.append(f"ATR: `${atr:.2f}`")
    return " · ".join(notes)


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

    # For 'Above' tier (1.5x-2.0x), require BOTH 20D breakout AND SMA200 trend to eliminate noise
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


def format_card(r):
    side = r["side"]
    risk = abs(r["trig"] - r["stop"])
    risk_pct = (risk / r["trig"] * 100) if r["trig"] > 0 else 0.0

    tags = [f"Vol **{r['vol_ratio']:.1f}x**"]
    if r["is_ep_gap"]:
        tags.append("⏳Episodic Pivot (המתן לתיקון)")
    else:
        tags.append("✅פריצה נקייה")
    if r["is_brk"]:
        tags.append("🚀פריצת 20D")
    if r["with_trend"]:
        tags.append("🏆SMA200")
    if r["mcap_missing"]:
        tags.append("⚠️ שווי שוק לבדיקה ידנית")
    else:
        tags.append(f"MCap `${r['mcap'] / 1e9:.1f}B`")

    missing_ind = []
    atr_str = f"${r['atr']:.2f} ({r['atr'] / r['price'] * 100:.1f}%)" if pd.notna(r["atr"]) else "N/A"
    if pd.isna(r["atr"]):
        missing_ind.append("ATR")
    rsi_str = f"{r['rsi']:.0f}" if pd.notna(r["rsi"]) else "N/A"
    if pd.isna(r["rsi"]):
        missing_ind.append("RSI")
    cci_str = f"{r['cci']:.0f}" if pd.notna(r["cci"]) else "N/A"
    if pd.isna(r["cci"]):
        missing_ind.append("CCI")

    if r["sma150"] is not None:
        rel = "מעל" if r["price"] > r["sma150"] else "מתחת ל-"
        sma_str = f"{rel} 150 SMA (`${r['sma150']:.2f}`)"
    else:
        sma_str = "150 SMA N/A"
        missing_ind.append("150 SMA")

    miss_note = f" | ⚠️ חסר לבדיקה: {','.join(missing_ind)}" if missing_ind else ""
    tp_text = position_tp_guidance(r)

    if side == "LONG":
        trig_line = f"Trig > `${r['trig']:.2f}` | Position Stop < `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"
    else:
        trig_line = f"Trig < `${r['trig']:.2f}` | Position Stop > `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"

    lines = [
        f"**{r['t']}** `${r['price']:,.2f}` (`{r['chg']:+.1f}%`) · {' · '.join(tags)}",
        f"• {trig_line}",
        f"• מדדים: ATR `{atr_str}` | RSI `{rsi_str}` | CCI `{cci_str}` | {sma_str}{miss_note}",
        f"• ניהול פוזישן: {tp_text}",
    ]
    return SEP.join(lines)


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl = sum(len(v) for v in found["LONG"].values())
    ns = sum(len(v) for v in found["SHORT"].values())

    desc_lines = [
        f"📅 {now:%d-%m-%Y %H:%M} IL",
        f"סרקנו: **{scanned}** | 🟢 איסוף (לונג): **{nl}** | 🔴 פיזור (שורט): **{ns}** (`> $4B`)",
        "🚨 Extreme ≥ 3.0x | 🔥 High 2.0x–3.0x | ⚡ Above 1.5x–2.0x (פריצה + מגמה)",
        "✅ פריצה נקייה (מוכן) · ⏳ Episodic Pivot (>12% — המתן לתיקון) · 🏆 SMA200",
    ]
    post({"embeds": [{
        "title": "📊 Unusual Volume — Institutional Position Pro",
        "description": SEP.join(desc_lines),
        "color": 0x3498DB,
        "footer": {"text": "StratNinja • Institutional Position Flow"},
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
    }]})

    for side, (dot, color, explain) in SIDES.items():
        for tier, emoji, heading in TIERS:
            rows = found[side][tier]
            if not rows:
                continue
            paste = ",".join(r["t"] for r in rows[:150])
            post({"content": f"{dot} {emoji} **{heading} — {side} ({len(rows)})**{SEP}{explain}{SEP}```{paste}```"})

            buf = ""
            for r in rows:
                card = format_card(r)
                if len(buf) + len(card) + 2 > 1850:
                    post({"content": buf})
                    buf = card
                else:
                    buf = (buf + SEP + SEP + card) if buf else card
            if buf:
                post({"content": buf})


if __name__ == "__main__":
    main()
