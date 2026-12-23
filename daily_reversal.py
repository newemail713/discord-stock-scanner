#!/usr/bin/env python3
"""Strat Daily Reversal (LONG ONLY • PRO FILTERED) -> Discord webhook."""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com_"
BOT_NAME = "DAILY_REVERSAL"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000   # $4B minimum market cap
REQUIRE_LOW_FIRST = True   # for 2D->3: daily low must occur before daily high
VOL_MULT = 1.2             # volume >= 1.2x 20-day avg for 2D->3
EMA_PERIOD = 50            # trend filter: 50-day EMA
SMA_LONG_PERIOD = 150      # macro trend reference: 150-day SMA
CLOSE_STRENGTH = 0.65      # close in top 35% for 2D->3
INSIDE_CLOSE_POS = 0.55    # close in top 45% for fresh inside bar (1)
NEW_LOW_WINDOW = 4         # new low can be 1 to 4 trading days ago
SWING_LOOKBACK = 10        # new low must undercut the prior 10 trading days
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

TICKERS = [
    "A", "AA", "AAL", "AAOI", "AAON", "AAPL", "ABBV", "ABNB", "ABT", "ACGL",
    "ACHR", "ACI", "ACM", "ACN", "ADBE", "ADC", "ADI", "ADM", "ADP", "ADSK",
    "ADT", "AEE", "AEIS", "AEP", "AFG", "AFL", "AFRM", "AGCO", "AGNC", "AGO",
    "AHR", "AIG", "AIT", "AIZ", "AJG", "AKAM", "ALAB", "ALB", "ALGM", "ALGN",
    "ALK", "ALL", "ALLE", "ALLY", "ALM", "ALNY", "ALSN", "AM", "AMAT", "AMCR",
    "AMD", "AME", "AMG", "AMGN", "AMH", "AMKR", "AMP", "AMT", "AMTM", "AMZN",
    "AN", "ANET", "ANT", "AON", "AOS", "APA", "APD", "APG", "APH", "APLD",
    "APO", "APP", "APPF", "APTV", "AR", "ARE", "ARES", "ARM", "ARMK", "ARW",
    "ARWR", "AS", "ASML", "ASND", "ASTS", "ATI", "ATO", "ATR", "AU", "AUGO",
    "AUR", "AVAV", "AVB", "AVGO", "AVT", "AVTR", "AVY", "AWI", "AWK", "AXON",
    "AXP", "AXS", "AXSM", "AXTA", "AYI", "AZN", "AZO", "BA", "BABA", "BAC",
    "BAH", "BALL", "BAM", "BAX", "BBIO", "BBWI", "BBY", "BC", "BDX", "BE",
    "BEN", "BEPC", "BF.B", "BFAM", "BG", "BHF", "BIDU", "BIIB", "BILL", "BIO",
    "BIRK", "BJ", "BKNG", "BKR", "BLDR", "BLK", "BLSH", "BMNR", "BMRN", "BMY",
    "BNY", "BOKF", "BR", "BRK.B", "BRKR", "BRO", "BROS", "BRX", "BSX", "BSY",
    "BURL", "BWA", "BWXT", "BX", "BXP", "BYD", "C", "CACC", "CACI", "CAG",
    "CAH", "CAI", "CAR", "CARR", "CART", "CASY", "CAT", "CAVA", "CB", "CBC",
    "CBOE", "CBRE", "CBSH", "CCC", "CCI", "CCJ", "CCK", "CCL", "CDE", "CDNS",
    "CDW", "CE", "CEG", "CELH", "CF", "CFG", "CFR", "CG", "CGNX", "CHD",
    "CHDN", "CHE", "CHH", "CHRD", "CHRW", "CHTR", "CHWY", "CHYM", "CI", "CIEN",
    "CINF", "CL", "CLF", "CLH", "CLSK", "CLX", "CMCSA", "CME", "CMG", "CMI",
    "CMS", "CNA", "CNC", "CNH", "CNM", "CNP", "COF", "COHR", "COIN", "COKE",
    "COLB", "COLD", "COLM", "COO", "COP", "COR", "CORT", "COST", "CPAY", "CPB",
    "CPNG", "CPRT", "CPT", "CR", "CRBG", "CRCL", "CRDO", "CRH", "CRL", "CRM",
    "CROX", "CRS", "CRUS", "CRWD", "CRWV", "CSCO", "CSGP", "CSL", "CSX", "CTAS",
    "CTSH", "CTVA", "CUBE", "CUZ", "CVNA", "CVS", "CVX", "CW", "CWEN", "CZR",
    "D", "DAL", "DAR", "DASH", "DBX", "DCI", "DD", "DDOG", "DDS", "DE",
    "DECK", "DELL", "DG", "DHI", "DHR", "DINO", "DIS", "DKNG", "DKS", "DLB",
    "DLR", "DLTR", "DOC", "DOCN", "DOCS", "DOCU", "DOV", "DOW", "DOX", "DPC",
    "DPZ", "DRI", "DRS", "DT", "DTE", "DTM", "DUK", "DUOL", "DVA", "DVN",
    "DXCM", "DY", "EBAY", "ECG", "ECHO", "ECL", "ED", "EEFT", "EFX", "EG",
    "EGP", "EHC", "EIX", "EL", "ELAN", "ELF", "ELS", "ELV", "EME", "EMN",
    "EMR", "ENPH", "ENSG", "ENTG", "EOG", "EPAM", "EPR", "EQH", "EQIX", "EQR",
    "EQT", "ES", "ESAB", "ESI", "ESS", "ESTC", "ETN", "ETR", "ETSY", "EVR",
    "EVRG", "EW", "EWBC", "EXC", "EXE", "EXEL", "EXLS", "EXP", "EXPD", "EXPE",
    "EXR", "F", "FAF", "FANG", "FAST", "FBIN", "FCN", "FCNCA", "FCX", "FDS",
    "FDX", "FDXF", "FE", "FERG", "FFIV", "FHB", "FHN", "FICO", "FIG", "FIGR",
    "FIS", "FISV", "FITB", "FIVE", "FIX", "FLEX", "FLS", "FLUT", "FN", "FNB",
    "FND", "FNF", "FORM", "FOXA", "FPS", "FR", "FRHC", "FRMI", "FRPT", "FRT",
    "FRVO", "FSLR", "FTAI", "FTNT", "FTV", "FWONA", "G", "GAP", "GD", "GDDY",
    "GE", "GEHC", "GEN", "GEV", "GFL", "GFS", "GGG", "GH", "GILD", "GIS",
    "GL", "GLPI", "GLW", "GLXY", "GM", "GME", "GMED", "GNRC", "GNTX", "GOOG",
    "GOOGL", "GPC", "GPK", "GPN", "GRAB", "GRMN", "GS", "GSAT", "GTES", "GTLB",
    "GWRE", "GXO", "H", "HAL", "HALO", "HAS", "HAYW", "HBAN", "HCA", "HD",
    "HEI", "HHH", "HIG", "HII", "HIMS", "HL", "HLI", "HLNE", "HLT", "HOLX",
    "HON", "HONA", "HOOD", "HPE", "HPQ", "HR", "HRB", "HRL", "HST", "HSY",
    "HUBB", "HUBS", "HUM", "HWM", "HXL", "IBKR", "IBM", "ICE", "IDA", "IDXX",
    "IESC", "IEX", "IFF", "ILMN", "INCY", "INGM", "INGR", "INIO", "INSM", "INTC",
    "INTU", "INVH", "IONQ", "IONS", "IP", "IPGP", "IQV", "IR", "IRDM", "IREN",
    "IRM", "ISRG", "IT", "ITT", "ITW", "IVZ", "J", "JAN", "JAZZ", "JBHT",
    "JBL", "JBS", "JCI", "JD", "JEF", "JHX", "JKHY", "JLL", "JMKE", "JNJ",
    "JOBY", "JPM", "KBR", "KD", "KDP", "KEX", "KEY", "KEYS", "KHC", "KIM",
    "KKR", "KLAC", "KMB", "KMI", "KMX", "KNSL", "KNX", "KO", "KR", "KRC",
    "KRMN", "KTOS", "KVYO", "L", "LAD", "LAMR", "LAZ", "LBRDA", "LBTYA", "LDOS",
    "LEA", "LECO", "LEN", "LFUS", "LH", "LHX", "LI", "LII", "LIN", "LINE",
    "LITE", "LKQ", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOAR", "LOPE",
    "LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW", "LYB",
    "LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MARA", "MAS", "MAT",
    "MBGL", "MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ", "MDT",
    "MDU", "MEDP", "MELI", "MET", "META", "MFP", "MGM", "MHK", "MIDD", "MKC",
    "MKL", "MKSI", "MKTX", "MLM", "MMM", "MNST", "MO", "MOD", "MOH", "MORN",
    "MOS", "MP", "MPC", "MPT", "MPWR", "MRK", "MRNA", "MRP", "MRSH", "MRVL",
    "MS", "MSA", "MSFT", "MSI", "MSM", "MSTR", "MTB", "MTCH", "MTD", "MTDR",
    "MTG", "MTSI", "MTZ", "MU", "NBIS", "NBIX", "NCLH", "NDAQ", "NDSN", "NEE",
    "NEM", "NET", "NEU", "NFG", "NFLX", "NI", "NIO", "NKE", "NLY", "NOC",
    "NOW", "NRG", "NSC", "NTAP", "NTRA", "NTRS", "NU", "NUE", "NVDA", "NVO",
    "NVR", "NVS", "NVST", "NWL", "NXPI", "NYT", "O", "OC", "ODFL", "OGE",
    "OGN", "OHI", "OKE", "OKLO", "OKTA", "OLED", "OLLI", "OLN", "OMC", "OMF",
    "ON", "ONB", "ONTO", "ORCL", "ORI", "ORLY", "OSK", "OTIS", "OVV", "OWL",
    "OXY", "OZK", "P", "PAG", "PANW", "PATH", "PAYC", "PAYX", "PB", "PBF",
    "PCAR", "PCG", "PCOR", "PCTY", "PDD", "PEG", "PEGA", "PEN", "PENN", "PEP",
    "PFE", "PFG", "PFGC", "PG", "PGR", "PH", "PHM", "PII", "PINC", "PINS",
    "PKG", "PLAB", "PLD", "PLNT", "PLTR", "PM", "PNC", "PNFP", "PNR", "PNW",
    "PODD", "POOL", "POST", "PPC", "PPG", "PPL", "PR", "PRGO", "PRI", "PRU",
    "PSA", "PSN", "PSX", "PTC", "PTEN", "PWR", "PYPL", "QCOM", "QDEL", "QGEN",
    "QS", "QSR", "R", "RACE", "RARE", "RBA", "RBC", "RBLX", "RCL", "RDDT",
    "RDN", "REG", "REGN", "REXR", "RF", "RGA", "RGEN", "RH", "RHI", "RHP",
    "RIG", "RIOT", "RIVN", "RJF", "RKLB", "RL", "RLI", "RMD", "RNG", "RNR",
    "ROIV", "ROK", "ROKU", "ROL", "ROP", "ROST", "RPM", "RRC", "RRX", "RS",
    "RSG", "RTX", "RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC", "SAM", "SAP",
    "SARO", "SBAC", "SBUX", "SCCO", "SCHL", "SCHW", "SCI", "SE", "SEB", "SEIC",
    "SF", "SFM", "SGI", "SHC", "SHEL", "SHOP", "SHW", "SIRI", "SITE", "SJM",
    "SLB", "SLG", "SLGN", "SLM", "SM", "SMCI", "SMG", "SNA", "SNDR", "SNOW",
    "SNPS", "SNX", "SNY", "SO", "SOFI", "SON", "SONY", "SOUN", "SPCX", "SPG",
    "SPGI", "SPOT", "SPSC", "SR", "SRE", "SRPT", "SSB", "SSD", "SSNC", "ST",
    "STAG", "STE", "STLA", "STLD", "STM", "STT", "STWD", "STX", "STZ", "SUI",
    "SUN", "SW", "SWK", "SWKS", "SYF", "SYK", "SYY", "T", "TAP", "TDC",
    "TDG", "TDY", "TEAM", "TECH", "TEL", "TEM", "TER", "TFC", "TFX", "TGT",
    "THC", "THG", "THO", "TIGO", "TJX", "TKO", "TKR", "TLN", "TM", "TMO",
    "TMUS", "TNL", "TOST", "TPG", "TPL", "TPR", "TREX", "TRGP", "TRMB", "TRN",
    "TRNO", "TROW", "TRU", "TRV", "TSCO", "TSLA", "TSM", "TSN", "TT", "TTD",
    "TTEK", "TTWO", "TW", "TWLO", "TXN", "TXRH", "TXT", "TYL", "U", "UAL",
    "UBER", "UDR", "UE", "UEC", "UHAL", "UHS", "UI", "UL", "ULTA", "UNH",
    "UNM", "UNP", "UPS", "UPST", "URI", "USB", "USFD", "UTHR", "V", "VAC",
    "VAL", "VEEV", "VFC", "VICI", "VIK", "VIRT", "VLO", "VMC", "VMI", "VNO",
    "VNOM", "VNT", "VOYA", "VRSK", "VRSN", "VRT", "VRTX", "VST", "VTR", "VTRS",
    "VVV", "VZ", "W", "WAB", "WAL", "WAT", "WBS", "WCC", "WCN", "WDAY",
    "WDC", "WEC", "WELL", "WEN", "WERN", "WEX", "WFC", "WFG", "WFRD", "WH",
    "WHR", "WING", "WK", "WLK", "WM", "WMB", "WMS", "WMT", "WOLF", "WOOF",
    "WPC", "WRB", "WSC", "WSM", "WSO", "WST", "WTFC", "WTM", "WTRG", "WTS",
    "WTW", "WU", "WWD", "WY", "WYNN", "XEL", "XOM", "XPEV", "XPO", "XRAY",
    "XYL", "XYZ", "YETI", "YUM", "Z", "ZBH", "ZBRA", "ZION", "ZM", "ZS",
    "ZTS", "ZWS",
]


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
        info = tk.info or {}
        mcap = info.get("marketCap")
        return float(mcap) if mcap and mcap > 0 else None
    except Exception:
        return None


def format_mcap(mcap):
    if mcap is None:
        return "Manual Check ⚠️"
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
    mad_tp = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad_tp.replace(0, float("nan")))).iloc[-1])

    sma150 = float(close.rolling(SMA_LONG_PERIOD).mean().iloc[-1]) if len(df) >= SMA_LONG_PERIOD else None
    high_20d = float(high.iloc[-21:-1].max()) if len(df) >= 21 else None

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
        "sma150": sma150 if (sma150 is not None and pd.notna(sma150)) else None,
        "high_20d": high_20d if (high_20d is not None and pd.notna(high_20d)) else None,
    }


def is_ftfc_green(df):
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    return (d.Close > d.Open) and (w.Close > w.Open) and (m.Close > m.Open)


def find_recent_new_low(df):
    """Checks if a fresh 10-day Swing Low occurred 1 to 4 trading days ago (before today),
    and no subsequent candle broke below that low."""
    n = len(df)
    if n < SWING_LOOKBACK + NEW_LOW_WINDOW + 2:
        return None

    lows = df["Low"].values
    for days_ago in range(1, NEW_LOW_WINDOW + 1):
        idx = n - 1 - days_ago
        cand_low = float(lows[idx])
        prior_min = float(lows[idx - SWING_LOOKBACK:idx].min())
        after_min = float(lows[idx + 1:].min())
        if cand_low < prior_min and after_min >= cand_low:
            return days_ago, cand_low
    return None


def scan():
    daily = download(TICKERS, "1d", "1y")
    outside_cands = []
    inside_cands = []
    scanned = 0

    for t in TICKERS:
        df = get(daily, yahoo(t))
        if df is None or len(df) < EMA_PERIOD + 5:
            continue
        scanned += 1
        cur, prev, prev2 = df.iloc[-1], df.iloc[-2], df.iloc[-3]

        if not (MIN_PRICE <= cur.Close <= MAX_PRICE):
            continue

        avg_vol = float(df.Volume.iloc[-21:-1].mean())
        vol_ratio = float(cur.Volume / avg_vol) if avg_vol > 0 else 0.0
        ema50 = float(df.Close.ewm(span=EMA_PERIOD, adjust=False).mean().iloc[-1])
        rng = float(cur.High - cur.Low)
        if rng <= 0:
            continue
        close_pos = float((cur.Close - cur.Low) / rng)

        # ---- SETUP 1: 2D -> 3 Bullish Outside Reversal -----------------------
        is_outside_3 = (cur.Low < prev.Low) and (cur.High > prev.High) and (cur.Close > cur.Open)
        if (
            is_outside_3
            and cur.Volume >= VOL_MULT * avg_vol
            and cur.Close > ema50
            and is_ftfc_green(df)
            and close_pos >= CLOSE_STRENGTH
        ):
            outside_cands.append({
                "setup": "2D->3",
                "t": t,
                "price": float(cur.Close),
                "high": float(cur.High),
                "low": float(cur.Low),
                "risk": rng,
                "range_pct": float((rng / cur.Low) * 100),
                "ref_pct": float((cur.Close / prev.High - 1) * 100),
                "vol_ratio": vol_ratio,
                "ind": calc_indicators(df),
                "final": True,
                "low_first": None,
                "mcap": None,
            })
            continue

        # ---- SETUP 2: Fresh Inside Bar (1) after Recent New Low (1-4d ago) ---
        cur_is_1 = (cur.High <= prev.High) and (cur.Low >= prev.Low) and (cur.Close > cur.Open)
        prev_not_1 = not (prev.High <= prev2.High and prev.Low >= prev2.Low)
        if (
            cur_is_1
            and prev_not_1
            and cur.Close > ema50
            and close_pos >= INSIDE_CLOSE_POS
        ):
            swing_low_info = find_recent_new_low(df)
            if swing_low_info is not None:
                days_ago, swing_low_px = swing_low_info
                agg = {"Open": "first", "Close": "last"}
                w = df.resample("W-FRI").agg(agg).iloc[-1]
                m = df.resample("MS").agg(agg).iloc[-1]
                if (w.Close > w.Open) or (m.Close > m.Open):
                    inside_cands.append({
                        "setup": "NEW_LOW->1",
                        "t": t,
                        "price": float(cur.Close),
                        "high": float(cur.High),
                        "low": float(cur.Low),
                        "days_ago": days_ago,
                        "swing_low": swing_low_px,
                        "risk": rng,
                        "range_pct": float((rng / cur.Low) * 100),
                        "ref_pct": float((cur.Close / swing_low_px - 1) * 100),
                        "vol_ratio": vol_ratio,
                        "ind": calc_indicators(df),
                        "final": True,
                        "low_first": None,
                        "mcap": None,
                    })

    # Intraday 15m Low-Before-High check ONLY for 2D->3 Outside Reversals
    if outside_cands:
        intra = download([c["t"] for c in outside_cands], "15m", "5d")
        for c in outside_cands:
            idf = get(intra, yahoo(c["t"]))
            if idf is None or idf.empty:
                continue
            c["final"] = bool(idf.index[-1].time() >= dt.time(15, 45))
            day = idf[idf.index.date == idf.index[-1].date()]
            c["low_first"] = bool(day.Low.idxmin() < day.High.idxmax())

    if REQUIRE_LOW_FIRST:
        outside_cands = [c for c in outside_cands if c["low_first"] is not False]

    # Market Cap >= $4B filter for both groups
    final_outside = []
    for c in outside_cands:
        mcap = get_market_cap(c["t"])
        if mcap is not None and mcap < MIN_MCAP:
            continue
        c["mcap"] = mcap
        final_outside.append(c)

    final_inside = []
    for c in inside_cands:
        mcap = get_market_cap(c["t"])
        if mcap is not None and mcap < MIN_MCAP:
            continue
        c["mcap"] = mcap
        final_inside.append(c)

    final_outside.sort(key=lambda c: c["ref_pct"], reverse=True)
    final_inside.sort(key=lambda c: (c["days_ago"], -c["vol_ratio"]))
    return final_outside, final_inside, scanned


def post(payload):
    payload["username"] = BOT_NAME
    if os.environ.get("DRY_RUN"):
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    while True:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1))
            continue
        r.raise_for_status()
        return


def build_stock_embed(c):
    ind = c["ind"]
    hi, lo, risk = c["high"], c["low"], max(c["risk"], 0.01)
    is_inside = (c["setup"] == "NEW_LOW->1")

    if is_inside:
        tp1 = hi + 1.5 * risk
        tp2 = hi + 2.5 * risk
        days_txt = "אתמול" if c["days_ago"] == 1 else f"לפני {c['days_ago']} ימים"
        setup_title = f"Fresh Inside Bar (1) • שפל חדש {days_txt}"
        header_stat = f"**Price:** `${c['price']:.2f}` (`+{c['ref_pct']:.2f}%` מהשפל `${c['swing_low']:.2f}` {days_txt}) • **Vol:** `{c['vol_ratio']:.1f}x`"
        tp_line = f"**Targets:** `TP1 (1.5R): ${tp1:.2f}` | `TP2 (2.5R): ${tp2:.2f}`"
        tip = f"💡 נר פנימי טרי (1) לאחר קביעת נמוך חדש ({days_txt}) — כניסה אך ורק בפריצת הגבוה של הנר הפנימי עם סטופ מתחת לנמוך שלו."
    else:
        tp1 = hi + 1.0 * risk
        tp2 = hi + 2.0 * risk
        tp_atr = hi + ind["atr"] if ind["atr"] else tp1
        status = "Closed ✅" if c["final"] else "Intraday ⏳"
        setup_title = "2D → 3 Outside Reversal"
        header_stat = f"**Price:** `${c['price']:.2f}` (`{c['ref_pct']:+.2f}%` vs Y-Hi) • **Vol:** `{c['vol_ratio']:.1f}x` • {status}"
        tp_line = f"**Targets:** `TP1 (1R): ${tp1:.2f}` | `TP2 (2R): ${tp2:.2f}` | `+1 ATR: ${tp_atr:.2f}`"
        tip = "💡 נר חוץ שורי לאחר איסוף נזילות מתחת לנמוך של אתמול — מימוש מדורג ב-TP1 ו-TP2."

    missing = []
    atr_str = f"${ind['atr']:.2f} ({(ind['atr'] / c['price']) * 100:.1f}%)" if ind["atr"] else "N/A"
    if not ind["atr"]:
        missing.append("ATR")
    rsi_str = f"{ind['rsi']:.1f}" if ind["rsi"] is not None else "N/A"
    if ind["rsi"] is None:
        missing.append("RSI")
    cci_str = f"{ind['cci']:.0f}" if ind["cci"] is not None else "N/A"
    if ind["cci"] is None:
        missing.append("CCI")

    if ind["sma150"] is not None:
        sma_rel = "Above" if c["price"] > ind["sma150"] else "Below"
        sma150_str = f"{sma_rel} 150SMA (${ind['sma150']:.2f})"
    else:
        sma150_str = "150SMA N/A"
        missing.append("150SMA")

    if c["mcap"] is None:
        missing.append("MCap")

    if ind["cci"] is not None and ind["cci"] >= 100:
        tip += " מומנטום חזק ב-CCI תומך בהמשך."

    desc_lines = [
        header_stat,
        f"**Setup:** `Trig > ${hi:.2f}` | `Stop < ${lo:.2f}` | Risk `${risk:.2f}` (`{c['range_pct']:.1f}%`)",
        tp_line,
        f"**Indicators:** `ATR: {atr_str}` • `RSI: {rsi_str}` • `CCI: {cci_str}` • `{sma150_str}`",
        tip,
    ]
    if missing:
        desc_lines.append(f"⚠️ לבדיקה ידנית — חסר נתון: {', '.join(missing)}")

    return {
        "title": f"🟢 LONG  |  {c['t']}  ({format_mcap(c['mcap'])})  —  {setup_title}",
        "description": NL.join(desc_lines),
        "color": 0x2ECC71 if not is_inside else 0x3498DB,
    }


def main():
    outside_cands, inside_cands, scanned = scan()
    now = dt.datetime.now(TZ)
    total = len(outside_cands) + len(inside_cands)

    embed = {
        "title": f"🔄 Strat Daily Reversal — LONG ONLY ({total})",
        "description": NL.join([
            f"📅 **{now:%d-%m-%Y}**  ⏰ **{now:%H:%M} IL**",
            f"🔍 נסרקו: **{scanned}** מניות | עברו סינון (`$4B+`): **{total}**",
            f"🟢 **2D → 3 Outside Reversal:** `{len(outside_cands)}` | 🔵 **Fresh Inside Bar (1) אחרי נמוך חדש (1–4 ימים):** `{len(inside_cands)}`",
        ]),
        "color": 0x2ECC71 if total > 0 else 0x808080,
        "footer": {"text": "Strat Ninja • 2D->3 & Fresh Inside Bar (Long Only)"},
    }
    post({"embeds": [embed]})

    if outside_cands:
        tickers_str = ",".join(c["t"] for c in outside_cands)
        post({"content": f"🟢 **2D → 3 Outside Reversal ({len(outside_cands)})**{NL}```{tickers_str}```"})
        for i in range(0, len(outside_cands), 5):
            post({"embeds": [build_stock_embed(c) for c in outside_cands[i:i + 5]]})

    if inside_cands:
        if outside_cands:
            post({"content": "**━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━**"})
        tickers_str = ",".join(c["t"] for c in inside_cands)
        post({"content": f"🔵 **Fresh Inside Bar (1) אחרי נמוך חדש (1–4 ימים) ({len(inside_cands)})**{NL}```{tickers_str}```"})
        for i in range(0, len(inside_cands), 5):
            post({"embeds": [build_stock_embed(c) for c in inside_cands[i:i + 5]]})


if __name__ == "__main__":
    main()
