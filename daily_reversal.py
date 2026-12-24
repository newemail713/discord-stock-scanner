#!/usr/bin/env python3
"""Strat Daily Reversal (LONG ONLY - PRO FILTERED) -> Clean Discord Embed Cards."""
import datetime as dt
import json
import os
import time
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1570177602956697650/AM1fTJP8LAtmdr9fMeHpEfr0l3DU_kZKgcFbhdkA-f9c62xB0DBEv2sS6fR1bFmM981_"
BOT_NAME = "DAILY_REVERSAL"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
REQUIRE_LOW_FIRST = True
VOL_MULT = 1.2
EMA_PERIOD = 50
SMA_LONG_PERIOD = 150
CLOSE_STRENGTH = 0.65
INSIDE_CLOSE_POS = 0.55
NEW_LOW_WINDOW = 5
MACRO_LOW_LOOKBACK = 63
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
    "ALK", "ALL", "ALLE", "ALLY", "ALNY", "ALSN", "AM", "AMAT", "AMCR", "AMD",
    "AME", "AMG", "AMGN", "AMH", "AMKR", "AMP", "AMT", "AMTM", "AMZN", "AN",
    "ANET", "ANT", "AON", "AOS", "APA", "APD", "APG", "APH", "APLD", "APO",
    "APP", "APPF", "APTV", "AR", "ARE", "ARES", "ARM", "ARMK", "ARW", "ARWR",
    "AS", "ASML", "ASND", "ASTS", "ATI", "ATO", "ATR", "AU", "AUGO", "AUR",
    "AVAV", "AVB", "AVGO", "AVT", "AVTR", "AVY", "AWI", "AWK", "AXON", "AXP",
    "AXS", "AXSM", "AXTA", "AYI", "AZN", "AZO", "BA", "BABA", "BAC", "BAH",
    "BALL", "BAM", "BAX", "BBIO", "BBWI", "BBY", "BC", "BDX", "BE", "BEN",
    "BEPC", "BF.B", "BFAM", "BG", "BHF", "BIDU", "BIIB", "BILL", "BIO", "BIRK",
    "BJ", "BKNG", "BKR", "BLDR", "BLK", "BLSH", "BMNR", "BMRN", "BMY", "BNY",
    "BOKF", "BR", "BRK.B", "BRKR", "BRO", "BROS", "BRX", "BSX", "BSY", "BURL",
    "BWA", "BWXT", "BX", "BXP", "BYD", "C", "CACC", "CACI", "CAG", "CAH",
    "CAR", "CARR", "CART", "CASY", "CAT", "CAVA", "CB", "CBOE", "CBRE", "CBSH",
    "CCC", "CCI", "CCJ", "CCK", "CCL", "CDE", "CDNS", "CDW", "CE", "CEG",
    "CELH", "CF", "CFG", "CFR", "CG", "CGNX", "CHD", "CHDN", "CHE", "CHH",
    "CHRD", "CHRW", "CHTR", "CHWY", "CHYM", "CI", "CIEN", "CINF", "CL", "CLF",
    "CLH", "CLSK", "CLX", "CMCSA", "CME", "CMG", "CMI", "CMS", "CNA", "CNC",
    "CNH", "CNM", "CNP", "COF", "COHR", "COIN", "COKE", "COLB", "COLD", "COLM",
    "COO", "COP", "COR", "CORT", "COST", "CPAY", "CPB", "CPNG", "CPRT", "CPT",
    "CR", "CRBG", "CRCL", "CRDO", "CRH", "CRL", "CRM", "CROX", "CRS", "CRUS",
    "CRWD", "CRWV", "CSCO", "CSGP", "CSL", "CSX", "CTAS", "CTSH", "CTVA", "CUBE",
    "CUZ", "CVNA", "CVS", "CVX", "CW", "CWEN", "CZR", "D", "DAL", "DAR",
    "DASH", "DBX", "DCI", "DD", "DDOG", "DDS", "DE", "DECK", "DELL", "DG",
    "DHI", "DHR", "DINO", "DIS", "DKNG", "DKS", "DLB", "DLR", "DLTR", "DOC",
    "DOCN", "DOCS", "DOCU", "DOV", "DOW", "DOX", "DPZ", "DRI", "DRS", "DT",
    "DTE", "DTM", "DUK", "DUOL", "DVA", "DVN", "DXCM", "DY", "EBAY", "ECG",
    "ECHO", "ECL", "ED", "EEFT", "EFX", "EG", "EGP", "EHC", "EIX", "EL",
    "ELAN", "ELF", "ELS", "ELV", "EME", "EMN", "EMR", "ENPH", "ENSG", "ENTG",
    "EOG", "EPAM", "EPR", "EQH", "EQIX", "EQR", "EQT", "ES", "ESAB", "ESI",
    "ESS", "ESTC", "ETN", "ETR", "ETSY", "EVR", "EVRG", "EW", "EWBC", "EXC",
    "EXE", "EXEL", "EXLS", "EXP", "EXPD", "EXPE", "EXR", "F", "FAF", "FANG",
    "FAST", "FBIN", "FCN", "FCNCA", "FCX", "FDS", "FDX", "FE", "FERG", "FFIV",
    "FHB", "FHN", "FICO", "FIG", "FIGR", "FIS", "FISV", "FITB", "FIVE", "FIX",
    "FLEX", "FLS", "FLUT", "FN", "FNB", "FND", "FNF", "FORM", "FOXA", "FR",
    "FRHC", "FRMI", "FRPT", "FRT", "FRVO", "FSLR", "FTAI", "FTNT", "FTV", "FWONA",
    "G", "GAP", "GD", "GDDY", "GE", "GEHC", "GEN", "GEV", "GFL", "GFS",
    "GGG", "GH", "GILD", "GIS", "GL", "GLPI", "GLW", "GLXY", "GM", "GME",
    "GMED", "GNRC", "GNTX", "GOOG", "GOOGL", "GPC", "GPK", "GPN", "GRAB", "GRMN",
    "GS", "GSAT", "GTES", "GTLB", "GWRE", "GXO", "H", "HAL", "HALO", "HAS",
    "HAYW", "HBAN", "HCA", "HD", "HEI", "HHH", "HIG", "HII", "HIMS", "HL",
    "HLI", "HLNE", "HLT", "HON", "HOOD", "HPE", "HPQ", "HR", "HRB", "HRL",
    "HST", "HSY", "HUBB", "HUBS", "HUM", "HWM", "HXL", "IBKR", "IBM", "ICE",
    "IDA", "IDXX", "IESC", "IEX", "IFF", "ILMN", "INCY", "INGM", "INGR", "INSM",
    "INTC", "INTU", "INVH", "IONQ", "IONS", "IP", "IPGP", "IQV", "IR", "IRDM",
    "IREN", "IRM", "ISRG", "IT", "ITT", "ITW", "IVZ", "J", "JAN", "JAZZ",
    "JBHT", "JBL", "JBS", "JCI", "JD", "JEF", "JHX", "JKHY", "JLL", "JNJ",
    "JOBY", "JPM", "KBR", "KD", "KDP", "KEX", "KEY", "KEYS", "KHC", "KIM",
    "KKR", "KLAC", "KMB", "KMI", "KMX", "KNSL", "KNX", "KO", "KR", "KRC",
    "KRMN", "KTOS", "KVYO", "L", "LAD", "LAMR", "LAZ", "LBRDA", "LBTYA", "LDOS",
    "LEA", "LECO", "LEN", "LFUS", "LH", "LHX", "LI", "LII", "LIN", "LINE",
    "LITE", "LKQ", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOAR", "LOPE",
    "LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW", "LYB",
    "LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MARA", "MAS", "MAT",
    "MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ", "MDT", "MDU",
    "MEDP", "MELI", "MET", "META", "MGM", "MHK", "MIDD", "MKC", "MKL", "MKSI",
    "MKTX", "MLM", "MMM", "MNST", "MO", "MOD", "MOH", "MORN", "MOS", "MP",
    "MPC", "MPT", "MPWR", "MRK", "MRNA", "MRP", "MRSH", "MRVL", "MS", "MSA",
    "MSFT", "MSI", "MSM", "MSTR", "MTB", "MTCH", "MTD", "MTDR", "MTG", "MTSI",
    "MTZ", "MU", "NBIS", "NBIX", "NCLH", "NDAQ", "NDSN", "NEE", "NEM", "NET",
    "NEU", "NFG", "NFLX", "NI", "NIO", "NKE", "NLY", "NOC", "NOW", "NRG",
    "NSC", "NTAP", "NTRA", "NTRS", "NU", "NUE", "NVDA", "NVO", "NVR", "NVS",
    "NVST", "NWL", "NXPI", "NYT", "O", "OC", "ODFL", "OGE", "OGN", "OHI",
    "OKE", "OKLO", "OKTA", "OLED", "OLLI", "OLN", "OMC", "OMF", "ON", "ONB",
    "ONTO", "ORCL", "ORI", "ORLY", "OSK", "OTIS", "OVV", "OWL", "OXY", "OZK",
    "P", "PAG", "PANW", "PATH", "PAYC", "PAYX", "PB", "PBF", "PCAR", "PCG",
    "PCOR", "PCTY", "PDD", "PEG", "PEGA", "PEN", "PENN", "PEP", "PFE", "PFG",
    "PFGC", "PG", "PGR", "PH", "PHM", "PII", "PINC", "PINS", "PKG", "PLAB",
    "PLD", "PLNT", "PLTR", "PM", "PNC", "PNFP", "PNR", "PNW", "PODD", "POOL",
    "POST", "PPC", "PPG", "PPL", "PR", "PRGO", "PRI", "PRU", "PSA", "PSN",
    "PSX", "PTC", "PTEN", "PWR", "PYPL", "QCOM", "QDEL", "QGEN", "QS", "QSR",
    "R", "RACE", "RARE", "RBA", "RBC", "RBLX", "RCL", "RDDT", "RDN", "REG",
    "REGN", "REXR", "RF", "RGA", "RGEN", "RH", "RHI", "RHP", "RIG", "RIOT",
    "RIVN", "RJF", "RKLB", "RL", "RLI", "RMD", "RNG", "RNR", "ROIV", "ROK",
    "ROKU", "ROL", "ROP", "ROST", "RPM", "RRC", "RRX", "RS", "RSG", "RTX",
    "RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC", "SAM", "SAP", "SARO", "SBAC",
    "SBUX", "SCCO", "SCHL", "SCHW", "SCI", "SE", "SEB", "SEIC", "SF", "SFM",
    "SGI", "SHC", "SHEL", "SHOP", "SHW", "SIRI", "SITE", "SJM", "SLB", "SLG",
    "SLGN", "SLM", "SM", "SMCI", "SMG", "SNA", "SNDR", "SNOW", "SNPS", "SNX",
    "SNY", "SO", "SOFI", "SON", "SONY", "SOUN", "SPCX", "SPG", "SPGI", "SPOT",
    "SPSC", "SR", "SRE", "SRPT", "SSB", "SSD", "SSNC", "ST", "STAG", "STE",
    "STLA", "STLD", "STM", "STT", "STWD", "STX", "STZ", "SUI", "SUN", "SW",
    "SWK", "SWKS", "SYF", "SYK", "SYY", "T", "TAP", "TDC", "TDG", "TDY",
    "TEAM", "TEL", "TEM", "TER", "TFC", "TFX", "TGT", "THC", "THG", "THO",
    "TIGO", "TJX", "TKO", "TKR", "TLN", "TM", "TMO", "TMUS", "TNL", "TOST",
    "TPG", "TPL", "TPR", "TREX", "TRGP", "TRMB", "TRN", "TRNO", "TROW", "TRU",
    "TRV", "TSCO", "TSLA", "TSM", "TSN", "TT", "TTD", "TTEK", "TTWO", "TW",
    "TWLO", "TXN", "TXRH", "TXT", "TYL", "U", "UAL", "UBER", "UDR", "UE",
    "UEC", "UHAL", "UHS", "UI", "UL", "ULTA", "UNH", "UNM", "UNP", "UPS",
    "UPST", "URI", "USB", "USFD", "UTHR", "V", "VAC", "VAL", "VEEV", "VFC",
    "VICI", "VIK", "VIRT", "VLO", "VMC", "VMI", "VNO", "VNOM", "VNT", "VOYA",
    "VRSK", "VRSN", "VRT", "VRTX", "VST", "VTR", "VTRS", "VVV", "VZ", "W",
    "WAB", "WAL", "WAT", "WBS", "WCC", "WCN", "WDAY", "WDC", "WEC", "WELL",
    "WEN", "WERN", "WEX", "WFC", "WFG", "WFRD", "WH", "WHR", "WING", "WK",
    "WLK", "WM", "WMB", "WMS", "WMT", "WOLF", "WOOF", "WPC", "WRB", "WSC",
    "WSM", "WSO", "WST", "WTFC", "WTM", "WTRG", "WTS", "WTW", "WU", "WWD",
    "WY", "WYNN", "XEL", "XOM", "XPEV", "XPO", "XRAY", "XYL", "XYZ", "YETI",
    "YUM", "Z", "ZBH", "ZBRA", "ZION", "ZM", "ZS", "ZTS", "ZWS",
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
        info = tk.info or {}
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
    mad = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad.replace(0, float("nan")))).iloc[-1])

    sma150 = float(close.rolling(SMA_LONG_PERIOD).mean().iloc[-1]) if len(df) >= SMA_LONG_PERIOD else None
    high_20d = float(high.iloc[-21:-1].max()) if len(df) >= 21 else None

    return {
        "atr": atr14 if pd.notna(atr14) else None,
        "rsi": rsi14 if pd.notna(rsi14) else None,
        "cci": cci20 if pd.notna(cci20) else None,
        "sma150": sma150 if (sma150 is not None and pd.notna(sma150)) else None,
        "high_20d": high_20d if (high_20d is not None and pd.notna(high_20d)) else None,
    }


def build_clean_tp_lines(price, high, low, ind, is_inside=False, days_ago=0):
    risk = high - low
    if risk <= 0:
        return "Trig / Stop N/A", "Targets N/A", "חסרים נתוני טווח לחישוב יעדים."

    if is_inside:
        tp1_r = high + (1.5 * risk)
        tp2_r = high + (2.5 * risk)
        level_line = f"Trig > `${high:.2f}`   |   Stop < `${low:.2f}`   |   Risk `${risk:.2f}`"
        target_line = f"TP1 (1.5R): `${tp1_r:.2f}`   |   TP2 (2.5R): `${tp2_r:.2f}`"
        days_txt = "אתמול" if days_ago == 1 else f"לפני {days_ago} ימים"
        tips = [f"נר פנימי (1) טרי ודחוס לאחר קביעת נמוך חדש בגרף הארוך ({days_txt}) — כניסה אך ורק בפריצת הגבוה."]
    else:
        tp1_r = high + (1.0 * risk)
        tp2_r = high + (2.0 * risk)
        level_line = f"Trig > `${high:.2f}`   |   Stop < `${low:.2f}`   |   Risk `${risk:.2f}`"
        target_line = f"TP1 (1R): `${tp1_r:.2f}`   |   TP2 (2R): `${tp2_r:.2f}`"
        tips = []

    atr = ind.get("atr")
    rsi = ind.get("rsi")
    cci = ind.get("cci")
    high_20d = ind.get("high_20d")

    if atr and atr > 0:
        tp_atr = high + atr
        target_line += f"   |   +1 ATR: `${tp_atr:.2f}`"
        if not is_inside:
            risk_in_atr = risk / atr
            if risk_in_atr >= 1.5:
                tips.append("נר חוץ רחב מאוד — מומלץ לממש 50% כבר ב-TP1 ולהעביר סטופ לכניסה.")
            else:
                tips.append("טווח נר מאוזן — מימוש מדורג ב-TP1 ו-TP2.")
    elif not is_inside:
        tips.append("מימוש מדורג ב-TP1 ו-TP2.")

    if high_20d and high_20d > high:
        dist_to_res = high_20d - high
        target_line += f"   |   20D High: `${high_20d:.2f}`"
        if dist_to_res < risk:
            tips.append("שים לב להתנגדות קרובה בשיא 20 יום — שקול מימוש חלקי לפני הפריצה.")

    if rsi is not None and rsi >= 68:
        tips.append("RSI גבוה — עדיפות למימוש מהיר ב-TP1.")
    elif cci is not None and cci >= 100:
        tips.append("מומנטום חזק ב-CCI תומך בהשארת חלק לרצה.")

    return level_line, target_line, " ".join(tips)


def is_ftfc_green(df):
    agg = {"Open": "first", "Close": "last"}
    d = df.iloc[-1]
    w = df.resample("W-FRI").agg(agg).iloc[-1]
    m = df.resample("MS").agg(agg).iloc[-1]
    return (d.Close > d.Open) and (w.Close > w.Open) and (m.Close > m.Open)


def find_macro_new_low(df):
    n = len(df)
    if n < MACRO_LOW_LOOKBACK + NEW_LOW_WINDOW + 2:
        return None

    lows = df["Low"].values
    for days_ago in range(1, NEW_LOW_WINDOW + 1):
        idx = n - 1 - days_ago
        cand_low = float(lows[idx])
        prior_min = float(lows[idx - MACRO_LOW_LOOKBACK:idx].min())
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
                "pct": float((cur.Close / prev.High - 1) * 100),
                "vol_ratio": vol_ratio,
                "ind": calc_indicators(df),
                "final": False,
                "low_first": None,
                "mcap": None,
                "days_ago": 0,
                "swing_low": 0.0,
            })
            continue

        cur_is_1 = (cur.High <= prev.High) and (cur.Low >= prev.Low) and (cur.Close > cur.Open)
        prev_not_1 = not (prev.High <= prev2.High and prev.Low >= prev2.Low)
        if (
            cur_is_1
            and prev_not_1
            and cur.Close > ema50
            and close_pos >= INSIDE_CLOSE_POS
        ):
            macro_low = find_macro_new_low(df)
            if macro_low is not None:
                days_ago, swing_low_px = macro_low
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
                        "risk": rng,
                        "range_pct": float((rng / cur.Low) * 100),
                        "pct": float((cur.Close / swing_low_px - 1) * 100),
                        "vol_ratio": vol_ratio,
                        "ind": calc_indicators(df),
                        "final": True,
                        "low_first": None,
                        "mcap": None,
                        "days_ago": days_ago,
                        "swing_low": swing_low_px,
                    })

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

    final_outside.sort(key=lambda c: c["pct"], reverse=True)
    final_inside.sort(key=lambda c: (c["days_ago"], -c["vol_ratio"]))
    return final_outside, final_inside, scanned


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


def build_stock_embed(c):
    is_inside = (c["setup"] == "NEW_LOW->1")
    mcap_str = format_mcap(c["mcap"])
    ind = c["ind"]
    missing = []

    if ind["atr"] is not None:
        atr_txt = f"${ind['atr']:.2f} ({(ind['atr'] / c['price']) * 100:.1f}%)"
    else:
        atr_txt = "N/A"
        missing.append("ATR")

    rsi_txt = f"{ind['rsi']:.1f}" if ind["rsi"] is not None else "N/A"
    if ind["rsi"] is None:
        missing.append("RSI")

    cci_txt = f"{ind['cci']:.0f}" if ind["cci"] is not None else "N/A"
    if ind["cci"] is None:
        missing.append("CCI")

    if ind["sma150"] is not None:
        sma_txt = f"Above 150SMA (${ind['sma150']:.2f}) ✅" if c["price"] > ind["sma150"] else f"Below 150SMA (${ind['sma150']:.2f}) ❌"
    else:
        sma_txt = "150SMA N/A ⚠️"
        missing.append("150SMA")

    level_line, target_line, tip_he = build_clean_tp_lines(
        c["price"], c["high"], c["low"], ind, is_inside=is_inside, days_ago=c["days_ago"]
    )

    if is_inside:
        days_txt = "1d ago" if c["days_ago"] == 1 else f"{c['days_ago']}d ago"
        header_stat = f"Price: `${c['price']:.2f}` (`+{c['pct']:.2f}%` off `${c['swing_low']:.2f}` Low, {days_txt})  •  Vol: `{c['vol_ratio']:.1f}x`"
        title_str = f"🔵 LONG  |  {c['t']}  ({mcap_str})  —  Fresh Inside Bar (1) after New Low"
        color = 0x3498DB
    else:
        status_txt = "Closed ✅" if c["final"] else "Intraday ⏳"
        header_stat = f"Price: `${c['price']:.2f}` (`{c['pct']:+.2f}%` vs Y-Hi)  •  Vol: `{c['vol_ratio']:.1f}x`  •  {status_txt}"
        title_str = f"🟢 LONG  |  {c['t']}  ({mcap_str})  —  2D → 3 Outside Reversal"
        color = 0x2ECC71

    lines = [
        header_stat,
        f"**{level_line}**",
        f"🎯 **{target_line}**",
        f"📊 `ATR(14): {atr_txt}`  •  `RSI(14): {rsi_txt}`  •  `CCI(20): {cci_txt}`  •  `{sma_txt}`",
        f"💡 {tip_he}",
    ]

    if missing or c["mcap"] is None:
        warn_items = ([] if c["mcap"] is not None else ["MCap"]) + missing
        lines.append(f"⚠️ **לבדיקה ידנית — חסר נתון:** `{', '.join(warn_items)}`")

    return {
        "title": title_str,
        "description": NL.join(lines),
        "color": color,
    }


def send_group(cands):
    embeds_batch = []
    for c in cands:
        embeds_batch.append(build_stock_embed(c))
        if len(embeds_batch) == 5:
            post({"embeds": embeds_batch})
            embeds_batch = []
            time.sleep(0.8)
    if embeds_batch:
        post({"embeds": embeds_batch})


def main():
    outside_cands, inside_cands, scanned = scan()
    now = dt.datetime.now(TZ)
    total = len(outside_cands) + len(inside_cands)

    if total == 0:
        embed = {
            "title": "🔄 Strat Daily Reversal — LONG ONLY (0)",
            "description": NL.join([
                f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
                f"🔍 **נסרקו:** `{scanned}` מניות  |  **התאמות:** `0`",
                "🛡️ אין מניות שעמדו בתנאי `2D→3` או `Fresh Inside Bar (1) after Macro New Low` היום.",
            ]),
            "color": 0x808080,
            "footer": {"text": "Strat Ninja • Daily Reversal Pro (Long Only)"},
        }
        post({"embeds": [embed]})
        return

    embed = {
        "title": f"🔄 Strat Daily Reversal — LONG ONLY ({total})",
        "description": NL.join([
            f"📅 {now:%d-%m-%Y}  ⏰ {now:%H:%M} IL",
            f"🔍 **נסרקו:** `{scanned}` מניות  |  **עברו סינון (`$4B+`):** `{total}`",
            f"🟢 **2D → 3 Outside Reversal:** `{len(outside_cands)}`  |  🔵 **Fresh Inside Bar (1) after New Low (1–5d):** `{len(inside_cands)}`",
        ]),
        "color": 0x2ECC71,
        "footer": {"text": "Strat Ninja • Clean Cards (Long Only)"},
    }
    post({"embeds": [embed]})

    if outside_cands:
        tickers_str = ",".join(c["t"] for c in outside_cands)
        post({"content": f"🟢 **2D → 3 Outside Reversal ({len(outside_cands)}):**{NL}```{tickers_str}```"})
        send_group(outside_cands)

    if inside_cands:
        if outside_cands:
            post({"content": "**━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━**"})
        tickers_str = ",".join(c["t"] for c in inside_cands)
        post({"content": f"🔵 **Fresh Inside Bar (1) after Macro New Low (1–5d) ({len(inside_cands)}):**{NL}```{tickers_str}```"})
        send_group(inside_cands)


if __name__ == "__main__":
    main()
