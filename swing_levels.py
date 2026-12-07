#!/usr/bin/env python3
"""Swing High & Lows Bot (Pro Filtered) - unbroken swing levels -> Discord webhook.

For each timeframe (Daily / Weekly / Monthly) the script finds the most recent
confirmed AND unbroken swing high and swing low (a pivot with SWING_BARS
lower/higher bars on each side, never closed beyond since formation).
Separates LONG (Support / Low) from SHORT (Resistance / High), ranks A+ setups
(with SMA200 trend + active price reaction), and sends Confluence & TF lists.

pip install yfinance pandas requests tzdata
1. Paste your webhook URL into WEBHOOK_URL below (keep it secret).
2. python swing_levels.py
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
MIN_PRICE, MAX_PRICE = 2, 2000
PROXIMITY_PCT = 0.5                                         # price within +/-0.5% of the level
SWING_BARS = {"Daily": 3, "Weekly": 3, "Monthly": 2}        # bars on each side of a pivot
RESAMPLE = {"Daily": None, "Weekly": "W-FRI", "Monthly": "MS"}
MIN_SAME_SIGNAL = 2    # sector read-out needs this many stocks with the same signal
MIN_SECTOR_SIZE = 5    # ...and this many stocks in the sector to judge its trend
TREND_UP_PCT, TREND_DOWN_PCT = 60, 40   # % of sector above its SMA200 -> up / down
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors_cache.json")
try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:  # Windows without tzdata -> use the PC clock
    TZ = None

SECTOR_HE = {
    "Basic Materials": "חומרים", "Communication Services": "טלקומוניקציה",
    "Consumer Cyclical": "צריכה מחזורית", "Consumer Defensive": "צריכה בסיסית",
    "Energy": "אנרגיה", "Financial Services": "שירותים פיננסים", "Healthcare": "בריאות",
    "Industrials": "תעשייה", "Real Estate": 'נדל"ן', "Technology": "טכנולוגיה",
    "Utilities": "תשתיות", "Unknown": "לא ידוע",
}
TF_HE = {"Daily": "יומית", "Weekly": "שבועית", "Monthly": "חודשית"}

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


# ---- data -------------------------------------------------------------------
def yahoo(t):
    """Yahoo writes class shares with a dash (BRK-B); TradingView with a dot (BRK.B)."""
    return t.replace(".", "-")


def download(tickers, interval, period, chunk=100):
    """Downloads in chunks so Yahoo doesn't throttle one huge request."""
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")  # keeps the multi-ticker column layout
        frames.append(yf.download(part, period=period, interval=interval, group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def get(data, sym):
    """One ticker's OHLCV table, or None if Yahoo returned nothing for it."""
    try:
        return data[sym].dropna()
    except KeyError:
        return None


def load_sectors(tickers):
    """Sector per ticker from Yahoo, cached in sectors_cache.json."""
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    missing = [t for t in tickers if t not in cache]
    if missing:
        print(f"Fetching sectors for {len(missing)} stocks (first run only)...")

        def fetch(t):
            try:
                return t, yf.Ticker(yahoo(t)).info.get("sector")
            except Exception:
                return t, None

        with ThreadPoolExecutor(max_workers=5) as ex:
            for t, sector in ex.map(fetch, missing):
                if sector:  # failed lookups are retried on the next run
                    cache[t] = sector
        try:
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except Exception:
            pass
    return cache


# ---- swing levels -----------------------------------------------------------
def last_unbroken_swings(highs, lows, closes, n):
    """Most recent confirmed AND unbroken swing high / swing low prices."""
    sh = sl = None
    total = len(highs)
    for i in range(total - n - 1, n - 1, -1):   # newest confirmed pivot first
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


def price_reaction(cur):
    """Returns ('LONG' | 'SHORT' | None) based on active candle rejection/bounce."""
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return None
    c_pos = float((cur.Close - cur.Low) / rng)
    lower_wick = float((min(cur.Open, cur.Close) - cur.Low) / rng)
    upper_wick = float((cur.High - max(cur.Open, cur.Close)) / rng)

    if (cur.Close > cur.Open and c_pos >= 0.55) or lower_wick >= 0.55:
        return "LONG"
    if (cur.Close < cur.Open and c_pos <= 0.45) or upper_wick >= 0.55:
        return "SHORT"
    return None


def scan():
    data = download(TICKERS, "1d", "5y")
    hits = {tf: {"Low": [], "High": []} for tf in SWING_BARS}
    tfs_of = {"Low": {}, "High": {}}
    meta = {}
    events = []
    uptrend = {}
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 30:
            continue
        scanned += 1
        cur = df.iloc[-1]
        price = float(cur.Close)
        if not (MIN_PRICE <= price <= MAX_PRICE):
            continue

        is_up = None
        if len(df) >= 200:
            is_up = price > float(df.Close.iloc[-200:].mean())
            uptrend[t] = is_up

        react = price_reaction(cur)
        meta[t] = {"price": price, "is_up": is_up, "react": react, "levels": {}}

        for tf, rule in RESAMPLE.items():
            bars = df if rule is None else df.resample(rule).agg(
                {"High": "max", "Low": "min", "Close": "last"}).dropna()
            sh, sl = last_unbroken_swings(bars.High.values, bars.Low.values, bars.Close.values, SWING_BARS[tf])
            for side, level in (("Low", sl), ("High", sh)):
                if level is not None and abs(price / level - 1) * 100 <= PROXIMITY_PCT:
                    hits[tf][side].append(t)
                    tfs_of[side].setdefault(t, set()).add(tf)
                    meta[t]["levels"][(side, tf)] = level
                    events.append((t, tf, side))

    def rank_key(t, side):
        m = meta[t]
        with_trend = (m["is_up"] is True) if side == "Low" else (m["is_up"] is False)
        has_react = (m["react"] == "LONG") if side == "Low" else (m["react"] == "SHORT")
        return (not (with_trend and has_react), not with_trend, not has_react, t)

    for tf, h in hits.items():
        for side in ("Low", "High"):
            h[side].sort(key=lambda t, s=side: rank_key(t, s))

    return hits, tfs_of, meta, events, uptrend, scanned, rank_key


def remark(side, up):
    """Rule-based market remark from the sector's trend (up = % of sector above SMA200)."""
    if up is None:
        return ""
    if side == "Low" and up >= TREND_UP_PCT:
        return "חיזוק מגמת עלייה בשוק"
    if side == "High" and up <= TREND_DOWN_PCT:
        return "חיזוק מגמת ירידה בשוק"
    return "חוסר יציבות בשוק"


def sector_analysis(events, uptrend, sectors):
    """Signals grouped by sector: same level type + timeframe on 2+ stocks."""
    by_sector = {}
    for t, tf, side in events:
        by_sector.setdefault(sectors.get(t, "Unknown"), {}).setdefault((side, tf), set()).add(t)

    lines = []
    for sec in sorted(by_sector, key=lambda s: -sum(len(v) for v in by_sector[s].values())):
        name = SECTOR_HE.get(sec, sec)
        members = [t for t in uptrend if sectors.get(t) == sec]
        up = None
        if sec != "Unknown" and len(members) >= MIN_SECTOR_SIZE:
            up = sum(uptrend[t] for t in members) / len(members) * 100

        groups = [(k, v) for k, v in by_sector[sec].items() if len(v) >= MIN_SAME_SIGNAL]
        if not groups:
            lines.append(f"• {name} — אין מספיק מניות באותו סיגנל.")
            continue
        for (side, tf), ts in sorted(groups, key=lambda kv: -len(kv[1])):
            kind = "תמיכה" if side == "Low" else "התנגדות"
            tail = f", {remark(side, up)}" if remark(side, up) else ""
            lines.append(f"• {name} — {', '.join(sorted(ts))}: תבנית {kind} {TF_HE[tf]}{tail}.")
    return lines[:12]


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = BOT_NAME
    if os.environ.get("DRY_RUN"):
        try:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        except UnicodeEncodeError:
            print(json.dumps(payload, ensure_ascii=True, indent=1))
        return
    if "PASTE_YOUR" in WEBHOOK_URL:
        raise SystemExit("Paste your webhook URL into WEBHOOK_URL at the top of the file.")
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:  # rate limited
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def format_details(ts, side, meta, tf_filter=None, limit=15):
    lines = []
    for t in ts[:limit]:
        m = meta[t]
        price = m["price"]
        with_trend = (m["is_up"] is True) if side == "Low" else (m["is_up"] is False)
        has_react = (m["react"] == "LONG") if side == "Low" else (m["react"] == "SHORT")

        badges = []
        if with_trend and has_react:
            badges.append("🏆A+")
        else:
            if with_trend:
                badges.append("📈Trend")
            if has_react:
                badges.append("⚡React")
        badge_str = (" " + " ".join(badges)) if badges else ""

        if tf_filter:
            lvl = m["levels"].get((side, tf_filter))
            lvl_txt = f"Lvl `${lvl:,.2f}`" if lvl else ""
        else:
            matched_tfs = [tf for (s, tf) in m["levels"] if s == side]
            lvl_txt = "+".join(matched_tfs)

        lines.append(f"• **{t}** `${price:,.2f}` | {lvl_txt}{badge_str}")
    return "\n".join(lines)


def send_section(head, ts, side, meta, tf_filter=None, per_msg=250):
    if not ts:
        return
    for i in range(0, len(ts), per_msg):
        part = ts[i:i + per_msg]
        prefix = head if i == 0 else ""
        details = format_details(part, side, meta, tf_filter=tf_filter) if i == 0 else ""
        extra = f"\n{details}" if details else ""
        post({"content": f"{prefix}```{','.join(part)}```{extra}"})


def main():
    hits, tfs_of, meta, events, uptrend, scanned, rank_key = scan()
    now = dt.datetime.now(TZ)

    conf_low = sorted([t for t, s in tfs_of["Low"].items() if len(s) >= 2],
                      key=lambda t: (-len(tfs_of["Low"][t]),) + rank_key(t, "Low"))
    conf_high = sorted([t for t, s in tfs_of["High"].items() if len(s) >= 2],
                       key=lambda t: (-len(tfs_of["High"][t]),) + rank_key(t, "High"))
    n_conf = len(conf_low) + len(conf_high)

    if events:
        lines = sector_analysis(events, uptrend, load_sectors(TICKERS))
        if lines:
            post({"embeds": [{
                "title": "🤖 ניתוח סקטוריאלי",
                "description": "\n\n".join(lines)[:4000],
                "color": 0x9B59B6,
                "footer": {"text": "Strat Ninja • Unbroken Swing Levels"},
            }]})

    tf_lines = [f"**{tf}:** {len(h['Low']) + len(h['High'])} "
                f"(🟢Low/Support: {len(h['Low'])} | 🔴High/Resist: {len(h['High'])})"
                for tf, h in hits.items()]
    post({"embeds": [{
        "title": "🎯 Swing Level Scanner (Unbroken Levels)",
        "description": (f"📅 {now:%d-%m-%Y %H:%M}\n"
                        f"📊 נסרקו: {scanned} | התאמות: **{len(events)}**\n"
                        f"🎯 קרבה: ±{PROXIMITY_PCT:g}% (רמות שלמות שלא נפרצו)\n"
                        f"🔥 Confluence (2+ TF): **{n_conf}** (🟢 {len(conf_low)} | 🔴 {len(conf_high)})\n"
                        f"🏆A+ = עם מגמת SMA200 + תגובת נר פעילה\n\n" + "\n".join(tf_lines)),
        "color": 0xE8A33D,
        "footer": {"text": "Strat Ninja • Unbroken Swing Levels"},
    }]})

    send_section(f"🟢🔥 **Confluence LONG (Support 2+ TF)** · {len(conf_low)}\n",
                 conf_low, "Low", meta)
    send_section(f"🔴🔥 **Confluence SHORT (Resistance 2+ TF)** · {len(conf_high)}\n",
                 conf_high, "High", meta)

    for tf in ("Monthly", "Weekly", "Daily"):
        h = hits[tf]
        send_section(f"🟢 **Swing Low (Support) — {tf}** · {len(h['Low'])}\n",
                     h["Low"], "Low", meta, tf_filter=tf)
        send_section(f"🔴 **Swing High (Resistance) — {tf}** · {len(h['High'])}\n",
                     h["High"], "High", meta, tf_filter=tf)


if __name__ == "__main__":
    main()
