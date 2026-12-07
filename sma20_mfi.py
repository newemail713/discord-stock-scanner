#!/usr/bin/env python3
"""StratNinja SMA20 + MFI (Pro) - oversold / overbought stocks with confirmed
reversal bars, trend filter, and risk levels -> Discord webhook.

Two conditions must hold together (money flow + price action):
  1. Money flow   - MFI(14) was oversold (<= 20) / overbought (>= 80) within the
                    last MFI_LOOKBACK daily bars.
  2. Price action - the last daily bar is a strong reversal bar:
        LONG : lower low than yesterday, green candle, closes above yesterday's close,
               strong upper close (>= 55% of bar range)
        SHORT: higher high than yesterday, red candle, closes below yesterday's close,
               strong lower close (<= 45% of bar range)
SMA20 is the target: requires at least MIN_DIST_PCT % room to SMA20.

pip install yfinance pandas requests tzdata
1. python sma20_mfi.py   (run after the US close, so the daily bar and its volume are final)
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python sma20_mfi.py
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
WEBHOOK_URL = "https://discord.com/api/webhooks/1570179649340702841/2i9qtgYJru1s_3r2JJ46A9yhoszVjgPwWNvyI49Vtmh-HoaC9svSbnuiEPa33h7kGvD-"
BOT_NAME = "StratNinja_SMA20_MFI"
MIN_PRICE, MAX_PRICE = 2, 2000
MFI_LEN = 14
MFI_OVERSOLD, MFI_OVERBOUGHT = 20, 80
MFI_LOOKBACK = 3        # the extreme may be on the reversal bar or one of the 2 bars before it
SMA_LEN = 20
TREND_SMA_LEN = 200     # major trend filter (SMA200)
MIN_DIST_PCT = 1.5      # minimum distance (%) to SMA20 target so there is enough room
CLOSE_STRENGTH = 0.55   # close must be in top 45% of bar range (LONG) or bottom 45% (SHORT)
VOL_MULT = 1.2          # volume >= 1.2x 20-day avg marks institutional confirmation (⚡)
MAX_ROWS = 20           # rows shown in each embed (the copy-paste list has up to 150)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:  # Windows without tzdata -> use the PC clock
    TZ = None

SIDES = {  # side -> (dot, embed colour, condition line, explanation line)
    "LONG": ("🟢", 0x57F287,
             f"💧 MFI({MFI_LEN}) ≤ {MFI_OVERSOLD} + בר היפוך עולה חזק (סגירה בחצי העליון)",
             f"📈 **לונג** = מרחק ≥ {MIN_DIST_PCT:g}% ליעד SMA20 | 🏆 עם מגמת SMA200 | ⚡ ווליום גבוה"),
    "SHORT": ("🔴", 0xED4245,
              f"💧 MFI({MFI_LEN}) ≥ {MFI_OVERBOUGHT} + בר היפוך יורד חזק (סגירה בחצי התחתון)",
              f"📉 **שורט** = מרחק ≥ {MIN_DIST_PCT:g}% ליעד SMA20 | 🏆 עם מגמת SMA200 | ⚡ ווליום גבוה"),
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


# ---- signal -----------------------------------------------------------------
def mfi(df, n=MFI_LEN):
    """Money Flow Index: volume-weighted RSI on the typical price."""
    tp = (df.High + df.Low + df.Close) / 3
    flow = tp * df.Volume
    delta = tp.diff()
    pos = flow.where(delta > 0, 0.0).rolling(n).sum()
    neg = flow.where(delta < 0, 0.0).rolling(n).sum()
    return 100 - 100 / (1 + pos / neg)


def close_position(c):
    """0.0 = closed at bar Low, 1.0 = closed at bar High."""
    rng = float(c.High - c.Low)
    return float(c.Close - c.Low) / rng if rng > 0 else 0.5


def signal(df):
    """Returns dict of metrics for the last bar, or None."""
    if len(df) < SMA_LEN + MFI_LEN + 2:
        return None
    cur, prev = df.iloc[-1], df.iloc[-2]
    price = float(cur.Close)
    if not (MIN_PRICE <= price <= MAX_PRICE):
        return None

    recent = mfi(df).iloc[-MFI_LOOKBACK:]
    if recent.isna().any():
        return None

    sma20 = float(df.Close.iloc[-SMA_LEN:].mean())
    dist = (sma20 / price - 1) * 100  # + = SMA20 above price (long target), - = below (short target)

    # Trend & volume confirmation badges
    has_sma200 = len(df) >= TREND_SMA_LEN
    sma200 = float(df.Close.iloc[-TREND_SMA_LEN:].mean()) if has_sma200 else None
    avg_vol = float(df.Volume.iloc[-21:-1].mean())
    high_vol = (avg_vol > 0) and (float(cur.Volume) >= VOL_MULT * avg_vol)
    c_pos = close_position(cur)

    # LONG: oversold MFI + lower low + green bar + close > prev close + strong upper close + room to SMA20
    if (recent.min() <= MFI_OVERSOLD and cur.Low < prev.Low and cur.Close > cur.Open
            and cur.Close > prev.Close and c_pos >= CLOSE_STRENGTH and dist >= MIN_DIST_PCT):
        with_trend = (price > sma200) if sma200 is not None else False
        return {
            "side": "LONG",
            "price": price,
            "mfi": float(recent.min()),
            "dist": dist,
            "sma20": sma20,
            "trig": float(cur.High),
            "stop": float(cur.Low),
            "with_trend": with_trend,
            "high_vol": high_vol,
        }

    # SHORT: overbought MFI + higher high + red bar + close < prev close + strong lower close + room to SMA20
    if (recent.max() >= MFI_OVERBOUGHT and cur.High > prev.High and cur.Close < cur.Open
            and cur.Close < prev.Close and c_pos <= (1 - CLOSE_STRENGTH) and (-dist) >= MIN_DIST_PCT):
        with_trend = (price < sma200) if sma200 is not None else False
        return {
            "side": "SHORT",
            "price": price,
            "mfi": float(recent.max()),
            "dist": dist,
            "sma20": sma20,
            "trig": float(cur.Low),
            "stop": float(cur.High),
            "with_trend": with_trend,
            "high_vol": high_vol,
        }

    return None


def scan():
    data = download(TICKERS, "1d", "2y")
    found, scanned = {"LONG": [], "SHORT": []}, 0
    for t in TICKERS:
        df = get(data, yahoo(t))
        if df is None or len(df) < 60:
            continue
        scanned += 1
        res = signal(df)
        if res:
            res["t"] = t
            found[res["side"]].append(res)

    # Prioritize: 1) With SMA200 trend, 2) High volume, 3) Most extreme MFI
    found["LONG"].sort(key=lambda r: (not r["with_trend"], not r["high_vol"], r["mfi"]))
    found["SHORT"].sort(key=lambda r: (not r["with_trend"], not r["high_vol"], -r["mfi"]))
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


def main():
    found, scanned = scan()
    now = dt.datetime.now(TZ)
    nl, ns = len(found["LONG"]), len(found["SHORT"])

    for side, (dot, color, condition, explain) in SIDES.items():
        rows = found[side]
        desc = (f"📅 {now:%d/%m/%Y %H:%M} IL\n"
                f"סרקנו: **{scanned}** | 🟢 לונג: **{nl}** | 🔴 שורט: **{ns}**\n"
                f"{condition}\n{explain}")
        if rows:
            w = max(len(r["t"]) for r in rows[:MAX_ROWS])
            lines = []
            for r in rows[:MAX_ROWS]:
                badges = ("🏆" if r["with_trend"] else "") + ("⚡" if r["high_vol"] else "")
                badges = f" {badges}" if badges else ""
                lines.append(
                    f"`{r['t']:<{w}}`{badges} ${r['price']:,.2f} | MFI {r['mfi']:.0f} | "
                    f"→ SMA20 {r['dist']:+.1f}% | Trig `{r['trig']:.2f}` | Stop `{r['stop']:.2f}`"
                )
            if len(rows) > MAX_ROWS:
                lines.append(f"… +{len(rows) - MAX_ROWS}")
            paste = ",".join(r["t"] for r in rows[:150])
            desc += f"\n\n**{side} · {len(rows)}**\n" + "\n".join(lines)
            desc += f"\n\n📋 **Tickers (copy-paste)**\n```{paste}```"
        else:
            desc += "\n\nאין סיגנלים."
        post({"embeds": [{
            "title": f"{dot} SMA20 + MFI (Pro) — {side.title()} [Daily]",
            "description": desc,
            "color": color,
            "footer": {"text": f"MFI({MFI_LEN}) · SMA20 target ≥{MIN_DIST_PCT:g}% · StratNinja"},
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        }]})


if __name__ == "__main__":
    main()
