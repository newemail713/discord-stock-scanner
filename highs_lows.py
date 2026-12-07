#!/usr/bin/env python3
"""All-Time / 52-Week highs & lows (Pro Filtered) -> Discord webhook.

A stock is listed when TODAY's daily candle made a new high / low:
  ATH  - High above every previous high in the stock's whole history
  ATL  - Low below every previous low
  52WH - High above the highest high of the previous 52 weeks
  52WL - Low below the lowest low of the previous 52 weeks
Each stock appears once, in its strongest group (ATH > ATL > 52WH > 52WL).
Confirmed closes beyond the level are prioritized over intraday wick rejections.

pip install yfinance pandas requests
1. python highs_lows.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python highs_lows.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1571317719440302082/nbSs_G9PGi2yR4fNGOFFgWYtMJ3-GSa2GLoF4JkYXHw9e6Q2iHzBvd42hQtJXuCyB6_A"
BOT_NAME = "StratNinja_Highs_Lows"
MIN_BARS = 30          # ignore stocks with less history than this
MIN_PRICE, MAX_PRICE = 2, 2000
VOL_MULT = 1.2         # volume >= 1.2x 20-day average flagged as institutional
MAX_DETAILS = 20       # detailed rows shown per group in Discord

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:  # Windows without tzdata -> use the PC clock
    TZ = None

GROUPS = [  # (key, emoji, hebrew description) - in the order they are posted
    ("ATH", "🚀", "שיא כל הזמנים (לונג חזק)"),
    ("52WH", "🟢", "שיא 52 שבועות"),
    ("ATL", "💀", "שפל כל הזמנים (חולשה קיצונית)"),
    ("52WL", "🔴", "שפל 52 שבועות"),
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


def get(data, sym):
    """One ticker's OHLCV table, or None if Yahoo returned nothing for it."""
    try:
        return data[sym].dropna()
    except KeyError:
        return None


# ---- scan -------------------------------------------------------------------
def classify(df):
    """(group, info_dict) for the last bar, or None."""
    prev = df.iloc[:-1]
    if len(prev) < MIN_BARS:
        return None
    cur = df.iloc[-1]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    year = prev[prev.index > df.index[-1] - pd.Timedelta(days=365)]
    if year.empty:
        return None

    avg_vol = float(prev.Volume.iloc[-20:].mean()) if len(prev) >= 20 else float(prev.Volume.mean())
    vol_ratio = float(cur.Volume / avg_vol) if avg_vol > 0 else 1.0
    sma20 = float(df.Close.iloc[-20:].mean()) if len(df) >= 20 else price
    dist_sma20 = (price / sma20 - 1) * 100

    ath_lvl = float(prev.High.max())
    atl_lvl = float(prev.Low.min())
    w52h_lvl = float(year.High.max())
    w52l_lvl = float(year.Low.min())

    group = None
    lvl = 0.0
    pct = 0.0
    confirmed = False

    # strongest group first
    if cur.High > ath_lvl:
        group = "ATH"
        lvl = ath_lvl
        pct = (cur.High / lvl - 1) * 100
        confirmed = price > lvl
    elif cur.Low < atl_lvl:
        group = "ATL"
        lvl = atl_lvl
        pct = (1 - cur.Low / lvl) * 100
        confirmed = price < lvl
    elif cur.High > w52h_lvl:
        group = "52WH"
        lvl = w52h_lvl
        pct = (cur.High / lvl - 1) * 100
        confirmed = price > lvl
    elif cur.Low < w52l_lvl:
        group = "52WL"
        lvl = w52l_lvl
        pct = (1 - cur.Low / lvl) * 100
        confirmed = price < lvl

    if not group:
        return None

    return group, {
        "price": price,
        "lvl": lvl,
        "pct": pct,
        "confirmed": confirmed,
        "vol_ratio": vol_ratio,
        "high_vol": vol_ratio >= VOL_MULT,
        "dist_sma20": dist_sma20,
    }


def scan(chunk=100):
    """Downloads full history in chunks (keeps memory low) and sorts every stock into one group."""
    found = {key: [] for key, _, _ in GROUPS}
    scanned = 0
    for i in range(0, len(TICKERS), chunk):
        part = TICKERS[i:i + chunk]
        syms = [yahoo(t) for t in part]
        if len(syms) == 1:
            syms.append("SPY")  # keeps the multi-ticker column layout
        print(f"Downloading {min(i + chunk, len(TICKERS))}/{len(TICKERS)} ...")
        try:
            data = yf.download(syms, period="max", interval="1d", group_by="ticker",
                               auto_adjust=False, progress=False, threads=True)
        except Exception as e:
            print(f"  chunk failed ({e}); skipping it")
            continue
        for t in part:
            df = get(data, yahoo(t))
            if df is None or len(df) < MIN_BARS + 1:
                continue
            scanned += 1
            hit = classify(df)
            if hit:
                grp, info = hit
                info["t"] = t
                found[grp].append(info)

    # Prioritize confirmed close beyond level, then high volume, then biggest breakout %
    for key, items in found.items():
        items.sort(key=lambda r: (r["confirmed"], r["high_vol"], r["pct"]), reverse=True)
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


def rows(tickers, per_row=10):
    """Ten tickers per line so Discord never splits a ticker across two lines."""
    return ",\n".join(",".join(tickers[i:i + per_row]) for i in range(0, len(tickers), per_row))


def main():
    found, scanned = scan()
    print(f"Scanned {scanned} stocks")
    now = dt.datetime.now(TZ)
    n = {key: len(v) for key, v in found.items()}

    post({"embeds": [{
        "title": "🏔️ All-Time / 52-Week — שיאים ושפלים",
        "description": (f"📅 {now:%d-%m-%Y %H:%M} | נסרקו: **{scanned}**\n"
                        "🔥 סגירה מעבר לרמה (מאושר) · ⚠️ פתיל/דחייה בסגירה · ⚡ ווליום גבוה (≥1.2x)\n\n"
                        f"🚀 ATH **{n['ATH']}** · 💀 ATL **{n['ATL']}** | "
                        f"🟢 52WH **{n['52WH']}** · 🔴 52WL **{n['52WL']}**"),
        "color": 0xF1C40F,
        "footer": {"text": "Strat Ninja • ATH/ATL/52W"},
    }]})

    for key, emoji, note in GROUPS:
        items = found[key]
        if not items:
            continue
        ts = [r["t"] for r in items]
        for i in range(0, len(ts), 150):                  # stay under Discord's 2000-char limit
            head = f"{emoji} **{key}** · {len(ts)} · {note}\n" if i == 0 else ""
            detail_block = ""
            if i == 0:
                lines = []
                for r in items[:MAX_DETAILS]:
                    status = "🔥" if r["confirmed"] else "⚠️"
                    vol_tag = "⚡" if r["high_vol"] else ""
                    lines.append(
                        f"• {status}{vol_tag} **{r['t']}** ${r['price']:,.2f} "
                        f"(Lvl `${r['lvl']:,.2f}`, +{r['pct']:.1f}%) | "
                        f"Vol {r['vol_ratio']:.1f}x | SMA20 {r['dist_sma20']:+.1f}%"
                    )
                if len(items) > MAX_DETAILS:
                    lines.append(f"… +{len(items) - MAX_DETAILS} נוספות ברשימה")
                detail_block = "\n" + "\n".join(lines)
            post({"content": f"{head}```{rows(ts[i:i + 150])}```{detail_block}"})


if __name__ == "__main__":
    main()
