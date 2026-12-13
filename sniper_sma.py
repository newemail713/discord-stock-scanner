#!/usr/bin/env python3
"""SniperSMA - SMA 50/100/150/200 Compression Scanner -> Clean Discord Embed Cards.

Features:
- Detects tight 4-SMA clusters (50 / 100 / 150 / 200) within MAX_SPREAD_PCT <= 2.0%.
- Categorizes into BREAKOUT, INSIDE (provides BOTH Long & Short triggers!), BULL, and BEAR.
- Filters Market Cap >= $4B (with manual check fallback if lookup fails).
- Clean, isolated Discord Embed cards per stock (zero Hebrew-English text collision, clear spacing).
- Removed noisy/contradictory sector analysis box.
- Safe NL = chr(10) string handling.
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1570178157703598090/mgw5DenTeirkt7exZwc-7QqjJ_BuO8MWXxmaWXnn_0NjirpLCHE86X7rsCrg3wwY9NOT"
BOT_NAME = "SniperSMA"
SMA_LENGTHS = (50, 100, 150, 200)
MAX_SPREAD_PCT = 2.0        # (highest SMA - lowest SMA) / lowest SMA, in % (<=)
MAX_DIST_PCT = 3.0          # max % distance of price from cluster edge
VOL_MULT = 1.2              # volume >= 1.2x 20-day avg for fresh breakout detection
MIN_MCAP = 4_000_000_000    # $4B minimum market cap
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

SECTIONS = [
    ("BREAKOUT", "🔥", "פריצה טרייה מעל הקלאסטר + ווליום", 0x2ECC71),
    ("INSIDE", "🎯", "מחיר בתוך הקלאסטר (מוכן לפריצה לשני הכיוונים)", 0xF1C40F),
    ("BULL", "📈", "קלאסטר = תמיכה מרובה (לונג)", 0x27AE60),
    ("BEAR", "📉", "קלאסטר = התנגדות מרובה (שורט)", 0xE74C3C),
]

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


def calc_technicals(df):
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

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
    }


# ---- scan -------------------------------------------------------------------
def scan():
    data = download(TICKERS, "1d", "2y")
    found = {"BREAKOUT": [], "INSIDE": [], "BULL": [], "BEAR": []}
    meta = {}
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < max(SMA_LENGTHS) + 5:
            continue
        scanned += 1
        close = df.Close
        smas = [float(close.iloc[-n:].mean()) for n in SMA_LENGTHS]
        prev_sma50 = float(close.iloc[-(50 + 5):-5].mean())
        sma50_rising = smas[0] > prev_sma50

        cur, prev = df.iloc[-1], df.iloc[-2]
        price = float(cur.Close)
        prev_close = float(prev.Close)
        avg_vol = float(df.Volume.iloc[-21:-1].mean())
        vol_ratio = float(cur.Volume) / avg_vol if avg_vol > 0 else 0.0

        lo, hi = min(smas), max(smas)
        spread_pct = (hi - lo) / lo * 100
        if spread_pct > MAX_SPREAD_PCT:
            continue

        if price > hi:
            dist_pct = (price - hi) / hi * 100
            if dist_pct > MAX_DIST_PCT:
                continue
            is_fresh_bo = (prev_close <= hi) and (vol_ratio >= VOL_MULT) and (cur.Close > cur.Open)
            kind = "BREAKOUT" if is_fresh_bo else "BULL"
        elif price < lo:
            dist_pct = (lo - price) / lo * 100
            if dist_pct > MAX_DIST_PCT:
                continue
            kind = "BEAR"
        else:
            dist_pct = 0.0
            kind = "INSIDE"

        found[kind].append(t)
        ind = calc_technicals(df)
        meta[t] = {
            "price": price,
            "spread": spread_pct,
            "dist": dist_pct,
            "vol": vol_ratio,
            "rising": sma50_rising,
            "hi": hi,
            "lo": lo,
            "trig_hi": float(cur.High),
            "trig_lo": float(cur.Low),
            "ind": ind,
            "mcap": None,
        }

    # Filter matched candidates by Market Cap >= $4B (keep if None for manual check)
    all_matched = [t for ts in found.values() for t in ts]
    allowed = set()
    for t in all_matched:
        mcap = get_market_cap(t)
        if mcap is not None and mcap < MIN_MCAP:
            continue
        meta[t]["mcap"] = mcap
        allowed.add(t)

    for k in found:
        found[k] = [t for t in found[k] if t in allowed]
        found[k].sort(key=lambda t: meta[t]["spread"])

    return found, meta, scanned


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


def build_stock_embed(t, kind, m, color_hex):
    """Clean, isolated LTR/RTL Discord Embed card per stock (zero text collision)."""
    slope = "↗️ Rising 50SMA" if m["rising"] else "↘️ Falling 50SMA"
    mcap_str = format_mcap(m["mcap"])
    ind = m["ind"]
    missing = []

    if ind["atr"] is not None:
        atr_txt = f"${ind['atr']:.2f} ({(ind['atr'] / m['price']) * 100:.1f}%)"
    else:
        atr_txt = "N/A"
        missing.append("ATR")

    rsi_txt = f"{ind['rsi']:.1f}" if ind["rsi"] is not None else "N/A"
    if ind["rsi"] is None:
        missing.append("RSI")

    cci_txt = f"{ind['cci']:.0f}" if ind["cci"] is not None else "N/A"
    if ind["cci"] is None:
        missing.append("CCI")

    lines = [
        f"Price: `${m['price']:.2f}`  •  Cluster: `${m['lo']:.2f} - ${m['hi']:.2f}` (`{slope}`)",
        f"`Spread: {m['spread']:.2f}%`  •  `Dist: {m['dist']:.2f}%`  •  `Vol: {m['vol']:.1f}x`",
    ]

    if kind == "INSIDE":
        # Inside the cluster: show BOTH Long breakout trigger & Short breakdown trigger!
        risk_l = max(m["trig_hi"] - m["lo"], 0.01)
        tp_l = m["trig_hi"] + 2.0 * risk_l
        risk_s = max(m["hi"] - m["trig_lo"], 0.01)
        tp_s = max(m["trig_lo"] - 2.0 * risk_s, 0.01)
        lines.append(f"🟢 **LONG:** Trig > `${m['trig_hi']:.2f}`  |  Stop < `${m['lo']:.2f}`  |  TP (2R): `${tp_l:.2f}`")
        lines.append(f"🔴 **SHORT:** Trig < `${m['trig_lo']:.2f}`  |  Stop > `${m['hi']:.2f}`  |  TP (2R): `${tp_s:.2f}`")
        tip_he = "המחיר דחוס בתוך 4 הממוצעים — כניסה אך ורק בפריצת הטריגר לכיוון הפריצה עם ווליום."
    elif kind in ("BREAKOUT", "BULL"):
        risk = max(m["trig_hi"] - m["lo"], 0.01)
        tp1 = m["trig_hi"] + 1.5 * risk
        tp2 = m["trig_hi"] + 2.5 * risk
        lines.append(f"🟢 **LONG:** Trig > `${m['trig_hi']:.2f}`  |  Stop < `${m['lo']:.2f}`  |  Risk `${risk:.2f}`")
        lines.append(f"🎯 **Targets:** TP1 (1.5R): `${tp1:.2f}`  |  TP2 (2.5R): `${tp2:.2f}`")
        tip_he = "קלאסטר 4 הממוצעים משמש כרצפת תמיכה — מימוש חלקי ב-TP1 והעברת סטופ לכניסה."
    else:
        risk = max(m["hi"] - m["trig_lo"], 0.01)
        tp1 = max(m["trig_lo"] - 1.5 * risk, 0.01)
        tp2 = max(m["trig_lo"] - 2.5 * risk, 0.01)
        lines.append(f"🔴 **SHORT:** Trig < `${m['trig_lo']:.2f}`  |  Stop > `${m['hi']:.2f}`  |  Risk `${risk:.2f}`")
        lines.append(f"🎯 **Targets:** TP1 (1.5R): `${tp1:.2f}`  |  TP2 (2.5R): `${tp2:.2f}`")
        tip_he = "קלאסטר 4 הממוצעים משמש כתקרת התנגדות — כיסוי חלקי ב-TP1 והורדת סטופ לכניסה."

    lines.append(f"📊 `ATR(14): {atr_txt}`  •  `RSI(14): {rsi_txt}`  •  `CCI(20): {cci_txt}`")
    lines.append(f"💡 {tip_he}")

    if missing or m["mcap"] is None:
        warn_items = ([] if m["mcap"] is not None else ["MCap"]) + missing
        lines.append(f"⚠️ **לבדיקה ידנית — חסר נתון:** `{', '.join(warn_items)}`")

    return {
        "title": f"{t}  ({mcap_str})  —  {kind}",
        "description": NL.join(lines),
        "color": color_hex,
    }


def main():
    found, meta, scanned = scan()
    total = sum(len(v) for v in found.values())
    now = dt.datetime.now(TZ)

    summary_lines = [
        f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
        f"🔍 **נסרקו:** `{scanned}` מניות  |  **צמודות לכיווץ ($4B+):** `{total}`",
        f"📐 **תנאים:** `SMA 50/100/150/200` · `Spread ≤ {MAX_SPREAD_PCT:.1f}%` · `Dist ≤ {MAX_DIST_PCT:.1f}%` · `MCap ≥ $4B`",
    ]
    if not total:
        summary_lines.append("🛡️ אין כרגע מניות בכיווץ בטווח המרחק המוגדר.")

    post({"embeds": [{
        "title": "🗜️ SniperSMA — 50 / 100 / 150 / 200 (Pro $4B+)",
        "description": NL.join(summary_lines),
        "color": 0xF1C40F,
        "footer": {"text": "Strat Ninja • Clean Cards (No Sector Noise)"},
    }]})

    if not total:
        return

    divider = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    for kind, emoji, note, color_hex in SECTIONS:
        ts = found[kind]
        if not ts:
            continue

        # Clear section header + copy-paste TradingView ticker block
        tv_block = f"```{','.join(ts)}```"
        post({"content": f"{divider}{NL}{emoji} **{kind} ({len(ts)})**  |  {note}{NL}{tv_block}"})

        # Send clean Embed cards in batches of 5 (keeps each card isolated & readable)
        embeds_batch = []
        for t in ts:
            embeds_batch.append(build_stock_embed(t, kind, meta[t], color_hex))
            if len(embeds_batch) == 5:
                post({"embeds": embeds_batch})
                embeds_batch = []
                time.sleep(0.8)

        if embeds_batch:
            post({"embeds": embeds_batch})


if __name__ == "__main__":
    main()
