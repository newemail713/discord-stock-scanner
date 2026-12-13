#!/usr/bin/env python3
"""Smart Money Options Flow & Whale Bets Scanner (Educational & Actionable Pro) -> Discord webhook.

Upgrades included:
1. Plain-Hebrew Educational Breakdown per Stock:
   - Explains in simple, clear Hebrew what the specific option contract means (Strike, Expiry,
     Days to Expiration, Volume vs Open Interest, Ask-Aggression, IV, and Earnings status).
   - Translates the options flow into a concrete trading takeaway for Day Trading vs. Swing Trading.
2. Dual-Mode Engine (Live Intraday Flow + Pre-Market Open Interest Accumulation) so it never
   returns 0 due to off-hours volume resets.
3. Clean Discord Embed Cards (strict RTL/LTR separation) + Smart Actionable Summary Box.
4. Updated 1,025-ticker institutional universe (includes SPCX, GOOG, TSM, ARM, HOOD, RKLB).
"""
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1579925736779685888/BbzFC9go07Ev-akgyUO8DnHhAwVOAsZs5Nr8DIbQgE_f-EL2EtcyQ-wu0h02Y6Nbqi3Q"
BOT_NAME = "OptionsScanner"
MIN_PRICE, MAX_PRICE = 5, 2000
MIN_MCAP = 4_000_000_000
MAX_DTE = 45
MAX_EXPS_PER_TICKER = 3

# Live Intraday thresholds
MIN_STRIKE_VOL = 300
MIN_VOL_OI = 1.2
MIN_PREMIUM_USD = 75_000

# Off-Hours / Pre-Market Open Interest Accumulation thresholds
MIN_OI_ACCUM = 2500
MIN_OI_NOTIONAL_USD = 250_000

OTM_MAX_PCT = 20.0
MIN_SKEW_RATIO = 1.5
MAX_OPT_CANDIDATES = 110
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
    "KRMN", "KTOS", "KVUE", "KVYO", "L", "LAD", "LAMR", "LAZ", "LBRDA", "LBTYA",
    "LDOS", "LEA", "LECO", "LEN", "LFUS", "LH", "LHX", "LI", "LII", "LIN",
    "LINE", "LITE", "LKQ", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOAR",
    "LOPE", "LOW", "LPLA", "LPX", "LRCX", "LSCC", "LSTR", "LULU", "LVS", "LW",
    "LYB", "LYFT", "LYV", "M", "MA", "MAA", "MANH", "MAR", "MARA", "MAS",
    "MAT", "MBGL", "MCD", "MCHP", "MCK", "MCO", "MDB", "MDGL", "MDLN", "MDLZ",
    "MDT", "MDU", "MEDP", "MELI", "MET", "META", "MFP", "MGM", "MHK", "MIDD",
    "MKC", "MKL", "MKSI", "MKTX", "MLM", "MMM", "MNST", "MO", "MOD", "MOH",
    "MORN", "MOS", "MP", "MPC", "MPT", "MPWR", "MRK", "MRNA", "MRP", "MRSH",
    "MRVL", "MS", "MSA", "MSFT", "MSI", "MSM", "MSTR", "MTB", "MTCH", "MTD",
    "MTDR", "MTG", "MTSI", "MTZ", "MU", "NBIS", "NBIX", "NCLH", "NDAQ", "NDSN",
    "NEE", "NEM", "NET", "NEU", "NFG", "NFLX", "NI", "NIO", "NKE", "NLY",
    "NOC", "NOW", "NRG", "NSC", "NTAP", "NTRA", "NTRS", "NU", "NUE", "NVDA",
    "NVO", "NVR", "NVS", "NVST", "NWL", "NXPI", "NYT", "O", "OC", "ODFL",
    "OGE", "OGN", "OHI", "OKE", "OKLO", "OKTA", "OLED", "OLLI", "OLN", "OMC",
    "OMF", "ON", "ONB", "ONTO", "ORCL", "ORI", "ORLY", "OSK", "OTIS", "OVV",
    "OWL", "OXY", "OZK", "P", "PAG", "PANW", "PATH", "PAYC", "PAYX", "PB",
    "PBF", "PCAR", "PCG", "PCOR", "PCTY", "PDD", "PEG", "PEGA", "PEN", "PENN",
    "PEP", "PFE", "PFG", "PFGC", "PG", "PGR", "PH", "PHM", "PII", "PINC",
    "PINS", "PKG", "PLAB", "PLD", "PLNT", "PLTR", "PM", "PNC", "PNFP", "PNR",
    "PNW", "PODD", "POOL", "POST", "PPC", "PPG", "PPL", "PR", "PRGO", "PRI",
    "PRU", "PSA", "PSN", "PSX", "PTC", "PTEN", "PWR", "PYPL", "QCOM", "QDEL",
    "QGEN", "QRVO", "QS", "QSR", "R", "RACE", "RARE", "RBA", "RBC", "RBLX",
    "RCL", "RDDT", "RDN", "REG", "REGN", "REXR", "RF", "RGA", "RGEN", "RH",
    "RHI", "RHP", "RIG", "RIOT", "RIVN", "RJF", "RKLB", "RL", "RLI", "RMD",
    "RNG", "RNR", "ROIV", "ROK", "ROKU", "ROL", "ROP", "ROST", "RPM", "RRC",
    "RRX", "RS", "RSG", "RTX", "RVMD", "RVTY", "RYAN", "RYN", "SAIA", "SAIC",
    "SAM", "SAP", "SARO", "SBAC", "SBUX", "SCCO", "SCHL", "SCHW", "SCI", "SE",
    "SEB", "SEIC", "SF", "SFM", "SGI", "SHC", "SHEL", "SHOP", "SHW", "SIRI",
    "SITE", "SJM", "SLB", "SLG", "SLGN", "SLM", "SM", "SMCI", "SMG", "SNA",
    "SNDR", "SNOW", "SNPS", "SNX", "SO", "SOFI", "SON", "SONY", "SOUN",
    "SPCX", "SPG", "SPGI", "SPOT", "SPSC", "SR", "SRE", "SRPT", "SSB", "SSD",
    "SSNC", "ST", "STAG", "STE", "STLA", "STLD", "STM", "STT", "STWD", "STX",
    "STZ", "SUI", "SUN", "SW", "SWK", "SWKS", "SYF", "SYK", "SYY", "T",
    "TAP", "TDC", "TDG", "TDY", "TEAM", "TECH", "TEL", "TEM", "TER", "TFC",
    "TFX", "TGT", "THC", "THG", "THO", "TIGO", "TJX", "TKO", "TKR", "TLN",
    "TM", "TMO", "TMUS", "TNL", "TOST", "TPG", "TPL", "TPR", "TREX", "TRGP",
    "TRMB", "TRN", "TRNO", "TROW", "TRU", "TRV", "TSCO", "TSLA", "TSM", "TSN",
    "TT", "TTD", "TTEK", "TTWO", "TW", "TWLO", "TXN", "TXRH", "TXT", "TYL",
    "U", "UAL", "UBER", "UDR", "UE", "UEC", "UHAL", "UHS", "UI", "UL",
    "ULTA", "UNH", "UNM", "UNP", "UPS", "UPST", "URI", "USB", "USFD", "UTHR",
    "V", "VAC", "VAL", "VEEV", "VFC", "VICI", "VIK", "VIRT", "VLO", "VMC",
    "VMI", "VNO", "VNOM", "VNT", "VOYA", "VRSK", "VRSN", "VRT", "VRTX", "VST",
    "VTR", "VTRS", "VVV", "VZ", "W", "WAB", "WAL", "WAT", "WBD", "WBS",
    "WCC", "WCN", "WDAY", "WDC", "WEC", "WELL", "WEN", "WERN", "WEX", "WFC",
    "WFG", "WFRD", "WH", "WHR", "WING", "WK", "WLK", "WM", "WMB", "WMS",
    "WMT", "WOLF", "WOOF", "WPC", "WRB", "WSC", "WSM", "WSO", "WST", "WTFC",
    "WTM", "WTRG", "WTS", "WTW", "WU", "WWD", "WY", "WYNN", "XEL", "XOM",
    "XPEV", "XPO", "XRAY", "XYL", "XYZ", "YETI", "YUM", "Z", "ZBH", "ZBRA",
    "ZION", "ZM", "ZS", "ZTS", "ZWS",
]


def yahoo(t):
    return t.replace(".", "-")


def download_daily(tickers, chunk=150):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")
        frames.append(yf.download(part, period="9mo", interval="1d", group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def calc_indicators(df):
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low),
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    atr14 = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])

    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    rsi14 = float((100 - (100 / (1 + rs))).iloc[-1])

    tp = (high + low + close) / 3.0
    sma_tp = tp.rolling(20).mean()
    mad_tp = tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    cci20 = float(((tp - sma_tp) / (0.015 * mad_tp.replace(0, np.nan))).iloc[-1])

    ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    sma150 = float(close.rolling(150).mean().iloc[-1]) if len(close) >= 150 else None
    return {"atr": atr14, "rsi": rsi14, "cci": cci20, "ema50": ema50, "sma150": sma150}


def check_earnings_days(tk_obj, today):
    try:
        cal = tk_obj.calendar
        if isinstance(cal, dict) and "Earnings Date" in cal:
            for d in cal["Earnings Date"]:
                ed = d.date() if hasattr(d, "date") else d
                diff = (ed - today).days
                if 0 <= diff <= 10:
                    return diff
    except Exception:
        pass
    return None


def fmt_money(val):
    if val >= 1_000_000:
        return f"${val / 1_000_000:.2f}M"
    return f"${val / 1_000:.0f}K"


def safe_float(val):
    try:
        v = float(val)
        return 0.0 if np.isnan(v) or np.isinf(v) else v
    except Exception:
        return 0.0


def safe_int(val):
    return int(round(safe_float(val)))


def analyze_options_worker(item):
    t, price, high, low, chg_pct, vol_ratio, ind, today = item
    time.sleep(0.15)
    try:
        tk = yf.Ticker(yahoo(t))
        mcap = None
        try:
            fi = getattr(tk, "fast_info", None)
            if fi:
                mcap = fi.get("marketCap") or fi.get("market_cap")
            if not mcap:
                mcap = (tk.info or {}).get("marketCap")
        except Exception:
            pass

        if mcap is not None and mcap < MIN_MCAP:
            return None

        exps = tk.options
        if not exps:
            return None

        valid_exps = []
        for e in exps:
            try:
                ed = dt.date.fromisoformat(e)
                dte = (ed - today).days
                if 0 <= dte <= MAX_DTE:
                    valid_exps.append((e, dte))
            except Exception:
                continue
        if not valid_exps:
            valid_exps = [(exps[0], 0)]

        best_call = None
        best_put = None
        tot_call_val = 0.0
        tot_put_val = 0.0
        any_live_vol = False

        for exp_str, dte in valid_exps[:MAX_EXPS_PER_TICKER]:
            chain = tk.option_chain(exp_str)
            calls = chain.calls
            puts = chain.puts

            exp_vol_sum = sum(safe_int(x) for x in calls.get("volume", [])) + sum(safe_int(x) for x in puts.get("volume", []))
            is_live_chain = exp_vol_sum > 0
            if is_live_chain:
                any_live_vol = True

            for _, row in calls.iterrows():
                v = safe_int(row.get("volume", 0))
                oi = safe_int(row.get("openInterest", 0))
                strike = safe_float(row.get("strike", 0))
                last_px = safe_float(row.get("lastPrice", 0))
                ask_px = safe_float(row.get("ask", 0))
                bid_px = safe_float(row.get("bid", 0))
                iv = safe_float(row.get("impliedVolatility", 0)) * 100.0
                mid_px = (ask_px + bid_px) / 2.0 if (ask_px > 0 and bid_px > 0) else last_px
                eff_px = max(last_px, mid_px)
                if eff_px <= 0.05 or strike <= 0:
                    continue

                otm_pct = (strike / price - 1.0) * 100.0
                if not (-1.0 <= otm_pct <= OTM_MAX_PCT):
                    continue

                if is_live_chain:
                    prem = v * eff_px * 100.0
                    tot_call_val += prem
                    qualifies = (v >= MIN_STRIKE_VOL and v >= MIN_VOL_OI * max(oi, 1) and prem >= MIN_PREMIUM_USD)
                    mode = "LIVE"
                else:
                    prem = oi * eff_px * 100.0
                    tot_call_val += prem
                    qualifies = (oi >= MIN_OI_ACCUM and prem >= MIN_OI_NOTIONAL_USD)
                    mode = "OI_ACCUM"

                if qualifies:
                    ask_agg = is_live_chain and (ask_px > 0 and last_px >= ask_px * 0.92)
                    cand = {
                        "side": "BULL",
                        "mode": mode,
                        "t": t,
                        "price": price,
                        "high": high,
                        "low": low,
                        "chg": chg_pct,
                        "stock_vol": vol_ratio,
                        "exp": exp_str,
                        "dte": dte,
                        "strike": strike,
                        "otm_pct": otm_pct,
                        "vol": v,
                        "oi": oi,
                        "vol_oi": (v / max(oi, 1)) if is_live_chain else 0.0,
                        "prem": prem,
                        "iv": iv,
                        "ask_agg": ask_agg,
                        "mcap": mcap,
                        "mcap_missing": (mcap is None),
                        "ind": ind,
                    }
                    if best_call is None or prem > best_call["prem"]:
                        best_call = cand

            for _, row in puts.iterrows():
                v = safe_int(row.get("volume", 0))
                oi = safe_int(row.get("openInterest", 0))
                strike = safe_float(row.get("strike", 0))
                last_px = safe_float(row.get("lastPrice", 0))
                ask_px = safe_float(row.get("ask", 0))
                bid_px = safe_float(row.get("bid", 0))
                iv = safe_float(row.get("impliedVolatility", 0)) * 100.0
                mid_px = (ask_px + bid_px) / 2.0 if (ask_px > 0 and bid_px > 0) else last_px
                eff_px = max(last_px, mid_px)
                if eff_px <= 0.05 or strike <= 0:
                    continue

                otm_pct = (1.0 - strike / price) * 100.0
                if not (-1.0 <= otm_pct <= OTM_MAX_PCT):
                    continue

                if is_live_chain:
                    prem = v * eff_px * 100.0
                    tot_put_val += prem
                    qualifies = (v >= MIN_STRIKE_VOL and v >= MIN_VOL_OI * max(oi, 1) and prem >= MIN_PREMIUM_USD)
                    mode = "LIVE"
                else:
                    prem = oi * eff_px * 100.0
                    tot_put_val += prem
                    qualifies = (oi >= MIN_OI_ACCUM and prem >= MIN_OI_NOTIONAL_USD)
                    mode = "OI_ACCUM"

                if qualifies:
                    ask_agg = is_live_chain and (ask_px > 0 and last_px >= ask_px * 0.92)
                    cand = {
                        "side": "BEAR",
                        "mode": mode,
                        "t": t,
                        "price": price,
                        "high": high,
                        "low": low,
                        "chg": chg_pct,
                        "stock_vol": vol_ratio,
                        "exp": exp_str,
                        "dte": dte,
                        "strike": strike,
                        "otm_pct": otm_pct,
                        "vol": v,
                        "oi": oi,
                        "vol_oi": (v / max(oi, 1)) if is_live_chain else 0.0,
                        "prem": prem,
                        "iv": iv,
                        "ask_agg": ask_agg,
                        "mcap": mcap,
                        "mcap_missing": (mcap is None),
                        "ind": ind,
                    }
                    if best_put is None or prem > best_put["prem"]:
                        best_put = cand

        if best_call is None and best_put is None:
            return None, any_live_vol

        earnings_days = check_earnings_days(tk, today)
        bull_out = None
        bear_out = None

        if best_call and tot_call_val >= MIN_SKEW_RATIO * max(tot_put_val, 1.0):
            best_call["skew"] = tot_call_val / max(tot_put_val, 1.0)
            best_call["earnings_days"] = earnings_days
            bull_out = best_call

        if best_put and tot_put_val >= MIN_SKEW_RATIO * max(tot_call_val, 1.0):
            best_put["skew"] = tot_put_val / max(tot_call_val, 1.0)
            best_put["earnings_days"] = earnings_days
            bear_out = best_put

        return (bull_out, bear_out), any_live_vol
    except Exception:
        return None


def scan():
    daily = download_daily(TICKERS)
    today = dt.datetime.now(TZ).date()
    pre_list = []

    for t in TICKERS:
        try:
            df = daily[yahoo(t)].dropna()
        except KeyError:
            continue
        if len(df) < 55:
            continue
        cur, prev = df.iloc[-1], df.iloc[-2]
        price = float(cur.Close)
        if not (MIN_PRICE <= price <= MAX_PRICE):
            continue

        avg_vol = float(df.Volume.iloc[-21:-1].mean())
        vol_ratio = float(cur.Volume / avg_vol) if avg_vol > 0 else 1.0
        chg_pct = (price / float(prev.Close) - 1.0) * 100.0
        dollar_vol = price * float(cur.Volume)
        if dollar_vol < 20_000_000:
            continue

        ind = calc_indicators(df)
        activity_score = vol_ratio * (1.0 + abs(chg_pct) / 5.0)
        pre_list.append((activity_score, (t, price, float(cur.High), float(cur.Low), chg_pct, vol_ratio, ind, today)))

    pre_list.sort(key=lambda x: x[0], reverse=True)
    candidates = [x[1] for x in pre_list[:MAX_OPT_CANDIDATES]]

    bull_hits = []
    bear_hits = []
    live_chains = 0
    chains_ok = 0

    with ThreadPoolExecutor(max_workers=2) as ex:
        for res in ex.map(analyze_options_worker, candidates):
            if not res:
                continue
            chains_ok += 1
            pair, is_live = res
            if is_live:
                live_chains += 1
            if pair:
                b_call, b_put = pair
                if b_call:
                    bull_hits.append(b_call)
                if b_put:
                    bear_hits.append(b_put)

    bull_hits.sort(key=lambda x: (x["ask_agg"], x["prem"]), reverse=True)
    bear_hits.sort(key=lambda x: (x["ask_agg"], x["prem"]), reverse=True)
    return bull_hits, bear_hits, len(candidates), chains_ok, live_chains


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


def build_detailed_hebrew_explanation(x):
    """Generates a crystal-clear, beginner-friendly Hebrew explanation of what the options flow signals."""
    ind = x["ind"]
    side = x["side"]
    dte = x["dte"]
    above_ema50 = x["price"] > ind["ema50"]

    # 1. Horizon interpretation (Day trade vs Swing)
    if dte <= 7:
        horizon = "טווח מיידי (מסחר יומי עד שבוע קרוב — הפקיעה תוך ימים ספורים ולכן המהלך צפוי להיות חד ומהיר)."
    elif dte <= 21:
        horizon = "טווח סווינג קצר (שבוע עד שלושה שבועות — קונים זמן למהלך נקי בלי להישחק תוך יום)."
    else:
        horizon = "טווח סווינג בינוני (שלושה עד שישה שבועות — מוסדיים בונים פוזיציה לקראת מהלך משמעותי)."

    # 2. Meaning of the bet
    if side == "BULL":
        if x["mode"] == "LIVE":
            if x["vol"] > x["oi"]:
                flow_meaning = "נפתחו היום חוזים חדשים לגמרי בכמות שעולה על כל הפוזיציות הפתוחות הקיימות — סימן מובהק לכניסת כסף חדש שמצפה שהמניה תעלה מעל מחיר היעד של האופציה."
            else:
                flow_meaning = "פעילות קניית אופציות קול גבוהה משמעותית מאופציות הפוט — השוק מתמחר המשך מומנטום חיובי."
        else:
            flow_meaning = "הצטברות ענקית של פוזיציות פתוחות לעלייה (בדיקת טרום-פתיחה) — שחקנים גדולים מחזיקים הימור כבד שהמניה תפרוץ למעלה."

        if x["ask_agg"]:
            urgency = "הקונה שילם את מחיר המוכר בלי לחכות להנחה — מעיד על דחיפות גבוהה להיכנס לפני שהמניה בורחת."
        elif not above_ema50:
            urgency = "חשוב לשים לב: המניה כרגע במגמה חלשה מתחת לממוצע 50, ולכן הימור גדול לעלייה כאן הוא 'מחשיד' ויכול לרמז על הודעה או היפוך קרוב."
        else:
            urgency = "הגרף כבר נמצא במגמה חיובית מעל ממוצע 50, כך שהאופציות מחזקות את כיוון המגמה הקיימת."

        action = "איך לפעול במניה: לא קונים בעיניים עצומות — ממתינים שהמניה תפרוץ בפועל את הגבוה של הנר האחרון (הטריגר) עם ווליום."
    else:
        if x["mode"] == "LIVE":
            if x["vol"] > x["oi"]:
                flow_meaning = "נפתחו היום חוזי פוט חדשים לגמרי בכמות גדולה — כסף חכם מהמר שהמניה תרד מתחת למחיר היעד של החוזה או מגדר תיקים מפני נפילה."
            else:
                flow_meaning = "זרימה כבדה לכיוון פוטים לעומת קולים — לחץ דובי ברור בלוח האופציות."
        else:
            flow_meaning = "הצטברות חריגה של חוזי פוט פתוחים (בדיקת טרום-פתיחה) — רמת המחיר הזו משמשת כמוקד משיכה או אזהרת שבירה."

        if x["ask_agg"]:
            urgency = "הקונה רכש את הפוטים באגרסיביות במחיר המוכר — מעיד על בהילות להגנה או הימור מיידי על ירידה."
        elif above_ema50:
            urgency = "חשוב לשים לב: המניה עדיין חזקה מעל ממוצע 50, ולכן הימור כבד לירידה כאן הוא 'מחשיד' ועשוי לאותת על מימוש קרוב או ידיעה שלילית."
        else:
            urgency = "המניה כבר חלשה מתחת לממוצע 50, כך שזרימת הפוטים מאשרת את המשך המגמה היורדת."

        action = "איך לפעול במניה: ממתינים לשבירה ברורה מתחת לנמוך של הנר האחרון (הטריגר לשורט) לפני כניסה."

    if x["earnings_days"] is not None:
        catalyst = f"הערת קטליזטור: לחברה יש דוחות כספיים בעוד {x['earnings_days']} ימים — ייתכן שההימור מכוון ישירות לתנודת הדוח (זהירות מגאפ)."
    else:
        catalyst = "הערת קטליזטור: אין דוחות כספיים קרובים בעשרת הימים הקרובים — מה שהופך את ההימור למעניין יותר כי הוא לא נובע סתם מהימור דוחות שגרתי."

    return NL.join([
        f"• **מה זה אומר:** {flow_meaning}",
        f"• **דחיפות ומגמה:** {urgency}",
        f"• **אופק זמן:** {horizon}",
        f"• **{catalyst}**",
        f"• **{action}**",
    ])


def build_whale_embed(x, color):
    ind = x["ind"]
    side = x["side"]
    trig = x["high"] if side == "BULL" else x["low"]
    stop = x["low"] if side == "BULL" else x["high"]
    risk = abs(trig - stop)

    mcap_str = f"${x['mcap'] / 1e9:.1f}B" if not x["mcap_missing"] else "Check MCap"
    mode_tag = "Live Ask-Sweep" if x["ask_agg"] else ("Live Flow" if x["mode"] == "LIVE" else "OI Positioning")

    sma150_str = "150SMA N/A"
    if ind["sma150"] is not None:
        rel = "Above 150SMA" if x["price"] > ind["sma150"] else "Below 150SMA"
        sma150_str = f"{rel} (${ind['sma150']:.2f})"

    if side == "BULL":
        contract_line = f"CALL ${x['strike']:.1f} ({x['otm_pct']:+.1f}%) | Exp {x['exp']} ({x['dte']}d) | Vol {x['vol']:,} | OI {x['oi']:,} | IV {x['iv']:.0f}%"
        setup_line = f"Trig > ${trig:.2f} | Stop < ${stop:.2f} | Risk ${risk:.2f} | TP1: ${trig + 1.5 * risk:.2f} | TP2: ${trig + 2.5 * risk:.2f}"
    else:
        contract_line = f"PUT ${x['strike']:.1f} (-{x['otm_pct']:.1f}%) | Exp {x['exp']} ({x['dte']}d) | Vol {x['vol']:,} | OI {x['oi']:,} | IV {x['iv']:.0f}%"
        setup_line = f"Trig < ${trig:.2f} | Stop > ${stop:.2f} | Risk ${risk:.2f} | TP1: ${max(trig - 1.5 * risk, 0.01):.2f} | TP2: ${max(trig - 2.5 * risk, 0.01):.2f}"

    ind_line = f"ATR: ${ind['atr']:.2f} | RSI: {ind['rsi']:.0f} | CCI: {ind['cci']:.0f} | {sma150_str} | Stock Vol: {x['stock_vol']:.1f}x"

    desc_lines = [
        f"**Price:** `${x['price']:.2f}` (`{x['chg']:+.1f}%`)  |  **Bet Size:** `{fmt_money(x['prem'])}`  |  **Skew:** `{x['skew']:.1f}x`",
        f"**Contract:** `{contract_line}`",
        f"**Stock Setup:** `{setup_line}`",
        f"**Indicators:** `{ind_line}`",
        "",
        "📖 **הסבר מפורט למסחר:**",
        build_detailed_hebrew_explanation(x),
    ]
    if x["mcap_missing"]:
        desc_lines.append("⚠️ נדרשת בדיקה ידנית של שווי השוק")

    return {
        "title": f"{side} | {x['t']}  •  {fmt_money(x['prem'])}  •  {mode_tag}  •  MCap {mcap_str}",
        "description": NL.join(desc_lines),
        "color": color,
    }


def build_action_summary(bull_hits, bear_hits):
    long_aligned = [x for x in bull_hits if x["price"] > x["ind"]["ema50"]]
    long_contrarian = [x for x in bull_hits if x["price"] <= x["ind"]["ema50"]]
    short_aligned = [x for x in bear_hits if x["price"] < x["ind"]["ema50"]]
    short_contrarian = [x for x in bear_hits if x["price"] >= x["ind"]["ema50"]]

    lines = [
        "🧠 **תוכנית פעולה — איפה הכסף החכם יושב:**",
        "",
    ]

    if long_aligned:
        items = [f"{x['t']} (`{fmt_money(x['prem'])}`, Trig > `${x['high']:.2f}`)" for x in long_aligned[:6]]
        lines.append(f"🟢 **מועמדות ללונג:** {', '.join(items)}")
    else:
        lines.append("🟢 **מועמדות ללונג:** אין כרגע זרימת Call תואמת מגמה.")

    if short_aligned:
        items = [f"{x['t']} (`{fmt_money(x['prem'])}`, Trig < `${x['low']:.2f}`)" for x in short_aligned[:6]]
        lines.append(f"🔴 **מועמדות לשורט:** {', '.join(items)}")
    else:
        lines.append("🔴 **מועמדות לשורט:** אין כרגע זרימת Put תואמת מגמה.")

    suspicious = []
    for x in long_contrarian[:4]:
        suspicious.append(f"🕵️ **{x['t']}** — Call `{fmt_money(x['prem'])}` נגד מגמה יורדת (מעקב מעל `${x['high']:.2f}`)")
    for x in short_contrarian[:4]:
        suspicious.append(f"🕵️ **{x['t']}** — Put `{fmt_money(x['prem'])}` נגד מגמה עולה (מעקב מתחת ל-`${x['low']:.2f}`)")

    if suspicious:
        lines.append("")
        lines.append("⚠️ **הימורים מחשידים נגד הגרף (הכנה לקטליזטור):**")
        lines.extend(suspicious)

    return NL.join(lines)


def main():
    bull_hits, bear_hits, scanned, chains_ok, live_chains = scan()
    now = dt.datetime.now(TZ)
    mode_label = "Live Intraday Flow" if live_chains > 0 else "Pre-Market / Open Interest Accumulation"

    summary_text = build_action_summary(bull_hits, bear_hits)
    header_lines = [
        f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M} IL  |  מצב סריקה: `{mode_label}`",
        f"🔍 נסרקו לעומק: **{scanned}** (שרשראות תקינות: {chains_ok})  |  🐋 Calls: **{len(bull_hits)}**  |  🐻 Puts: **{len(bear_hits)}**",
        "",
        summary_text,
    ]

    post({
        "embeds": [{
            "title": "🐋 Smart Money Options Flow — הכנה לתנועה חדה",
            "description": NL.join(header_lines)[:4000],
            "color": 0x9B59B6,
            "footer": {"text": "Smart Money Options Flow • 0–45 DTE • Educational & Clean Embeds"},
        }]
    })

    if bull_hits:
        tv_bull = ",".join(x["t"] for x in bull_hits[:150])
        post({"content": f"━━━━━━━━━━━━━━━━━━━━━━{NL}🟢 **Whale CALL Flow — לונג ({len(bull_hits)})**{NL}```{tv_bull}```"})
        for i in range(0, len(bull_hits), 3):
            post({"embeds": [build_whale_embed(x, 0x2ECC71) for x in bull_hits[i:i + 3]]})

    if bear_hits:
        tv_bear = ",".join(x["t"] for x in bear_hits[:150])
        post({"content": f"━━━━━━━━━━━━━━━━━━━━━━{NL}🔴 **Whale PUT Flow — שורט / אזהרת תנועה ({len(bear_hits)})**{NL}```{tv_bear}```"})
        for i in range(0, len(bear_hits), 3):
            post({"embeds": [build_whale_embed(x, 0xE74C3C) for x in bear_hits[i:i + 3]]})


if __name__ == "__main__":
    main()
