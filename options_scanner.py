#!/usr/bin/env python3
"""Smart Money Options Flow & Whale Bets Scanner (Anti-Throttle Pro) -> Discord webhook."""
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
WEBHOOK_URL = "https://discord.com"
BOT_NAME = "OptionsScanner"
MIN_PRICE, MAX_PRICE = 5, 2000
MAX_DTE = 35                   # scan expirations up to 35 days out
MAX_EXPS_PER_TICKER = 2        # 2 nearest expirations per ticker to stay fast & unblocked
MIN_LIVE_VOL = 300             # min contracts in live session
MIN_LIVE_VOL_OI = 1.2          # today's volume >= 1.2x Open Interest
MIN_LIVE_PREM = 50_000         # $50K+ real cash bet in live session
MIN_PREMKT_OI = 1_500          # 1,500+ open contracts pre-market
MIN_PREMKT_VAL = 75_000        # $75K+ notional value pre-market
OTM_MIN_PCT = -2.0             # slightly ITM to 18% OTM
OTM_MAX_PCT = 18.0
MIN_SKEW_RATIO = 1.4           # Call/Put or Put/Call dominance
MAX_DYNAMIC_MOVERS = 12        # top volume-spike movers added to core options leaders
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None

# Core high-liquidity options leaders (> $4B) guaranteed to have deep option chains
CORE_OPTIONS_LEADERS = [
    "NVDA", "TSLA", "AAPL", "AMD", "PLTR", "META", "AMZN", "MSFT", "GOOGL", "AVGO",
    "MSTR", "COIN", "HOOD", "ARM", "SMCI", "NFLX", "UBER", "SOFI", "RIVN", "BABA",
    "INTC", "MU", "QCOM", "CRM", "ORCL", "BA", "DIS", "JPM", "BAC", "GS",
    "XOM", "CVX", "LLY", "UNH", "RKLB", "OKLO", "MRNA", "SHOP", "SNOW", "CRWD",
]

EXTRA_UNIVERSE = [
    "A", "AA", "AAL", "AAOI", "AAON", "ABBV", "ABNB", "ABT", "ACGL", "ACHR",
    "ACI", "ACM", "ACN", "ADBE", "ADC", "ADI", "ADM", "ADP", "ADSK", "ADT",
    "AEE", "AEIS", "AEP", "AFG", "AFL", "AFRM", "AGCO", "AGO", "AHR", "AIG",
    "AIT", "AIZ", "AJG", "AKAM", "ALAB", "ALB", "ALGM", "ALGN", "ALL", "ALLE",
    "ALLY", "ALNY", "ALSN", "AM", "AMAT", "AMCR", "AME", "AMG", "AMGN", "AMH",
    "AMKR", "AMP", "AMT", "AN", "ANET", "AON", "AOS", "APA", "APD", "APG",
    "APH", "APLD", "APO", "APP", "APPF", "APTV", "AR", "ARE", "ARES", "ARMK",
    "ARW", "ARWR", "AS", "ASML", "ASND", "ASTS", "ATI", "ATO", "ATR", "AU",
    "AUR", "AVAV", "AVB", "AVT", "AVY", "AWI", "AWK", "AXON", "AXP", "AXS",
    "AXSM", "AXTA", "AYI", "AZN", "AZO", "BAH", "BALL", "BAM", "BAX", "BBIO",
    "BBY", "BDX", "BE", "BEN", "BEPC", "BF.B", "BFAM", "BG", "BIDU", "BIIB",
    "BIO", "BIRK", "BJ", "BKNG", "BKR", "BLDR", "BLK", "BMRN", "BMY", "BNY",
    "BOKF", "BR", "BRK.B", "BRKR", "BRO", "BROS", "BRX", "BSX", "BSY", "BURL",
    "BWA", "BWXT", "BX", "BXP", "C", "CACI", "CAG", "CAH", "CAR", "CARR",
    "CART", "CASY", "CAT", "CAVA", "CB", "CBOE", "CBRE", "CBSH", "CCI", "CCJ",
    "CCK", "CCL", "CDE", "CDNS", "CDW", "CEG", "CELH", "CF", "CFG", "CFR",
    "CG", "CHD", "CHDN", "CHE", "CHRD", "CHRW", "CHTR", "CHWY", "CI", "CIEN",
    "CINF", "CL", "CLH", "CLSK", "CLX", "CMCSA", "CME", "CMG", "CMI", "CMS",
    "CNA", "CNC", "CNH", "CNP", "COF", "COHR", "COKE", "COO", "COP", "COR",
    "COST", "CPAY", "CPB", "CPNG", "CPRT", "CPT", "CR", "CRBG", "CRCL", "CRDO",
    "CRH", "CRL", "CRS", "CRUS", "CSCO", "CSGP", "CSL", "CSX", "CTAS", "CTSH",
    "CTVA", "CUBE", "CVNA", "CVS", "CW", "CWEN", "CZR", "D", "DAL", "DAR",
    "DASH", "DBX", "DCI", "DD", "DDOG", "DDS", "DE", "DECK", "DELL", "DG",
    "DHI", "DHR", "DKNG", "DKS", "DLB", "DLR", "DLTR", "DOC", "DOCU", "DOV",
    "DOW", "DOX", "DPZ", "DRI", "DRS", "DT", "DTE", "DTM", "DUK", "DUOL",
    "DVA", "DVN", "DXCM", "DY", "EBAY", "ECG", "ECHO", "ECL", "ED", "EFX",
    "EG", "EGP", "EHC", "EIX", "EL", "ELAN", "ELF", "ELS", "ELV", "EME",
    "EMN", "EMR", "ENSG", "ENTG", "EOG", "EPAM", "EQH", "EQIX", "EQR", "EQT",
    "ES", "ESAB", "ESI", "ESS", "ESTC", "ETN", "ETR", "EVR", "EVRG", "EW",
    "EWBC", "EXC", "EXE", "EXEL", "EXLS", "EXP", "EXPD", "EXPE", "EXR", "F",
    "FAF", "FANG", "FAST", "FCNCA", "FCX", "FDS", "FDX", "FE", "FERG", "FFIV",
    "FHN", "FICO", "FIG", "FIS", "FISV", "FITB", "FIX", "FLEX", "FLS", "FLUT",
    "FN", "FNB", "FND", "FNF", "FOXA", "FR", "FRT", "FSLR", "FTAI", "FTNT",
    "FTV", "FWONA", "G", "GAP", "GD", "GDDY", "GE", "GEHC", "GEN", "GEV",
    "GFL", "GFS", "GGG", "GH", "GILD", "GIS", "GL", "GLPI", "GLW", "GLXY",
    "GM", "GME", "GMED", "GNRC", "GNTX", "GOOG", "GPC", "GPN", "GRAB", "GRMN",
    "GSAT", "GWRE", "GXO", "H", "HAL", "HALO", "HAS", "HBAN", "HCA", "HD",
    "HEI", "HIG", "HII", "HIMS", "HLT", "HOLX", "HON", "HPE", "HRL", "HST",
    "HSY", "HUBB", "HUBS", "HUM", "HWM", "IBKR", "IBM", "ICE", "IDXX", "IEX",
    "IFF", "ILMN", "INCY", "INGR", "INSM", "INTU", "INVH", "IONQ", "IP", "IQV",
    "IR", "IREN", "IRM", "ISRG", "IT", "ITT", "ITW", "J", "JBHT", "JBS",
    "JCI", "JD", "JEF", "JHX", "JKHY", "JLL", "JNJ", "JOBY", "KDP", "KEY",
    "KEYS", "KHC", "KIM", "KKR", "KLAC", "KMB", "KMI", "KO", "KR", "KTOS",
    "L", "LDOS", "LEA", "LECO", "LEN", "LH", "LHX", "LI", "LII", "LIN",
    "LITE", "LLY", "LLYVA", "LMT", "LNC", "LNG", "LNT", "LOW", "LPLA", "LRCX",
    "LSCC", "LVS", "LYB", "LYV", "MA", "MAA", "MAR", "MARA", "MAS", "MCD",
    "MCHP", "MCK", "MCO", "MDB", "MDLN", "MDLZ", "MDT", "MEDP", "MELI", "MET",
    "MGM", "MKC", "MKL", "MLM", "MMM", "MNST", "MO", "MOH", "MORN", "MPC",
    "MPWR", "MRK", "MRP", "MRSH", "MRVL", "MS", "MSI", "MTB", "MTD", "NBIS",
    "NDAQ", "NEE", "NEM", "NET", "NI", "NIO", "NKE", "NOC", "NOW", "NRG",
    "NSC", "NTAP", "NTRS", "NU", "NUE", "NVO", "NVS", "NXPI", "O", "ODFL",
    "OHI", "OKE", "OKTA", "OLED", "OMC", "ON", "ORCL", "ORLY", "OTIS", "OWL",
    "OXY", "PAG", "PANW", "PAYX", "PCAR", "PCG", "PDD", "PEG", "PEP", "PFE",
    "PFG", "PG", "PGR", "PH", "PHM", "PINS", "PKG", "PLD", "PM", "PNC",
    "PNR", "PNW", "PODD", "PPG", "PPL", "PRI", "PRU", "PSA", "PSX", "PTC",
    "PWR", "QCOM", "QSR", "RACE", "RBLX", "RCL", "RDDT", "REG", "REGN", "RF",
    "RJF", "RLI", "RMD", "ROIV", "ROK", "ROL", "ROP", "ROST", "RSG", "RTX",
    "SBAC", "SBUX", "SCHW", "SCI", "SE", "SFM", "SHEL", "SHW", "SIRI", "SJM",
    "SLB", "SNA", "SNOW", "SNPS", "SNY", "SO", "SPCX", "SPG", "SPGI", "SPOT",
    "SRE", "SSNC", "STE", "STLD", "STM", "STT", "STX", "STZ", "SUI", "SWK",
    "SYF", "SYK", "SYY", "T", "TAP", "TDG", "TEAM", "TEL", "TER", "TFC",
    "TGT", "THC", "TJX", "TKO", "TLN", "TM", "TMO", "TMUS", "TPG", "TPR",
    "TRGP", "TRV", "TSCO", "TSM", "TT", "TTWO", "TWLO", "TXN", "TXT", "TYL",
    "U", "UAL", "UDR", "UHS", "UL", "ULTA", "UNP", "UPS", "URI", "USB",
    "V", "VEEV", "VICI", "VLO", "VMC", "VRSK", "VRSN", "VRT", "VRTX", "VST",
    "VTR", "VZ", "WAB", "WAT", "WBS", "WCC", "WCN", "WDAY", "WDC", "WEC",
    "WELL", "WFC", "WM", "WMB", "WMT", "WRB", "WST", "WTW", "WYNN", "XEL",
    "XPEV", "XYL", "YUM", "ZBH", "ZBRA", "ZM", "ZS", "ZTS",
]


def yahoo(t):
    return t.replace(".", "-")


def download_daily(tickers, chunk=150):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")
        frames.append(yf.download(part, period="8mo", interval="1d", group_by="ticker",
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


def scan_single_ticker_options(t, price, high, low, chg_pct, vol_ratio, ind, today):
    """Sequential polite fetch with retry to prevent Yahoo cloud IP blocks."""
    for attempt in range(2):
        try:
            tk = yf.Ticker(yahoo(t))
            exps = tk.options
            if not exps:
                time.sleep(0.4)
                continue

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

            best_call_live = None
            best_put_live = None
            best_call_oi = None
            best_put_oi = None
            tot_call_val = 0.0
            tot_put_val = 0.0
            any_live_vol = False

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
                    if eff_px <= 0:
                        continue

                    if v > 0:
                        any_live_vol = True

                    live_prem = v * eff_px * 100.0
                    oi_val = oi * eff_px * 100.0
                    tot_call_val += max(live_prem, oi_val * 0.25)

                    otm_pct = (strike / price - 1.0) * 100.0
                    if OTM_MIN_PCT <= otm_pct <= OTM_MAX_PCT:
                        ask_agg = (ask_px > 0 and last_px >= ask_px * 0.92)
                        base_item = {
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
                            "iv": iv,
                            "ask_agg": ask_agg,
                            "ind": ind,
                        }
                        if v >= MIN_LIVE_VOL and v >= MIN_LIVE_VOL_OI * max(oi, 1) and live_prem >= MIN_LIVE_PREM:
                            c_live = dict(base_item, mode="LIVE", prem=live_prem)
                            if best_call_live is None or live_prem > best_call_live["prem"]:
                                best_call_live = c_live
                        if oi >= MIN_PREMKT_OI and oi_val >= MIN_PREMKT_VAL:
                            c_oi = dict(base_item, mode="PREMARKET_OI", prem=oi_val)
                            if best_call_oi is None or oi_val > best_call_oi["prem"]:
                                best_call_oi = c_oi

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
                    if eff_px <= 0:
                        continue

                    if v > 0:
                        any_live_vol = True

                    live_prem = v * eff_px * 100.0
                    oi_val = oi * eff_px * 100.0
                    tot_put_val += max(live_prem, oi_val * 0.25)

                    otm_pct = (1.0 - strike / price) * 100.0
                    if OTM_MIN_PCT <= otm_pct <= OTM_MAX_PCT:
                        ask_agg = (ask_px > 0 and last_px >= ask_px * 0.92)
                        base_item = {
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
                            "iv": iv,
                            "ask_agg": ask_agg,
                            "ind": ind,
                        }
                        if v >= MIN_LIVE_VOL and v >= MIN_LIVE_VOL_OI * max(oi, 1) and live_prem >= MIN_LIVE_PREM:
                            p_live = dict(base_item, mode="LIVE", prem=live_prem)
                            if best_put_live is None or live_prem > best_put_live["prem"]:
                                best_put_live = p_live
                        if oi >= MIN_PREMKT_OI and oi_val >= MIN_PREMKT_VAL:
                            p_oi = dict(base_item, mode="PREMARKET_OI", prem=oi_val)
                            if best_put_oi is None or oi_val > best_put_oi["prem"]:
                                best_put_oi = p_oi

            chosen_call = best_call_live if best_call_live else best_call_oi
            chosen_put = best_put_live if best_put_live else best_put_oi
            earnings_days = check_earnings_days(tk, today) if (chosen_call or chosen_put) else None

            bull_out = None
            bear_out = None
            if chosen_call and tot_call_val >= MIN_SKEW_RATIO * max(tot_put_val, 1.0):
                chosen_call["skew"] = tot_call_val / max(tot_put_val, 1.0)
                chosen_call["earnings_days"] = earnings_days
                bull_out = chosen_call

            if chosen_put and tot_put_val >= MIN_SKEW_RATIO * max(tot_call_val, 1.0):
                chosen_put["skew"] = tot_put_val / max(tot_call_val, 1.0)
                chosen_put["earnings_days"] = earnings_days
                bear_out = chosen_put

            return True, any_live_vol, bull_out, bear_out
        except Exception:
            time.sleep(0.5)
    return False, False, None, None


def scan():
    all_tickers = sorted(set(CORE_OPTIONS_LEADERS + EXTRA_UNIVERSE))
    daily = download_daily(all_tickers)
    today = dt.datetime.now(TZ).date()

    stock_info = {}
    movers = []

    for t in all_tickers:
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
        ind = calc_indicators(df)
        info_tuple = (t, price, float(cur.High), float(cur.Low), chg_pct, vol_ratio, ind, today)
        stock_info[t] = info_tuple

        if t not in CORE_OPTIONS_LEADERS and (price * float(cur.Volume)) >= 25_000_000:
            score = vol_ratio * (1.0 + abs(chg_pct) / 4.0)
            movers.append((score, info_tuple))

    movers.sort(key=lambda x: x[0], reverse=True)
    scan_queue = [stock_info[t] for t in CORE_OPTIONS_LEADERS if t in stock_info]
    scan_queue.extend([x[1] for x in movers[:MAX_DYNAMIC_MOVERS]])

    bull_hits = []
    bear_hits = []
    chains_ok = 0
    live_detected = False

    for item in scan_queue:
        ok, is_live, b_call, b_put = scan_single_ticker_options(*item)
        if ok:
            chains_ok += 1
        if is_live:
            live_detected = True
        if b_call:
            bull_hits.append(b_call)
        if b_put:
            bear_hits.append(b_put)
        time.sleep(0.22)

    bull_hits.sort(key=lambda x: (x["mode"] == "LIVE", x["ask_agg"], x["prem"]), reverse=True)
    bear_hits.sort(key=lambda x: (x["mode"] == "LIVE", x["ask_agg"], x["prem"]), reverse=True)
    return bull_hits[:10], bear_hits[:10], len(scan_queue), chains_ok, live_detected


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


def build_detailed_explanation(x):
    side = x["side"]
    ind = x["ind"]
    dte = x["dte"]
    above_ema50 = x["price"] > ind["ema50"]
    aligned = above_ema50 if side == "BULL" else (not above_ema50)

    if dte <= 7:
        horizon = "מסחר יומי / סווינג קצר מאוד (פקיעה תוך ימים ספורים)"
    elif dte <= 21:
        horizon = "סווינג קצר-בינוני (1 עד 3 שבועות)"
    else:
        horizon = "בניית פוזיציה לסווינג (3 עד 5 שבועות)"

    if side == "BULL":
        if x["mode"] == "LIVE":
            what = f"נפתחו היום {x['vol']:,} חוזי Call חדשים בסטרייק ${x['strike']:.1f} (פי {x['vol_oi']:.1f} מהחוזים הקיימים) — כסף מוסדי מהמר שהמניה תעבור את המחיר הזה."
        else:
            what = f"הצטברו {x['oi']:,} חוזי Call פתוחים בשווי {fmt_money(x['prem'])} בסטרייק ${x['strike']:.1f} — השוק מתמחר פוטנציאל עלייה לכיוון היעד."
        trend_note = "תומך במגמת העלייה הקיימת מעל ממוצע 50." if aligned else "הימור מחשיד נגד המגמה היורדת — עשוי לרמז על הודעה או היפוך קרוב."
        action = f"ממתינים לפתיחה ונכנסים ללונג במניה רק בפריצת ${x['high']:.2f} עם סטופ מתחת ל-${x['low']:.2f}."
    else:
        if x["mode"] == "LIVE":
            what = f"נפתחו היום {x['vol']:,} חוזי Put חדשים בסטרייק ${x['strike']:.1f} (פי {x['vol_oi']:.1f} מהחוזים הקיימים) — סוחרים גדולים מהמרים על ירידה או מגדרים מפולת."
        else:
            what = f"הצטברו {x['oi']:,} חוזי Put פתוחים בשווי {fmt_money(x['prem'])} בסטרייק ${x['strike']:.1f} — לחץ דובי משמעותי לקראת הפתיחה."
        trend_note = "מחזק את מגמת הירידה הקיימת מתחת לממוצע 50." if aligned else "הימור דובי מחשיד על מניה שנמצאת בעלייה — זהירות משבירה למטה."
        action = f"ממתינים לפתיחה ונכנסים לשורט במניה רק בשבירת ${x['low']:.2f} עם סטופ מעל ${x['high']:.2f}."

    urgency = "קנייה דחופה במחיר המוכר (Ask-Sweep) שמעידה על בהילות להיכנס. " if x["ask_agg"] else ""
    cat = f"שים לב: דוחות כספיים בעוד {x['earnings_days']} ימים." if x["earnings_days"] is not None else "אין דוחות ב-10 הימים הקרובים (זרימה נקייה)."

    return f"📖 **הסבר מפורט:** {what} {urgency}{trend_note} אופק מתאים: {horizon}. {cat} {action}"


def build_whale_embed(x):
    side = x["side"]
    ind = x["ind"]
    trig = x["high"] if side == "BULL" else x["low"]
    stop = x["low"] if side == "BULL" else x["high"]
    risk = abs(trig - stop)

    above_ema50 = x["price"] > ind["ema50"]
    aligned = above_ema50 if side == "BULL" else (not above_ema50)

    badges = [fmt_money(x["prem"])]
    badges.append("LIVE Flow" if x["mode"] == "LIVE" else "Pre-Market OI")
    if x["ask_agg"]:
        badges.append("Ask-Sweep")
    badges.append("With 50EMA" if aligned else "Contrarian Alert")

    if side == "BULL":
        color = 0x2ECC71
        opt_line = f"**Contract:** `Call ${x['strike']:.1f}` (`{x['otm_pct']:+.1f}%`) | Exp `{x['exp']}` ({x['dte']}d) | Vol `{x['vol']:,}` vs OI `{x['oi']:,}` | IV `{x['iv']:.0f}%`"
        stock_line = f"**Stock Setup:** `Trig > ${trig:.2f}` | `Stop < ${stop:.2f}` | Risk `${risk:.2f}` | `TP1: ${trig + 1.5 * risk:.2f}`"
    else:
        color = 0xE74C3C
        opt_line = f"**Contract:** `Put ${x['strike']:.1f}` (`-{x['otm_pct']:.1f}%`) | Exp `{x['exp']}` ({x['dte']}d) | Vol `{x['vol']:,}` vs OI `{x['oi']:,}` | IV `{x['iv']:.0f}%`"
        stock_line = f"**Stock Setup:** `Trig < ${trig:.2f}` | `Stop > ${stop:.2f}` | Risk `${risk:.2f}` | `TP1: ${max(trig - 1.5 * risk, 0.01):.2f}`"

    sma150_str = f"{'Above' if x['price'] > ind['sma150'] else 'Below'} 150SMA (${ind['sma150']:.2f})" if ind["sma150"] else "150SMA N/A"
    ind_line = f"**Indicators:** `ATR: ${ind['atr']:.2f}` | `RSI: {ind['rsi']:.0f}` | `CCI: {ind['cci']:.0f}` | `{sma150_str}`"
    exp_text = build_detailed_explanation(x)

    return {
        "title": f"{'CALL' if side == 'BULL' else 'PUT'} | {x['t']}  •  {'  •  '.join(badges)}",
        "description": NL.join([
            f"**Price:** `${x['price']:.2f}` (`{x['chg']:+.1f}%`) | **Call/Put Skew:** `{x['skew']:.1f}x` | **Stock Vol:** `{x['stock_vol']:.1f}x`",
            opt_line,
            stock_line,
            ind_line,
            exp_text,
        ]),
        "color": color,
    }


def build_action_summary(bull_hits, bear_hits):
    long_aligned = [x for x in bull_hits if x["price"] > x["ind"]["ema50"]]
    long_contra = [x for x in bull_hits if x["price"] <= x["ind"]["ema50"]]
    short_aligned = [x for x in bear_hits if x["price"] < x["ind"]["ema50"]]
    short_contra = [x for x in bear_hits if x["price"] >= x["ind"]["ema50"]]

    lines = ["🧠 **תוכנית פעולה — איפה הכסף הגדול יושב:**", ""]
    if long_aligned:
        items = [f"**{x['t']}** (`{fmt_money(x['prem'])}`, Trig > `${x['high']:.2f}`)" for x in long_aligned[:5]]
        lines.append(f"🟢 **מועמדות מובילות ללונג (זרימת Call + מגמה תומכת):** {', '.join(items)}")
    if short_aligned:
        items = [f"**{x['t']}** (`{fmt_money(x['prem'])}`, Trig < `${x['low']:.2f}`)" for x in short_aligned[:5]]
        lines.append(f"🔴 **מועמדות מובילות לשורט (זרימת Put + מגמה יורדת):** {', '.join(items)}")

    suspicious = []
    for x in long_contra[:4]:
        suspicious.append(f"🕵️ **{x['t']}** — הימור Call (`{fmt_money(x['prem'])}`) נגד מגמת ירידה (בדוק פריצה מעל `${x['high']:.2f}`)")
    for x in short_contra[:4]:
        suspicious.append(f"🕵️ **{x['t']}** — הימור Put (`{fmt_money(x['prem'])}`) נגד מגמת עלייה (זהירות משבירה מתחת ל-`${x['low']:.2f}`)")

    if suspicious:
        lines.append("")
        lines.append("⚠️ **הימורים 'מחשידים' נגד הגרף (הכנה לתנועה חדה / קטליזטור):**")
        lines.extend(suspicious)

    if len(lines) == 2:
        lines.append("לא נמצאו הימורים קיצוניים שעברו את סינון האיכות בסריקה הנוכחית.")
    return NL.join(lines)


def main():
    bull_hits, bear_hits, queued, chains_ok, live_detected = scan()
    now = dt.datetime.now(TZ)
    mode_label = "Live Intraday Flow" if live_detected else "Pre-Market / Open Interest Accumulation"

    header_lines = [
        f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M} IL | מצב סריקה: **{mode_label}**",
        f"🔍 נסרקו: **{queued}** מובילות | שרשראות שנמשכו בהצלחה: **{chains_ok}/{queued}**",
        f"🐋 Whale Calls (לונג): **{len(bull_hits)}** | 🐻 Whale Puts (שורט): **{len(bear_hits)}**",
        "",
        build_action_summary(bull_hits, bear_hits),
    ]

    post({
        "embeds": [{
            "title": "🐋 Smart Money Options Flow — הכנה לתנועה חדה",
            "description": NL.join(header_lines)[:4000],
            "color": 0x9B59B6,
            "footer": {"text": "Smart Money Options Flow • 0–35 DTE • StratNinja Pro"},
        }]
    })

    if bull_hits:
        tv_bull = ",".join(x["t"] for x in bull_hits)
        post({"content": f"🟢 **Whale CALL Flow — לונג ({len(bull_hits)})**{NL}```{tv_bull}```"})
        for i in range(0, len(bull_hits), 4):
            post({"embeds": [build_whale_embed(x) for x in bull_hits[i:i + 4]]})

    if bear_hits:
        post({"content": "**━━━━━━━━━━━━━━━━━━━━━━**"})
        tv_bear = ",".join(x["t"] for x in bear_hits)
        post({"content": f"🔴 **Whale PUT Flow — שורט / אזהרת תנועה ({len(bear_hits)})**{NL}```{tv_bear}```"})
        for i in range(0, len(bear_hits), 4):
            post({"embeds": [build_whale_embed(x) for x in bear_hits[i:i + 4]]})


if __name__ == "__main__":
    main()
