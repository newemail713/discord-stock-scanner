#!/usr/bin/env python3
"""Daily Combo Scanner -> Discord webhook (High-Probability Strat patterns).

pip install yfinance pandas requests tzdata
1. Paste your webhook URL into WEBHOOK_URL below (keep it secret).
2. python daily_scanner.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python daily_scanner.py
"""
import json
import os
import time
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179340895920138/wKW_p48lw-OwCom5MF3eftxCZ8r37i-av5VuSUYRmmuS5iPQCwEYQCGCWMKDqFIBQ0K7"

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

MIN_PRICE, MAX_PRICE = 5, 2000
VOL_MULT = 1.2        # volume >= 1.2x 20-day average
WICK_RATIO = 0.6      # wick >= 60% of candle range
CLOSE_STRENGTH = 0.65 # Bull close in top 35% of range; Bear close in bottom 35%
SMA_PERIOD = 50       # Trend filter: 50-day moving average

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

BULL = ["2D In-Conflict", "Hammer"]
BEAR = ["2U In-Conflict", "Shooting Star"]
OUTSIDE = ["3 Green", "3 Red"]


# ---- Strat logic ------------------------------------------------------------
def strat_type(cur, prev):
    if cur.High > prev.High and cur.Low < prev.Low:
        return "3"
    if cur.High <= prev.High and cur.Low >= prev.Low:
        return "1"
    return "2U" if cur.High > prev.High else "2D"


def color(c):
    return 1 if c.Close > c.Open else -1 if c.Close < c.Open else 0


def wick_pattern(c):
    rng = c.High - c.Low
    if rng <= 0:
        return None
    lower = (min(c.Open, c.Close) - c.Low) / rng
    upper = (c.High - max(c.Open, c.Close)) / rng
    if lower >= WICK_RATIO:
        return "Hammer"
    if upper >= WICK_RATIO:
        return "Shooting Star"
    return None


def close_position(c):
    """Returns 0.0 (closed at Low) to 1.0 (closed at High)."""
    rng = c.High - c.Low
    return (c.Close - c.Low) / rng if rng > 0 else 0.5


def ftfc(df):
    """+1 if Day, Week and Month are all green, -1 if all red, else 0."""
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    colors = {color(d), color(w), color(m)}
    return colors.pop() if len(colors) == 1 else 0


# ---- scan -------------------------------------------------------------------
def download(tickers, chunk=100):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [t.replace(".", "-") for t in tickers[i:i + chunk]]
        frames.append(yf.download(part, period="2y", interval="1d", group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def scan(tickers):
    data = download(tickers)
    res = {k: [] for k in BULL + BEAR + OUTSIDE}
    levels = {}  # stores (High, Low) for trigger/stop calculation
    scanned = ftfc_up = ftfc_down = 0

    for t in tickers:
        try:
            df = data[t.replace(".", "-")].dropna()
        except KeyError:
            continue
        if len(df) < SMA_PERIOD + 5:
            continue
        scanned += 1

        cur, prev = df.iloc[-1], df.iloc[-2]
        avg_vol = df.Volume.iloc[-21:-1].mean()
        sma50 = df.Close.ewm(span=SMA_PERIOD, adjust=False).mean().iloc[-1]

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE) or cur.Volume < VOL_MULT * avg_vol:
            continue

        f = ftfc(df)
        ftfc_up += f > 0
        ftfc_down += f < 0

        kind, col, wp = strat_type(cur, prev), color(cur), wick_pattern(cur)
        c_pos = close_position(cur)

        # ---- BULL FILTERS: FTFC Green + Above SMA50 + Strong Upper Close ----
        is_bull_trend = (f == 1) and (cur.Close > sma50) and (c_pos >= CLOSE_STRENGTH)
        if is_bull_trend:
            if kind == "2D" and col > 0:
                res["2D In-Conflict"].append(t)
                levels[t] = (cur.High, cur.Low)
            if wp == "Hammer" and col >= 0:
                res["Hammer"].append(t)
                levels[t] = (cur.High, cur.Low)
            if kind == "3" and col > 0:
                res["Outside Green"].append(t)
                levels[t] = (cur.High, cur.Low)

        # ---- BEAR FILTERS: FTFC Red + Below SMA50 + Strong Lower Close ------
        is_bear_trend = (f == -1) and (cur.Close < sma50) and (c_pos <= (1 - CLOSE_STRENGTH))
        if is_bear_trend:
            if kind == "2U" and col < 0:
                res["2U In-Conflict"].append(t)
                levels[t] = (cur.High, cur.Low)
            if wp == "Shooting Star" and col <= 0:
                res["Shooting Star"].append(t)
                levels[t] = (cur.High, cur.Low)
            if kind == "3" and col < 0:
                res["Outside Red"].append(t)
                levels[t] = (cur.High, cur.Low)

    return res, levels, scanned, ftfc_up + ftfc_down


# ---- Discord ----------------------------------------------------------------
def post(payload):
    payload["username"] = "Daily Scanner"
    if os.environ.get("DRY_RUN"):
        print(json.dumps(payload, ensure_ascii=True, indent=1))
        return
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def block(emoji, title, names, res, levels, is_bull=True, per_msg=250):
    uniq = sorted({t for n in names for t in res[n]})
    if not uniq:
        return []
    parts = " · ".join(f"{n} {len(res[n])}" for n in names if res[n])
    msgs = []
    for i in range(0, len(uniq), per_msg):
        head = f"{emoji} **{title} ({len(uniq)})** · {parts}
" if i == 0 else ""
        # TradingView watchlist copy-paste block
        tv_list = f"```{','.join(uniq[i:i + per_msg])}```"
        # Entry Trigger & Stop levels breakdown
        lines = []
        for t in uniq[i:i + per_msg][:25]:  # limit detailed lines to avoid Discord char cap
            hi, lo = levels[t]
            if is_bull:
                lines.append(f"• **{t}**: Trigger > `{hi:.2f}` | Stop < `{lo:.2f}`")
            else:
                lines.append(f"• **{t}**: Trigger < `{lo:.2f}` | Stop > `{hi:.2f}`")
        details = "
".join(lines)
        msgs.append(f"{head}{tv_list}
{details}")
    return msgs


def main():
    res, levels, scanned, aligned = scan(TICKERS)
    bull = {t for n in BULL for t in res[n]}
    bear = {t for n in BEAR for t in res[n]}
    out = {t for n in OUTSIDE for t in res[n]}
    now = dt.datetime.now(TZ)

    embed = {
        "title": "📊 Daily Combo Scanner (Filtered)",
        "description": (
            f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M}

"
            f"📊 **Scan Summary:**
"
            f"Scanned: {scanned} | High-Prob Signals: {len(bull | bear | out)}
"
            f"🟢 BULL: {len(bull)} 🔴 BEAR: {len(bear)}

"
            f"Filters: FTFC Aligned + SMA50 + Top/Bottom 35% Close"
        ),
        "color": 0x4A7BD0,
        "footer": {"text": "Strat Ninja • Pro Filter"},
    }
    post({"embeds": [embed]})

    for text in (block("🟢", "BULL Daily", BULL, res, levels, is_bull=True)
                 + block("🔴", "BEAR Daily", BEAR, res, levels, is_bull=False)
                 + block("⚡", "3 Green", ["3 Green"], res, levels, is_bull=True)
                 + block("⚡", "3 Red", ["3 Red"], res, levels, is_bull=False)):
        post({"content": text})


if __name__ == "__main__":
    main()
