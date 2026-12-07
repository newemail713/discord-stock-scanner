#!/usr/bin/env python3
"""StratNinja_BollingerBands - Bollinger Band reversion scan (Pro Filtered) -> Discord webhook.

Bands: BB(20, 2) on Daily and Weekly bars (two separate blocks, Daily first).
Target of every signal: rebound to the SMA20.
  LONG  = price pierced the LOWER band      SHORT = price pierced the UPPER band
Strength tiers (each stock lands in exactly one):
  Watch         - the candle touched the band but closed back inside (touch only)
  Fire          - the candle CLOSED outside the band
  Squeeze+Fire  - a Fire that came out of a squeeze (band width in its lowest
                  SQUEEZE_PCTL % of the last SQUEEZE_WINDOW bars within the last SQUEEZE_BARS bars)

Upgrades:
  - Price filter: MIN_PRICE = 2, MAX_PRICE = 2000
  - RSI(14) extreme filter: <= 30 for LONG, >= 70 for SHORT
  - Band-walk protection: at least one of the prior 2 bars closed inside the bands
  - Trend tag (SMA200 Daily / SMA50 Weekly) + Reversal/Bounce bar confirmation
  - Detailed target & % gain to SMA20 breakdown in Discord

pip install yfinance pandas numpy requests
1. Paste your webhook URL into WEBHOOK_URL below (keep it secret).
2. python bollinger_sniper.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python bollinger_sniper.py
"""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179044157296770/_IwN3ti23X9U0TpqRcewaYATw8y4kYxoWIJyv3tPlgivDFf5zlXsTtKxmkPfNPamIHwl"
BOT_NAME = "StratNinja_BollingerBands"
MIN_PRICE, MAX_PRICE = 2, 2000
TIMEFRAMES = ["Daily", "Weekly"]        # sent one after the other, in this order
RESAMPLE = {"Daily": None, "Weekly": "W-FRI"}
TF_ICON = {"Daily": "📅", "Weekly": "🗓️"}
BB_LEN, BB_MULT = 20, 2
RSI_LEN = 14
RSI_OVERSOLD, RSI_OVERBOUGHT = 30, 70
SQUEEZE_WINDOW = {"Daily": 126, "Weekly": 52}   # ~6 months of daily / ~1 year of weekly bars
SQUEEZE_BARS = 5                        # squeeze counts if it happened within the last 5 bars
SQUEEZE_PCTL = 20
MAX_DETAIL_ROWS = 20
try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:  # Windows without tzdata -> use the PC clock
    TZ = None

TIERS = [  # (tier, emoji, heading)
    ("Squeeze+Fire", "💎", "BB Squeeze+Fire"),
    ("Fire", "🔥", "Fire"),
    ("Watch", "👀", "Watch"),
]
SIDES = {  # side -> (dot, embed colour, hebrew explanation)
    "LONG": ("🟢", 0x57F287, f"📈 **לונג** = נגיעה/שבירת BB תחתון + RSI ≤ {RSI_OVERSOLD} → Target: ריבאונד SMA20"),
    "SHORT": ("🔴", 0xED4245, f"📉 **שורט** = נגיעה/פריצת BB עליון + RSI ≥ {RSI_OVERBOUGHT} → Target: ריבאונד SMA20"),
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


# ---- indicators & signal ----------------------------------------------------
def calc_rsi(close, n=RSI_LEN):
    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def is_reversal_bar(bars, side):
    """Checks for rejection wick or reversal close on the latest bar."""
    cur, prev = bars.iloc[-1], bars.iloc[-2]
    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return False
    c_pos = float(cur.Close - cur.Low) / rng
    lower_wick = float(min(cur.Open, cur.Close) - cur.Low) / rng
    upper_wick = float(cur.High - max(cur.Open, cur.Close)) / rng

    if side == "LONG":
        return (cur.Close > cur.Open and c_pos >= 0.5) or (lower_wick >= 0.45) or (cur.Close > prev.Close)
    else:
        return (cur.Close < cur.Open and c_pos <= 0.5) or (upper_wick >= 0.45) or (cur.Close < prev.Close)


def classify(bars, window, tf):
    """Returns dict of signal metrics for the last bar, or None."""
    close = bars.Close
    c = float(close.iloc[-1])
    if not (MIN_PRICE <= c <= MAX_PRICE):
        return None

    sma = close.rolling(BB_LEN).mean()
    sd = close.rolling(BB_LEN).std(ddof=0)       # population std, like TradingView
    upper, lower = sma + BB_MULT * sd, sma - BB_MULT * sd
    rsi_series = calc_rsi(close)

    h, l = float(bars.High.iloc[-1]), float(bars.Low.iloc[-1])
    u, d, m = float(upper.iloc[-1]), float(lower.iloc[-1]), float(sma.iloc[-1])
    rsi_val = float(rsi_series.iloc[-1])
    if np.isnan(u) or np.isnan(rsi_val) or u <= d:
        return None

    touch_low, touch_up = l <= d, h >= u
    if touch_low and touch_up:
        side = "LONG" if c < m else "SHORT"
    elif touch_low:
        side = "LONG"
    elif touch_up:
        side = "SHORT"
    else:
        return None

    # RSI extreme filter
    if side == "LONG" and rsi_val > RSI_OVERSOLD:
        return None
    if side == "SHORT" and rsi_val < RSI_OVERBOUGHT:
        return None

    # Band-walk protection: at least one of the prior 2 bars must have closed inside the bands
    c1, c2 = float(close.iloc[-2]), float(close.iloc[-3])
    d1, d2 = float(lower.iloc[-2]), float(lower.iloc[-3])
    u1, u2 = float(upper.iloc[-2]), float(upper.iloc[-3])
    if side == "LONG" and not (c1 >= d1 or c2 >= d2):
        return None
    if side == "SHORT" and not (c1 <= u1 or c2 <= u2):
        return None

    tier = "Watch"
    if (c < d) if side == "LONG" else (c > u):   # closed outside the band
        width = ((upper - lower) / sma).dropna().values
        squeezed = width[-SQUEEZE_BARS:].min() <= np.percentile(width[-window:], SQUEEZE_PCTL)
        tier = "Squeeze+Fire" if squeezed else "Fire"

    # Trend filter alignment (SMA200 on Daily, SMA50 on Weekly)
    trend_len = 200 if tf == "Daily" else 50
    with_trend = False
    if len(close) >= trend_len:
        trend_sma = float(close.iloc[-trend_len:].mean())
        with_trend = (c > trend_sma) if side == "LONG" else (c < trend_sma)

    rev = is_reversal_bar(bars, side)
    target_pct = (m / c - 1) * 100
    pct_b = (c - d) / (u - d)

    return {
        "side": side,
        "tier": tier,
        "price": c,
        "sma20": m,
        "target_pct": target_pct,
        "rsi": rsi_val,
        "pct_b": pct_b,
        "with_trend": with_trend,
        "rev": rev,
    }


def scan(data, tf):
    rule = RESAMPLE[tf]
    found = {s: {t: [] for t, _, _ in TIERS} for s in SIDES}
    scanned = 0
    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        bars = df if rule is None else df.resample(rule).agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
        if len(bars) < BB_LEN + SQUEEZE_BARS + 3:
            continue
        scanned += 1
        sig = classify(bars, SQUEEZE_WINDOW[tf], tf)
        if sig:
            sig["t"] = t
            found[sig["side"]][sig["tier"]].append(sig)

    # Sort best setups first: With-Trend & Reversal bar first, then most stretched (%B)
    for side, tiers in found.items():
        for tier, items in tiers.items():
            items.sort(key=lambda x: (
                not x["with_trend"],
                not x["rev"],
                x["pct_b"] if side == "LONG" else -x["pct_b"]
            ))
    return found, scanned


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


def chunks(items, n=250):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def send_tier(head, items):
    ts = [x["t"] for x in items]
    for i, part in enumerate(chunks(ts)):
        if i == 0:
            lines = []
            for x in items[:MAX_DETAIL_ROWS]:
                tags = ("🏆" if x["with_trend"] else "") + ("⚡" if x["rev"] else "")
                tag_str = f" {tags}" if tags else ""
                lines.append(
                    f"• **{x['t']}**{tag_str}: `${x['price']:.2f}` | RSI `{x['rsi']:.0f}` | "
                    f"Target SMA20: `${x['sma20']:.2f}` (`{x['target_pct']:+.1f}%`)"
                )
            if len(items) > MAX_DETAIL_ROWS:
                lines.append(f"… +{len(items) - MAX_DETAIL_ROWS} נוספים")
            details = "\n".join(lines)
            post({"content": f"{head}```{','.join(part)}```\n{details}"})
        else:
            post({"content": f"```{','.join(part)}```"})


def main():
    now = dt.datetime.now(TZ)
    data = download(TICKERS, "1d", "3y")   # one download serves every timeframe
    for tf in TIMEFRAMES:
        post({"content": f"**━━━━━━━━━━  {TF_ICON[tf]} {tf.upper()}  ━━━━━━━━━━**"})
        found, scanned = scan(data, tf)
        n = {s: sum(len(v) for v in found[s].values()) for s in SIDES}

        for side, (dot, color, explain) in SIDES.items():
            desc = (f"📅 {now:%d/%m/%Y %H:%M} IL\n"
                    f"סרקנו: **{scanned}** | 🟢 לונג: **{n['LONG']}** | 🔴 שורט: **{n['SHORT']}**\n"
                    "💎 Squeeze+Fire | 🔥 Fire | 👀 Watch | 🏆 עם המגמה | ⚡ בר היפוך\n" + explain)
            if not n[side]:
                desc += "\n\nאין סיגנלים."
            post({"embeds": [{
                "title": f"{dot} BB Reversion — {side.title()} [{tf}]",
                "description": desc,
                "color": color,
                "footer": {"text": "BB(20,2) + RSI(14) · SMA20 target · StratNinja"},
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            }]})

            for tier, emoji, heading in TIERS:
                items = found[side][tier]
                if items:
                    send_tier(f"{emoji} **{heading} {side} [{tf}]** · {len(items)}\n", items)


if __name__ == "__main__":
    main()
