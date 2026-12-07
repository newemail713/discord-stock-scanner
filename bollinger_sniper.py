#!/usr/bin/env python3
"""StratNinja_BollingerBands - Pro Bollinger Band Reversion Scan -> Discord webhook.

Bands: BB(20, 2) on Daily and Weekly bars (two separate blocks, Daily first).
Target of every signal: rebound to the SMA20.
  LONG  = price pierced the LOWER band + RSI(14) <= 30 (oversold)
  SHORT = price pierced the UPPER band + RSI(14) >= 70 (overbought)

Upgrades included:
  - Price filter: $2 to $2,000
  - RSI(14) extreme filter (<= 30 for LONG, >= 70 for SHORT)
  - Band-Walk protection: requires at least one of the prior 2 bars to be inside the bands
  - Rejection / Reversal candle confirmation tag (⚡)
  - Trend alignment tag (🏆) vs SMA200 (Daily) / SMA50 (Weekly)
  - Exact SMA20 Target price, upside/downside % potential, and RSI breakdown

pip install yfinance pandas numpy requests tzdata
1. python bollinger_sniper.py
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
RSI_OVERSOLD = 30.0
RSI_OVERBOUGHT = 70.0
SQUEEZE_WINDOW = {"Daily": 126, "Weekly": 52}   # ~6 months of daily / ~1 year of weekly bars
SQUEEZE_BARS = 5                        # squeeze counts if it happened within the last 5 bars
SQUEEZE_PCTL = 20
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
    "LONG": ("🟢", 0x57F287, f"📈 **לונג** = מחיר מתחת BB תחתון + RSI ≤ {RSI_OVERSOLD:g} → Target: ריבאונד SMA20"),
    "SHORT": ("🔴", 0xED4245, f"📉 **שורט** = מחיר מעל BB עליון + RSI ≥ {RSI_OVERBOUGHT:g} → Target: ריבאונד SMA20"),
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


def calc_rsi(close, n=RSI_LEN):
    """Wilder's RSI(14)."""
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return float((100 - 100 / (1 + rs)).iloc[-1])


# ---- signal -----------------------------------------------------------------
def classify(bars, window, trend_len):
    """Returns dict with signal details or None if filtered out."""
    close = bars.Close
    c = float(close.iloc[-1])
    if not (MIN_PRICE <= c <= MAX_PRICE):
        return None

    sma = close.rolling(BB_LEN).mean()
    sd = close.rolling(BB_LEN).std(ddof=0)       # population std, like TradingView
    upper, lower = sma + BB_MULT * sd, sma - BB_MULT * sd

    o = float(bars.Open.iloc[-1])
    h = float(bars.High.iloc[-1])
    l = float(bars.Low.iloc[-1])
    u, d, m = float(upper.iloc[-1]), float(lower.iloc[-1]), float(sma.iloc[-1])
    if np.isnan(u) or u <= d or len(bars) < 3:
        return None

    touch_low, touch_up = l <= d, h >= u
    if touch_low and touch_up:                   # one huge bar through both bands -> use the close
        side = "LONG" if c < m else "SHORT"
    elif touch_low:
        side = "LONG"
    elif touch_up:
        side = "SHORT"
    else:
        return None

    # Band-Walk Protection: at least 1 of the prior 2 bars must have closed inside the bands
    c1, u1, d1 = float(close.iloc[-2]), float(upper.iloc[-2]), float(lower.iloc[-2])
    c2, u2, d2 = float(close.iloc[-3]), float(upper.iloc[-3]), float(lower.iloc[-3])
    if side == "LONG":
        if not (c1 >= d1 or c2 >= d2):
            return None
    else:
        if not (c1 <= u1 or c2 <= u2):
            return None

    # RSI(14) extreme filter
    rsi = calc_rsi(close)
    if np.isnan(rsi):
        return None
    if side == "LONG" and rsi > RSI_OVERSOLD:
        return None
    if side == "SHORT" and rsi < RSI_OVERBOUGHT:
        return None

    # Tier classification
    tier = "Watch"
    if (c < d) if side == "LONG" else (c > u):   # closed outside the band
        width = ((upper - lower) / sma).dropna().values
        squeezed = width[-SQUEEZE_BARS:].min() <= np.percentile(width[-window:], SQUEEZE_PCTL)
        tier = "Squeeze+Fire" if squeezed else "Fire"

    # Reversal / Rejection candle confirmation (⚡)
    rng = h - l
    if side == "LONG":
        lower_wick = (min(o, c) - l) / rng if rng > 0 else 0
        rejection = (c > o) or (lower_wick >= 0.45)
        target_pct = (m / c - 1) * 100
    else:
        upper_wick = (h - max(o, c)) / rng if rng > 0 else 0
        rejection = (c < o) or (upper_wick >= 0.45)
        target_pct = (1 - m / c) * 100

    # Long-term trend alignment (🏆): Daily vs SMA200, Weekly vs SMA50
    trend_sma = float(close.iloc[-trend_len:].mean()) if len(close) >= trend_len else m
    with_trend = (c > trend_sma) if side == "LONG" else (c < trend_sma)

    pct_b = (c - d) / (u - d)
    # Priority score: with_trend + rejection first, then most stretched (%B)
    priority = (1 if with_trend else 0) + (1 if rejection else 0)

    return {
        "side": side,
        "tier": tier,
        "pct_b": pct_b,
        "priority": priority,
        "price": c,
        "target": m,
        "target_pct": target_pct,
        "rsi": rsi,
        "rejection": rejection,
        "with_trend": with_trend,
    }


def scan(data, tf):
    rule = RESAMPLE[tf]
    trend_len = 200 if tf == "Daily" else 50
    found = {s: {t: [] for t, _, _ in TIERS} for s in SIDES}
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        bars = df if rule is None else df.resample(rule).agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
        if len(bars) < BB_LEN + SQUEEZE_BARS + 5:
            continue
        scanned += 1
        sig = classify(bars, SQUEEZE_WINDOW[tf], trend_len)
        if sig:
            sig["t"] = t
            found[sig["side"]][sig["tier"]].append(sig)

    # Sort: highest priority (trend + rejection) first, then most stretched
    for side, tiers in found.items():
        for tier, items in tiers.items():
            if side == "LONG":
                items.sort(key=lambda x: (-x["priority"], x["pct_b"]))
            else:
                items.sort(key=lambda x: (-x["priority"], -x["pct_b"]))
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


def chunks(items, n=250):  # keeps each message under Discord's 2000-char limit
    for i in range(0, len(items), n):
        yield items[i:i + n]


def send_tier(head, items):
    ts = [x["t"] for x in items]
    for i, part in enumerate(chunks(ts)):
        tv_block = f"```{','.join(part)}```"
        if i == 0:
            lines = []
            for x in items[:15]:
                badges = ("🏆" if x["with_trend"] else "") + ("⚡" if x["rejection"] else "")
                b_str = f" {badges}" if badges else ""
                lines.append(
                    f"• **{x['t']}**{b_str}: `{x['price']:.2f}` → Target `{x['target']:.2f}` "
                    f"(`+{x['target_pct']:.1f}%`) | RSI `{x['rsi']:.0f}`"
                )
            details = "
".join(lines)
            post({"content": f"{head}{tv_block}
{details}"})
        else:
            post({"content": tv_block})


def main():
    now = dt.datetime.now(TZ)
    data = download(TICKERS, "1d", "3y")   # one download serves every timeframe
    for tf in TIMEFRAMES:
        post({"content": f"**━━━━━━━━━━  {TF_ICON[tf]} {tf.upper()}  ━━━━━━━━━━**"})
        found, scanned = scan(data, tf)
        n = {s: sum(len(v) for v in found[s].values()) for s in SIDES}

        for side, (dot, color, explain) in SIDES.items():
            desc = (f"📅 {now:%d/%m/%Y %H:%M} IL · מחירים: ${MIN_PRICE}–${MAX_PRICE}
"
                    f"סרקנו: **{scanned}** | 🟢 לונג: **{n['LONG']}** | 🔴 שורט: **{n['SHORT']}**
"
                    "💎 Squeeze+Fire | 🔥 Fire (סגירה מחוץ) | 👀 Watch (נגיעה בלבד)
"
                    "🏆 עם המגמה הראשית | ⚡ אישור נר בלימה/היפוך
" + explain)
            if not n[side]:
                desc += "

אין סיגנלים."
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
                    send_tier(f"{emoji} **{heading} {side} [{tf}]** · {len(items)}
", items)


if __name__ == "__main__":
    main()
