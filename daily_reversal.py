#!/usr/bin/env python3
"""Strat Daily Reversal (LONG ONLY • PRO FILTERED) -> Discord webhook.

Finds high-probability bullish outside reversals (2D -> 3):
1. Took out yesterday's LOW first, then reversed and broke yesterday's HIGH.
2. Verified intraday (15m) that the daily LOW occurred BEFORE the daily HIGH.
3. Trend & Momentum filters: Above 50 EMA, Weekly/Monthly FTFC Green, Strong Close, High Volume.
4. Market Cap >= $4B (with manual review fallback if Yahoo fails to fetch).
5. Full trade management card: Trigger, Stop, ATR(14), RSI(14), CCI(20), 150 SMA, and Dynamic TP Guidance.

pip install yfinance pandas requests tzdata
1. python daily_reversal.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python daily_reversal.py
"""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570177602956697650/AM1fTJP8LAtmdr9fMeHpEfr0l3DU_kZKgcFbhdkA-f9c62xB0DBEv2sS6fR1bFmM981_"
BOT_NAME = "DAILY_REVERSAL"
MIN_PRICE, MAX_PRICE = 2, 2000
MIN_MCAP = 4_000_000_000   # $4B minimum market cap
REQUIRE_LOW_FIRST = True   # the day's low must come before its high (true 2D -> 3 reversal)
VOL_MULT = 1.2             # volume >= 1.2x 20-day average
EMA_PERIOD = 50            # trend filter: 50-day Exponential Moving Average
SMA_LONG_PERIOD = 150      # macro trend reference: 150-day Simple Moving Average
CLOSE_STRENGTH = 0.65      # close must be in top 35% of the daily candle range

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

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
"YUM", "Z", "ZBH", "ZBRA", "ZG", "ZION", "ZM", "ZS", "ZTS", "ZWS"
]


# ---- data & helpers ---------------------------------------------------------
def yahoo(t):
    """Yahoo writes class shares with a dash (BRK-B); TradingView with a dot (BRK.B)."""
    return t.replace(".", "-")


def download(tickers, interval, period, chunk=100):
    """Downloads in chunks so Yahoo doesn't throttle one huge request."""
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")
        frames.append(yf.download(part, period=period, interval=interval, group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def get(data, sym):
    """One ticker's OHLCV table, or None if Yahoo returned nothing for it."""
    try:
        return data[sym].dropna()
    except KeyError:
        return None


def get_market_cap(ticker):
    """Fetches market cap for a single passing ticker. Returns float or None on failure."""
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
        return "⚠️ לבדיקה ידנית"
    if mcap >= 1e12:
        return f"${mcap / 1e12:.2f}T"
    return f"${mcap / 1e9:.1f}B"


def calc_indicators(df):
    """Computes ATR(14), RSI(14), CCI(20), 150 SMA, and 20-day High."""
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # ATR(14)
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs()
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
    mad = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad.replace(0, float("nan")))).iloc[-1])

    # 150 SMA
    sma150 = float(close.rolling(SMA_LONG_PERIOD).mean().iloc[-1]) if len(df) >= SMA_LONG_PERIOD else None

    # 20-day prior structure high (excluding today)
    high_20d = float(high.iloc[-21:-1].max()) if len(df) >= 21 else None

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
        "sma150": sma150 if (sma150 is not None and pd.notna(sma150)) else None,
        "high_20d": high_20d if (high_20d is not None and pd.notna(high_20d)) else None,
    }


def build_tp_guidance(price, high, low, ind):
    """Dynamic Take-Profit guidance tailored for wide-range Outside Bar (2D -> 3) reversals."""
    risk = high - low
    if risk <= 0:
        return "⚠️ חסרים נתוני טווח לחישוב יעדים"

    tp1_r = high + (1.0 * risk)
    tp2_r = high + (2.0 * risk)
    notes = []

    atr = ind.get("atr")
    rsi = ind.get("rsi")
    cci = ind.get("cci")
    high_20d = ind.get("high_20d")

    # Outside bars already consumed significant daily range; check Risk vs ATR
    if atr and atr > 0:
        risk_in_atr = risk / atr
        if risk_in_atr >= 1.5:
            notes.append(f"נר חוץ רחב ({risk_in_atr:.1f}x ATR) — מומלץ לממש 50% כבר ב-`1R` (`${tp1_r:.2f}`) ולהעביר סטופ לכניסה")
        else:
            tp_atr = high + atr
            notes.append(f"יעד תנודתיות יומי (`+1 ATR`): `${tp_atr:.2f}` | יעדי `R`: `${tp1_r:.2f}` (1R) -> `${tp2_r:.2f}` (2R)")
    else:
        notes.append(f"יעדי `R`: `${tp1_r:.2f}` (1R) -> `${tp2_r:.2f}` (2R)")

    # Structural resistance check (20-day High)
    if high_20d and high_20d > high:
        dist_to_res = high_20d - high
        if dist_to_res < risk:
            notes.append(f"התנגדות שיא 20 יום קרובה ב-`${high_20d:.2f}` (מימוש חלקי לפני פריצה)")

    # Momentum check (RSI / CCI)
    if rsi is not None and rsi >= 68:
        notes.append(f"RSI מתוח (`{rsi:.0f}`) — עדיפות למימוש מהיר ב-1R")
    elif cci is not None and cci >= 100:
        notes.append(f"מומנטום CCI חזק (`{cci:.0f}`) — תומך בהשארת חלק לרצה")

    return " · ".join(notes)


def is_ftfc_green(df):
    """True if Day, Week and Month candles are all green (Close > Open)."""
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    return (d.Close > d.Open) and (w.Close > w.Open) and (m.Close > m.Open)


# ---- scan -------------------------------------------------------------------
def scan():
    daily = download(TICKERS, "1d", "1y")
    cands, scanned = [], 0

    # Step 1 (daily bars): outside bar (3) + trend + volume + close strength
    for t in TICKERS:
        df = get(daily, yahoo(t))
        if df is None or len(df) < EMA_PERIOD + 5:
            continue
        scanned += 1
        cur, prev = df.iloc[-1], df.iloc[-2]

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE):
            continue

        # Must be an outside bar (took out yesterday's low AND high) and closed green
        if not (cur.Low < prev.Low and cur.High > prev.High and cur.Close > cur.Open):
            continue

        # Filter 1: Volume >= 1.2x 20-day average
        avg_vol = df.Volume.iloc[-21:-1].mean()
        if cur.Volume < VOL_MULT * avg_vol:
            continue

        # Filter 2: Above 50 EMA
        ema50 = float(df.Close.ewm(span=EMA_PERIOD, adjust=False).mean().iloc[-1])
        if cur.Close <= ema50:
            continue

        # Filter 3: Full Time Frame Continuity (Day, Week, Month all green)
        if not is_ftfc_green(df):
            continue

        # Filter 4: Strong close in top 35% of daily range
        rng = float(cur.High - cur.Low)
        close_pos = float((cur.Close - cur.Low) / rng) if rng > 0 else 0.0
        if close_pos < CLOSE_STRENGTH:
            continue

        ind = calc_indicators(df)

        cands.append({
            "t": t,
            "price": float(cur.Close),
            "high": float(cur.High),
            "low": float(cur.Low),
            "risk": rng,
            "range_pct": float((rng / cur.Low) * 100),
            "pct": float((cur.Close / prev.High - 1) * 100),
            "vol_ratio": float(cur.Volume / avg_vol) if avg_vol > 0 else 0.0,
            "ind": ind,
            "final": False,
            "low_first": None,
            "mcap": None,
        })

    # Step 2 (15-minute bars, candidates only): was the low set BEFORE the high?
    if cands:
        intra = download([c["t"] for c in cands], "15m", "5d")
        for c in cands:
            idf = get(intra, yahoo(c["t"]))
            if idf is None or idf.empty:
                continue
            c["final"] = bool(idf.index[-1].time() >= dt.time(15, 45))
            day = idf[idf.index.date == idf.index[-1].date()]
            c["low_first"] = bool(day.Low.idxmin() < day.High.idxmax())

    if REQUIRE_LOW_FIRST:
        cands = [c for c in cands if c["low_first"] is not False]

    # Step 3: Filter by Market Cap >= $4B (keep if None so user can manually check)
    filtered_cands = []
    for c in cands:
        mcap = get_market_cap(c["t"])
        if mcap is not None and mcap < MIN_MCAP:
            continue
        c["mcap"] = mcap
        filtered_cands.append(c)

    filtered_cands.sort(key=lambda c: c["pct"], reverse=True)
    return filtered_cands, scanned


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = BOT_NAME
    if os.environ.get("DRY_RUN"):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def format_card(c):
    status = "✅ סגור" if c["final"] else "⏳ תוך-יומי"
    ind = c["ind"]
    missing = []

    atr_str = f"${ind['atr']:.2f} ({(ind['atr'] / c['price']) * 100:.1f}%)" if ind["atr"] else "N/A"
    if not ind["atr"]:
        missing.append("ATR")

    rsi_str = f"{ind['rsi']:.1f}" if ind["rsi"] is not None else "N/A"
    if ind["rsi"] is None:
        missing.append("RSI")

    cci_str = f"{ind['cci']:.0f}" if ind["cci"] is not None else "N/A"
    if ind["cci"] is None:
        missing.append("CCI")

    if ind["sma150"] is not None:
        rel = "מעל 🟢" if c["price"] > ind["sma150"] else "מתחת 🔴"
        sma150_str = f"{rel} (`${ind['sma150']:.2f}`)"
    else:
        sma150_str = "N/A"
        missing.append("150 SMA")

    tp_text = build_tp_guidance(c["price"], c["high"], c["low"], ind)
    warn_line = f"
⚠️ **לבדיקה ידנית:** חסר {', '.join(missing)}" if missing else ""

    return (
        f"🟢 **{c['t']}** (`${c['price']:.2f}` | {c['pct']:+.2f}% vs Y-Hi) · {status} · שווי שוק: **{format_mcap(c['mcap'])}**
"
        f"• **סטופ וטריגר:** Trig `>{c['high']:.2f}` | Stop `<{c['low']:.2f}` (סיכון: `${c['risk']:.2f}` / `{c['range_pct']:.1f}%` | נפח `{c['vol_ratio']:.1f}x`)
"
        f"• **אינדיקטורים:** ATR(14): `{atr_str}` | RSI(14): `{rsi_str}` | CCI(20): `{cci_str}` | 150 SMA: {sma150_str}
"
        f"• **ניהול ומימוש רווחים:** {tp_text}{warn_line}"
    )


def send_chunked_cards(cands):
    """Sends stock cards in safe batches under Discord's 2000-character limit."""
    batch = []
    cur_len = 0
    for c in cands:
        card = format_card(c)
        if cur_len + len(card) + 2 > 1850 and batch:
            post({"content": "

".join(batch)})
            batch = [card]
            cur_len = len(card)
        else:
            batch.append(card)
            cur_len += len(card) + 2
    if batch:
        post({"content": "

".join(batch)})


def main():
    cands, scanned = scan()
    now = dt.datetime.now(TZ)

    if not cands:
        embed = {
            "title": "🔄 Strat Daily Reversal — LONG ONLY (Filtered)",
            "description": (
                f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M}
"
                f"Scanned: **{scanned}** | Matches: **0**
"
                f"אין מניות שעמדו בכל תנאי הסינון היום (2D→3, 15m Low First, >50 EMA, FTFC Green, Vol ≥1.2x, Top 35% Close, MCap ≥$4B)."
            ),
            "color": 0x808080,
            "footer": {"text": "Strat Ninja • Daily Reversal Pro (Long)"},
        }
        post({"embeds": [embed]})
        return

    embed = {
        "title": f"🔄 Strat Daily Reversal — LONG ONLY ({len(cands)})",
        "description": (
            f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M} | נסרקו: **{scanned}** מניות
"
            f"סינון: `2D→3` · `15m Low First` · `>50 EMA` · `FTFC Green` · `Vol ≥1.2x` · `Top 35% Close` · `MCap ≥$4B`"
        ),
        "color": 0x2ECC71,
        "footer": {"text": "✅ נר סגור | ⏳ תוך-יומי • Strat Ninja"},
    }
    post({"embeds": [embed]})

    # TradingView copy-paste watchlist block
    tickers_str = ",".join(c["t"] for c in cands)
    post({"content": f"📋 **TradingView Watchlist ({len(cands)}):**
```{tickers_str}```"})

    # Detailed trade management cards
    send_chunked_cards(cands)


if __name__ == "__main__":
    main()
