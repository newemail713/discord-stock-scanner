#!/usr/bin/env python3
"""All-Time / 52-Week Position Trading Scanner (Pro Filtered) -> Discord webhook.

Upgrades included:
1. Clean Discord Embed Cards per stock (eliminates RTL/LTR text collision and messy lines).
2. Updated 1,025-ticker institutional universe (includes SPCX, GOOG, TSM, ARM, HOOD, RKLB, etc.).
3. Both LONG (ATH / 52WH) & SHORT (ATL / 52WL) with >= $4B Market Cap filter.
4. Base Breakout vs. Extended Tagging (<= 4.0% from SMA20 = Ready Now; > 4.0% = Wait for Pullback).
5. Full Technical Trade Card per ticker: ATR(14), RSI(14), CCI(20), 150 SMA, and Position Trail.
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1571317719440302082/nbSs_G9PGi2yR4fNGOFFgWYtMJ3-GSa2GLoF4JkYXHw9e6Q2iHzBvd42hQtJXuCyB6_A"
BOT_NAME = "StratNinja_Highs_Lows"
MIN_BARS = 30
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
VOL_MULT = 1.2
MAX_BASE_DIST_PCT = 4.0
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

GROUPS = [
    ("ATH", "🚀", "שיא כל הזמנים (פוזישן לונג)", 0x2ECC71, True),
    ("52WH", "🟢", "שיא 52 שבועות (פוזישן לונג)", 0x27AE60, True),
    ("ATL", "💀", "שפל כל הזמנים (פוזישן שורט)", 0xE74C3C, False),
    ("52WL", "🔴", "שפל 52 שבועות (פוזישן שורט)", 0xC0392B, False),
]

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
    sma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else float(close.iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None

    return {
        "atr": atr14,
        "rsi": rsi14,
        "cci": cci20,
        "ema10": ema10,
        "sma20": sma20,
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


def position_hebrew_tip(r):
    """Pure Hebrew tip with zero English brackets/symbols to keep RTL clean."""
    is_long = r["group"] in ("ATH", "52WH")
    rsi = r["rsi"]

    if is_long:
        if r["extended"]:
            return "המניה מתוחה רחוק מממוצע 20 — עדיף להמתין לתיקון רגוע לממוצע 10 או 20 לפני כניסה לפוזישן."
        if pd.notna(rsi) and rsi >= 72:
            return "יציאה נקייה מהתבססות עם מומנטום חזק — מומלץ להיכנס מדורג ולנהל סטופ נגרר מתחת לממוצע 50."
        return "פריצת בסיס איכותית לפוזישן — כניסה מעל הטריגר וניהול רווחים נגרר לאורך ממוצע 20 ו-50."
    else:
        if r["extended"]:
            return "המניה מתוחה למטה רחוק מממוצע 20 — עדיף להמתין לתיקון עולה קל לממוצע 10 לפני שורט."
        if pd.notna(rsi) and rsi <= 28:
            return "שבירה במכירת יתר עמוקה — כניסה מדורגת בשבירת הטריגר וניהול נגרר מתחת לממוצע 50."
        return "שבירת שפל משמעותית לפוזישן שורט — כניסה מתחת לטריגר וניהול נגרר לאורך ממוצע 20 ו-50."


# ---- scan -------------------------------------------------------------------
def classify(df):
    prev = df.iloc[:-1]
    if len(prev) < MIN_BARS:
        return None
    cur = df.iloc[-1]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    year = prev[prev.index > df.index[-1] - pd.Timedelta(days=365)]
    if year.empty:
        return None

    avg_vol = float(prev.Volume.iloc[-20:].mean()) if len(prev) >= 20 else float(prev.Volume.mean())
    vol_ratio = float(cur.Volume / avg_vol) if avg_vol > 0 else 1.0

    ath_lvl = float(prev.High.max())
    atl_lvl = float(prev.Low.min())
    w52h_lvl = float(year.High.max())
    w52l_lvl = float(year.Low.min())

    group = None
    lvl = 0.0
    pct = 0.0
    confirmed = False

    if cur.High > ath_lvl:
        group = "ATH"
        lvl = ath_lvl
        pct = (cur.High / lvl - 1) * 100
        confirmed = price > lvl
    elif cur.Low < atl_lvl:
        group = "ATL"
        lvl = atl_lvl
        pct = (1 - cur.Low / lvl) * 100
        confirmed = price < lvl
    elif cur.High > w52h_lvl:
        group = "52WH"
        lvl = w52h_lvl
        pct = (cur.High / lvl - 1) * 100
        confirmed = price > lvl
    elif cur.Low < w52l_lvl:
        group = "52WL"
        lvl = w52l_lvl
        pct = (1 - cur.Low / lvl) * 100
        confirmed = price < lvl

    if not group:
        return None

    ind = calc_indicators(df)
    sma20 = ind["sma20"]
    dist_sma20 = (price / sma20 - 1) * 100
    is_long = group in ("ATH", "52WH")
    extended = (dist_sma20 > MAX_BASE_DIST_PCT) if is_long else (dist_sma20 < -MAX_BASE_DIST_PCT)

    atr_pad = ind["atr"] if pd.notna(ind["atr"]) else (price * 0.02)
    if is_long:
        trig = float(cur.High)
        stop = min(float(cur.Low), trig - 1.5 * atr_pad)
    else:
        trig = float(cur.Low)
        stop = max(float(cur.High), trig + 1.5 * atr_pad)

    return group, {
        "group": group,
        "price": price,
        "lvl": lvl,
        "pct": pct,
        "confirmed": confirmed,
        "vol_ratio": vol_ratio,
        "high_vol": vol_ratio >= VOL_MULT,
        "dist_sma20": dist_sma20,
        "extended": extended,
        "trig": trig,
        "stop": stop,
        "atr": ind["atr"],
        "rsi": ind["rsi"],
        "cci": ind["cci"],
        "ema10": ind["ema10"],
        "sma20": sma20,
        "sma50": ind["sma50"],
        "sma150": ind["sma150"],
    }


def scan(chunk=100):
    raw_found = {key: [] for key, _, _, _, _ in GROUPS}
    scanned = 0
    for i in range(0, len(TICKERS), chunk):
        part = TICKERS[i:i + chunk]
        syms = [yahoo(t) for t in part]
        if len(syms) == 1:
            syms.append("SPY")
        print(f"Downloading {min(i + chunk, len(TICKERS))}/{len(TICKERS)} ...")
        try:
            data = yf.download(syms, period="max", interval="1d", group_by="ticker",
                               auto_adjust=False, progress=False, threads=True)
        except Exception as e:
            print(f"  chunk failed ({e}); skipping it")
            continue
        for t in part:
            df = get(data, yahoo(t))
            if df is None or len(df) < MIN_BARS + 1:
                continue
            scanned += 1
            hit = classify(df)
            if hit:
                grp, info = hit
                info["t"] = t
                raw_found[grp].append(info)

    all_cands = sorted({r["t"] for items in raw_found.values() for r in items})
    mcaps = fetch_mcap(all_cands) if all_cands else {}

    found = {key: [] for key, _, _, _, _ in GROUPS}
    for key, items in raw_found.items():
        for r in items:
            mcap = mcaps.get(r["t"])
            if mcap is not None and mcap < MIN_MCAP:
                continue
            r["mcap"] = mcap
            r["mcap_missing"] = (mcap is None)
            found[key].append(r)

        found[key].sort(key=lambda r: (
            not r["extended"],
            r["confirmed"],
            r["high_vol"],
            r["pct"],
        ), reverse=True)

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


def rows(tickers, per_row=10):
    return ("," + NL).join(",".join(tickers[i:i + per_row]) for i in range(0, len(tickers), per_row))


def build_stock_embed(r, color):
    is_long = r["group"] in ("ATH", "52WH")
    risk = abs(r["trig"] - r["stop"])
    risk_pct = (risk / r["trig"] * 100) if r["trig"] > 0 else 0.0

    mcap_str = f"${r['mcap'] / 1e9:.1f}B" if not r["mcap_missing"] else "Check MCap"
    status_badge = "Base Ready" if not r["extended"] else f"Extended ({r['dist_sma20']:+.1f}% vs SMA20)"
    conf_badge = "Confirmed Close" if r["confirmed"] else "Intraday Touch"

    atr_str = f"${r['atr']:.2f} ({r['atr'] / r['price'] * 100:.1f}%)" if pd.notna(r["atr"]) else "N/A"
    rsi_str = f"{r['rsi']:.0f}" if pd.notna(r["rsi"]) else "N/A"
    cci_str = f"{r['cci']:.0f}" if pd.notna(r["cci"]) else "N/A"

    if r["sma150"] is not None:
        rel_150 = "Above 150SMA" if r["price"] > r["sma150"] else "Below 150SMA"
        sma150_str = f"{rel_150} (${r['sma150']:.2f})"
    else:
        sma150_str = "150SMA N/A"

    trail_str = f"SMA50 ${r['sma50']:.2f}" if r["sma50"] else f"SMA20 ${r['sma20']:.2f}"

    if is_long:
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
        f"**Price:** `${r['price']:,.2f}`  |  **Level:** `${r['lvl']:,.2f}` (`+{r['pct']:.1f}%`)  |  **Vol:** `{r['vol_ratio']:.1f}x`",
        f"**Setup:** `{setup_line}`",
        f"**Targets:** `{targets_line}`",
        f"**Indicators:** `{ind_line}`",
        f"💡 {position_hebrew_tip(r)}",
    ]
    if r["mcap_missing"]:
        desc_lines.append("⚠️ נדרשת בדיקה ידנית של שווי השוק")

    return {
        "title": f"{r['group']} | {r['t']}  •  {status_badge}  •  {conf_badge}  •  MCap {mcap_str}",
        "description": NL.join(desc_lines),
        "color": color,
    }


def main():
    found, scanned = scan()
    print(f"Scanned {scanned} stocks")
    now = dt.datetime.now(TZ)
    n = {key: len(v) for key, v in found.items()}

    desc_lines = [
        f"📅 {now:%d-%m-%Y %H:%M} IL  |  נסרקו: **{scanned}** מניות (`> $4B`)",
        "פריצות שיא/שפל לניהול פוזישן שבועי-חודשי (יציאה מהתבססות מול מתיחת יתר)",
        "",
        f"🚀 ATH: **{n['ATH']}**  |  🟢 52WH: **{n['52WH']}**  |  💀 ATL: **{n['ATL']}**  |  🔴 52WL: **{n['52WL']}**",
    ]
    post({"embeds": [{
        "title": "🏔️ All-Time / 52-Week — Position Scanner Pro",
        "description": NL.join(desc_lines),
        "color": 0xF1C40F,
        "footer": {"text": "Strat Ninja • Clean Position Cards"},
    }]})

    for key, emoji, note, color, _ in GROUPS:
        items = found[key]
        if not items:
            continue
        ts = [r["t"] for r in items]
        post({"content": f"━━━━━━━━━━━━━━━━━━━━━━{NL}{emoji} **{key}** ({len(ts)}) · {note}{NL}```{rows(ts[:150])}```"})

        for i in range(0, len(items), 5):
            embeds_batch = [build_stock_embed(r, color) for r in items[i:i + 5]]
            post({"embeds": embeds_batch})


if __name__ == "__main__":
    main()
