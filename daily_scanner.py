#!/usr/bin/env python3
"""Daily Combo Scanner -> Discord webhook (Clean RTL/LTR Discord Cards + Balanced Bull/Bear).

Features:
- Keeps ONLY '2D In-Conflict' & 'Hammer' (Long) and '2U In-Conflict' & 'Shooting Star' (Short).
- Balanced Bull filter: Requires primary uptrend (> 150 SMA or > 50 EMA) + Weekly OR Monthly green
  so genuine Hammer / 2D reversals aren't blocked by strict all-3-TF FTFC on pullback days.
- Clean Discord Embed cards per stock (zero RTL/LTR Hebrew-English text collision, clear visual spacing).
- Market Cap >= $4B filter with manual check fallback.
- Safe NL = chr(10) string handling.
"""
import json
import os
import time
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179340895920138/wKW_p48lw-OwCom5MF3eftxCZ8r37i-av5VuSUYRmmuS5iPQCwEYQCGCWMKDqFIBQ0K7"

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
"ZION", "ZM", "ZS", "ZTS", "ZWS"
]

MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000  # $4B
VOL_MULT = 1.15           # volume >= 1.15x 20-day average
WICK_RATIO = 0.55         # wick >= 55% of candle range
CLOSE_STRENGTH = 0.60     # Bull close in top 40% of range; Bear close in bottom 40%
EMA_PERIOD = 50
SMA_LONG_PERIOD = 150
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

BULL = ["2D In-Conflict", "Hammer"]
BEAR = ["2U In-Conflict", "Shooting Star"]


# ---- Strat & Technical Indicators -------------------------------------------
def strat_type(cur, prev):
    if cur.High > prev.High and cur.Low < prev.Low:
        return "3"
    if cur.High <= prev.High and cur.Low >= prev.Low:
        return "1"
    return "2U" if cur.High > prev.High else "2D"


def color(c):
    return 1 if c.Close > c.Open else -1 if c.Close < c.Open else 0


def wick_pattern(c):
    rng = c.High - c.Low
    if rng <= 0:
        return None
    lower = (min(c.Open, c.Close) - c.Low) / rng
    upper = (c.High - max(c.Open, c.Close)) / rng
    if lower >= WICK_RATIO:
        return "Hammer"
    if upper >= WICK_RATIO:
        return "Shooting Star"
    return None


def close_position(c):
    rng = c.High - c.Low
    return (c.Close - c.Low) / rng if rng > 0 else 0.5


def timeframe_colors(df):
    """Returns (day_col, week_col, month_col)."""
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    return color(d), color(w), color(m)


def calc_technicals(df):
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    cur_close = float(close.iloc[-1])
    cur_high = float(high.iloc[-1])
    cur_low = float(low.iloc[-1])

    try:
        prev_close = close.shift(1)
        tr = pd.concat([
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs()
        ], axis=1).max(axis=1)
        atr_val = float(tr.rolling(14).mean().iloc[-1])
        atr_pct = (atr_val / cur_close) * 100 if cur_close > 0 else None
    except Exception:
        atr_val, atr_pct = None, None

    try:
        delta = close.diff()
        up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        rs = up / dn
        rsi_val = float((100 - (100 / (1 + rs))).iloc[-1])
    except Exception:
        rsi_val = None

    try:
        tp = (high + low + close) / 3.0
        sma_tp = tp.rolling(20).mean()
        mad_tp = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
        cci_val = float(((tp - sma_tp) / (0.015 * mad_tp)).iloc[-1])
    except Exception:
        cci_val = None

    try:
        if len(df) >= SMA_LONG_PERIOD:
            sma150 = float(close.iloc[-SMA_LONG_PERIOD:].mean())
            above_150 = cur_close > sma150
        else:
            sma150, above_150 = None, None
    except Exception:
        sma150, above_150 = None, None

    try:
        swing_hi_20 = float(high.iloc[-21:-1].max())
        swing_lo_20 = float(low.iloc[-21:-1].min())
    except Exception:
        swing_hi_20, swing_lo_20 = None, None

    return {
        "hi": cur_high,
        "lo": cur_low,
        "close": cur_close,
        "atr": atr_val,
        "atr_pct": atr_pct,
        "rsi": rsi_val,
        "cci": cci_val,
        "sma150": sma150,
        "above_150": above_150,
        "swing_hi_20": swing_hi_20,
        "swing_lo_20": swing_lo_20,
    }


def check_mcap_4b(ticker):
    try:
        info = yf.Ticker(ticker.replace(".", "-")).fast_info
        mcap = getattr(info, "market_cap", None)
        if mcap is None or float(mcap) <= 0:
            return False, None, True
        val = float(mcap)
        return (val >= MIN_MCAP), val, False
    except Exception:
        return False, None, True


def build_clean_tp_lines(tech, is_bull):
    """Creates clean, isolated lines without mixing Hebrew and English formulas on the same line."""
    hi, lo = tech["hi"], tech["lo"]
    atr = tech["atr"]
    rsi = tech["rsi"]
    cci = tech["cci"]
    risk = max(hi - lo, 0.01)

    if is_bull:
        trig = hi
        stop = lo
        t1_rr = trig + 1.5 * risk
        t2_rr = trig + 2.5 * risk
        sw_hi = tech["swing_hi_20"]

        level_line = f"Trig > `{trig:.2f}`   |   Stop < `{stop:.2f}`   |   Risk `${risk:.2f}`"

        if sw_hi and sw_hi > trig * 1.005:
            dist_sw = ((sw_hi - trig) / trig) * 100
            if dist_sw < 2.5:
                target_line = f"TP1: `{sw_hi:.2f}` (+{dist_sw:.1f}% Swing High)   |   TP2: `{t2_rr:.2f}` (2.5R)"
                tip_he = "התנגדות קרובה — מומלץ לממש חלק ראשון ב-TP1 ולהעביר סטופ לכניסה."
            else:
                target_line = f"TP1: `{t1_rr:.2f}` (1.5R)   |   TP2: `{sw_hi:.2f}` (+{dist_sw:.1f}% Swing High)"
                tip_he = "הדרך פתוחה לשיא 20 יום — מימוש מדורג ב-TP1 ו-TP2."
        else:
            target_line = f"TP1: `{t1_rr:.2f}` (1.5R)   |   TP2: `{t2_rr:.2f}` (2.5R)"
            tip_he = "אין התנגדות קרובה — מימוש חלקי ב-1.5R והובלת סטופ לעבר 2.5R."

        if atr:
            atr_t = trig + 1.5 * atr
            target_line += f"   |   ATR Target: `{atr_t:.2f}`"

        if rsi is not None and rsi >= 68:
            tip_he += " (RSI גבוה — מומלץ מימוש מהיר)."
        elif cci is not None and cci > 100:
            tip_he += " (מומנטום CCI חזק תומך בהמשך)."

        return level_line, target_line, tip_he

    else:
        trig = lo
        stop = hi
        t1_rr = max(trig - 1.5 * risk, 0.01)
        t2_rr = max(trig - 2.5 * risk, 0.01)
        sw_lo = tech["swing_lo_20"]

        level_line = f"Trig < `{trig:.2f}`   |   Stop > `{stop:.2f}`   |   Risk `${risk:.2f}`"

        if sw_lo and sw_lo < trig * 0.995:
            dist_sw = ((trig - sw_lo) / trig) * 100
            if dist_sw < 2.5:
                target_line = f"TP1: `{sw_lo:.2f}` (-{dist_sw:.1f}% Swing Low)   |   TP2: `{t2_rr:.2f}` (2.5R)"
                tip_he = "תמיכה קרובה — מומלץ לכסות חלק ראשון ב-TP1 ולהוריד סטופ לכניסה."
            else:
                target_line = f"TP1: `{t1_rr:.2f}` (1.5R)   |   TP2: `{sw_lo:.2f}` (-{dist_sw:.1f}% Swing Low)"
                tip_he = "הדרך פתוחה לשפל 20 יום — מימוש מדורג ב-TP1 ו-TP2."
        else:
            target_line = f"TP1: `{t1_rr:.2f}` (1.5R)   |   TP2: `{t2_rr:.2f}` (2.5R)"
            tip_he = "אין תמיכה קרובה — כיסוי חלקי ב-1.5R והובלת סטופ לעבר 2.5R."

        if atr:
            atr_t = max(trig - 1.5 * atr, 0.01)
            target_line += f"   |   ATR Target: `{atr_t:.2f}`"

        if rsi is not None and rsi <= 32:
            tip_he += " (RSI נמוך מאוד — מומלץ כיסוי מהיר מחשש לריבאונד)."
        elif cci is not None and cci < -100:
            tip_he += " (מומנטום שלילי חזק ב-CCI תומך בהמשך ירידה)."

        return level_line, target_line, tip_he


# ---- scan -------------------------------------------------------------------
def download(tickers, chunk=100):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [t.replace(".", "-") for t in tickers[i:i + chunk]]
        frames.append(yf.download(part, period="2y", interval="1d", group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def scan(tickers):
    data = download(tickers)
    res = {k: [] for k in BULL + BEAR}
    tech_map = {}
    patterns_by_ticker = {}
    scanned = 0

    for t in tickers:
        try:
            df = data[t.replace(".", "-")].dropna()
        except KeyError:
            continue
        if len(df) < EMA_PERIOD + 5:
            continue
        scanned += 1

        cur, prev = df.iloc[-1], df.iloc[-2]
        avg_vol = df.Volume.iloc[-21:-1].mean()
        ema50 = df.Close.ewm(span=EMA_PERIOD, adjust=False).mean().iloc[-1]
        sma150 = df.Close.iloc[-SMA_LONG_PERIOD:].mean() if len(df) >= SMA_LONG_PERIOD else ema50

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE) or cur.Volume < VOL_MULT * avg_vol:
            continue

        d_col, w_col, m_col = timeframe_colors(df)
        kind, col, wp = strat_type(cur, prev), color(cur), wick_pattern(cur)
        c_pos = close_position(cur)

        # ---- BALANCED BULL FILTERS:
        # Primary uptrend (> EMA50 or > SMA150) + at least Weekly OR Monthly green + strong upper close
        bull_trend_ok = (cur.Close > ema50 or cur.Close > sma150) and (w_col == 1 or m_col == 1)
        if bull_trend_ok and c_pos >= CLOSE_STRENGTH:
            matched_pats = []
            if kind == "2D" and col > 0:
                res["2D In-Conflict"].append(t)
                matched_pats.append("2D In-Conflict")
            if wp == "Hammer" and col >= 0:
                res["Hammer"].append(t)
                matched_pats.append("Hammer")
            if matched_pats:
                tech_map[t] = calc_technicals(df)
                patterns_by_ticker[t] = " + ".join(matched_pats)

        # ---- BEAR FILTERS:
        # Primary downtrend (< EMA50) + FTFC Red (Day, Week & Month red) + strong lower close
        bear_trend_ok = (cur.Close < ema50) and (d_col == -1 and w_col == -1 and m_col == -1)
        if bear_trend_ok and c_pos <= (1 - CLOSE_STRENGTH):
            matched_pats = []
            if kind == "2U" and col < 0:
                res["2U In-Conflict"].append(t)
                matched_pats.append("2U In-Conflict")
            if wp == "Shooting Star" and col <= 0:
                res["Shooting Star"].append(t)
                matched_pats.append("Shooting Star")
            if matched_pats:
                tech_map[t] = calc_technicals(df)
                patterns_by_ticker[t] = " + ".join(matched_pats)

    all_matched = sorted({t for k in res for t in res[k]})
    mcap_map = {}
    unverified_mcap = set()

    for t in all_matched:
        ok, mcap_val, failed = check_mcap_4b(t)
        if failed:
            unverified_mcap.add(t)
            mcap_map[t] = None
        elif ok:
            mcap_map[t] = mcap_val

    allowed = set(mcap_map.keys())
    for k in res:
        res[k] = [t for t in res[k] if t in allowed]

    return res, tech_map, patterns_by_ticker, mcap_map, unverified_mcap, scanned


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = "Daily Scanner"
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


def format_mcap_short(val):
    if val is None:
        return "Unverified MCap"
    if val >= 1e12:
        return f"${val / 1e12:.2f}T"
    return f"${val / 1e9:.1f}B"


def build_stock_embed(t, pat_name, tech, mcap_val, is_bull):
    """Builds a clean, structured Discord Embed per stock so Hebrew & English never collide."""
    side_emoji = "🟢 LONG" if is_bull else "🔴 SHORT"
    color_hex = 0x2ECC71 if is_bull else 0xE74C3C
    mcap_str = format_mcap_short(mcap_val)

    missing = []
    if tech["atr"] is not None and tech["atr_pct"] is not None:
        atr_txt = f"${tech['atr']:.2f} ({tech['atr_pct']:.1f}%)"
    else:
        atr_txt = "N/A"
        missing.append("ATR")

    rsi_txt = f"{tech['rsi']:.1f}" if tech["rsi"] is not None else "N/A"
    if tech["rsi"] is None:
        missing.append("RSI")

    cci_txt = f"{tech['cci']:.0f}" if tech["cci"] is not None else "N/A"
    if tech["cci"] is None:
        missing.append("CCI")

    if tech["above_150"] is True:
        sma_txt = f"Above 150SMA (${tech['sma150']:.2f}) ✅"
    elif tech["above_150"] is False:
        sma_txt = f"Below 150SMA (${tech['sma150']:.2f}) ❌"
    else:
        sma_txt = "150SMA N/A ⚠️"
        missing.append("150SMA")

    level_line, target_line, tip_he = build_clean_tp_lines(tech, is_bull)

    # Pure LTR block for numbers/indicators, separate pure RTL line for Hebrew guidance
    lines = [
        f"**{level_line}**",
        f"🎯 **{target_line}**",
        f"📊 `ATR: {atr_txt}`  •  `RSI: {rsi_txt}`  •  `CCI: {cci_txt}`  •  `{sma_txt}`",
        f"💡 {tip_he}",
    ]

    if missing or mcap_val is None:
        warn_items = ([] if mcap_val is not None else ["MCap"]) + missing
        lines.append(f"⚠️ **לבדיקה ידנית — חסר נתון:** `{', '.join(warn_items)}`")

    return {
        "title": f"{side_emoji}  |  {t}  ({mcap_str})  —  {pat_name}",
        "description": NL.join(lines),
        "color": color_hex,
    }


def send_group_messages(emoji, title, names, res, tech_map, patterns_by_ticker, mcap_map, is_bull=True):
    uniq = sorted({t for n in names for t in res[n]})

    # Clear visual divider message between LONG and SHORT sections
    divider = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    if not uniq:
        post({"content": f"{divider}{NL}{emoji} **{title} (0)** — אין מועמדות שעמדו בתנאי האיכות היום."})
        return

    parts = " · ".join(f"{n}: {len(res[n])}" for n in names if res[n])
    head = f"{divider}{NL}{emoji} **{title} ({len(uniq)})**  |  {parts}"
    tv_list = f"```{','.join(uniq)}```"
    post({"content": f"{head}{NL}{tv_list}"})

    # Send up to 5 clean Embed cards per Discord message (well under 6000-char embed total limit)
    embeds_batch = []
    for t in uniq:
        emb = build_stock_embed(
            t,
            patterns_by_ticker.get(t, ""),
            tech_map[t],
            mcap_map.get(t),
            is_bull
        )
        embeds_batch.append(emb)
        if len(embeds_batch) == 5:
            post({"embeds": embeds_batch})
            embeds_batch = []
            time.sleep(0.8)

    if embeds_batch:
        post({"embeds": embeds_batch})


def main():
    res, tech_map, patterns_by_ticker, mcap_map, unverified_mcap, scanned = scan(TICKERS)
    bull = {t for n in BULL for t in res[n]}
    bear = {t for n in BEAR for t in res[n]}
    now = dt.datetime.now(TZ)

    desc_lines = [
        f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
        "",
        f"🔍 **נסרקו:** `{scanned}` מניות  |  **עברו סינון ($4B+):** `{len(bull | bear)}`",
        f"🟢 **BULL (לונג):** `{len(bull)}`   |   🔴 **BEAR (שורט):** `{len(bear)}`",
        "📐 **תבניות:** `2D In-Conflict` · `Hammer` (לונג)  |  `2U In-Conflict` · `Shooting Star` (שורט)",
    ]
    if unverified_mcap:
        desc_lines.append(f"⚠️ **לבדיקה ידנית (לא אומת שווי שוק):** `{', '.join(sorted(unverified_mcap))}`")

    summary_embed = {
        "title": "📊 Daily Combo Scanner (Pro $4B+)",
        "description": NL.join(desc_lines),
        "color": 0x4A7BD0,
        "footer": {"text": "Strat Ninja • Clean Cards ($4B+)"},
    }
    post({"embeds": [summary_embed]})

    send_group_messages("🟢", "BULL Daily (לונג)", BULL, res, tech_map, patterns_by_ticker, mcap_map, is_bull=True)
    send_group_messages("🔴", "BEAR Daily (שורט)", BEAR, res, tech_map, patterns_by_ticker, mcap_map, is_bull=False)


if __name__ == "__main__":
    main()
