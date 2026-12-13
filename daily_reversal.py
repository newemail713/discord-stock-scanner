#!/usr/bin/env python3
"""Strat Daily Reversal (LONG ONLY • PRO FILTERED) -> Clean Discord Embed Cards.

Finds high-probability bullish outside reversals (2D -> 3):
1. Took out yesterday's LOW first, then reversed and broke yesterday's HIGH.
2. Verified intraday (15m) that the daily LOW occurred BEFORE the daily HIGH.
3. Trend & Momentum filters: Above 50 EMA, Weekly/Monthly FTFC Green, Strong Close, High Volume.
4. Market Cap >= $4B (with manual review fallback if Yahoo fails to fetch).
5. Clean, isolated LTR/RTL Discord Embed Cards per stock (zero text collision).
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
NL = chr(10)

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


# ---- data & helpers ---------------------------------------------------------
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


def calc_indicators(df):
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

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
    high_20d = float(high.iloc[-21:-1].max()) if len(df) >= 21 else None

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
        "sma150": sma150 if (sma150 is not None and pd.notna(sma150)) else None,
        "high_20d": high_20d if (high_20d is not None and pd.notna(high_20d)) else None,
    }


def build_clean_tp_lines(price, high, low, ind):
    """Builds separate LTR numeric lines and a clean RTL Hebrew guidance line."""
    risk = high - low
    if risk <= 0:
        return "Trig / Stop N/A", "Targets N/A", "חסרים נתוני טווח לחישוב יעדים."

    tp1_r = high + (1.0 * risk)
    tp2_r = high + (2.0 * risk)
    atr = ind.get("atr")
    rsi = ind.get("rsi")
    cci = ind.get("cci")
    high_20d = ind.get("high_20d")

    level_line = f"Trig > `${high:.2f}`   |   Stop < `${low:.2f}`   |   Risk `${risk:.2f}`"
    target_line = f"TP1 (1R): `${tp1_r:.2f}`   |   TP2 (2R): `${tp2_r:.2f}`"

    tips = []
    if atr and atr > 0:
        risk_in_atr = risk / atr
        tp_atr = high + atr
        target_line += f"   |   +1 ATR: `${tp_atr:.2f}`"
        if risk_in_atr >= 1.5:
            tips.append("נר חוץ רחב מאוד — מומלץ לממש 50% כבר ב-TP1 ולהעביר סטופ לכניסה.")
        else:
            tips.append("טווח נר מאוזן — מימוש מדורג ב-TP1 ו-TP2.")
    else:
        tips.append("מימוש מדורג ב-TP1 ו-TP2.")

    if high_20d and high_20d > high:
        dist_to_res = high_20d - high
        target_line += f"   |   20D High: `${high_20d:.2f}`"
        if dist_to_res < risk:
            tips.append("שים לב להתנגדות קרובה בשיא 20 יום — שקול מימוש חלקי לפני הפריצה.")

    if rsi is not None and rsi >= 68:
        tips.append("RSI גבוה — עדיפות למימוש מהיר ב-TP1.")
    elif cci is not None and cci >= 100:
        tips.append("מומנטום חזק ב-CCI תומך בהשארת חלק לרצה.")

    return level_line, target_line, " ".join(tips)


def is_ftfc_green(df):
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    return (d.Close > d.Open) and (w.Close > w.Open) and (m.Close > m.Open)


# ---- scan -------------------------------------------------------------------
def scan():
    daily = download(TICKERS, "1d", "1y")
    cands, scanned = [], 0

    for t in TICKERS:
        df = get(daily, yahoo(t))
        if df is None or len(df) < EMA_PERIOD + 5:
            continue
        scanned += 1
        cur, prev = df.iloc[-1], df.iloc[-2]

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE):
            continue

        if not (cur.Low < prev.Low and cur.High > prev.High and cur.Close > cur.Open):
            continue

        avg_vol = df.Volume.iloc[-21:-1].mean()
        if cur.Volume < VOL_MULT * avg_vol:
            continue

        ema50 = float(df.Close.ewm(span=EMA_PERIOD, adjust=False).mean().iloc[-1])
        if cur.Close <= ema50:
            continue

        if not is_ftfc_green(df):
            continue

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


def build_stock_embed(c):
    """Builds a clean Discord Embed per stock so LTR numbers & RTL Hebrew never collide."""
    status_txt = "Closed ✅" if c["final"] else "Intraday ⏳"
    mcap_str = format_mcap(c["mcap"])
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

    if ind["sma150"] is not None:
        sma_txt = f"Above 150SMA (${ind['sma150']:.2f}) ✅" if c["price"] > ind["sma150"] else f"Below 150SMA (${ind['sma150']:.2f}) ❌"
    else:
        sma_txt = "150SMA N/A ⚠️"
        missing.append("150SMA")

    level_line, target_line, tip_he = build_clean_tp_lines(c["price"], c["high"], c["low"], ind)

    lines = [
        f"Price: `${c['price']:.2f}` (`{c['pct']:+.2f}%` vs Y-Hi)  •  Vol: `{c['vol_ratio']:.1f}x`  •  {status_txt}",
        f"**{level_line}**",
        f"🎯 **{target_line}**",
        f"📊 `ATR(14): {atr_txt}`  •  `RSI(14): {rsi_txt}`  •  `CCI(20): {cci_txt}`  •  `{sma_txt}`",
        f"💡 {tip_he}",
    ]

    if missing or c["mcap"] is None:
        warn_items = ([] if c["mcap"] is not None else ["MCap"]) + missing
        lines.append(f"⚠️ **לבדיקה ידנית — חסר נתון:** `{', '.join(warn_items)}`")

    return {
        "title": f"🟢 LONG  |  {c['t']}  ({mcap_str})  —  2D → 3 Outside Reversal",
        "description": NL.join(lines),
        "color": 0x2ECC71,
    }


def main():
    cands, scanned = scan()
    now = dt.datetime.now(TZ)

    if not cands:
        embed = {
            "title": "🔄 Strat Daily Reversal — LONG ONLY (0)",
            "description": NL.join([
                f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
                f"🔍 **נסרקו:** `{scanned}` מניות  |  **התאמות:** `0`",
                "🛡️ אין מניות שעמדו בכל תנאי ההיפוך היום (`2D→3` · `15m Low First` · `>50 EMA` · `FTFC Green` · `MCap ≥$4B`).",
            ]),
            "color": 0x808080,
            "footer": {"text": "Strat Ninja • Daily Reversal Pro (Long Only)"},
        }
        post({"embeds": [embed]})
        return

    embed = {
        "title": f"🔄 Strat Daily Reversal — LONG ONLY ({len(cands)})",
        "description": NL.join([
            f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
            f"🔍 **נסרקו:** `{scanned}` מניות  |  **עברו סינון:** `{len(cands)}`",
            "📐 **סינון:** `2D→3` · `15m Low First` · `>50 EMA` · `FTFC Green` · `Vol ≥1.2x` · `MCap ≥$4B`",
        ]),
        "color": 0x2ECC71,
        "footer": {"text": "Strat Ninja • Clean Cards (Long Only)"},
    }
    post({"embeds": [embed]})

    tickers_str = ",".join(c["t"] for c in cands)
    post({"content": f"📋 **TradingView Watchlist ({len(cands)}):**{NL}```{tickers_str}```"})

    embeds_batch = []
    for c in cands:
        embeds_batch.append(build_stock_embed(c))
        if len(embeds_batch) == 5:
            post({"embeds": embeds_batch})
            embeds_batch = []
            time.sleep(0.8)

    if embeds_batch:
        post({"embeds": embeds_batch})


if __name__ == "__main__":
    main()
