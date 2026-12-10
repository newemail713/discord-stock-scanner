#!/usr/bin/env python3
"""StratNinja SMA20 + MFI (Pro Filtered) - oversold / overbought stocks with confirmed
reversal bars, trend filter, Market Cap filter, and risk levels -> Discord webhook.

Upgrades included:
1. Both LONG & SHORT on Daily bars.
2. Market Cap filter (>= $4B) checked ONLY on candidates, with manual review fallback.
3. Full Technical Trade Card per ticker: ATR(14), RSI(14), CCI(20), 150 SMA status,
   and Dynamic Tiered Take-Profit Guidance (1.5R / 10 EMA + SMA20 mean reversion target).
4. Safe Discord message chunking (never hits the 4096-char embed limit).

pip install yfinance pandas numpy requests tzdata
1. python sma20_mfi.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python sma20_mfi.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179649340702841/2i9qtgYJru1s_3r2JJ46A9yhoszVjgPwWNvyI49Vtmh-HoaC9svSbnuiEPa33h7kGvD-"
BOT_NAME = "StratNinja_SMA20_MFI"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
MFI_LEN = 14
MFI_OVERSOLD, MFI_OVERBOUGHT = 20, 80
MFI_LOOKBACK = 3
SMA_LEN = 20
TREND_SMA_LEN = 200
MIN_DIST_PCT = 1.5
CLOSE_STRENGTH = 0.55
VOL_MULT = 1.2
SEP = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

SIDES = {
    "LONG": (
        "🟢",
        0x57F287,
        f"💧 MFI({MFI_LEN}) <= {MFI_OVERSOLD} + בר היפוך עולה חזק (סגירה בחצי העליון)",
        f"📈 **לונג** = מרחק >= {MIN_DIST_PCT:g}% ליעד SMA20 | 🏆 עם מגמת SMA200 | ⚡ ווליום גבוה",
    ),
    "SHORT": (
        "🔴",
        0xED4245,
        f"💧 MFI({MFI_LEN}) >= {MFI_OVERBOUGHT} + בר היפוך יורד חזק (סגירה בחצי התחתון)",
        f"📉 **שורט** = מרחק >= {MIN_DIST_PCT:g}% ליעד SMA20 | 🏆 עם מגמת SMA200 | ⚡ ווליום גבוה",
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


def mfi(df, n=MFI_LEN):
    tp = (df.High + df.Low + df.Close) / 3
    flow = tp * df.Volume
    delta = tp.diff()
    pos = flow.where(delta > 0, 0.0).rolling(n).sum()
    neg = flow.where(delta < 0, 0.0).rolling(n).sum()
    return 100 - 100 / (1 + pos / neg)


def calc_extra_indicators(df):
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
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None

    return {
        "atr": atr14,
        "rsi": rsi14,
        "cci": cci20,
        "ema10": ema10,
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


def close_position(c):
    rng = float(c.High - c.Low)
    return float(c.Close - c.Low) / rng if rng > 0 else 0.5


def dynamic_tp_guidance(r):
    side = r["side"]
    trig = r["trig"]
    stop = r["stop"]
    sma20 = r["sma20"]
    ema10 = r["ema10"]
    atr = r["atr"]
    rsi = r["rsi"]
    cci = r["cci"]
    risk = abs(trig - stop)

    notes = []
    if side == "LONG":
        tp1 = max(ema10, trig + 1.2 * risk) if ema10 > trig else (trig + 1.5 * risk)
        if sma20 > tp1 * 1.015:
            notes.append(f"יעד 1 (EMA10/1.5R): `${tp1:.2f}` | יעד 2 (SMA20): `${sma20:.2f}` (`{r['dist']:+.1f}%`)")
        else:
            notes.append(f"יעד ראשי (SMA20): `${sma20:.2f}` (`{r['dist']:+.1f}%`)")
        if pd.notna(rsi) and rsi <= 30:
            notes.append(f"RSI מכירת יתר ({rsi:.0f}) -> ריבאונד מהיר ל-EMA10")
        elif pd.notna(cci) and cci < -120:
            notes.append(f"CCI קיצוני ({cci:.0f}) -> פוטנציאל דחיפה למעלה")
    else:
        tp1 = min(ema10, trig - 1.2 * risk) if ema10 < trig else (trig - 1.5 * risk)
        if sma20 < tp1 * 0.985:
            notes.append(f"יעד 1 (EMA10/1.5R): `${tp1:.2f}` | יעד 2 (SMA20): `${sma20:.2f}` (`{r['dist']:+.1f}%`)")
        else:
            notes.append(f"יעד ראשי (SMA20): `${sma20:.2f}` (`{r['dist']:+.1f}%`)")
        if pd.notna(rsi) and rsi >= 70:
            notes.append(f"RSI מתוח ({rsi:.0f}) -> מימוש מהיר ל-EMA10")
        elif pd.notna(cci) and cci > 120:
            notes.append(f"CCI קיצוני ({cci:.0f}) -> מומנטום ירידה חזק")

    if pd.notna(atr) and atr > 0:
        notes.append(f"ATR: `${atr:.2f}`")
    return " · ".join(notes)


# ---- signal & scan ----------------------------------------------------------
def signal(df):
    if len(df) < SMA_LEN + MFI_LEN + 2:
        return None
    cur, prev = df.iloc[-1], df.iloc[-2]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    recent = mfi(df).iloc[-MFI_LOOKBACK:]
    if recent.isna().any():
        return None

    sma20 = float(df.Close.iloc[-SMA_LEN:].mean())
    dist = (sma20 / price - 1) * 100

    has_sma200 = len(df) >= TREND_SMA_LEN
    sma200 = float(df.Close.iloc[-TREND_SMA_LEN:].mean()) if has_sma200 else None
    avg_vol = float(df.Volume.iloc[-21:-1].mean())
    high_vol = (avg_vol > 0) and (float(cur.Volume) >= VOL_MULT * avg_vol)
    c_pos = close_position(cur)

    if (recent.min() <= MFI_OVERSOLD and cur.Low < prev.Low and cur.Close > cur.Open
            and cur.Close > prev.Close and c_pos >= CLOSE_STRENGTH and dist >= MIN_DIST_PCT):
        with_trend = (price > sma200) if sma200 is not None else False
        extra = calc_extra_indicators(df)
        return {
            "side": "LONG",
            "price": price,
            "mfi": float(recent.min()),
            "dist": dist,
            "sma20": sma20,
            "trig": float(cur.High),
            "stop": float(cur.Low),
            "with_trend": with_trend,
            "high_vol": high_vol,
            "atr": extra["atr"],
            "rsi": extra["rsi"],
            "cci": extra["cci"],
            "ema10": extra["ema10"],
            "sma150": extra["sma150"],
        }

    if (recent.max() >= MFI_OVERBOUGHT and cur.High > prev.High and cur.Close < cur.Open
            and cur.Close < prev.Close and c_pos <= (1 - CLOSE_STRENGTH) and (-dist) >= MIN_DIST_PCT):
        with_trend = (price < sma200) if sma200 is not None else False
        extra = calc_extra_indicators(df)
        return {
            "side": "SHORT",
            "price": price,
            "mfi": float(recent.max()),
            "dist": dist,
            "sma20": sma20,
            "trig": float(cur.Low),
            "stop": float(cur.High),
            "with_trend": with_trend,
            "high_vol": high_vol,
            "atr": extra["atr"],
            "rsi": extra["rsi"],
            "cci": extra["cci"],
            "ema10": extra["ema10"],
            "sma150": extra["sma150"],
        }

    return None


def scan():
    data = download(TICKERS, "1d", "2y")
    raw_hits, scanned = [], 0
    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        scanned += 1
        res = signal(df)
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

    found["LONG"].sort(key=lambda r: (not r["with_trend"], not r["high_vol"], r["mfi"]))
    found["SHORT"].sort(key=lambda r: (not r["with_trend"], not r["high_vol"], -r["mfi"]))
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
    if r["with_trend"]:
        tags.append("🏆עם המגמה")
    if r["high_vol"]:
        tags.append("⚡ווליום גבוה")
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
    tp_text = dynamic_tp_guidance(r)

    if side == "LONG":
        trig_line = f"Trig > `${r['trig']:.2f}` | Stop < `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"
    else:
        trig_line = f"Trig < `${r['trig']:.2f}` | Stop > `${r['stop']:.2f}` (סיכון `${risk:.2f}` / `{risk_pct:.1f}%`)"

    tag_line = f" · {' · '.join(tags)}" if tags else ""
    lines = [
        f"**{r['t']}** `${r['price']:,.2f}` · MFI `{r['mfi']:.0f}`{tag_line}",
        f"• {trig_line}",
        f"• מדדים: ATR `{atr_str}` | RSI `{rsi_str}` | CCI `{cci_str}` | {sma_str}{miss_note}",
        f"• מימוש רווחים: {tp_text}",
    ]
    return SEP.join(lines)


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl, ns = len(found["LONG"]), len(found["SHORT"])

    for side, (dot, color, condition, explain) in SIDES.items():
        rows = found[side]
        desc_lines = [
            f"📅 {now:%d/%m/%Y %H:%M} IL",
            f"סרקנו: **{scanned}** | 🟢 לונג: **{nl}** | 🔴 שורט: **{ns}** (`> $4B`)",
            condition,
            explain,
        ]
        if not rows:
            desc_lines.append("")
            desc_lines.append("אין סיגנלים.")

        post({"embeds": [{
            "title": f"{dot} SMA20 + MFI (Pro) — {side.title()} [Daily]",
            "description": SEP.join(desc_lines),
            "color": color,
            "footer": {"text": f"MFI({MFI_LEN}) · SMA20 target >={MIN_DIST_PCT:g}% · StratNinja Pro"},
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
