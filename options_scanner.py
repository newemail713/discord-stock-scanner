#!/usr/bin/env python3
"""Options Flow & Big Directional Bets Scanner -> Discord webhook.

Scans the nearest expiration date for every ticker and reports:
1. Unusual Option Volume Flow (Long-first: Call flow, then Put warnings)
2. Big OTM Directional Bets for the nearest expiration (Calls & Puts)

Includes:
- Long-first layout tailored for long-biased investors
- Graph confirmation badge (Price > 50 EMA and green day)
- Relative volume anomaly badge (Vol / OI >= 2.5x)
- Upcoming earnings warning within 5 days
- Safe newline handling via chr(10) to prevent copy-paste syntax errors
"""
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

# ---- settings ---------------------------------------------------------------
WEBHOOK_URL = "https://discord.com/api/webhooks/1579925736779685888/BbzFC9go07Ev-akgyUO8DnHhAwVOAsZs5Nr8DIbQgE_f-EL2EtcyQ-wu0h02Y6Nbqi3Q"
BOT_NAME = "OptionsScanner"
MIN_PRICE, MAX_PRICE = 2, 2000
MIN_OPT_VOL = 1000         # minimum daily option volume for Flow
MIN_VOL_OI_RATIO = 1.5     # daily volume >= 1.5x Open Interest
ANOMALY_RATIO = 2.5        # Vol/OI >= 2.5x flagged as high anomaly
MIN_CP_RATIO = 1.8         # Call/Put or Put/Call dominance ratio
OTM_MIN_PCT = 2.0          # minimum % out-of-the-money for directional bets
OTM_MAX_PCT = 15.0         # maximum % out-of-the-money for directional bets
MIN_BET_VOL = 2000         # minimum volume on single OTM strike
MAX_ROWS = 20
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
"YUM", "Z", "ZBH", "ZBRA", "ZG", "ZION", "ZM", "ZS", "ZTS", "ZWS"
]


def yahoo(t):
    return t.replace(".", "-")


def download_daily(tickers, chunk=150):
    frames = []
    for i in range(0, len(tickers), chunk):
        part = [yahoo(t) for t in tickers[i:i + chunk]]
        if len(part) == 1:
            part.append("SPY")
        frames.append(yf.download(part, period="4mo", interval="1d", group_by="ticker",
                                  auto_adjust=False, progress=False, threads=True))
    return pd.concat(frames, axis=1)


def check_earnings_soon(tk_obj, today):
    try:
        cal = tk_obj.calendar
        if isinstance(cal, dict) and "Earnings Date" in cal:
            dates = cal["Earnings Date"]
            for d in dates:
                ed = d.date() if hasattr(d, "date") else d
                if 0 <= (ed - today).days <= 5:
                    return True
    except Exception:
        pass
    return False


def analyze_ticker(item):
    t, price, ema50, is_green, today = item
    try:
        tk = yf.Ticker(yahoo(t))
        exps = tk.options
        if not exps:
            return None
        nearest_exp = exps[0]
        chain = tk.option_chain(nearest_exp)
        calls = chain.calls.fillna(0)
        puts = chain.puts.fillna(0)

        c_vol = int(calls["volume"].sum())
        p_vol = int(puts["volume"].sum())
        c_oi = int(calls["openInterest"].sum())
        p_oi = int(puts["openInterest"].sum())

        tot_vol = c_vol + p_vol
        tot_oi = max(c_oi + p_oi, 1)
        vol_oi = tot_vol / tot_oi

        earnings_warn = check_earnings_soon(tk, today)
        confirmed_bull = (price > ema50) and is_green

        flow_res = None
        if tot_vol >= MIN_OPT_VOL and vol_oi >= MIN_VOL_OI_RATIO:
            if c_vol >= MIN_CP_RATIO * max(p_vol, 1):
                flow_res = {
                    "side": "BULL",
                    "t": t,
                    "exp": nearest_exp,
                    "price": price,
                    "vol": c_vol,
                    "oi": c_oi,
                    "vol_oi": c_vol / max(c_oi, 1),
                    "ratio": c_vol / max(p_vol, 1),
                    "confirmed": confirmed_bull,
                    "earnings": earnings_warn,
                }
            elif p_vol >= MIN_CP_RATIO * max(c_vol, 1):
                flow_res = {
                    "side": "BEAR",
                    "t": t,
                    "exp": nearest_exp,
                    "price": price,
                    "vol": p_vol,
                    "oi": p_oi,
                    "vol_oi": p_vol / max(p_oi, 1),
                    "ratio": p_vol / max(c_vol, 1),
                    "confirmed": False,
                    "earnings": earnings_warn,
                }

        bets_res = []
        # Big OTM Call Bets (Long)
        otm_calls = calls[
            (calls["strike"] >= price * (1 + OTM_MIN_PCT / 100.0)) &
            (calls["strike"] <= price * (1 + OTM_MAX_PCT / 100.0)) &
            (calls["volume"] >= MIN_BET_VOL)
        ]
        for _, row in otm_calls.iterrows():
            v = int(row["volume"])
            oi = int(row["openInterest"])
            if v >= 2.0 * max(oi, 1):
                bets_res.append({
                    "side": "BULL",
                    "t": t,
                    "exp": nearest_exp,
                    "price": price,
                    "strike": float(row["strike"]),
                    "otm_pct": (float(row["strike"]) / price - 1.0) * 100.0,
                    "vol": v,
                    "oi": oi,
                    "vol_oi": v / max(oi, 1),
                    "confirmed": confirmed_bull,
                    "earnings": earnings_warn,
                })

        # Big OTM Put Bets (Short / Hedge Warning)
        otm_puts = puts[
            (puts["strike"] <= price * (1 - OTM_MIN_PCT / 100.0)) &
            (puts["strike"] >= price * (1 - OTM_MAX_PCT / 100.0)) &
            (puts["volume"] >= MIN_BET_VOL)
        ]
        for _, row in otm_puts.iterrows():
            v = int(row["volume"])
            oi = int(row["openInterest"])
            if v >= 2.0 * max(oi, 1):
                bets_res.append({
                    "side": "BEAR",
                    "t": t,
                    "exp": nearest_exp,
                    "price": price,
                    "strike": float(row["strike"]),
                    "otm_pct": (1.0 - float(row["strike"]) / price) * 100.0,
                    "vol": v,
                    "oi": oi,
                    "vol_oi": v / max(oi, 1),
                    "confirmed": False,
                    "earnings": earnings_warn,
                })

        return flow_res, bets_res
    except Exception:
        return None


def scan():
    daily = download_daily(TICKERS)
    candidates = []
    today = dt.datetime.now(TZ).date()

    for t in TICKERS:
        try:
            df = daily[yahoo(t)].dropna()
        except KeyError:
            continue
        if len(df) < 55:
            continue
        cur = df.iloc[-1]
        price = float(cur.Close)
        if not (MIN_PRICE <= price <= MAX_PRICE):
            continue
        ema50 = float(df.Close.ewm(span=50, adjust=False).mean().iloc[-1])
        is_green = bool(cur.Close > cur.Open)
        candidates.append((t, price, ema50, is_green, today))

    flows = {"BULL": [], "BEAR": []}
    bets = {"BULL": [], "BEAR": []}

    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(analyze_ticker, candidates):
            if not res:
                continue
            f_res, b_list = res
            if f_res:
                flows[f_res["side"]].append(f_res)
            for b in b_list:
                bets[b["side"]].append(b)

    flows["BULL"].sort(key=lambda x: (x["confirmed"], x["vol_oi"]), reverse=True)
    flows["BEAR"].sort(key=lambda x: x["vol_oi"], reverse=True)
    bets["BULL"].sort(key=lambda x: (x["confirmed"], x["vol"]), reverse=True)
    bets["BEAR"].sort(key=lambda x: x["vol"], reverse=True)

    return flows, bets, len(candidates)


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


def badges(item):
    b = []
    if item.get("confirmed"):
        b.append("🏆")
    if item.get("vol_oi", 0) >= ANOMALY_RATIO:
        b.append("🔥")
    if item.get("earnings"):
        b.append("⚠️ Earnings")
    return (" " + " ".join(b)) if b else ""


def main():
    flows, bets, scanned = scan()
    now = dt.datetime.now(TZ)

    # 1. LONG-FIRST FLOW EMBED
    bull_flow_lines = []
    for x in flows["BULL"][:MAX_ROWS]:
        bull_flow_lines.append(
            f"🟢 **{x['t']}** `${x['price']:.2f}` | Exp `{x['exp']}` | "
            f"Calls `{x['vol']:,}` (OI `{x['oi']:,}`, `{x['vol_oi']:.1f}x`) | "
            f"C/P `{x['ratio']:.1f}x`{badges(x)}"
        )

    bear_flow_lines = []
    for x in flows["BEAR"][:10]:
        bear_flow_lines.append(
            f"🔴 **{x['t']}** `${x['price']:.2f}` | Exp `{x['exp']}` | "
            f"Puts `{x['vol']:,}` (`{x['vol_oi']:.1f}x` OI) | P/C `{x['ratio']:.1f}x`{badges(x)}"
        )

    desc1 = [
        f"📅 {now:%d-%m-%Y} ⏰ {now:%H:%M} | Scanned: {scanned}",
        "🏆 >50 EMA & Green Day · 🔥 Vol/OI >=2.5x · ⚠️ Earnings <=5d",
        "",
        f"### 🟢 זרימת אופציות חריגה ללונג (Call Flow - {len(flows['BULL'])})",
    ]
    desc1.extend(bull_flow_lines if bull_flow_lines else ["אין זרימת Call חריגה היום."])
    desc1.append("")
    desc1.append(f"### ⚠️ אזהרת שורט / גידור (Put Flow - {len(flows['BEAR'])})")
    desc1.extend(bear_flow_lines if bear_flow_lines else ["אין זרימת Put חריגה היום."])

    post({
        "embeds": [{
            "title": "📊 Options Flow Scanner (Nearest Expiration)",
            "description": NL.join(desc1)[:4000],
            "color": 0x2ECC71,
            "footer": {"text": "Long-First Options Flow • Nearest Expiry"},
        }]
    })

    # 2. BIG DIRECTIONAL OTM BETS EMBED
    bull_bet_lines = []
    for x in bets["BULL"][:MAX_ROWS]:
        bull_bet_lines.append(
            f"🚀 **{x['t']}** `${x['price']:.2f}` -> Strike **`${x['strike']:.1f}`** (`+{x['otm_pct']:.1f}%`) | "
            f"Exp `{x['exp']}` | Vol `{x['vol']:,}` (`{x['vol_oi']:.1f}x` OI){badges(x)}"
        )

    bear_bet_lines = []
    for x in bets["BEAR"][:10]:
        bear_bet_lines.append(
            f"☄️ **{x['t']}** `${x['price']:.2f}` -> Put **`${x['strike']:.1f}`** (`-{x['otm_pct']:.1f}%`) | "
            f"Exp `{x['exp']}` | Vol `{x['vol']:,}` (`{x['vol_oi']:.1f}x` OI){badges(x)}"
        )

    desc2 = [
        f"### 🚀 הימורי קיצון לעלייה לטווח מיידי (OTM Calls - {len(bets['BULL'])})",
    ]
    desc2.extend(bull_bet_lines if bull_bet_lines else ["אין הימורי OTM Call חריגים היום."])
    desc2.append("")
    desc2.append(f"### ☄️ הימורי קיצון לירידה (OTM Puts Warning - {len(bets['BEAR'])})")
    desc2.extend(bear_bet_lines if bear_bet_lines else ["אין הימורי OTM Put חריגים היום."])

    post({
        "embeds": [{
            "title": "🎯 Big OTM Directional Bets (Nearest Expiration)",
            "description": NL.join(desc2)[:4000],
            "color": 0x3498DB,
            "footer": {"text": "Big OTM Bets • Nearest Expiry"},
        }]
    })

    # 3. TradingView Watchlist for Long opportunities
    long_tickers = sorted({x["t"] for x in flows["BULL"]} | {x["t"] for x in bets["BULL"]})
    if long_tickers:
        tv_str = ",".join(long_tickers)
        post({"content": f"📋 **TradingView Long Options Watchlist ({len(long_tickers)}):**{NL}```{tv_str}```"})


if __name__ == "__main__":
    main()
