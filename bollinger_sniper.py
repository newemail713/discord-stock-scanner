#!/usr/bin/env python3
"""StratNinja_BollingerBands (Pro Filtered) - Bollinger Band reversion scan -> Discord webhook.

Upgrades included:
1. Both LONG & SHORT across Daily and Weekly timeframes.
2. Market Cap filter (>= $4B) checked ONLY on candidates, with manual review fallback.
3. Sector Concentration Guard: alerts when 5+ stocks in the same sector cluster on BB extremes.
4. Hard Entry Trigger (> High for Long, < Low for Short) & Stop levels.
5. Full Technical Trade Card per ticker: ATR(14), RSI(14), CCI(20), 150 SMA status,
   and Dynamic Tiered Take-Profit Guidance (1.5R / 10 EMA + SMA20 mean reversion target).

pip install yfinance pandas numpy requests tzdata
1. python bollinger_sniper.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python bollinger_sniper.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179044157296770/_IwN3ti23X9U0TpqRcewaYATw8y4kYxoWIJyv3tPlgivDFf5zlXsTtKxmkPfNPamIHwl"
BOT_NAME = "StratNinja_BollingerBands"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
TIMEFRAMES = ["Daily", "Weekly"]
RESAMPLE = {"Daily": None, "Weekly": "W-FRI"}
TF_ICON = {"Daily": "📅", "Weekly": "🗓️"}
BB_LEN, BB_MULT = 20, 2
RSI_LEN = 14
RSI_OVERSOLD, RSI_OVERBOUGHT = 30, 70
SQUEEZE_WINDOW = {"Daily": 126, "Weekly": 52}
SQUEEZE_BARS = 5
SQUEEZE_PCTL = 20
SECTOR_CROWD_ALERT = 5
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors_cache.json")
SEP = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

SECTOR_HE = {
    "Basic Materials": "חומרים",
    "Communication Services": "טלקומוניקציה",
    "Consumer Cyclical": "צריכה מחזורית",
    "Consumer Defensive": "צריכה בסיסית",
    "Energy": "אנרגיה",
    "Financial Services": "שירותים פיננסים",
    "Healthcare": "בריאות",
    "Industrials": "תעשייה",
    "Real Estate": "נדלן",
    "Technology": "טכנולוגיה",
    "Utilities": "תשתיות",
    "Unknown": "לא ידוע",
}

TIERS = [
    ("Squeeze+Fire", "💎", "BB Squeeze+Fire"),
    ("Fire", "🔥", "Fire"),
    ("Watch", "👀", "Watch"),
]

SIDES = {
    "LONG": ("🟢", 0x57F287, "📈 **לונג** = נגיעה/שבירת BB תחתון + RSI <= 30 -> יעד: חזרה ל-SMA20"),
    "SHORT": ("🔴", 0xED4245, "📉 **שורט** = נגיעה/פריצת BB עליון + RSI >= 70 -> יעד: חזרה ל-SMA20"),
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


def calc_rsi(close, n=RSI_LEN):
    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def calc_extra_indicators(bars):
    close = bars["Close"]
    high = bars["High"]
    low = bars["Low"]

    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low),
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr14 = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])

    tp = (high + low + close) / 3.0
    sma_tp = tp.rolling(20).mean()
    mad_tp = tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad_tp.replace(0, np.nan))).iloc[-1])

    ema10 = float(close.ewm(span=10, adjust=False).mean().iloc[-1])
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None

    return {
        "atr": atr14,
        "cci": cci20,
        "ema10": ema10,
        "sma150": sma150,
    }


def load_sector_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def fetch_mcap_and_sector(tickers, cache):
    results = {}
    cache_updated = False

    def worker(t):
        mcap = None
        sec = cache.get(t)
        try:
            tk = yf.Ticker(yahoo(t))
            fi = getattr(tk, "fast_info", None)
            if fi:
                mcap = fi.get("marketCap") or fi.get("market_cap")
            if not mcap or not sec:
                info = tk.info or {}
                if not mcap:
                    mcap = info.get("marketCap")
                if not sec:
                    sec = info.get("sector")
        except Exception:
            pass
        return t, mcap, sec

    with ThreadPoolExecutor(max_workers=6) as ex:
        for t, mcap, sec in ex.map(worker, tickers):
            results[t] = (mcap, sec or "Unknown")
            if sec and t not in cache:
                cache[t] = sec
                cache_updated = True

    if cache_updated:
        try:
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except Exception:
            pass
    return results


def is_reversal_bar(bars, side):
    cur, prev = bars.iloc[-1], bars.iloc[-2]
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return False
    c_pos = float(cur.Close - cur.Low) / rng
    lower_wick = float(min(cur.Open, cur.Close) - cur.Low) / rng
    upper_wick = float(cur.High - max(cur.Open, cur.Close)) / rng

    if side == "LONG":
        return (cur.Close > cur.Open and c_pos >= 0.5) or (lower_wick >= 0.45) or (cur.Close > prev.Close)
    return (cur.Close < cur.Open and c_pos <= 0.5) or (upper_wick >= 0.45) or (cur.Close < prev.Close)


def dynamic_tp_guidance(x):
    side = x["side"]
    trig = x["trig"]
    stop = x["stop"]
    sma20 = x["sma20"]
    ema10 = x["ema10"]
    atr = x["atr"]
    cci = x["cci"]
    risk = abs(trig - stop)

    notes = []
    if side == "LONG":
        tp1 = max(ema10, trig + 1.2 * risk) if ema10 > trig else (trig + 1.5 * risk)
        if sma20 > tp1 * 1.015:
            notes.append(f"יעד 1 (EMA10/1.5R): `${tp1:.2f}` | יעד 2 (SMA20): `${sma20:.2f}` (`{x['target_pct']:+.1f}%`)")
        else:
            notes.append(f"יעד ראשי (SMA20): `${sma20:.2f}` (`{x['target_pct']:+.1f}%`)")
        if pd.notna(cci) and cci < -150:
            notes.append(f"קיצון CCI ({cci:.0f}) -> פוטנציאל קפיצה חדה ל-EMA10")
    else:
        tp1 = min(ema10, trig - 1.2 * risk) if ema10 < trig else (trig - 1.5 * risk)
        if sma20 < tp1 * 0.985:
            notes.append(f"יעד 1 (EMA10/1.5R): `${tp1:.2f}` | יעד 2 (SMA20): `${sma20:.2f}` (`{x['target_pct']:+.1f}%`)")
        else:
            notes.append(f"יעד ראשי (SMA20): `${sma20:.2f}` (`{x['target_pct']:+.1f}%`)")
        if pd.notna(cci) and cci > 150:
            notes.append(f"קיצון CCI ({cci:.0f}) -> פוטנציאל מימוש חד ל-EMA10")

    if pd.notna(atr) and atr > 0:
        notes.append(f"ATR: `${atr:.2f}`")
    return " · ".join(notes)


# ---- classification & scan --------------------------------------------------
def classify(bars, window, tf):
    close = bars.Close
    c = float(close.iloc[-1])
    if not (MIN_PRICE <= c <= MAX_PRICE):
        return None

    sma = close.rolling(BB_LEN).mean()
    sd = close.rolling(BB_LEN).std(ddof=0)
    upper, lower = sma + BB_MULT * sd, sma - BB_MULT * sd
    rsi_series = calc_rsi(close)

    h, l = float(bars.High.iloc[-1]), float(bars.Low.iloc[-1])
    u, d, m = float(upper.iloc[-1]), float(lower.iloc[-1]), float(sma.iloc[-1])
    rsi_val = float(rsi_series.iloc[-1])
    if np.isnan(u) or np.isnan(rsi_val) or u <= d:
        return None

    touch_low, touch_up = l <= d, h >= u
    if touch_low and touch_up:
        side = "LONG" if c < m else "SHORT"
    elif touch_low:
        side = "LONG"
    elif touch_up:
        side = "SHORT"
    else:
        return None

    if side == "LONG" and rsi_val > RSI_OVERSOLD:
        return None
    if side == "SHORT" and rsi_val < RSI_OVERBOUGHT:
        return None

    c1, c2 = float(close.iloc[-2]), float(close.iloc[-3])
    d1, d2 = float(lower.iloc[-2]), float(lower.iloc[-3])
    u1, u2 = float(upper.iloc[-2]), float(upper.iloc[-3])
    if side == "LONG" and not (c1 >= d1 or c2 >= d2):
        return None
    if side == "SHORT" and not (c1 <= u1 or c2 <= u2):
        return None

    tier = "Watch"
    if (c < d) if side == "LONG" else (c > u):
        width = ((upper - lower) / sma).dropna().values
        squeezed = width[-SQUEEZE_BARS:].min() <= np.percentile(width[-window:], SQUEEZE_PCTL)
        tier = "Squeeze+Fire" if squeezed else "Fire"

    trend_len = 200 if tf == "Daily" else 50
    with_trend = False
    if len(close) >= trend_len:
        trend_sma = float(close.iloc[-trend_len:].mean())
        with_trend = (c > trend_sma) if side == "LONG" else (c < trend_sma)

    rev = is_reversal_bar(bars, side)
    extra = calc_extra_indicators(bars)
    trig = h if side == "LONG" else l
    stop = l if side == "LONG" else h

    return {
        "side": side,
        "tier": tier,
        "price": c,
        "trig": trig,
        "stop": stop,
        "sma20": m,
        "target_pct": (m / c - 1) * 100,
        "rsi": rsi_val,
        "pct_b": (c - d) / (u - d),
        "with_trend": with_trend,
        "rev": rev,
        "atr": extra["atr"],
        "cci": extra["cci"],
        "ema10": extra["ema10"],
        "sma150": extra["sma150"],
    }


def scan(data, tf, cache):
    rule = RESAMPLE[tf]
    raw_hits = []
    scanned = 0
    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        bars = df if rule is None else df.resample(rule).agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
        if len(bars) < BB_LEN + SQUEEZE_BARS + 3:
            continue
        scanned += 1
        sig = classify(bars, SQUEEZE_WINDOW[tf], tf)
        if sig:
            sig["t"] = t
            raw_hits.append(sig)

    found = {s: {t: [] for t, _, _ in TIERS} for s in SIDES}
    sector_counts = {"LONG": {}, "SHORT": {}}

    if not raw_hits:
        return found, sector_counts, scanned

    meta_map = fetch_mcap_and_sector(sorted({x["t"] for x in raw_hits}), cache)

    for x in raw_hits:
        mcap, sec = meta_map.get(x["t"], (None, "Unknown"))
        if mcap is not None and mcap < MIN_MCAP:
            continue
        x["mcap"] = mcap
        x["mcap_missing"] = (mcap is None)
        x["sector"] = sec
        found[x["side"]][x["tier"]].append(x)
        sector_counts[x["side"]][sec] = sector_counts[x["side"]].get(sec, 0) + 1

    for side, tiers in found.items():
        for tier, items in tiers.items():
            items.sort(key=lambda x: (
                not x["with_trend"],
                not x["rev"],
                x["pct_b"] if side == "LONG" else -x["pct_b"],
            ))
    return found, sector_counts, scanned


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


def format_card(x, crowded_sectors):
    side = x["side"]
    risk = abs(x["trig"] - x["stop"])
    risk_pct = (risk / x["trig"] * 100) if x["trig"] > 0 else 0.0

    tags = []
    if x["with_trend"]:
        tags.append("🏆עם המגמה")
    if x["rev"]:
        tags.append("⚡בר היפוך")
    if x["sector"] in crowded_sectors:
        tags.append(f"⚠️ עומס סקטוריאלי ({SECTOR_HE.get(x['sector'], x['sector'])})")
    if x["mcap_missing"]:
        tags.append("⚠️ שווי שוק לבדיקה ידנית")
    else:
        tags.append(f"MCap `${x['mcap'] / 1e9:.1f}B`")

    missing_ind = []
    atr_str = f"${x['atr']:.2f} ({x['atr'] / x['price'] * 100:.1f}%)" if pd.notna(x["atr"]) else "N/A"
    if pd.isna(x["atr"]):
        missing_ind.append("ATR")
    cci_str = f"{x['cci']:.0f}" if pd.notna(x["cci"]) else "N/A"
    if pd.isna(x["cci"]):
        missing_ind.append("CCI")

    if x["sma150"] is not None:
        rel = "מעל" if x["price"] > x["sma150"] else "מתחת ל-"
        sma_str = f"{rel} 150 SMA (`${x['sma150']:.2f}`)"
    else:
        sma_str = "150 SMA N/A"
        missing_ind.append("150 SMA")

    miss_note = f" | ⚠️ חסר לבדיקה: {','.join(missing_ind)}" if missing_ind else ""
    tp_text = dynamic_tp_guidance(x)

    if side == "LONG":
        trig_line = f"Trig > `${x['trig']:.2f}` | Stop < `${x['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"
    else:
        trig_line = f"Trig < `${x['trig']:.2f}` | Stop > `${x['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"

    tag_line = f" · {' · '.join(tags)}" if tags else ""
    lines = [
        f"**{x['t']}** `${x['price']:.2f}`{tag_line}",
        f"• {trig_line}",
        f"• מדדים: RSI `{x['rsi']:.0f}` | CCI `{cci_str}` | ATR `{atr_str}` | {sma_str}{miss_note}",
        f"• מימוש רווחים: {tp_text}",
    ]
    return SEP.join(lines)


def send_tier(head, items, crowded_sectors):
    ts = [x["t"] for x in items]
    post({"content": f"{head}```{','.join(ts)}```"})

    buf = ""
    for x in items:
        card = format_card(x, crowded_sectors)
        if len(buf) + len(card) + 2 > 1850:
            post({"content": buf})
            buf = card
        else:
            buf = (buf + SEP + SEP + card) if buf else card
    if buf:
        post({"content": buf})


def main():
    now = dt.datetime.now(TZ)
    cache = load_sector_cache()
    data = download(TICKERS, "1d", "3y")

    for tf in TIMEFRAMES:
        post({"content": f"**━━━━━━━━━━  {TF_ICON[tf]} {tf.upper()}  ━━━━━━━━━━**"})
        found, sector_counts, scanned = scan(data, tf, cache)
        n = {s: sum(len(v) for v in found[s].values()) for s in SIDES}

        for side, (dot, color, explain) in SIDES.items():
            crowded = {s for s, cnt in sector_counts[side].items() if s != "Unknown" and cnt >= SECTOR_CROWD_ALERT}
            warn_lines = []
            for s in sorted(crowded):
                warn_lines.append(
                    f"⚠️ **עומס סקטוריאלי ב-{SECTOR_HE.get(s, s)}** ({sector_counts[side][s]} מניות) — זהירות מתנועה מערכתית!"
                )

            desc_lines = [
                f"📅 {now:%d/%m/%Y %H:%M} IL",
                f"סרקנו: **{scanned}** | 🟢 לונג: **{n['LONG']}** | 🔴 שורט: **{n['SHORT']}** (`> $4B`)",
                "💎 Squeeze+Fire | 🔥 Fire | 👀 Watch | 🏆 עם המגמה | ⚡ בר היפוך",
                explain,
            ]
            if warn_lines:
                desc_lines.append("")
                desc_lines.extend(warn_lines)
            if not n[side]:
                desc_lines.append("")
                desc_lines.append("אין סיגנלים.")

            post({"embeds": [{
                "title": f"{dot} BB Reversion — {side.title()} [{tf}]",
                "description": SEP.join(desc_lines),
                "color": color,
                "footer": {"text": "BB(20,2) + RSI(14) + CCI(20) + 150 SMA · StratNinja Pro"},
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            }]})

            for tier, emoji, heading in TIERS:
                items = found[side][tier]
                if items:
                    send_tier(f"{emoji} **{heading} {side} [{tf}]** · {len(items)}{SEP}", items, crowded)


if __name__ == "__main__":
    main()
