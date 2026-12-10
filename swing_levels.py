#!/usr/bin/env python3
"""Swing High & Lows Bot (Pro Filtered) - unbroken swing levels -> Discord webhook.

Upgrades included:
1. Deduplicated LONG & SHORT watchlists (Confluence 2+ TF & Daily A+ only).
2. 4-Layer Long/Short Protection:
   - Rejection/Bounce wick or strong candle close required (no falling knives).
   - Hard Trigger (> High for Long, < Low for Short) & Stop levels.
   - Sector Concentration Guard (alerts when 5+ stocks in same sector cluster on levels).
   - Market Cap filter (>= $4B) checked on candidates only, with manual review fallback.
3. Full Technical Trade Card per ticker: ATR(14), RSI(14), CCI(20), 150 SMA status,
   and Dynamic Take-Profit Guidance (structure + volatility + momentum).

pip install yfinance pandas requests tzdata
1. python swing_levels.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python swing_levels.py
"""
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570178540274450585/KRPPrqWt3SVzOWEaI9--K6KoYChF00EWg_JZkNk7STUjqzSa-e9rh-hSQCQBVo8kYKpy"
BOT_NAME = "Swing High & Lows Bot"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000        # $4B minimum market cap
PROXIMITY_PCT = 0.5             # price within +/-0.5% of unbroken swing level
SWING_BARS = {"Daily": 3, "Weekly": 3, "Monthly": 2}
RESAMPLE = {"Daily": None, "Weekly": "W-FRI", "Monthly": "MS"}
SECTOR_CROWD_ALERT = 5          # warn if >= 5 stocks in the same sector hit same-side levels
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors_cache.json")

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
    """Computes ATR(14), RSI(14), CCI(20), SMA(150), SMA(200), and 20d High/Low."""
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # ATR(14)
    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low),
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr14 = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])

    # RSI(14)
    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = up / dn.replace(0, float("nan"))
    rsi14 = float((100 - (100 / (1 + rs))).iloc[-1])

    # CCI(20)
    tp = (high + low + close) / 3.0
    sma_tp = tp.rolling(20).mean()
    mad_tp = tp.rolling(20).apply(lambda x: (abs(x - x.mean())).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad_tp.replace(0, float("nan")))).iloc[-1])

    # SMA 150 & SMA 200
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None
    sma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None

    # 20-day structure (excluding today)
    hi20 = float(high.iloc[-21:-1].max()) if len(high) >= 21 else float(high.max())
    lo20 = float(low.iloc[-21:-1].min()) if len(low) >= 21 else float(low.min())

    return {
        "atr": atr14,
        "rsi": rsi14,
        "cci": cci20,
        "sma150": sma150,
        "sma200": sma200,
        "hi20": hi20,
        "lo20": lo20,
    }


def fetch_mcap_and_sector(tickers, cache):
    """Fetches Market Cap (and missing sectors) ONLY for filtered candidates."""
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


def load_sector_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ---- swing levels & reaction ------------------------------------------------
def last_unbroken_swings(highs, lows, closes, n):
    """Most recent confirmed AND unbroken swing high / swing low prices."""
    sh = sl = None
    total = len(highs)
    for i in range(total - n - 1, n - 1, -1):
        if sh is None and highs[i] > highs[i - n:i].max() and highs[i] >= highs[i + 1:i + n + 1].max():
            lvl = float(highs[i])
            if i + 1 >= total - 1 or closes[i + 1:-1].max() <= lvl:
                sh = lvl
        if sl is None and lows[i] < lows[i - n:i].min() and lows[i] <= lows[i + 1:i + n + 1].min():
            lvl = float(lows[i])
            if i + 1 >= total - 1 or closes[i + 1:-1].min() >= lvl:
                sl = lvl
        if sh is not None and sl is not None:
            break
    return sh, sl


def candle_rejection(cur):
    """Requires active rejection/bounce wick or strong directional close (no falling knives)."""
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return None
    c_pos = float((cur.Close - cur.Low) / rng)
    lower_wick = float((min(cur.Open, cur.Close) - cur.Low) / rng)
    upper_wick = float((cur.High - max(cur.Open, cur.Close)) / rng)

    if lower_wick >= 0.45 or (cur.Close > cur.Open and c_pos >= 0.55):
        return "LONG"
    if upper_wick >= 0.45 or (cur.Close < cur.Open and c_pos <= 0.45):
        return "SHORT"
    return None


def dynamic_tp_guidance(side, trig, stop, ind):
    """Builds tailored take-profit advice from structure, ATR, RSI, and CCI."""
    risk = abs(trig - stop)
    if risk <= 0:
        return "ניהול ידני לפי מבנה מחיר"

    atr = ind["atr"]
    rsi = ind["rsi"]
    cci = ind["cci"]
    notes = []

    if side == "LONG":
        tp1 = trig + 1.5 * risk
        tp2 = trig + 2.5 * risk
        # Check nearby 20d high resistance
        if trig < ind["hi20"] < tp1:
            notes.append(f"התנגדות 20D קרובה ב-${ind['hi20']:.2f} (ממש חלקי שם)")
        else:
            notes.append(f"יעד 1 (1.5R): ${tp1:.2f} | יעד 2 (2.5R): ${tp2:.2f}")
        if pd.notna(rsi) and rsi >= 68:
            notes.append(f"RSI מתוח ({rsi:.0f}) -> מימוש חלקי מהיר ב-1R")
        elif pd.notna(cci) and cci > 100:
            notes.append(f"מומנטום CCI חזק ({cci:.0f}) -> השאר רצה")
    else:
        tp1 = trig - 1.5 * risk
        tp2 = trig - 2.5 * risk
        # Check nearby 20d low support
        if tp1 < ind["lo20"] < trig:
            notes.append(f"תמיכת 20D קרובה ב-${ind['lo20']:.2f} (ממש חלקי שם)")
        else:
            notes.append(f"יעד 1 (1.5R): ${tp1:.2f} | יעד 2 (2.5R): ${tp2:.2f}")
        if pd.notna(rsi) and rsi <= 32:
            notes.append(f"RSI מכירת יתר ({rsi:.0f}) -> מימוש חלקי מהיר ב-1R")
        elif pd.notna(cci) and cci < -100:
            notes.append(f"מומנטום CCI שלילי חזק ({cci:.0f}) -> השאר רצה")

    if pd.notna(atr) and atr > 0:
        notes.append(f"טווח ATR יומי: ${atr:.2f}")
    return " · ".join(notes)


# ---- scan -------------------------------------------------------------------
def scan():
    data = download(TICKERS, "1d", "5y")
    raw_cands = []
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 155:
            continue
        scanned += 1
        cur = df.iloc[-1]
        price = float(cur.Close)
        if not (MIN_PRICE <= price <= MAX_PRICE):
            continue

        react = candle_rejection(cur)
        if react is None:
            continue  # Protection layer 1: skip falling knives / unrejected candles

        ind = calc_indicators(df)
        is_up200 = (price > ind["sma200"]) if ind["sma200"] is not None else False
        is_dn200 = (price < ind["sma200"]) if ind["sma200"] is not None else False

        matched = {"LONG": {}, "SHORT": {}}
        for tf, rule in RESAMPLE.items():
            bars = df if rule is None else df.resample(rule).agg(
                {"High": "max", "Low": "min", "Close": "last"}).dropna()
            sh, sl = last_unbroken_swings(
                bars.High.values, bars.Low.values, bars.Close.values, SWING_BARS[tf]
            )
            if sl is not None and abs(price / sl - 1) * 100 <= PROXIMITY_PCT:
                matched["LONG"][tf] = sl
            if sh is not None and abs(price / sh - 1) * 100 <= PROXIMITY_PCT:
                matched["SHORT"][tf] = sh

        # Keep only high-conviction setups (Confluence 2+ TF OR Daily A+ with SMA200 + Reaction)
        for side, dir_ok in (("LONG", is_up200), ("SHORT", is_dn200)):
            if react != side:
                continue
            lvls = matched[side]
            if not lvls:
                continue
            is_conf = len(lvls) >= 2
            is_aplus = ("Daily" in lvls) and dir_ok
            if not (is_conf or is_aplus):
                continue

            if side == "LONG":
                trig = float(cur.High)
                stop = min(float(cur.Low), min(lvls.values()))
            else:
                trig = float(cur.Low)
                stop = max(float(cur.High), max(lvls.values()))

            raw_cands.append({
                "t": t,
                "side": side,
                "price": price,
                "lvls": lvls,
                "is_conf": is_conf,
                "is_aplus": is_aplus,
                "trig": trig,
                "stop": stop,
                "ind": ind,
            })

    if not raw_cands:
        return [], [], {}, scanned

    # Fetch Market Cap & Sector ONLY for candidates
    cache = load_sector_cache()
    uniq_tickers = sorted({c["t"] for c in raw_cands})
    meta_map = fetch_mcap_and_sector(uniq_tickers, cache)

    filtered = []
    sector_counts = {"LONG": {}, "SHORT": {}}

    for c in raw_cands:
        mcap, sec = meta_map.get(c["t"], (None, "Unknown"))
        if mcap is not None and mcap < MIN_MCAP:
            continue  # Exclude confirmed < $4B stocks
        c["mcap"] = mcap
        c["mcap_missing"] = (mcap is None)
        c["sector"] = sec
        filtered.append(c)
        sector_counts[c["side"]][sec] = sector_counts[c["side"]].get(sec, 0) + 1

    def sort_key(c):
        return (not c["is_conf"], -len(c["lvls"]), not c["is_aplus"], c["t"])

    longs = sorted([c for c in filtered if c["side"] == "LONG"], key=sort_key)
    shorts = sorted([c for c in filtered if c["side"] == "SHORT"], key=sort_key)
    return longs, shorts, sector_counts, scanned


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


def format_card(c, crowded_sectors):
    t = c["t"]
    side = c["side"]
    ind = c["ind"]
    risk = abs(c["trig"] - c["stop"])
    risk_pct = (risk / c["trig"] * 100) if c["trig"] > 0 else 0.0

    # Badges
    tf_order = [tf for tf in ("Monthly", "Weekly", "Daily") if tf in c["lvls"]]
    tf_str = "+".join(tf_order)
    lvl_details = " | ".join(f"{tf[:1]}: `${c['lvls'][tf]:.2f}`" for tf in tf_order)

    tags = []
    if c["is_conf"]:
        tags.append(f"🔥Confluence ({tf_str})")
    if c["is_aplus"]:
        tags.append("🏆A+")
    if c["sector"] in crowded_sectors:
        tags.append(f"⚠️ עומס סקטוריאלי ({SECTOR_HE.get(c['sector'], c['sector'])})")
    if c["mcap_missing"]:
        tags.append("⚠️ שווי שוק לבדיקה ידנית")
    else:
        tags.append(f"MCap `${c['mcap'] / 1e9:.1f}B`")

    # Technicals line
    missing_ind = []
    atr_str = f"${ind['atr']:.2f} ({ind['atr'] / c['price'] * 100:.1f}%)" if pd.notna(ind["atr"]) else "N/A"
    if pd.isna(ind["atr"]):
        missing_ind.append("ATR")
    rsi_str = f"{ind['rsi']:.0f}" if pd.notna(ind["rsi"]) else "N/A"
    if pd.isna(ind["rsi"]):
        missing_ind.append("RSI")
    cci_str = f"{ind['cci']:.0f}" if pd.notna(ind["cci"]) else "N/A"
    if pd.isna(ind["cci"]):
        missing_ind.append("CCI")

    if ind["sma150"] is not None:
        rel = "מעל" if c["price"] > ind["sma150"] else "מתחת ל-"
        sma_str = f"{rel} 150 SMA (`${ind['sma150']:.2f}`)"
    else:
        sma_str = "150 SMA N/A"
        missing_ind.append("150 SMA")

    miss_note = f" | ⚠️ חסר לבדיקה: {','.join(missing_ind)}" if missing_ind else ""
    tp_text = dynamic_tp_guidance(side, c["trig"], c["stop"], ind)

    if side == "LONG":
        trig_line = f"Trig > `${c['trig']:.2f}` | Stop < `${c['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"
    else:
        trig_line = f"Trig < `${c['trig']:.2f}` | Stop > `${c['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"

    return (
        f"**{t}** `${c['price']:.2f}` · {' · '.join(tags)}"
        f"• רמות: {lvl_details}"
        f"• {trig_line}"
        f"• מדדים: ATR `{atr_str}` | RSI `{rsi_str}` | CCI `{cci_str}` | {sma_str}{miss_note}"
        f"• מימוש רווחים: {tp_text}"
    )


def send_side_messages(emoji, title, items, crowded_sectors):
    if not items:
        return
    tickers_csv = ",".join(c["t"] for c in items)
    header = f"{emoji} **{title} ({len(items)})**
```{tickers_csv}```"
    post({"content": header})

    # Chunk cards safely under Discord's 2000-char limit
    buf = ""
    for c in items:
        card = format_card(c, crowded_sectors)
        if len(buf) + len(card) + 2 > 1850:
            post({"content": buf})
            buf = card
        else:
            buf = f"{buf}

{card}" if buf else card
    if buf:
        post({"content": buf})


def main():
    longs, shorts, sector_counts, scanned = scan()
    now = dt.datetime.now(TZ)

    crowded_long = {s for s, cnt in sector_counts["LONG"].items() if s != "Unknown" and cnt >= SECTOR_CROWD_ALERT}
    crowded_short = {s for s, cnt in sector_counts["SHORT"].items() if s != "Unknown" and cnt >= SECTOR_CROWD_ALERT}

    warn_lines = []
    for s in sorted(crowded_long):
        warn_lines.append(f"⚠️ **עומס תמיכות ב-{SECTOR_HE.get(s, s)}** ({sector_counts['LONG'][s]} מניות) — זהירות משבירה סקטוריאלית!")
    for s in sorted(crowded_short):
        warn_lines.append(f"⚠️ **עומס התנגדויות ב-{SECTOR_HE.get(s, s)}** ({sector_counts['SHORT'][s]} מניות) — זהירות מפריצה סקטוריאלית!")

    desc = (
        f"📅 {now:%d-%m-%Y %H:%M}"
        f"📊 נסרקו: {scanned} | עברו סינון איכות (`> $4B` + תגובת נר): **{len(longs) + len(shorts)}**"
        f"🟢 LONG: **{len(longs)}** | 🔴 SHORT: **{len(shorts)}**"
        f"🛡️ הגנות פעילות: איחוד כפילויות (D/W/M) · חובת דחיית נר · טריגר/סטופ · התראת עומס סקטוריאלי"
    )
    if warn_lines:
        desc += "

" + "".join(warn_lines)

    post({"embeds": [{
        "title": "🎯 Swing Level Scanner Pro (Filtered & Protected)",
        "description": desc,
        "color": 0xE8A33D,
        "footer": {"text": "Strat Ninja • Unbroken Swing Levels Pro"},
    }]})

    send_side_messages("🟢", "LONG Swing Setups (Support + Rejection)", longs, crowded_long)
    send_side_messages("🔴", "SHORT Swing Setups (Resistance + Rejection)", shorts, crowded_short)


if __name__ == "__main__":
    main()
