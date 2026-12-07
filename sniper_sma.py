#!/usr/bin/env python3
"""SniperSMA - SMA 50/100/150/200 compression -> Discord webhook (Pro Sniper Filter).

A stock is "compressed" when its four moving averages (50/100/150/200, daily)
all sit within MAX_SPREAD_PCT of each other, AND the price is within MAX_DIST_PCT
of the cluster edge (true sniper proximity).
  BREAKOUT = freshly broke out above the cluster today with high volume
  INSIDE   = price inside the cluster
  BULL     = price above the cluster within MAX_DIST_PCT (cluster = multiple support)
  BEAR     = price below the cluster within MAX_DIST_PCT (cluster = multiple resistance)

pip install yfinance pandas requests
1. python sniper_sma.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python sniper_sma.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1570178157703598090/mgw5DenTeirkt7exZwc-7QqjJ_BuO8MWXxmaWXnn_0NjirpLCHE86X7rsCrg3wwY9NOT"
BOT_NAME = "SniperSMA"
SMA_LENGTHS = (50, 100, 150, 200)
MAX_SPREAD_PCT = 2.0   # (highest SMA - lowest SMA) / lowest SMA, in % (<=)
MAX_DIST_PCT = 3.0     # max % distance of price from cluster edge (keeps it a true "toucher")
VOL_MULT = 1.2         # volume >= 1.2x 20-day avg for fresh breakout detection
BREADTH_PCT = 70       # report a sector when >= 70% of its stocks trend the same way
MIN_SECTOR_SIZE = 5    # ...and only if the sector has at least this many stocks
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors_cache.json")
try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:  # Windows without tzdata -> use the PC clock
    TZ = None

SECTOR_HE = {
    "Basic Materials": "חומרים", "Communication Services": "טלקומוניקציה",
    "Consumer Cyclical": "צריכה מחזורית", "Consumer Defensive": "צריכה בסיסית",
    "Energy": "אנרגיה", "Financial Services": "פיננסים", "Healthcare": "בריאות",
    "Industrials": "תעשייה", "Real Estate": 'נדל"ן', "Technology": "טכנולוגיה",
    "Utilities": "תשתיות", "Unknown": "לא ידוע",
}
# kind -> (where the price is relative to the SMA zone, market-direction remark)
VERDICT = {
    "BREAKOUT": ("פרץ מעל ", "פריצה טרייה בווליום"),
    "BULL": ("מעל ", "תנועה חיובית בשוק"),
    "BEAR": ("מתחת ל", "תנועה שלילית בשוק"),
    "INSIDE": ("בתוך ", "ממתין לפריצה"),
}
SECTIONS = [
    ("BREAKOUT", "🔥", "פריצה טרייה מעל הקלאסטר + ווליום"),
    ("INSIDE", "🎯", "מחיר בתוך הקלאסטר"),
    ("BULL", "📈", "קלאסטר = תמיכה מרובה (צמוד)"),
    ("BEAR", "📉", "קלאסטר = התנגדות מרובה (צמוד)"),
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


# ---- scan -------------------------------------------------------------------
def scan():
    data = download(TICKERS, "1d", "2y")
    found = {"BREAKOUT": [], "INSIDE": [], "BULL": [], "BEAR": []}
    meta = {}   # stores spread%, dist%, sma50_rising, trigger/stop info per ticker
    uptrend, scanned = {}, 0   # uptrend[t] = price above its SMA200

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

        uptrend[t] = price > smas[-1]

        lo, hi = min(smas), max(smas)
        spread_pct = (hi - lo) / lo * 100
        if spread_pct > MAX_SPREAD_PCT:
            continue

        # Calculate distance from cluster edge
        if price > hi:
            dist_pct = (price - hi) / hi * 100
            if dist_pct > MAX_DIST_PCT:
                continue
            # Check for fresh breakout: yesterday closed inside/below cluster + high volume today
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
        meta[t] = {
            "spread": spread_pct,
            "dist": dist_pct,
            "vol": vol_ratio,
            "rising": sma50_rising,
            "hi": hi,
            "lo": lo,
            "trig": float(cur.High),
            "stop": float(cur.Low),
        }

    # Sort each bucket from tightest compression (lowest spread%) first
    for ts in found.values():
        ts.sort(key=lambda t: meta[t]["spread"])
    return found, meta, uptrend, scanned


def sector_analysis(found, uptrend, sectors):
    """Rule-based sector read-out: signals grouped by sector + sector breadth."""
    by_sector = {}
    for kind, ts in found.items():
        for t in ts:
            by_sector.setdefault(sectors.get(t, "Unknown"), {}).setdefault(kind, []).append(t)

    lines = []
    order = sorted(by_sector, key=lambda s: -sum(len(v) for v in by_sector[s].values()))
    for sec in order:
        name = SECTOR_HE.get(sec, sec)
        for kind in ("BREAKOUT", "BULL", "BEAR", "INSIDE"):
            ts = by_sector[sec].get(kind)
            if ts:
                pos, remark = VERDICT[kind]
                noun = "מחירים" if len(ts) > 1 else "מחיר"
                lines.append(f"• {name} — {', '.join(ts)}: {noun} {pos}אזור ה-SMA, {remark}.")
        members = [t for t in uptrend if sectors.get(t) == sec]
        if sec != "Unknown" and len(members) >= MIN_SECTOR_SIZE:
            up = sum(uptrend[t] for t in members) / len(members) * 100
            if 100 - up >= BREADTH_PCT:
                lines.append(f"• {100 - up:.0f}% מהתעשייה {name} נמצאת במגמת ירידה.")
            elif up >= BREADTH_PCT:
                lines.append(f"• {up:.0f}% מהתעשייה {name} נמצאת במגמת עלייה.")
    return lines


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


def chunks(items, n=250):  # keeps each message under Discord's 2000-char limit
    for i in range(0, len(items), n):
        yield items[i:i + n]


def main():
    found, meta, uptrend, scanned = scan()
    total = sum(len(v) for v in found.values())
    now = dt.datetime.now(TZ)

    desc = (f"📅 {now:%d-%m-%Y %H:%M}

"
            f"**{scanned}** מניות נסרקו · **{total}** צמודות לכיווץ (Spread ≤ {MAX_SPREAD_PCT:.1f}% | Dist ≤ {MAX_DIST_PCT:.1f}%)
"
            f"כל 4 הממוצעים (50/100/150/200) דחוסים — ללא סינון מחיר.")
    if not total:
        desc += "

אין כרגע מניות בכיווץ בטווח המרחק המוגדר."
    post({"embeds": [{
        "title": "🗜️ SniperSMA — 50 / 100 / 150 / 200 (Pro)",
        "description": desc,
        "color": 0xF1C40F,
        "footer": {"text": "Strat Ninja • SMA Compression"},
    }]})
    if not total:
        return

    for kind, emoji, note in SECTIONS:
        ts = found[kind]
        if not ts:
            continue
        for i, part in enumerate(chunks(ts)):
            head = f"{emoji} **{kind}** — {len(ts)} · {note}
" if i == 0 else ""
            tv_block = f"```{','.join(part)}```"
            details = []
            for t in part[:20]:
                m = meta[t]
                slope = "↗️" if m["rising"] else "↘️"
                if kind in ("BREAKOUT", "BULL", "INSIDE"):
                    details.append(
                        f"• **{t}** {slope} | Spread `{m['spread']:.2f}%` | Dist `{m['dist']:.2f}%` | Vol `{m['vol']:.1f}x` | Trig > `{m['trig']:.2f}` | Stop < `{m['lo']:.2f}`"
                    )
                else:
                    details.append(
                        f"• **{t}** {slope} | Spread `{m['spread']:.2f}%` | Dist `{m['dist']:.2f}%` | Vol `{m['vol']:.1f}x` | Trig < `{m['stop']:.2f}` | Stop > `{m['hi']:.2f}`"
                    )
            post({"content": f"{head}{tv_block}
" + "
".join(details)})

    lines = sector_analysis(found, uptrend, load_sectors(TICKERS))
    if lines:
        post({"embeds": [{
            "title": "🤖 ניתוח סקטוריאלי",
            "description": "

".join(lines)[:4000],
            "color": 0xF1C40F,
            "footer": {"text": "Strat Ninja • SMA Compression"},
        }]})


if __name__ == "__main__":
    main()
