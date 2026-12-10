#!/usr/bin/env python3
"""Smart Money Options Flow & Whale Bets Scanner (Pro) -> Discord webhook.

Fixes why yfinance returned 0:
1. Two-Stage Funnel: first filters 980 tickers by stock volume/movement (so Yahoo does NOT
   rate-limit 980 sequential option_chain calls), then scans active candidates safely.
2. Multi-Expiration Scan (0 to 45 DTE - up to 4 upcoming expirations): smart money rarely
   buys only 0DTE/1DTE; scanning 7-45 DTE catches real institutional positioning.
3. Dollar Premium & Ask-Side Aggression: requires >= $150,000 real cash premium on a strike
   plus Vol > OI, detecting aggressive buyers ('Last >= Ask * 0.93') vs passive writers.
4. Smart Actionable Summary Box: classifies setups into:
   - High-Conviction LONG (Call whale flow + bullish chart structure)
   - High-Conviction SHORT (Put whale flow + bearish chart structure)
   - Suspicious / Contrarian Alerts (heavy flow AGAINST the current trend -> possible catalyst)
5. Market Cap filter (>= $4B) with manual review fallback + full ATR/RSI/CCI/150 SMA cards.

pip install yfinance pandas numpy requests tzdata
1. python options_scanner.py
   Test without sending (Windows cmd):  set DRY_RUN=1  &&  python options_scanner.py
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
MAX_DTE = 45                   # scan expirations up to 45 days out
MAX_EXPS_PER_TICKER = 4        # check up to 4 upcoming expirations
MIN_STRIKE_VOL = 500           # minimum contracts on single strike
MIN_VOL_OI = 1.5               # new positioning: today's volume >= 1.5x Open Interest
MIN_PREMIUM_USD = 150_000      # minimum $150K real cash bet on a single strike
OTM_MIN_PCT = 1.0              # 1% to 18% OTM (or near-ATM)
OTM_MAX_PCT = 18.0
MIN_SKEW_RATIO = 2.0           # Call/Put or Put/Call dollar/volume dominance
MAX_OPT_CANDIDATES = 180       # top active stocks sent to option_chain to avoid Yahoo throttle
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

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


def analyze_options_worker(item):
    t, price, high, low, chg_pct, vol_ratio, ind, today = item
    time.sleep(0.08)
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
        tot_call_prem = 0.0
        tot_put_prem = 0.0
        tot_call_vol = 0
        tot_put_vol = 0

        for exp_str, dte in valid_exps[:MAX_EXPS_PER_TICKER]:
            chain = tk.option_chain(exp_str)
            calls = chain.calls.fillna(0)
            puts = chain.puts.fillna(0)

            for _, row in calls.iterrows():
                v = int(row.get("volume", 0))
                oi = int(row.get("openInterest", 0))
                strike = float(row.get("strike", 0))
                last_px = float(row.get("lastPrice", 0))
                ask_px = float(row.get("ask", 0))
                bid_px = float(row.get("bid", 0))
                iv = float(row.get("impliedVolatility", 0)) * 100.0
                mid_px = (ask_px + bid_px) / 2.0 if (ask_px > 0 and bid_px > 0) else last_px
                eff_px = max(last_px, mid_px)
                prem = v * eff_px * 100.0

                if strike >= price * 0.98:
                    tot_call_prem += prem
                    tot_call_vol += v

                otm_pct = (strike / price - 1.0) * 100.0
                if (
                    -1.0 <= otm_pct <= OTM_MAX_PCT
                    and v >= MIN_STRIKE_VOL
                    and v >= MIN_VOL_OI * max(oi, 1)
                    and prem >= MIN_PREMIUM_USD
                ):
                    ask_agg = (ask_px > 0 and last_px >= ask_px * 0.92)
                    cand = {
                        "side": "BULL",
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
                        "vol_oi": v / max(oi, 1),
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
                v = int(row.get("volume", 0))
                oi = int(row.get("openInterest", 0))
                strike = float(row.get("strike", 0))
                last_px = float(row.get("lastPrice", 0))
                ask_px = float(row.get("ask", 0))
                bid_px = float(row.get("bid", 0))
                iv = float(row.get("impliedVolatility", 0)) * 100.0
                mid_px = (ask_px + bid_px) / 2.0 if (ask_px > 0 and bid_px > 0) else last_px
                eff_px = max(last_px, mid_px)
                prem = v * eff_px * 100.0

                if strike <= price * 1.02:
                    tot_put_prem += prem
                    tot_put_vol += v

                otm_pct = (1.0 - strike / price) * 100.0
                if (
                    -1.0 <= otm_pct <= OTM_MAX_PCT
                    and v >= MIN_STRIKE_VOL
                    and v >= MIN_VOL_OI * max(oi, 1)
                    and prem >= MIN_PREMIUM_USD
                ):
                    ask_agg = (ask_px > 0 and last_px >= ask_px * 0.92)
                    cand = {
                        "side": "BEAR",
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
                        "vol_oi": v / max(oi, 1),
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
            return None

        earnings_days = check_earnings_days(tk, today)
        bull_out = None
        bear_out = None

        if best_call and tot_call_prem >= MIN_SKEW_RATIO * max(tot_put_prem, 1.0):
            best_call["skew"] = tot_call_prem / max(tot_put_prem, 1.0)
            best_call["earnings_days"] = earnings_days
            bull_out = best_call

        if best_put and tot_put_prem >= MIN_SKEW_RATIO * max(tot_call_prem, 1.0):
            best_put["skew"] = tot_put_prem / max(tot_call_prem, 1.0)
            best_put["earnings_days"] = earnings_days
            bear_out = best_put

        return bull_out, bear_out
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
        if dollar_vol < 15_000_000:
            continue

        ind = calc_indicators(df)
        activity_score = vol_ratio * (1.0 + abs(chg_pct) / 5.0)
        pre_list.append((activity_score, (t, price, float(cur.High), float(cur.Low), chg_pct, vol_ratio, ind, today)))

    pre_list.sort(key=lambda x: x[0], reverse=True)
    candidates = [x[1] for x in pre_list[:MAX_OPT_CANDIDATES]]

    bull_hits = []
    bear_hits = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(analyze_options_worker, candidates):
            if not res:
                continue
            b_call, b_put = res
            if b_call:
                bull_hits.append(b_call)
            if b_put:
                bear_hits.append(b_put)

    bull_hits.sort(key=lambda x: (x["ask_agg"], x["prem"]), reverse=True)
    bear_hits.sort(key=lambda x: (x["ask_agg"], x["prem"]), reverse=True)
    return bull_hits, bear_hits, len(candidates)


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


def format_whale_card(x):
    ind = x["ind"]
    side = x["side"]
    trig = x["high"] if side == "LONG" else x["low"]
    stop = x["low"] if side == "LONG" else x["high"]
    risk = abs(trig - stop)

    above_ema50 = x["price"] > ind["ema50"]
    aligned = above_ema50 if side == "BULL" else (not above_ema50)

    tags = [f"💰 פרמיה **{fmt_money(x['prem'])}**"]
    if x["ask_agg"]:
        tags.append("🔥קנייה אגרסיבית ב-Ask")
    if x["vol_oi"] >= 3.0:
        tags.append(f"🚨Vol/OI `{x['vol_oi']:.1f}x`")
    else:
        tags.append(f"Vol/OI `{x['vol_oi']:.1f}x`")
    if aligned:
        tags.append("🏆תואם מגמת 50 EMA")
    else:
        tags.append("🕵️הימור נגד המגמה (חשוד לקטליזטור!)")

    if x["earnings_days"] is not None:
        tags.append(f"📅דוחות בעוד {x['earnings_days']} ימים")
    else:
        tags.append("✨ללא דוחות קרובים")

    if x["mcap_missing"]:
        tags.append("⚠️ שווי שוק לבדיקה ידנית")
    else:
        tags.append(f"MCap `${x['mcap'] / 1e9:.1f}B`")

    sma150_str = "N/A"
    if ind["sma150"] is not None:
        rel = "מעל" if x["price"] > ind["sma150"] else "מתחת ל-"
        sma150_str = f"{rel} 150 SMA (`${ind['sma150']:.2f}`)"

    if side == "BULL":
        opt_line = (
            f"• חוזה: Call **`${x['strike']:.1f}`** (`{x['otm_pct']:+.1f}%`) | "
            f"פקיעה `{x['exp']}` ({x['dte']}d) | Vol `{x['vol']:,}` vs OI `{x['oi']:,}` | IV `{x['iv']:.0f}%`"
        )
        stock_line = (
            f"• מסחר במניה: Trig > `${trig:.2f}` | Stop < `${stop:.2f}` (סיכון `${risk:.2f}`) | "
            f"יעד 1: `${trig + 1.5 * risk:.2f}` | יעד 2: `${trig + 2.5 * risk:.2f}`"
        )
    else:
        opt_line = (
            f"• חוזה: Put **`${x['strike']:.1f}`** (`-{x['otm_pct']:.1f}%`) | "
            f"פקיעה `{x['exp']}` ({x['dte']}d) | Vol `{x['vol']:,}` vs OI `{x['oi']:,}` | IV `{x['iv']:.0f}%`"
        )
        stock_line = (
            f"• מסחר במניה: Trig < `${trig:.2f}` | Stop > `${stop:.2f}` (סיכון `${risk:.2f}`) | "
            f"יעד 1: `${trig - 1.5 * risk:.2f}` | יעד 2: `${trig - 2.5 * risk:.2f}`"
        )

    ind_line = (
        f"• מדדים: ATR `${ind['atr']:.2f}` | RSI `{ind['rsi']:.0f}` | "
        f"CCI `{ind['cci']:.0f}` | {sma150_str} | Stock Vol `{x['stock_vol']:.1f}x`"
    )

    lines = [
        f"**{x['t']}** `${x['price']:.2f}` (`{x['chg']:+.1f}%`) · {' · '.join(tags)}",
        opt_line,
        stock_line,
        ind_line,
    ]
    return NL.join(lines)


def build_action_summary(bull_hits, bear_hits):
    long_aligned = [x for x in bull_hits if x["price"] > x["ind"]["ema50"]]
    long_contrarian = [x for x in bull_hits if x["price"] <= x["ind"]["ema50"]]
    short_aligned = [x for x in bear_hits if x["price"] < x["ind"]["ema50"]]
    short_contrarian = [x for x in bear_hits if x["price"] >= x["ind"]["ema50"]]

    lines = [
        "🧠 **תוכנית פעולה — איפה הכסף החכם יושב היום:**",
        "",
    ]

    if long_aligned:
        items = [f"**{x['t']}** (`{fmt_money(x['prem'])}`, Trig > `${x['high']:.2f}`)" for x in long_aligned[:6]]
        lines.append(f"🟢 **מועמדות מובילות ללונג (זרימת Call + מגמה תומכת):** {', '.join(items)}")
    else:
        lines.append("🟢 **מועמדות מובילות ללונג:** אין כרגע שילוב של זרימת Call + מגמה עולה.")

    if short_aligned:
        items = [f"**{x['t']}** (`{fmt_money(x['prem'])}`, Trig < `${x['low']:.2f}`)" for x in short_aligned[:6]]
        lines.append(f"🔴 **מועמדות מובילות לשורט (זרימת Put + מגמה יורדת):** {', '.join(items)}")
    else:
        lines.append("🔴 **מועמדות מובילות לשורט:** אין כרגע שילוב של זרימת Put + מגמה יורדת.")

    suspicious = []
    for x in long_contrarian[:4]:
        suspicious.append(f"🕵️ **{x['t']}** (קניית Call ב-`{fmt_money(x['prem'])}` למרות ירידה/חולשה בגרף — בדוק פריצה מעל `${x['high']:.2f}`)")
    for x in short_contrarian[:4]:
        suspicious.append(f"🕵️ **{x['t']}** (קניית Put ב-`{fmt_money(x['prem'])}` למרות שיא/מגמה עולה — שים לב לשבירה מתחת ל-`${x['low']:.2f}`)")

    if suspicious:
        lines.append("")
        lines.append("⚠️ **הימורים 'מחשידים' נגד הגרף (הכנה לתנועה מפתיעה / קטליזטור):**")
        lines.extend(suspicious)

    return NL.join(lines)


def main():
    bull_hits, bear_hits, scanned = scan()
    now = dt.datetime.now(TZ)

    summary_text = build_action_summary(bull_hits, bear_hits)
    header_lines = [
        f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M} IL | נסרקו לעומק: {scanned} מניות פעילות (`> $4B`)",
        f"🐋 Whale Calls: **{len(bull_hits)}** | 🐻 Whale Puts: **{len(bear_hits)}** (פרמיה ≥ $150K · 0–45 DTE)",
        "🔥 קנייה אגרסיבית ב-Ask · 🚨 Vol/OI ≥ 3.0x · 🕵️ הימור נגד המגמה",
        "",
        summary_text,
    ]

    post({
        "embeds": [{
            "title": "🐋 Smart Money Options Flow — הכנה לתנועה חדה",
            "description": NL.join(header_lines)[:4000],
            "color": 0x9B59B6,
            "footer": {"text": "Smart Money Options Flow • 0–45 DTE • StratNinja Pro"},
        }]
    })

    if bull_hits:
        tv_bull = ",".join(x["t"] for x in bull_hits[:150])
        post({"content": f"🟢 **Whale CALL Flow — לונג ({len(bull_hits)})**{NL}```{tv_bull}```"})
        buf = ""
        for x in bull_hits:
            card = format_whale_card(x)
            if len(buf) + len(card) + 2 > 1850:
                post({"content": buf})
                buf = card
            else:
                buf = (buf + NL + NL + card) if buf else card
        if buf:
            post({"content": buf})

    if bear_hits:
        tv_bear = ",".join(x["t"] for x in bear_hits[:150])
        post({"content": f"🔴 **Whale PUT Flow — שורט / אזהרת תנועה ({len(bear_hits)})**{NL}```{tv_bear}```"})
        buf = ""
        for x in bear_hits:
            card = format_whale_card(x)
            if len(buf) + len(card) + 2 > 1850:
                post({"content": buf})
                buf = card
            else:
                buf = (buf + NL + NL + card) if buf else card
        if buf:
            post({"content": buf})


if __name__ == "__main__":
    main()
