#!/usr/bin/env python3
"""Swing Level Scanner (Unbroken Levels • Pro $4B+ • Clean Discord Cards).

Features:
- Scans Daily, Weekly & Monthly unbroken swing lows (Support) and swing highs (Resistance).
- Eliminates duplicate stock rows by merging timeframes per stock (D+W+M Confluence & Daily A+).
- 4 Protection Layers for Long & Short:
  1. Rejection / Bounce candle filter (blocks falling knives).
  2. Strict Breakout Trigger (> High) & Stop (< Low/Level).
  3. Sector Breadth Guard (warns when 5+ stocks in the same sector sit on support/resistance together).
  4. Market Cap >= $4B filter with manual review fallback.
- Clean, isolated LTR/RTL Discord Embed cards per stock (zero text collision).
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
BOT_NAME = "SwingLevels"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000        # $4B minimum market cap
PROXIMITY_PCT = 0.65            # within 0.65% of unbroken swing level
SWING_WINDOW = 5                # bars on each side to define a swing pivot
MIN_WICK_OR_CLOSE = 0.45        # rejection wick >= 45% or close in favorable half
SECTOR_CROWD_THRESHOLD = 5      # warn if >= 5 stocks from same sector cluster on levels
SMA_TREND_PERIOD = 200
SMA_LONG_PERIOD = 150
NL = chr(10)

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
    "Financial Services": "פיננסים",
    "Healthcare": "בריאות",
    "Industrials": "תעשייה",
    "Real Estate": "נדל\"ן",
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
"BBY", "BC", "BDX", "BE", "BEN", "BEPC", "BF.B", "BFAM", "BG",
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
"FE", "FERG", "FFIV", "FHB", "FHN", "FICO", "FIG", "FIGR", "FIS",
"FISV", "FITB", "FIVE", "FIX", "FLEX", "FLS", "FLUT", "FN", "FNB", "FND",
"FNF", "FORM", "FOXA", "FPS", "FR", "FRHC", "FRMI", "FRPT", "FRT",
"FRVO", "FSLR", "FTAI", "FTNT", "FTV", "FWONA", "G", "GAP", "GD",
"GDDY", "GE", "GEHC", "GEN", "GEV", "GFL", "GFS", "GGG", "GH", "GILD",
"GIS", "GL", "GLPI", "GLW", "GLXY", "GM", "GME", "GMED", "GNRC", "GNTX",
"GOOG", "GOOGL", "GPC", "GPK", "GPN", "GRMN", "GS", "GSAT", "GTES", "GTLB",
"GWRE", "GXO", "H", "HAL", "HALO", "HAS", "HAYW", "HBAN", "HCA", "HD",
"HEI", "HHH", "HIG", "HII", "HL", "HLI", "HLNE", "HLT", "HON",
"HPE", "HPQ", "HR", "HRB", "HRL", "HST", "HSY", "HUBB", "HUBS",
"HUM", "HWM", "HXL", "IBKR", "IBM", "ICE", "IDA", "IDXX", "IESC", "IEX",
"IFF", "ILMN", "INCY", "INGM", "INGR", "INSM", "INTC", "INTU", "INVH",
"IONQ", "IONS", "IP", "IPGP", "IQV", "IR", "IRDM", "IREN", "IRM", "ISRG",
"IT", "ITT", "ITW", "IVZ", "J", "JAN", "JAZZ", "JBHT", "JBL", "JBS",
"JCI", "JEF", "JHX", "JKHY", "JLL", "JNJ", "JPM", "KBR", "KD",
"KDP", "KEX", "KEY", "KEYS", "KHC", "KIM", "KKR", "KLAC", "KMB", "KMI",
"KMX", "KNSL", "KNX", "KO", "KR", "KRC", "KRMN", "KTOS", "KVUE", "KVYO",
"L", "LAD", "LAMR", "LAZ", "LBRDA", "LBTYA", "LDOS", "LEA",
"LECO", "LEN", "LFUS", "LH", "LHX", "LII", "LIN", "LINE", "LITE",
"LKQ", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOAR", "LOPE",
"LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW", "LYB",
"LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MAS", "MAT",
"MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ", "MDT", "MDU",
"MEDP", "MET", "META", "MGM", "MHK", "MIDD", "MKC", "MKL", "MKSI",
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
"TDC", "TDG", "TDY", "TEAM", "TEL", "TEM", "TER", "TFC", "TFX",
"TGT", "THC", "THG", "THO", "TIGO", "TKO", "TKR", "TLN", "TMO", "TMUS",
"TNL", "TOST", "TPG", "TPL", "TPR", "TREX", "TRGP", "TRMB", "TRN", "TRNO",
"TROW", "TRU", "TRV", "TSCO", "TSLA", "TSN", "TT", "TTD", "TTEK", "TTWO",
"TW", "TWLO", "TXN", "TXRH", "TXT", "TYL", "U", "UAL", "UBER", "UDR",
"UE", "UHAL", "UHS", "UI", "UL", "ULTA", "UNH", "UNM", "UNP",
"UPS", "URI", "USB", "USFD", "UTHR", "V", "VAC", "VAL", "VEEV", "VFC",
"VICI", "VIK", "VIRT", "VLO", "VMC", "VMI", "VNO", "VNOM", "VNT", "VOYA",
"VRSK", "VRSN", "VRT", "VRTX", "VST", "VTR", "VTRS", "VVV", "VZ", "W",
"WAB", "WAL", "WAT", "WBD", "WBS", "WCC", "WCN", "WDAY", "WDC", "WEC",
"WELL", "WEN", "WERN", "WEX", "WFC", "WFG", "WFRD", "WH", "WHR", "WING",
"WK", "WLK", "WM", "WMB", "WMS", "WMT", "WOLF", "WOOF", "WPC", "WRB",
"WSC", "WSM", "WSO", "WST", "WTFC", "WTM", "WTRG", "WTS", "WTW", "WU",
"WWD", "WY", "WYNN", "XEL", "XOM", "XPO", "XRAY", "XYL", "XYZ", "YETI",
"YUM", "Z", "ZBH", "ZBRA", "ZION", "ZM", "ZS", "ZTS", "ZWS",
"CRM", "NOW", "NTAP", "DIS", "TJX", "SRE", "AVB", "EQR", "HOLX",
"TSM", "ASML", "ARM", "SAP", "SHOP", "SONY", "MELI", "NU", "SE", "GRAB",
"NVO", "AZN", "NVS", "SNY", "TM", "BABA", "PDD", "JD", "BIDU", "NIO",
"XPEV", "LI", "HOOD", "HIMS", "NBIS", "SOUN", "UPST", "RKLB", "OKLO",
"CCJ", "UEC", "JOBY", "ACHR", "MARA", "RIOT", "CLSK"
]


# ---- helpers ----------------------------------------------------------------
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


def load_sectors(tickers):
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    missing = [t for t in tickers if t not in cache]
    if missing:
        def fetch(t):
            try:
                return t, yf.Ticker(yahoo(t)).info.get("sector")
            except Exception:
                return t, None

        with ThreadPoolExecutor(max_workers=5) as ex:
            for t, sec in ex.map(fetch, missing):
                if sec:
                    cache[t] = sec
        try:
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except Exception:
            pass
    return cache


def get_market_cap(ticker):
    try:
        tk = yf.Ticker(yahoo(ticker))
        mcap = getattr(tk.fast_info, "market_cap", None)
        if mcap and mcap > 0:
            return float(mcap)
        info = tk.info
        mcap = info.get("marketCap")
        return float(mcap) if mcap and mcap > 0 else None
    except Exception:
        return None


def format_mcap(mcap):
    if mcap is None:
        return "Unverified MCap"
    if mcap >= 1e12:
        return f"${mcap / 1e12:.2f}T"
    return f"${mcap / 1e9:.1f}B"


def find_unbroken_swing_low(df, w=SWING_WINDOW):
    """Finds the nearest unbroken swing low below or near current price."""
    if len(df) < 2 * w + 5:
        return None
    lows = df["Low"].values
    closes = df["Close"].values
    cur_close = float(closes[-1])
    cur_low = float(lows[-1])

    best_lvl = None
    best_dist = 999.0

    for i in range(len(df) - w - 2, w - 1, -1):
        cand = float(lows[i])
        if cand == float(lows[i - w:i + w + 1].min()):
            # Check that no subsequent daily close broke cleanly below this swing low
            subsequent_closes = closes[i + 1:]
            if len(subsequent_closes) > 0 and float(subsequent_closes.min()) < cand * 0.996:
                continue
            dist_pct = abs(cur_close - cand) / cand * 100
            touch_pct = abs(cur_low - cand) / cand * 100
            if min(dist_pct, touch_pct) <= PROXIMITY_PCT and dist_pct < best_dist:
                best_dist = dist_pct
                best_lvl = cand
    return best_lvl


def find_unbroken_swing_high(df, w=SWING_WINDOW):
    """Finds the nearest unbroken swing high above or near current price."""
    if len(df) < 2 * w + 5:
        return None
    highs = df["High"].values
    closes = df["Close"].values
    cur_close = float(closes[-1])
    cur_high = float(highs[-1])

    best_lvl = None
    best_dist = 999.0

    for i in range(len(df) - w - 2, w - 1, -1):
        cand = float(highs[i])
        if cand == float(highs[i - w:i + w + 1].max()):
            subsequent_closes = closes[i + 1:]
            if len(subsequent_closes) > 0 and float(subsequent_closes.max()) > cand * 1.004:
                continue
            dist_pct = abs(cand - cur_close) / cand * 100
            touch_pct = abs(cand - cur_high) / cand * 100
            if min(dist_pct, touch_pct) <= PROXIMITY_PCT and dist_pct < best_dist:
                best_dist = dist_pct
                best_lvl = cand
    return best_lvl


def calc_technicals(df):
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    cur_close = float(close.iloc[-1])

    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs()
    ], axis=1).max(axis=1)
    atr14 = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])

    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = up / dn.replace(0, float("nan"))
    rsi14 = float((100 - (100 / (1 + rs))).iloc[-1])

    tp = (high + low + close) / 3.0
    sma_tp = tp.rolling(20).mean()
    mad = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad.replace(0, float("nan")))).iloc[-1])

    sma150 = float(close.rolling(SMA_LONG_PERIOD).mean().iloc[-1]) if len(df) >= SMA_LONG_PERIOD else None
    sma200 = float(close.rolling(SMA_TREND_PERIOD).mean().iloc[-1]) if len(df) >= SMA_TREND_PERIOD else None

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
        "sma150": sma150 if (sma150 is not None and pd.notna(sma150)) else None,
        "sma200": sma200 if (sma200 is not None and pd.notna(sma200)) else None,
        "above_150": (cur_close > sma150) if (sma150 is not None and pd.notna(sma150)) else None,
        "above_200": (cur_close > sma200) if (sma200 is not None and pd.notna(sma200)) else None,
    }


def has_bull_rejection(cur):
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return False
    lower_wick = (min(float(cur.Open), float(cur.Close)) - float(cur.Low)) / rng
    close_pos = (float(cur.Close) - float(cur.Low)) / rng
    return (lower_wick >= MIN_WICK_OR_CLOSE) or (close_pos >= 0.50 and float(cur.Close) >= float(cur.Open))


def has_bear_rejection(cur):
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return False
    upper_wick = (float(cur.High) - max(float(cur.Open), float(cur.Close))) / rng
    close_pos = (float(cur.Close) - float(cur.Low)) / rng
    return (upper_wick >= MIN_WICK_OR_CLOSE) or (close_pos <= 0.50 and float(cur.Close) <= float(cur.Open))


# ---- scan -------------------------------------------------------------------
def scan():
    daily = download(TICKERS, "1d", "2y")
    sectors = load_sectors(TICKERS)

    long_cands = []
    short_cands = []
    scanned = 0

    agg_ohlcv = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}

    for t in TICKERS:
        df = get(daily, yahoo(t))
        if df is None or len(df) < 60:
            continue
        scanned += 1
        cur = df.iloc[-1]
        price = float(cur.Close)

        if not (MIN_PRICE <= price <= MAX_PRICE):
            continue

        w_df = df.resample("W-FRI").agg(agg_ohlcv).dropna()
        m_df = df.resample("MS").agg(agg_ohlcv).dropna()

        # ---- Check Support Levels (Daily, Weekly, Monthly) ----
        d_sup = find_unbroken_swing_low(df, w=5)
        w_sup = find_unbroken_swing_low(w_df, w=3)
        m_sup = find_unbroken_swing_low(m_df, w=2)

        sup_tfs = []
        sup_levels = []
        if d_sup is not None:
            sup_tfs.append("Daily")
            sup_levels.append(d_sup)
        if w_sup is not None:
            sup_tfs.append("Weekly")
            sup_levels.append(w_sup)
        if m_sup is not None:
            sup_tfs.append("Monthly")
            sup_levels.append(m_sup)

        if sup_tfs and has_bull_rejection(cur):
            ind = calc_technicals(df)
            is_confluence = len(sup_tfs) >= 2
            is_a_plus = (len(sup_tfs) == 1 and ind["above_200"] is True)
            if is_confluence or is_a_plus:
                key_lvl = min(sup_levels)
                stop_lvl = min(float(cur.Low), key_lvl) * 0.998
                trig_lvl = float(cur.High)
                long_cands.append({
                    "t": t,
                    "price": price,
                    "tfs": "+".join(sup_tfs),
                    "tf_count": len(sup_tfs),
                    "level": key_lvl,
                    "trig": trig_lvl,
                    "stop": stop_lvl,
                    "ind": ind,
                    "sector": sectors.get(t, "Unknown"),
                    "mcap": None,
                    "crowd_warn": False,
                })

        # ---- Check Resistance Levels (Daily, Weekly, Monthly) ----
        d_res = find_unbroken_swing_high(df, w=5)
        w_res = find_unbroken_swing_high(w_df, w=3)
        m_res = find_unbroken_swing_high(m_df, w=2)

        res_tfs = []
        res_levels = []
        if d_res is not None:
            res_tfs.append("Daily")
            res_levels.append(d_res)
        if w_res is not None:
            res_tfs.append("Weekly")
            res_levels.append(w_res)
        if m_res is not None:
            res_tfs.append("Monthly")
            res_levels.append(m_res)

        if res_tfs and has_bear_rejection(cur):
            ind = calc_technicals(df)
            is_confluence = len(res_tfs) >= 2
            is_a_plus = (len(res_tfs) == 1 and ind["above_200"] is False)
            if is_confluence or is_a_plus:
                key_lvl = max(res_levels)
                stop_lvl = max(float(cur.High), key_lvl) * 1.002
                trig_lvl = float(cur.Low)
                short_cands.append({
                    "t": t,
                    "price": price,
                    "tfs": "+".join(res_tfs),
                    "tf_count": len(res_tfs),
                    "level": key_lvl,
                    "trig": trig_lvl,
                    "stop": stop_lvl,
                    "ind": ind,
                    "sector": sectors.get(t, "Unknown"),
                    "mcap": None,
                    "crowd_warn": False,
                })

    # Filter matched candidates by Market Cap >= $4B (keep if None for manual check)
    def filter_mcap(items):
        out = []
        for c in items:
            mcap = get_market_cap(c["t"])
            if mcap is not None and mcap < MIN_MCAP:
                continue
            c["mcap"] = mcap
            out.append(c)
        return out

    long_cands = filter_mcap(long_cands)
    short_cands = filter_mcap(short_cands)

    # Sector Breadth Guard: flag sectors where >= 5 stocks pile onto support/resistance simultaneously
    def apply_sector_guard(items):
        counts = {}
        for c in items:
            sec = c["sector"]
            if sec != "Unknown":
                counts[sec] = counts.get(sec, 0) + 1
        crowded = {sec: cnt for sec, cnt in counts.items() if cnt >= SECTOR_CROWD_THRESHOLD}
        for c in items:
            if c["sector"] in crowded:
                c["crowd_warn"] = True
        return crowded

    long_crowded = apply_sector_guard(long_cands)
    short_crowded = apply_sector_guard(short_cands)

    long_cands.sort(key=lambda x: (-x["tf_count"], x["t"]))
    short_cands.sort(key=lambda x: (-x["tf_count"], x["t"]))

    return long_cands, short_cands, long_crowded, short_crowded, scanned


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = BOT_NAME
    if os.environ.get("DRY_RUN"):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if "PASTE_YOUR" in WEBHOOK_URL:
        raise RuntimeError("Paste your Swing Levels Discord Webhook URL into WEBHOOK_URL at the top of swing_levels.py!")
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def build_stock_embed(c, is_bull):
    side_emoji = "🟢 LONG" if is_bull else "🔴 SHORT"
    color_hex = 0x2ECC71 if is_bull else 0xE74C3C
    mcap_str = format_mcap(c["mcap"])
    badge = f"🔥 {c['tfs']}" if c["tf_count"] >= 2 else "⭐ Daily A+"
    ind = c["ind"]
    missing = []

    if ind["atr"] is not None:
        atr_txt = f"${ind['atr']:.2f} ({(ind['atr'] / c['price']) * 100:.1f}%)"
    else:
        atr_txt = "N/A"
        missing.append("ATR")

    rsi_txt = f"{ind['rsi']:.1f}" if ind["rsi"] is not None else "N/A"
    if ind["rsi"] is None:
        missing.append("RSI")

    cci_txt = f"{ind['cci']:.0f}" if ind["cci"] is not None else "N/A"
    if ind["cci"] is None:
        missing.append("CCI")

    if ind["above_150"] is True:
        sma_txt = f"Above 150SMA (${ind['sma150']:.2f}) ✅"
    elif ind["above_150"] is False:
        sma_txt = f"Below 150SMA (${ind['sma150']:.2f}) ❌"
    else:
        sma_txt = "150SMA N/A ⚠️"
        missing.append("150SMA")

    if is_bull:
        risk = max(c["trig"] - c["stop"], 0.01)
        tp1 = c["trig"] + 1.5 * risk
        tp2 = c["trig"] + 2.5 * risk
        level_line = f"Support: `${c['level']:.2f}`  |  Trig > `${c['trig']:.2f}`  |  Stop < `${c['stop']:.2f}`  |  Risk `${risk:.2f}`"
        target_line = f"TP1 (1.5R): `${tp1:.2f}`  |  TP2 (2.5R): `${tp2:.2f}`"
        tip_he = "כניסה אך ורק בפריצת הטריגר מעל נר הדחייה — מימוש חלקי ב-TP1 והעברת סטופ לכניסה."
    else:
        risk = max(c["stop"] - c["trig"], 0.01)
        tp1 = max(c["trig"] - 1.5 * risk, 0.01)
        tp2 = max(c["trig"] - 2.5 * risk, 0.01)
        level_line = f"Resist: `${c['level']:.2f}`  |  Trig < `${c['trig']:.2f}`  |  Stop > `${c['stop']:.2f}`  |  Risk `${risk:.2f}`"
        target_line = f"TP1 (1.5R): `${tp1:.2f}`  |  TP2 (2.5R): `${tp2:.2f}`"
        tip_he = "כניסה אך ורק בשבירת הטריגר מתחת לנר הדחייה — כיסוי חלקי ב-TP1 והורדת סטופ לכניסה."

    lines = [
        f"Price: `${c['price']:.2f}`  •  Sector: `{c['sector']}`",
        f"**{level_line}**",
        f"🎯 **{target_line}**",
        f"📊 `ATR(14): {atr_txt}`  •  `RSI(14): {rsi_txt}`  •  `CCI(20): {cci_txt}`  •  `{sma_txt}`",
        f"💡 {tip_he}",
    ]

    if c["crowd_warn"]:
        sec_he = SECTOR_HE.get(c["sector"], c["sector"])
        lines.append(f"⚠️ **אזהרת עומס סקטוריאלי ({sec_he}):** מניות רבות מהסקטור יושבות יחד על הרמה — סיכון שבירה גבוה.")

    if missing or c["mcap"] is None:
        warn_items = ([] if c["mcap"] is not None else ["MCap"]) + missing
        lines.append(f"⚠️ **לבדיקה ידנית — חסר נתון:** `{', '.join(warn_items)}`")

    return {
        "title": f"{side_emoji}  |  {c['t']}  ({mcap_str})  —  {badge}",
        "description": NL.join(lines),
        "color": color_hex,
    }


def send_group(emoji, title, items, is_bull):
    divider = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    if not items:
        post({"content": f"{divider}{NL}{emoji} **{title} (0)** — אין מועמדות שעמדו בתנאי האיכות והדחייה היום."})
        return

    tv_list = f"```{','.join(c['t'] for c in items)}```"
    post({"content": f"{divider}{NL}{emoji} **{title} ({len(items)})**{NL}{tv_list}"})

    batch = []
    for c in items:
        batch.append(build_stock_embed(c, is_bull))
        if len(batch) == 5:
            post({"embeds": batch})
            batch = []
            time.sleep(0.8)
    if batch:
        post({"embeds": batch})


def main():
    long_cands, short_cands, long_crowded, short_crowded, scanned = scan()
    now = dt.datetime.now(TZ)

    summary_lines = [
        f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
        f"🔍 **נסרקו:** `{scanned}` מניות  |  **עברו סינון ($4B+):** `{len(long_cands) + len(short_cands)}`",
        f"🟢 **LONG (תמיכות):** `{len(long_cands)}`   |   🔴 **SHORT (התנגדויות):** `{len(short_cands)}`",
        "🛡️ **הגנות פעילות:** קונפלואנס `D+W+M` / `A+` · חובת נר דחייה · טריגר פריצה · סינון `$4B+`",
    ]
    if long_crowded:
        warn_secs = ", ".join(f"{SECTOR_HE.get(s, s)} ({cnt})" for s, cnt in long_crowded.items())
        summary_lines.append(f"⚠️ **עומס תמיכות סקטוריאלי (זהירות משבירה):** {warn_secs}")
    if short_crowded:
        warn_secs = ", ".join(f"{SECTOR_HE.get(s, s)} ({cnt})" for s, cnt in short_crowded.items())
        summary_lines.append(f"⚠️ **עומס התנגדויות סקטוריאלי:** {warn_secs}")

    post({"embeds": [{
        "title": "🎯 Swing Level Scanner (Unbroken Levels • Pro $4B+)",
        "description": NL.join(summary_lines),
        "color": 0x3498DB,
        "footer": {"text": "Strat Ninja • Clean Cards & Sector Guard"},
    }]})

    send_group("🟢", "LONG — Unbroken Support Levels", long_cands, is_bull=True)
    send_group("🔴", "SHORT — Unbroken Resistance Levels", short_cands, is_bull=False)


if __name__ == "__main__":
    main()
