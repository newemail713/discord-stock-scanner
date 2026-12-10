#!/usr/bin/env python3
"""Daily Combo Scanner -> Discord webhook (High-Probability Strat patterns).

pip install yfinance pandas requests tzdata
1. Paste your webhook URL into WEBHOOK_URL below (keep it secret).
2. python daily_scanner.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python daily_scanner.py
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
"RIG", "RIVN", "RJF", "RL", "RLI", "RMD", "RNG", "RNR", "ROIV", "ROK",
"ROKU", "ROL", "ROP", "ROST", "RPM", "RRC", "RRX", "RS", "RSG", "RTX",
"RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC", "SAM", "SARO", "SBAC", "SBUX",
"SCCO", "SCHL", "SCHW", "SCI", "SEB", "SEIC", "SF", "SFM", "SGI", "SHC",
"SHEL", "SHW", "SIRI", "SITE", "SJM", "SLB", "SLG", "SLGN", "SLM", "SM",
"SMCI", "SMG", "SNA", "SNDR", "SNOW", "SNPS", "SNX", "SO", "SOFI", "SON",
"SPCX", "SPG", "SPGI", "SPOT", "SPSC", "SR", "SRPT", "SSB", "SSD", "SSNC",
"ST", "STAG", "STE", "STLA", "STLD", "STM", "STT", "STWD", "STX", "STZ",
"SUI", "SUN", "SW", "SWK", "SWKS", "SYF", "SYK", "SYY", "T", "TAP",
"TDC", "TDG", "TDY", "TEAM", "TECH", "TEL", "TEM", "TER", "TFC", "TFX",
"TGT", "THC", "THG", "THO", "TIGO", "TKO", "TKR", "TLN", "TMO", "TMUS",
"TNL", "TOST", "TPG", "TPL", "TPR", "TREX", "TRGP", "TRMB", "TRN", "TRNO",
"TROW", "TRU", "TRV", "TSCO", "TSLA", "TSN", "TT", "TTD", "TTEK", "TTWO",
"TW", "TWLO", "TXN", "TXRH", "TXT", "TYL", "U", "UAL", "UBER", "UDR",
"UE", "UHAL", "UHAL.B", "UHS", "UI", "UL", "ULTA", "UNH", "UNM", "UNP",
"UPS", "URI", "USB", "USFD", "UTHR", "V", "VAC", "VAL", "VEEV", "VFC",
"VICI", "VIK", "VIRT", "VLO", "VMC", "VMI", "VNO", "VNOM", "VNT", "VOYA",
"VRSK", "VRSN", "VRT", "VRTX", "VST", "VTR", "VTRS", "VVV", "VZ", "W",
"WAB", "WAL", "WAT", "WBD", "WBS", "WCC", "WCN", "WDAY", "WDC", "WEC",
"WELL", "WEN", "WERN", "WEX", "WFC", "WFG", "WFRD", "WH", "WHR", "WING",
"WK", "WLK", "WM", "WMB", "WMS", "WMT", "WOLF", "WOOF", "WPC", "WRB",
"WSC", "WSM", "WSO", "WST", "WTFC", "WTM", "WTRG", "WTS", "WTW", "WU",
"WWD", "WY", "WYNN", "XEL", "XOM", "XPO", "XRAY", "XYL", "XYZ", "YETI",
"YUM", "Z", "ZBH", "ZBRA", "ZG", "ZION", "ZM", "ZS", "ZTS", "ZWS"
]

MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000  # 4 מיליארד דולר
VOL_MULT = 1.2            # volume >= 1.2x 20-day average
WICK_RATIO = 0.6          # wick >= 60% of candle range
CLOSE_STRENGTH = 0.65     # Bull close in top 35% of range; Bear close in bottom 35%
EMA_PERIOD = 50           # Trend filter: 50-day EMA
SMA_LONG_PERIOD = 150     # Structural trend reference: 150-day SMA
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
    """Returns 0.0 (closed at Low) to 1.0 (closed at High)."""
    rng = c.High - c.Low
    return (c.Close - c.Low) / rng if rng > 0 else 0.5


def ftfc(df):
    """+1 if Day, Week and Month are all green, -1 if all red, else 0."""
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    colors = {color(d), color(w), color(m)}
    return colors.pop() if len(colors) == 1 else 0


def calc_technicals(df):
    """Calculates ATR(14), RSI(14), CCI(20), SMA(150), and multi-factor profit plan."""
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    cur_close = float(close.iloc[-1])
    cur_high = float(high.iloc[-1])
    cur_low = float(low.iloc[-1])

    # ATR (14) & ATR %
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

    # RSI (14)
    try:
        delta = close.diff()
        up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        rs = up / dn
        rsi_val = float((100 - (100 / (1 + rs))).iloc[-1])
    except Exception:
        rsi_val = None

    # CCI (20)
    try:
        tp = (high + low + close) / 3.0
        sma_tp = tp.rolling(20).mean()
        mad_tp = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
        cci_val = float(((tp - sma_tp) / (0.015 * mad_tp)).iloc[-1])
    except Exception:
        cci_val = None

    # SMA (150)
    try:
        if len(df) >= SMA_LONG_PERIOD:
            sma150 = float(close.iloc[-SMA_LONG_PERIOD:].mean())
            above_150 = cur_close > sma150
        else:
            sma150, above_150 = None, None
    except Exception:
        sma150, above_150 = None, None

    # Recent 20-day structural swing levels (excluding today)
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
    """Returns (passes_filter, mcap_value, failed_lookup)."""
    try:
        info = yf.Ticker(ticker.replace(".", "-")).fast_info
        mcap = getattr(info, "market_cap", None)
        if mcap is None or float(mcap) <= 0:
            return False, None, True
        val = float(mcap)
        return (val >= MIN_MCAP), val, False
    except Exception:
        return False, None, True


def build_profit_guidance(tech, is_bull):
    """Multi-factor take-profit guidance (ATR, R:R, 20D swing resistance/support, RSI/CCI momentum)."""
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

        notes = []
        # Structural resistance check
        if sw_hi and sw_hi > trig * 1.005:
            dist_sw = ((sw_hi - trig) / trig) * 100
            if dist_sw < 2.5:
                notes.append(f"התנגדות קרובה ב-`{sw_hi:.2f}` (+{dist_sw:.1f}%) — שקול מימוש חלקי ראשון שם")
            else:
                notes.append(f"יעד מבני ראשון בשיא 20 יום `{sw_hi:.2f}` (+{dist_sw:.1f}%), יעד המשך ב-`{t2_rr:.2f}` (2.5R)")
        else:
            notes.append(f"אין התנגדות קרובה ב-20 יום — מימוש חלקי ב-`{t1_rr:.2f}` (1.5R) והובלת סטופ לעבר `{t2_rr:.2f}` (2.5R)")

        # ATR volatility & RSI/CCI momentum context
        if atr:
            atr_target = trig + 1.5 * atr
            notes.append(f"טווח ATR יומי `{atr:.2f}$` (יעד תנודתיות סביר: `{atr_target:.2f}`)")
        if rsi is not None and rsi >= 68:
            notes.append("RSI גבוה — מומלץ לממש חלקית מהר ולא להמתין ליעד רחוק")
        elif cci is not None and cci > 100:
            notes.append("מומנטום CCI חזק (>100) — תומך בהשארת חלק מהפוזיציה לרצה")

        return f"Trig > `{trig:.2f}` | Stop < `{stop:.2f}` (סיכון `{risk:.2f}$`)", " · ".join(notes)

    else:
        trig = lo
        stop = hi
        t1_rr = max(trig - 1.5 * risk, 0.01)
        t2_rr = max(trig - 2.5 * risk, 0.01)
        sw_lo = tech["swing_lo_20"]

        notes = []
        if sw_lo and sw_lo < trig * 0.995:
            dist_sw = ((trig - sw_lo) / trig) * 100
            if dist_sw < 2.5:
                notes.append(f"תמיכה קרובה ב-`{sw_lo:.2f}` (-{dist_sw:.1f}%) — שקול כיסוי חלקי ראשון שם")
            else:
                notes.append(f"יעד מבני ראשון בשפל 20 יום `{sw_lo:.2f}` (-{dist_sw:.1f}%), יעד המשך ב-`{t2_rr:.2f}` (2.5R)")
        else:
            notes.append(f"אין תמיכה קרובה ב-20 יום — כיסוי חלקי ב-`{t1_rr:.2f}` (1.5R) והובלת סטופ לעבר `{t2_rr:.2f}` (2.5R)")

        if atr:
            atr_target = max(trig - 1.5 * atr, 0.01)
            notes.append(f"טווח ATR יומי `{atr:.2f}$` (יעד תנודתיות סביר: `{atr_target:.2f}`)")
        if rsi is not None and rsi <= 32:
            notes.append("RSI נמוך מאוד — מומלץ לממש חלקית מהר מחשש לקפיצת תיקון")
        elif cci is not None and cci < -100:
            notes.append("מומנטום שלילי חזק (CCI <-100) — תומך בהמשך ירידה")

        return f"Trig < `{trig:.2f}` | Stop > `{stop:.2f}` (סיכון `{risk:.2f}$`)", " · ".join(notes)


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
    scanned = ftfc_up = ftfc_down = 0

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

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE) or cur.Volume < VOL_MULT * avg_vol:
            continue

        f = ftfc(df)
        ftfc_up += f > 0
        ftfc_down += f < 0

        kind, col, wp = strat_type(cur, prev), color(cur), wick_pattern(cur)
        c_pos = close_position(cur)

        # ---- BULL FILTERS: FTFC Green + Above EMA50 + Strong Upper Close ----
        is_bull_trend = (f == 1) and (cur.Close > ema50) and (c_pos >= CLOSE_STRENGTH)
        if is_bull_trend:
            matched = False
            if kind == "2D" and col > 0:
                res["2D In-Conflict"].append(t)
                matched = True
            if wp == "Hammer" and col >= 0:
                res["Hammer"].append(t)
                matched = True
            if matched:
                tech_map[t] = calc_technicals(df)

        # ---- BEAR FILTERS: FTFC Red + Below EMA50 + Strong Lower Close ------
        is_bear_trend = (f == -1) and (cur.Close < ema50) and (c_pos <= (1 - CLOSE_STRENGTH))
        if is_bear_trend:
            matched = False
            if kind == "2U" and col < 0:
                res["2U In-Conflict"].append(t)
                matched = True
            if wp == "Shooting Star" and col <= 0:
                res["Shooting Star"].append(t)
                matched = True
            if matched:
                tech_map[t] = calc_technicals(df)

    # Filter ONLY matched candidates by Market Cap >= $4B (keep failed lookups for manual check)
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

    return res, tech_map, mcap_map, unverified_mcap, scanned, ftfc_up + ftfc_down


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
        return "⚠️ לא אומת שווי שוק"
    if val >= 1e12:
        return f"${val / 1e12:.2f}T"
    return f"${val / 1e9:.1f}B"


def format_ticker_card(t, tech, mcap_val, is_bull):
    mcap_str = format_mcap_short(mcap_val)
    missing_fields = []

    if tech["atr"] is not None and tech["atr_pct"] is not None:
        atr_str = f"`{tech['atr']:.2f}$` (`{tech['atr_pct']:.1f}%`)"
    else:
        atr_str = "`N/A`"
        missing_fields.append("ATR")

    if tech["rsi"] is not None:
        rsi_str = f"`{tech['rsi']:.1f}`"
    else:
        rsi_str = "`N/A`"
        missing_fields.append("RSI")

    if tech["cci"] is not None:
        cci_str = f"`{tech['cci']:.0f}`"
    else:
        cci_str = "`N/A`"
        missing_fields.append("CCI")

    if tech["above_150"] is True:
        sma150_str = f"✅ מעל 150SMA (`{tech['sma150']:.2f}`)"
    elif tech["above_150"] is False:
        sma150_str = f"❌ מתחת ל-150SMA (`{tech['sma150']:.2f}`)"
    else:
        sma150_str = "⚠️ 150SMA חסר"
        missing_fields.append("150SMA")

    trig_stop_str, tp_guidance = build_profit_guidance(tech, is_bull)

    warn_tag = ""
    if missing_fields or mcap_val is None:
        warn_items = ([] if mcap_val is not None else ["MCap"]) + missing_fields
        warn_tag = f" | ⚠️ **לבדיקה ידנית (חסר: {', '.join(warn_items)})**"

    line1 = f"• **{t}** ({mcap_str}) | {trig_stop_str}{warn_tag}"
    line2 = f"  📊 ATR: {atr_str} · RSI: {rsi_str} · CCI: {cci_str} · {sma150_str}"
    line3 = f"  🎯 **תוכנית מימוש (TP):** {tp_guidance}"
    return f"{line1}{NL}{line2}{NL}{line3}"


def send_group_messages(emoji, title, names, res, tech_map, mcap_map, is_bull=True):
    uniq = sorted({t for n in names for t in res[n]})
    if not uniq:
        return
    parts = " · ".join(f"{n} {len(res[n])}" for n in names if res[n])
    head = f"{emoji} **{title} ({len(uniq)})** · {parts}"
    tv_list = f"```{','.join(uniq)}```"
    post({"content": f"{head}{NL}{tv_list}"})

    # Send detailed cards in chunks to stay safely below Discord's 2000-char limit
    chunk_lines = []
    curr_len = 0
    for t in uniq:
        card = format_ticker_card(t, tech_map[t], mcap_map.get(t), is_bull)
        if curr_len + len(card) + 2 > 1850 and chunk_lines:
            post({"content": NL.join(chunk_lines)})
            chunk_lines = []
            curr_len = 0
        chunk_lines.append(card)
        curr_len += len(card) + 2

    if chunk_lines:
        post({"content": NL.join(chunk_lines)})


def main():
    res, tech_map, mcap_map, unverified_mcap, scanned, aligned = scan(TICKERS)
    bull = {t for n in BULL for t in res[n]}
    bear = {t for n in BEAR for t in res[n]}
    now = dt.datetime.now(TZ)

    desc_lines = [
        f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M}",
        "",
        "📊 **Scan Summary:**",
        f"Scanned: {scanned} | Qualified (>= $4B): {len(bull | bear)}",
        f"🟢 BULL: {len(bull)} 🔴 BEAR: {len(bear)}",
        "Filters: FTFC Aligned + >50 EMA + Top/Bottom 35% Close + MCap >= $4B (No 3-Bars)",
    ]
    if unverified_mcap:
        desc_lines.append(f"⚠️ לבדיקה ידנית (לא אומת MCap): {', '.join(sorted(unverified_mcap))}")

    embed = {
        "title": "📊 Daily Combo Scanner (Pro $4B+)",
        "description": NL.join(desc_lines),
        "color": 0x4A7BD0,
        "footer": {"text": "Strat Ninja • Pro Filter ($4B+)"},
    }
    post({"embeds": [embed]})

    send_group_messages("🟢", "BULL Daily", BULL, res, tech_map, mcap_map, is_bull=True)
    send_group_messages("🔴", "BEAR Daily", BEAR, res, tech_map, mcap_map, is_bull=False)


if __name__ == "__main__":
    main()
