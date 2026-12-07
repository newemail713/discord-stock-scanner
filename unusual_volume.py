#!/usr/bin/env python3
"""StratNinja_UnusualVolume - Unusual Volume + Institutional Flow -> Discord webhook.

Detects stocks trading on abnormal volume relative to their 20-day average:
  Extreme Volume : >= 3.0x 20-day avg (heavy institutional activity)
  High Volume    : 2.0x - 3.0x 20-day avg (strong momentum & interest)
  Above Average  : 1.5x - 2.0x 20-day avg (elevated participation)

Quality filters built-in:
  - Price range: $2 - $2,000
  - Directional conviction: >= 1.0% daily move + strong close (top/bottom 45% of bar)
  - Separates Accumulation (LONG / Green) from Distribution (SHORT / Red)
  - Flags 20-day High/Low breakouts (🚀) and SMA200 trend alignment (🏆)

pip install yfinance pandas requests
1. python unusual_volume.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python unusual_volume.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1579631181119496263/RIGZByNLz3S-QMx3kCxY0oSXBiU2WZARfqaMMvT6sgE4gFIgtQ5HRFrpw5xTsAxMDqL5"
BOT_NAME = "StratNinja_UnusualVolume"
MIN_PRICE, MAX_PRICE = 2, 2000
AVG_VOL_LEN = 20
MIN_MOVE_PCT = 1.0         # minimum absolute daily % change to filter flat churn
CLOSE_STRENGTH = 0.55      # LONG close in top 45% of bar; SHORT in bottom 45%
MAX_ROWS = 20              # detailed rows shown per tier
try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

TIERS = [
    ("Extreme", "🚨", "Extreme Volume (≥ 3.0x)"),
    ("High", "🔥", "High Volume (2.0x – 3.0x)"),
    ("Above", "⚡", "Above Average (1.5x – 2.0x)"),
]

SIDES = {
    "LONG": ("🟢", 0x57F287, "📈 **איסוף (לונג)** = ווליום חריג + סגירה ירוקה חזקה"),
    "SHORT": ("🔴", 0xED4245, "📉 **פיזור (שורט)** = ווליום חריג + סגירה אדומה חלשה"),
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


# ---- scan -------------------------------------------------------------------
def classify(df):
    """Analyzes the last bar for unusual volume with directional conviction."""
    if len(df) < AVG_VOL_LEN + 2:
        return None
    cur, prev = df.iloc[-1], df.iloc[-2]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    avg_vol = float(df.Volume.iloc[-(AVG_VOL_LEN + 1):-1].mean())
    if avg_vol <= 0:
        return None
    vol_ratio = float(cur.Volume) / avg_vol
    if vol_ratio < 1.5:
        return None

    rng = float(cur.High - cur.Low)
    if rng <= 0:
        return None
    c_pos = (price - float(cur.Low)) / rng
    chg_pct = (price / float(prev.Close) - 1) * 100

    if abs(chg_pct) < MIN_MOVE_PCT:
        return None

    if cur.Close > cur.Open and chg_pct >= MIN_MOVE_PCT and c_pos >= CLOSE_STRENGTH:
        side = "LONG"
    elif cur.Close < cur.Open and chg_pct <= -MIN_MOVE_PCT and c_pos <= (1 - CLOSE_STRENGTH):
        side = "SHORT"
    else:
        return None

    if vol_ratio >= 3.0:
        tier = "Extreme"
    elif vol_ratio >= 2.0:
        tier = "High"
    else:
        tier = "Above"

    # Quality flags: 20-day breakout/breakdown & SMA200 trend alignment
    prev_20 = df.iloc[-(AVG_VOL_LEN + 1):-1]
    is_brk = (price > float(prev_20.High.max())) if side == "LONG" else (price < float(prev_20.Low.min()))
    with_trend = False
    if len(df) >= 200:
        sma200 = float(df.Close.iloc[-200:].mean())
        with_trend = (price > sma200) if side == "LONG" else (price < sma200)

    return {
        "side": side,
        "tier": tier,
        "price": price,
        "chg": chg_pct,
        "vol_ratio": vol_ratio,
        "is_brk": is_brk,
        "with_trend": with_trend,
        "high": float(cur.High),
        "low": float(cur.Low),
    }


def scan():
    data = download(TICKERS, "1d", "1y")
    found = {s: {t: [] for t, _, _ in TIERS} for s in SIDES}
    scanned = 0

    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < AVG_VOL_LEN + 5:
            continue
        scanned += 1
        res = classify(df)
        if res:
            res["t"] = t
            found[res["side"]][res["tier"]].append(res)

    # Sort each tier: breakouts + trend aligned first, then highest volume ratio
    for side in found:
        for tier in found[side]:
            found[side][tier].sort(
                key=lambda r: (r["is_brk"], r["with_trend"], r["vol_ratio"]),
                reverse=True
            )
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
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl = sum(len(v) for v in found["LONG"].values())
    ns = sum(len(v) for v in found["SHORT"].values())

    post({"embeds": [{
        "title": "📊 Unusual Volume Scanner — כסף מוסדי בתנועה",
        "description": (
            f"📅 {now:%d-%m-%Y %H:%M} IL\n"
            f"סרקנו: **{scanned}** | 🟢 איסוף (לונג): **{nl}** | 🔴 פיזור (שורט): **{ns}**\n"
            f"🚨 Extreme ≥ 3.0x | 🔥 High 2.0x–3.0x | ⚡ Above 1.5x–2.0x\n"
            f"🚀 פריצת/שבירת 20 יום | 🏆 עם מגמת SMA 200"
        ),
        "color": 0x3498DB,
        "footer": {"text": "StratNinja • Unusual Volume"},
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
    }]})

    for side, (dot, color, explain) in SIDES.items():
        side_total = sum(len(v) for v in found[side].values())
        if not side_total:
            continue
        for tier, emoji, heading in TIERS:
            rows = found[side][tier]
            if not rows:
                continue
            w = max(len(r["t"]) for r in rows)
            lines = []
            for r in rows[:MAX_ROWS]:
                tags = ("🚀" if r["is_brk"] else "") + ("🏆" if r["with_trend"] else "")
                trig = r["high"] if side == "LONG" else r["low"]
                stop = r["low"] if side == "LONG" else r["high"]
                lines.append(
                    f"`{r['t']:<{w}}` ${r['price']:,.2f} ({r['chg']:+.1f}%) | "
                    f"Vol **{r['vol_ratio']:.1f}x** | Trig `{trig:.2f}` Stop `{stop:.2f}` {tags}"
                )
            if len(rows) > MAX_ROWS:
                lines.append(f"… +{len(rows) - MAX_ROWS}")
            paste = ",".join(r["t"] for r in rows[:150])
            desc = (
                f"{explain}\n\n"
                + "\n".join(lines)
                + f"\n\n📋 **Tickers (copy-paste)**\n```{paste}```"
            )
            post({"embeds": [{
                "title": f"{dot} {emoji} {heading} — {side} ({len(rows)})",
                "description": desc[:4000],
                "color": color,
                "footer": {"text": "Vol vs 20D Avg · StratNinja"},
            }]})


if __name__ == "__main__":
    main()
