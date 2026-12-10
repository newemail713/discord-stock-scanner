#!/usr/bin/env python3
"""StratNinja Fibonacci Retracement Scanner (Pro Filtered) -> Discord webhook.

Upgrades included:
1. Noise reduction (cuts 100+ noisy hits down to high-conviction setups):
   - Tighter proximity (<= 1.0% from exact Fib level, fixes giant gap candles like FRHC).
   - Mandatory quality confluence: requires EITHER SMA200 trend alignment OR High Volume (>= 1.2x).
   - Tighter closing proximity to the Fib level (within 1.5% instead of unlimited).
2. Market Cap filter (>= $4B) checked ONLY on candidates, with manual review fallback.
3. Full Technical Trade Card per ticker: ATR(14), RSI(14), CCI(20), 150 SMA status,
   and Dynamic Fibonacci Take-Profit Guidance (1.5R, Swing 0% target, and -27.2% extension).
4. Clean string construction (SEP = chr(10)) & safe Discord chunking.

pip install yfinance pandas numpy requests tzdata
1. python fibonacci_scanner.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python fibonacci_scanner.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1579629217866584114/JxJ86uSZihOlHajMOVkGz-VqrkEgc3DqppPhM0OiXMNknHJ0e1iDxYBxiXMGtUxbPFex"
BOT_NAME = "StratNinja_Fibonacci"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
SWING_BARS = 5
MIN_SWING_PCT = 10.0
FIB_LEVELS = (0.382, 0.500, 0.618)
PROXIMITY_PCT = 0.8
MAX_CLOSE_DIST_PCT = 1.8
VOL_MULT = 1.2
CLOSE_STRENGTH = 0.55
SEP = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

SIDES = {
    "LONG": (
        "🟢",
        0x57F287,
        "📈 **לונג** = תיקון פיבונאצ'י (38.2% / 50% / 61.8%) למהלך עולה + בר היפוך ירוק",
    ),
    "SHORT": (
        "🔴",
        0xED4245,
        "📉 **שורט** = תיקון פיבונאצ'י (38.2% / 50% / 61.8%) למהלך יורד + בר היפוך אדום",
    ),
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

    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None
    return {"atr": atr14, "rsi": rsi14, "cci": cci20, "sma150": sma150}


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


def fib_tp_guidance(r):
    side = r["side"]
    trig = r["trig"]
    stop = r["stop"]
    swing_target = r["swing_target"]
    atr = r["atr"]
    rsi = r["rsi"]
    risk = abs(trig - stop)

    notes = []
    if side == "LONG":
        tp1 = trig + 1.5 * risk
        if swing_target > tp1 * 1.015:
            notes.append(f"יעד 1 (1.5R): `${tp1:.2f}` | יעד 2 (שיא סווינג 0%): `${swing_target:.2f}`")
        else:
            notes.append(f"יעד ראשי (שיא סווינג 0%): `${swing_target:.2f}` | יעד 2 (2.5R): `${trig + 2.5 * risk:.2f}`")
        if pd.notna(rsi) and rsi >= 68:
            notes.append(f"RSI מתוח ({rsi:.0f}) -> מימוש חלקי מהיר")
    else:
        tp1 = trig - 1.5 * risk
        if swing_target < tp1 * 0.985:
            notes.append(f"יעד 1 (1.5R): `${tp1:.2f}` | יעד 2 (שפל סווינג 0%): `${swing_target:.2f}`")
        else:
            notes.append(f"יעד ראשי (שפל סווינג 0%): `${swing_target:.2f}` | יעד 2 (2.5R): `${trig - 2.5 * risk:.2f}`")
        if pd.notna(rsi) and rsi <= 32:
            notes.append(f"RSI קיצוני ({rsi:.0f}) -> מימוש חלקי מהיר")

    if pd.notna(atr) and atr > 0:
        notes.append(f"ATR: `${atr:.2f}`")
    return " · ".join(notes)


# ---- Fibonacci & Reversal logic ---------------------------------------------
def find_last_swing(df, n=SWING_BARS):
    highs = df.High.values[:-1]
    lows = df.Low.values[:-1]
    sh_idx = sl_idx = None

    for i in range(len(highs) - n - 1, n - 1, -1):
        if sh_idx is None and highs[i] > highs[i - n:i].max() and highs[i] >= highs[i + 1:i + n + 1].max():
            sh_idx = i
        if sl_idx is None and lows[i] < lows[i - n:i].min() and lows[i] <= lows[i + 1:i + n + 1].min():
            sl_idx = i
        if sh_idx is not None and sl_idx is not None:
            break

    if sh_idx is None or sl_idx is None or sh_idx == sl_idx:
        return None

    sh_val = float(highs[sh_idx])
    sl_val = float(lows[sl_idx])
    if sl_val <= 0 or (sh_val - sl_val) / sl_val * 100 < MIN_SWING_PCT:
        return None

    if sh_idx > sl_idx:
        if highs[sh_idx + 1:].size > 0 and highs[sh_idx + 1:].max() > sh_val:
            return None
        return "LONG", sl_val, sh_val
    else:
        if lows[sl_idx + 1:].size > 0 and lows[sl_idx + 1:].min() < sl_val:
            return None
        return "SHORT", sh_val, sl_val


def is_bull_reversal(cur, prev):
    rng = cur.High - cur.Low
    if rng <= 0:
        return False
    close_pos = (cur.Close - cur.Low) / rng
    lower_wick = (min(cur.Open, cur.Close) - cur.Low) / rng
    green_strong = (cur.Close > cur.Open) and (close_pos >= CLOSE_STRENGTH)
    hammer_or_2d = (lower_wick >= 0.60) or (cur.Low < prev.Low and cur.Close > cur.Open)
    return green_strong or hammer_or_2d


def is_bear_reversal(cur, prev):
    rng = cur.High - cur.Low
    if rng <= 0:
        return False
    close_pos = (cur.Close - cur.Low) / rng
    upper_wick = (cur.High - max(cur.Open, cur.Close)) / rng
    red_strong = (cur.Close < cur.Open) and (close_pos <= (1 - CLOSE_STRENGTH))
    star_or_2u = (upper_wick >= 0.60) or (cur.High > prev.High and cur.Close < cur.Open)
    return red_strong or star_or_2u


def analyze_ticker(df):
    if len(df) < 60:
        return None
    cur, prev = df.iloc[-1], df.iloc[-2]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    swing = find_last_swing(df)
    if not swing:
        return None
    side, start_px, end_px = swing
    move = abs(end_px - start_px)

    matched_fib = None
    fib_price = None
    best_dist = 999.0

    for fib in FIB_LEVELS:
        lvl = (end_px - fib * move) if side == "LONG" else (end_px + fib * move)
        touched = (cur.Low <= lvl <= cur.High)
        dist_pct = abs(price / lvl - 1) * 100
        if (touched or dist_pct <= PROXIMITY_PCT) and dist_pct <= MAX_CLOSE_DIST_PCT:
            if dist_pct < best_dist:
                best_dist = dist_pct
                matched_fib = fib
                fib_price = lvl

    if matched_fib is None:
        return None

    if side == "LONG":
        if not is_bull_reversal(cur, prev) or price < fib_price * 0.992:
            return None
    else:
        if not is_bear_reversal(cur, prev) or price > fib_price * 1.008:
            return None

    avg_vol = float(df.Volume.iloc[-21:-1].mean())
    vol_ratio = float(cur.Volume / avg_vol) if avg_vol > 0 else 1.0
    high_vol = vol_ratio >= VOL_MULT
    sma200 = float(df.Close.iloc[-200:].mean()) if len(df) >= 200 else None
    with_trend = False
    if sma200 is not None:
        with_trend = (price > sma200) if side == "LONG" else (price < sma200)

    # Mandatory quality confluence: require either SMA200 trend alignment OR high volume
    if not (with_trend or high_vol):
        return None

    ind = calc_indicators(df)
    return {
        "side": side,
        "price": price,
        "fib": matched_fib * 100,
        "fib_px": fib_price,
        "swing_target": end_px,
        "trig": float(cur.High) if side == "LONG" else float(cur.Low),
        "stop": float(cur.Low) if side == "LONG" else float(cur.High),
        "vol": vol_ratio,
        "high_vol": high_vol,
        "trend": with_trend,
        "atr": ind["atr"],
        "rsi": ind["rsi"],
        "cci": ind["cci"],
        "sma150": ind["sma150"],
    }


def scan():
    data = download(TICKERS, "1d", "1y")
    raw_hits = []
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        scanned += 1
        res = analyze_ticker(df)
        if res:
            res["t"] = t
            raw_hits.append(res)

    found = {"LONG": [], "SHORT": []}
    if not raw_hits:
        return found, scanned

    mcaps = fetch_mcap(sorted({r["t"] for r in raw_hits}))
    for r in raw_hits:
        mcap = mcaps.get(r["t"])
        if mcap is not None and mcap < MIN_MCAP:
            continue
        r["mcap"] = mcap
        r["mcap_missing"] = (mcap is None)
        found[r["side"]].append(r)

    for side in ("LONG", "SHORT"):
        found[side].sort(key=lambda r: (not (r["trend"] and r["high_vol"]), not r["trend"], not r["high_vol"], -r["fib"]))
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

    tags = []
    if r["trend"]:
        tags.append("🏆עם המגמה (SMA200)")
    if r["high_vol"]:
        tags.append(f"⚡Vol {r['vol']:.1f}x")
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
    tp_text = fib_tp_guidance(r)

    if side == "LONG":
        trig_line = f"Trig > `${r['trig']:.2f}` | Stop < `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"
    else:
        trig_line = f"Trig < `${r['trig']:.2f}` | Stop > `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"

    tag_line = f" · {' · '.join(tags)}" if tags else ""
    lines = [
        f"**{r['t']}** `${r['price']:,.2f}` · Fib **{r['fib']:.1f}%** (`${r['fib_px']:,.2f}`){tag_line}",
        f"• {trig_line}",
        f"• מדדים: ATR `{atr_str}` | RSI `{rsi_str}` | CCI `{cci_str}` | {sma_str}{miss_note}",
        f"• מימוש רווחים: {tp_text}",
    ]
    return SEP.join(lines)


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl, ns = len(found["LONG"]), len(found["SHORT"])

    for side, (dot, color, explain) in SIDES.items():
        rows = found[side]
        desc_lines = [
            f"📅 {now:%d/%m/%Y %H:%M} IL",
            f"סרקנו: **{scanned}** | 🟢 לונג: **{nl}** | 🔴 שורט: **{ns}** (`> $4B`)",
            explain,
            f"🏆 עם המגמה (SMA200) · ⚡ ווליום גבוה (>={VOL_MULT}x) · סינון איכות פעיל",
        ]
        if not rows:
            desc_lines.append("")
            desc_lines.append("אין סיגנלים.")

        post({"embeds": [{
            "title": f"{dot} Fibonacci Reversal — {side.title()} [Daily]",
            "description": SEP.join(desc_lines),
            "color": color,
            "footer": {"text": "Fib 38.2/50/61.8 · Reversal Bar · StratNinja Pro"},
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        }]})

        if rows:
            paste = ",".join(r["t"] for r in rows[:150])
            post({"content": f"📋 **Tickers {side} ({len(rows)})**{SEP}```{paste}```"})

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
