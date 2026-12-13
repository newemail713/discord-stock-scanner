#!/usr/bin/env python3
"""Massive Pro Breakout Scanner (scanner.py) -> Discord webhook.

Smart Adaptive Institutional Breakout Logic:
1. Trims bloated parquet universe down to liquid >= $4B US stocks (< 15 sec runtime).
2. Scans 3 high-potential institutional setups (LONG):
   - Pattern A: Darvas / Consolidation Box Breakout (tight base breakout above resistance)
   - Pattern B: Descending Trendline Breakout (clean organic downtrend line break — strictly blocks gap-driven breakouts!)
   - Pattern C: High-Volume 20-Day Pivot Breakout (institutional accumulation breakout >= 1.45x Vol)
3. Composite Quality Score (0-100) ranks setups by:
   - Relative Volume surge, Relative Strength vs SPY, SMA200/EMA50 alignment, and Risk/Reward.
4. Always sends a Discord Summary / Heartbeat + Top Setups with annotated dark-mode charts.
"""
import os
import time
import json
import requests
import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ---- settings ---------------------------------------------------------------
# If you prefer hardcoding your webhook directly, replace None below with "https://discord.com/api/webhooks/..."
HARDCODED_WEBHOOK_URL = None
WEBHOOK_URL = HARDCODED_WEBHOOK_URL or os.environ.get("DISCORD_WEBHOOK_URL")
API_KEY = os.environ.get("MASSIVE_API_KEY")

DATA_FILE = "market_data.parquet"
MCAP_CACHE_FILE = "market_caps.json"
MIN_MARKET_CAP = 4_000_000_000  # $4B minimum
MIN_PRICE = 10.0                # minimum stock price
MIN_DOLLAR_VOL = 30_000_000     # $30M daily dollar volume minimum
MIN_ATR_PCT = 1.0               # minimum daily volatility 1.0%
MAX_GAP_PCT = 5.0               # general overnight gap cap
MAX_TRENDLINE_GAP_PCT = 1.5     # strict cap on overnight gap for trendline breakouts (organic break only)
MIN_REL_VOL = 1.15              # minimum breakout volume >= 1.15x 20-day avg
MAX_ALERTS_PER_DAY = 6          # send top 6 highest-scoring setups per day
NL = chr(10)

try:
    TZ = ZoneInfo("Asia/Jerusalem")
except Exception:
    TZ = None


def get_last_trading_day():
    today = datetime.utcnow()
    if today.weekday() == 5:
        today -= timedelta(days=1)
    elif today.weekday() == 6:
        today -= timedelta(days=2)
    return today.strftime("%Y-%m-%d")


def load_market_caps():
    if os.path.exists(MCAP_CACHE_FILE):
        try:
            with open(MCAP_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_market_caps(mcaps):
    try:
        with open(MCAP_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(mcaps, f)
    except Exception:
        pass


def get_market_cap(ticker, mcaps_cache):
    if ticker in mcaps_cache:
        val = mcaps_cache[ticker]
        if val is not None and float(val) > 0:
            return float(val)
        return None
    try:
        yf_t = ticker.replace(".", "-")
        tk = yf.Ticker(yf_t)
        info = getattr(tk, "fast_info", None)
        mcap = getattr(info, "market_cap", None) if info else None
        if not mcap:
            mcap = (tk.info or {}).get("marketCap")
        if mcap is not None and float(mcap) > 0:
            mcaps_cache[ticker] = float(mcap)
            return float(mcap)
    except Exception:
        pass
    return None


def get_spy_20d_return():
    try:
        spy = yf.download("SPY", period="2mo", interval="1d", progress=False)
        if isinstance(spy.columns, pd.MultiIndex):
            spy = spy.xs("SPY", axis=1, level=1)
        close = spy["Close"].dropna()
        if len(close) >= 21:
            return float((close.iloc[-1] / close.iloc[-21] - 1) * 100)
    except Exception:
        pass
    return 0.0


def trim_universe(df, mcaps_cache):
    if df.empty:
        return df

    latest = df.sort_values("Date").groupby("Ticker").tail(10)
    stats = latest.groupby("Ticker").agg(
        last_close=("Close", "last"),
        avg_vol=("Volume", "mean"),
    )
    stats["dollar_vol"] = stats["last_close"] * stats["avg_vol"]

    liquid_mask = (
        stats.index.str.isalpha()
        & (stats.index.str.len() <= 4)
        & (stats["last_close"] >= MIN_PRICE)
        & (stats["dollar_vol"] >= MIN_DOLLAR_VOL)
    )
    candidates = stats[liquid_mask].index.tolist()

    kept = []
    for t in candidates:
        cached = mcaps_cache.get(t)
        if cached is not None and 0 < float(cached) < MIN_MARKET_CAP:
            continue
        kept.append(t)

    return df[df["Ticker"].isin(kept)].copy()


def get_active_us_tickers():
    if API_KEY:
        for days_back in range(0, 6):
            check_date = (datetime.utcnow() - timedelta(days=days_back)).strftime("%Y-%m-%d")
            url = f"https://api.polygon.io/v2/aggs/grouped/locale/us/market/stocks/{check_date}?adjusted=true&apiKey={API_KEY}"
            try:
                res = requests.get(url, timeout=15).json()
                if "results" in res and len(res["results"]) > 1000:
                    tickers = []
                    for bar in res["results"]:
                        t = bar.get("T", "")
                        c = bar.get("c", 0)
                        v = bar.get("v", 0)
                        if t.isalpha() and len(t) <= 4 and c >= MIN_PRICE and (c * v) >= MIN_DOLLAR_VOL:
                            tickers.append(t)
                    return sorted(list(set(tickers)))
            except Exception:
                pass
    return [
        "AAPL", "MSFT", "NVDA", "TSLA", "AMD", "META", "AMZN", "GOOGL", "PLTR", "COIN",
        "AVGO", "NFLX", "CRM", "ORCL", "UBER", "ABNB", "SNOW", "PANW", "CRWD", "NOW",
        "JPM", "GS", "MS", "V", "MA", "UNH", "LLY", "XOM", "CVX", "CAT", "GE", "BA",
        "TSM", "ASML", "ARM", "SHOP", "MELI", "NU", "HOOD", "HIMS", "RKLB", "OKLO", "CCJ"
    ]


def bootstrap_history_fast(mcaps_cache):
    tickers = get_active_us_tickers()
    tickers = [t for t in tickers if not (mcaps_cache.get(t) and 0 < float(mcaps_cache[t]) < MIN_MARKET_CAP)]
    print(f"Bootstrapping history for {len(tickers)} liquid US stocks...")
    all_rows = []
    chunk_size = 150
    for i in range(0, len(tickers), chunk_size):
        chunk = tickers[i:i + chunk_size]
        data = yf.download(chunk, period="1y", interval="1d", group_by="ticker", threads=True, progress=False)
        for t in chunk:
            try:
                sub = data[t].dropna(subset=["Close"]) if len(chunk) > 1 else data.dropna(subset=["Close"])
                for dt_idx, row in sub.iterrows():
                    all_rows.append({
                        "Ticker": t,
                        "Date": dt_idx.strftime("%Y-%m-%d"),
                        "Open": round(float(row["Open"]), 4),
                        "High": round(float(row["High"]), 4),
                        "Low": round(float(row["Low"]), 4),
                        "Close": round(float(row["Close"]), 4),
                        "Volume": int(row["Volume"])
                    })
            except Exception:
                continue
        time.sleep(1.5)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df.to_parquet(DATA_FILE, index=False)
    return df


def update_via_yfinance(df, mcaps_cache):
    tickers = sorted(df["Ticker"].unique().tolist())
    if not tickers:
        return bootstrap_history_fast(mcaps_cache)

    print(f"Updating {len(tickers)} trimmed tickers via yfinance...")
    all_new = []
    chunk_size = 150
    for i in range(0, len(tickers), chunk_size):
        chunk = tickers[i:i + chunk_size]
        try:
            data = yf.download(chunk, period="5d", interval="1d", group_by="ticker", threads=True, progress=False)
        except Exception:
            time.sleep(2.5)
            continue
        for t in chunk:
            try:
                sub = data[t].dropna(subset=["Close"]) if len(chunk) > 1 else data.dropna(subset=["Close"])
                for dt_idx, row in sub.iterrows():
                    all_new.append({
                        "Ticker": t,
                        "Date": dt_idx.strftime("%Y-%m-%d"),
                        "Open": round(float(row["Open"]), 4),
                        "High": round(float(row["High"]), 4),
                        "Low": round(float(row["Low"]), 4),
                        "Close": round(float(row["Close"]), 4),
                        "Volume": int(row["Volume"])
                    })
            except Exception:
                continue
        time.sleep(1.5)

    if all_new:
        df = pd.concat([df, pd.DataFrame(all_new)], ignore_index=True)
        df = df.drop_duplicates(subset=["Ticker", "Date"], keep="last")
        df = df.sort_values("Date").groupby("Ticker").tail(250).reset_index(drop=True)
        df.to_parquet(DATA_FILE, index=False)
    return df


def update_daily_grouped(df, mcaps_cache):
    before_cnt = df["Ticker"].nunique() if not df.empty else 0
    df = trim_universe(df, mcaps_cache)
    after_cnt = df["Ticker"].nunique() if not df.empty else 0
    if before_cnt != after_cnt and not df.empty:
        print(f"Trimmed scan universe from {before_cnt} down to {after_cnt} liquid stocks.")
        df.to_parquet(DATA_FILE, index=False)

    target_date = get_last_trading_day()
    if not df.empty and target_date in df["Date"].values:
        return df

    polygon_ok = False
    if API_KEY:
        try:
            url = f"https://api.polygon.io/v2/aggs/grouped/locale/us/market/stocks/{target_date}?adjusted=true&apiKey={API_KEY}"
            res = requests.get(url, timeout=15).json()
            if "results" in res and len(res["results"]) > 500:
                existing_tickers = set(df["Ticker"].unique())
                new_rows = []
                for bar in res["results"]:
                    t = bar.get("T", "")
                    c = bar.get("c", 0)
                    v = bar.get("v", 0)
                    if t in existing_tickers or (t.isalpha() and len(t) <= 4 and c >= MIN_PRICE and (c * v) >= MIN_DOLLAR_VOL):
                        new_rows.append({
                            "Ticker": t,
                            "Date": target_date,
                            "Open": bar["o"],
                            "High": bar["h"],
                            "Low": bar["l"],
                            "Close": bar["c"],
                            "Volume": bar["v"]
                        })
                if new_rows:
                    df = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)
                    df = df.drop_duplicates(subset=["Ticker", "Date"], keep="last")
                    df = df.sort_values("Date").groupby("Ticker").tail(250).reset_index(drop=True)
                    df.to_parquet(DATA_FILE, index=False)
                    polygon_ok = True
        except Exception as e:
            print(f"Polygon update failed ({e}), switching to yfinance...")

    if not polygon_ok:
        df = update_via_yfinance(df, mcaps_cache)
    return df


def calculate_indicators(sub_df):
    sub_df = sub_df.sort_values("Date").copy()
    sub_df["EMA50"] = sub_df["Close"].ewm(span=50, adjust=False).mean()
    sub_df["SMA150"] = sub_df["Close"].rolling(150).mean()
    sub_df["SMA200"] = sub_df["Close"].rolling(200).mean()
    sub_df["Vol_SMA20"] = sub_df["Volume"].rolling(20).mean()
    sub_df["Rel_Vol"] = sub_df["Volume"] / sub_df["Vol_SMA20"]

    high_low = sub_df["High"] - sub_df["Low"]
    high_close = np.abs(sub_df["High"] - sub_df["Close"].shift())
    low_close = np.abs(sub_df["Low"] - sub_df["Close"].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    sub_df["ATR"] = tr.rolling(14).mean()
    sub_df["ATR_Pct"] = (sub_df["ATR"] / sub_df["Close"]) * 100

    delta = sub_df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    sub_df["RSI"] = 100 - (100 / (1 + rs))
    return sub_df


def generate_modern_chart(ticker, plot_df, pattern_en, resistance, support, stop, target, trend_coords=None, box_span=None):
    plot_df = plot_df.reset_index(drop=True).copy()
    n = len(plot_df)
    curr = plot_df.iloc[-1]
    prev = plot_df.iloc[-2]
    daily_chg = ((curr["Close"] - prev["Close"]) / prev["Close"]) * 100

    fig = plt.figure(figsize=(11, 7.2), facecolor="#0b0e14")
    ax = fig.add_axes([0.04, 0.10, 0.88, 0.72], facecolor="#0f131a")

    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.grid(True, color="#1c222e", linestyle="-", linewidth=0.7)
    ax.set_axisbelow(True)

    fig.text(0.04, 0.935, "MASSIVE PRO SCANNER  •  EMA50 (Blue)  |  SMA200 (Orange)", color="#7e8899", fontsize=9, fontweight="bold")
    fig.text(0.04, 0.892, ticker, color="#ffffff", fontsize=22, fontweight="bold")
    fig.text(0.04 + len(ticker) * 0.022, 0.895, "Daily", color="#6d78c9", fontsize=12, fontweight="bold")

    price_str = f"${curr['Close']:.2f}"
    fig.text(0.04, 0.848, price_str, color="#ffffff", fontsize=16, fontweight="bold")

    chg_color = "#26a69a" if daily_chg >= 0 else "#ef5350"
    chg_bg = "#132e2b" if daily_chg >= 0 else "#33191c"
    chg_sign = "+" if daily_chg >= 0 else ""
    fig.text(
        0.04 + len(price_str) * 0.0155, 0.851, f" {chg_sign}{daily_chg:.2f}% ",
        color=chg_color, fontsize=10, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor=chg_bg, edgecolor="none")
    )

    fig.text(
        0.92, 0.90, f"  {pattern_en.title()} Breakout  ",
        color="#e0e6f0", fontsize=10.5, fontweight="bold", ha="right",
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#171c26", edgecolor="#2a3242", linewidth=1)
    )

    if box_span is not None:
        bx_start, bx_end = box_span
        box_rect = Rectangle(
            (bx_start - 0.4, support), (bx_end - bx_start + 0.8), (resistance - support),
            facecolor="#2962ff", edgecolor="#2962ff", alpha=0.10, linewidth=1.0, zorder=1
        )
        ax.add_patch(box_rect)

    if "EMA50" in plot_df.columns and plot_df["EMA50"].notna().any():
        ax.plot(range(n), plot_df["EMA50"], color="#29b6f6", linewidth=1.2, alpha=0.85, zorder=2)
    if "SMA200" in plot_df.columns and plot_df["SMA200"].notna().any():
        ax.plot(range(n), plot_df["SMA200"], color="#ffa726", linewidth=1.3, alpha=0.85, zorder=2)

    for i, row in plot_df.iterrows():
        c = "#26a69a" if row["Close"] >= row["Open"] else "#ef5350"
        ax.plot([i, i], [row["Low"], row["High"]], color=c, linewidth=1.0, zorder=3)
        body_bottom = min(row["Open"], row["Close"])
        body_height = max(abs(row["Close"] - row["Open"]), (plot_df["High"].max() - plot_df["Low"].min()) * 0.002)
        rect = Rectangle((i - 0.32, body_bottom), 0.64, body_height, facecolor=c, edgecolor=c, zorder=4)
        ax.add_patch(rect)

    ax_vol = ax.twinx()
    ax_vol.set_ylim(0, plot_df["Volume"].max() * 4.5)
    ax_vol.axis("off")
    vol_colors = ["#1b4d47" if r["Close"] >= r["Open"] else "#522226" for _, r in plot_df.iterrows()]
    ax_vol.bar(range(n), plot_df["Volume"], color=vol_colors, width=0.6, alpha=0.55, zorder=1)

    levels = [
        ("TGT", target, "#ab47bc", "#26142b"),
        ("BRK", resistance, "#26a69a", "#122b28"),
        ("STP", stop, "#ef5350", "#2e161b"),
    ]

    used_y = []
    y_span = max(plot_df["High"].max(), target) - min(plot_df["Low"].min(), stop)

    for label, lvl, col, bg_col in levels:
        ax.axhline(lvl, color=col, linestyle="--", linewidth=0.95, alpha=0.8, zorder=2)
        display_y = lvl
        for uy in used_y:
            if abs(display_y - uy) < y_span * 0.045:
                display_y -= y_span * 0.048
        used_y.append(display_y)
        ax.text(
            1.5, display_y, f" {label} {lvl:.2f} ",
            color=col, fontsize=8.5, fontweight="bold", va="center", ha="left", zorder=6,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=bg_col, edgecolor=col, linewidth=0.8)
        )

    if trend_coords:
        (x1, y1), (x2, y2) = trend_coords
        ax.plot([x1, x2], [y1, y2], color="#ffd54f", linestyle="-", linewidth=1.6, zorder=5)

    ax.yaxis.tick_right()
    ax.tick_params(axis="y", colors="#6e7787", labelsize=9, length=0)
    ax.set_xlim(-1, n + 2)

    all_y_vals = [plot_df["Low"].min(), plot_df["High"].max(), stop, resistance, target]
    y_min = min(all_y_vals) * 0.96
    y_max = max(all_y_vals) * 1.03
    ax.set_ylim(y_min, y_max)

    tick_indices = np.linspace(4, n - 5, 6, dtype=int)
    tick_labels = [datetime.strptime(plot_df.loc[idx, "Date"], "%Y-%m-%d").strftime("%b %d") for idx in tick_indices]
    ax.set_xticks(tick_indices)
    ax.set_xticklabels(tick_labels, color="#6e7787", fontsize=9)
    ax.tick_params(axis="x", length=0, pad=8)

    fig.text(
        0.5, 0.03,
        f"MASSIVE PRO SCANNER  •  BREAKOUTS  •  {curr['Date']} IL",
        color="#555e6e", fontsize=8.5, ha="center", fontweight="bold"
    )

    plt.savefig("chart.png", dpi=160, facecolor="#0b0e14")
    plt.close(fig)


def format_mcap(mcap):
    if mcap is None or mcap <= 0:
        return "Manual Check"
    if mcap >= 1e12:
        return f"${mcap / 1e12:.2f}T"
    return f"${mcap / 1e9:.1f}B"


def score_setup(curr, rs_vs_spy, rr, bonus=0.0):
    rel_vol_pts = min(float(curr["Rel_Vol"]), 3.5) * 14.0
    rs_pts = max(min(rs_vs_spy, 15.0), -5.0) * 1.5
    rr_pts = min(rr, 4.0) * 6.0
    rsi_val = float(curr["RSI"]) if pd.notna(curr["RSI"]) else 55.0
    rsi_pts = 8.0 if 52 <= rsi_val <= 68 else (3.0 if rsi_val < 74 else -5.0)
    return round(rel_vol_pts + rs_pts + rr_pts + rsi_pts + bonus, 1)


def has_hollow_gaps(window_df, max_single_gap_pct=4.5):
    """Checks if a consolidation or trendline span was distorted by huge overnight jumps."""
    if len(window_df) < 3:
        return False
    prev_closes = window_df["Close"].shift(1)
    gaps = ((window_df["Open"] - prev_closes).abs() / prev_closes) * 100
    return bool((gaps.dropna() > max_single_gap_pct).any())


def find_best_setup(ticker, sub_df, mcaps_cache, spy_20d_ret):
    if len(sub_df) < 85:
        return None

    curr = sub_df.iloc[-1]
    prev = sub_df.iloc[-2]

    if pd.isna(curr["Rel_Vol"]) or curr["Rel_Vol"] < MIN_REL_VOL:
        return None
    if pd.isna(curr["ATR_Pct"]) or curr["ATR_Pct"] < MIN_ATR_PCT:
        return None
    if curr["Close"] <= curr["Open"]:
        return None

    candle_rng = curr["High"] - curr["Low"]
    if candle_rng <= 0 or ((curr["Close"] - curr["Low"]) / candle_rng) < 0.50:
        return None

    gap_pct = ((curr["Open"] - prev["Close"]) / prev["Close"]) * 100
    if gap_pct > MAX_GAP_PCT:
        return None

    long_ma = curr["SMA200"] if pd.notna(curr["SMA200"]) else curr["SMA150"]
    above_long_ma = bool(pd.notna(long_ma) and curr["Close"] > long_ma)
    above_ema50 = bool(pd.notna(curr["EMA50"]) and curr["Close"] > curr["EMA50"])

    if not (above_long_ma or above_ema50):
        return None

    stock_20d_ret = ((curr["Close"] / sub_df["Close"].iloc[-21]) - 1) * 100 if len(sub_df) >= 21 else 0.0
    rs_vs_spy = stock_20d_ret - spy_20d_ret

    mcap = get_market_cap(ticker, mcaps_cache)
    if mcap is not None and mcap < MIN_MARKET_CAP:
        return None

    trend_label = (
        ">EMA50 & >SMA200 ✓" if (above_ema50 and above_long_ma)
        else (">SMA200 (Pullback)" if above_long_ma else ">EMA50 (Early Turn)")
    )

    # ---- PATTERN A: Darvas / Consolidation Box Breakout ----
    max_lookback = min(95, len(sub_df) - 1)
    candidate_windows = [w for w in [15, 25, 40, 60, 85] if w <= max_lookback]

    best_box = None
    for w in candidate_windows:
        box_df = sub_df.iloc[-(w + 1):-1]
        box_high = float(box_df["High"].max())
        box_low = float(box_df["Low"].min())
        if box_low <= 0:
            continue
        box_range_pct = ((box_high - box_low) / box_low) * 100

        if box_range_pct > 22.0:
            continue

        pct_above = ((curr["Close"] - box_high) / box_high) * 100
        if not (prev["Close"] <= box_high and 0.05 <= pct_above <= 5.5):
            continue

        best_box = (w, box_high, box_low, box_range_pct)

    if best_box is not None:
        w, box_high, box_low, box_range_pct = best_box
        stop_lvl = float(sub_df.iloc[-6:-1]["Low"].min())
        if stop_lvl >= curr["Close"] * 0.985:
            stop_lvl = box_low
        risk = curr["Close"] - stop_lvl
        if risk > 0:
            measured_target = box_high + (box_high - box_low)
            target_lvl = max(measured_target, curr["Close"] + 2.2 * risk)
            rr = (target_lvl - curr["Close"]) / risk

            plot_df = sub_df.tail(140).reset_index(drop=True)
            bx_end = len(plot_df) - 2
            bx_start = max(0, bx_end - w + 1)

            bonus = 10.0 if (above_ema50 and above_long_ma) else 4.0
            return {
                "score": score_setup(curr, rs_vs_spy, rr, bonus=bonus),
                "ticker": ticker,
                "pattern_he": "פריצת התכנסות / דרווס בוקס",
                "pattern_en": "DARVAS / BOX",
                "plot_df": plot_df,
                "resistance": box_high,
                "support": box_low,
                "stop": stop_lvl,
                "target": target_lvl,
                "mcap": mcap,
                "rs_spy": rs_vs_spy,
                "trend_note": trend_label,
                "extra_label": "Box Range",
                "extra_val": f"{box_range_pct:.1f}% ({w}d)  •  RS {rs_vs_spy:+.1f}%",
                "trend_coords": None,
                "box_span": (bx_start, bx_end),
            }

    # ---- PATTERN B: Descending Trendline Breakout (Strict Organic Anti-Gap Guard) ----
    # 1. Breakout candle itself must NOT jump over the trendline via an overnight gap!
    if gap_pct <= MAX_TRENDLINE_GAP_PCT:
        recent = sub_df.tail(75).reset_index(drop=True)
        search_window = recent.iloc[:-10]
        peak_idx = int(search_window["High"].idxmax())
        peak_price = float(recent.loc[peak_idx, "High"])

        # 2. Ensure the pullback span wasn't distorted by a huge overnight cliff/gap
        span_df = recent.iloc[peak_idx:]
        if not has_hollow_gaps(span_df, max_single_gap_pct=4.5) and ((peak_price - curr["Close"]) / curr["Close"]) * 100 <= 25.0:
            mid_df = recent.iloc[peak_idx + 4:-2]
            if len(mid_df) >= 3:
                valid_slopes = []
                for idx, row in mid_df.iterrows():
                    s = (float(row["High"]) - peak_price) / (idx - peak_idx)
                    if s >= 0:
                        continue
                    closes_above = 0
                    for check_i in range(peak_idx + 1, len(recent) - 1):
                        line_val = peak_price + s * (check_i - peak_idx)
                        if float(recent.loc[check_i, "Close"]) > line_val * 1.006:
                            closes_above += 1
                    if closes_above == 0:
                        valid_slopes.append((s, int(idx)))

                if valid_slopes:
                    best_slope, _ = max(valid_slopes, key=lambda x: x[0])
                    curr_idx = len(recent) - 1
                    trend_res = peak_price + best_slope * (curr_idx - peak_idx)
                    prev_res = peak_price + best_slope * (curr_idx - 1 - peak_idx)
                    pct_above = ((curr["Close"] - trend_res) / trend_res) * 100

                    # 3. Stock must open BELOW or right on the trendline and push through organically intraday!
                    opened_below_or_at_line = float(curr["Open"]) <= trend_res * 1.003
                    if opened_below_or_at_line and prev["Close"] <= prev_res and 0.05 <= pct_above <= 4.5:
                        bars_count = curr_idx - peak_idx
                        support_lvl = float(recent.iloc[peak_idx:]["Low"].min())
                        stop_lvl = float(recent.iloc[-6:-1]["Low"].min())
                        if stop_lvl >= curr["Close"] * 0.985:
                            stop_lvl = support_lvl
                        risk = curr["Close"] - stop_lvl
                        if risk > 0:
                            target_lvl = max(peak_price, curr["Close"] + 2.2 * risk)
                            rr = (target_lvl - curr["Close"]) / risk

                            plot_df = sub_df.tail(140).reset_index(drop=True)
                            offset = len(plot_df) - len(recent)
                            trend_coords = [(peak_idx + offset, peak_price), (curr_idx + offset, trend_res)]

                            bonus = 8.0 if above_long_ma else 3.0
                            return {
                                "score": score_setup(curr, rs_vs_spy, rr, bonus=bonus),
                                "ticker": ticker,
                                "pattern_he": "פריצת קו מגמה יורד (אורגנית ללא גאפ)",
                                "pattern_en": "DESCENDING TRENDLINE",
                                "plot_df": plot_df,
                                "resistance": trend_res,
                                "support": support_lvl,
                                "stop": stop_lvl,
                                "target": target_lvl,
                                "mcap": mcap,
                                "rs_spy": rs_vs_spy,
                                "trend_note": trend_label,
                                "extra_label": "Trend Span",
                                "extra_val": f"{bars_count} bars  •  Gap {gap_pct:+.1f}%",
                                "trend_coords": trend_coords,
                                "box_span": None,
                            }

    # ---- PATTERN C: Institutional 20-Day High Pivot Breakout (High Conviction Flow) ----
    if curr["Rel_Vol"] >= 1.45 and above_ema50 and above_long_ma and rs_vs_spy >= 1.5:
        piv_df = sub_df.iloc[-21:-1]
        piv_high = float(piv_df["High"].max())
        piv_low = float(piv_df["Low"].min())
        pct_above = ((curr["Close"] - piv_high) / piv_high) * 100
        if prev["Close"] <= piv_high and 0.1 <= pct_above <= 5.0:
            stop_lvl = float(sub_df.iloc[-6:-1]["Low"].min())
            if stop_lvl >= curr["Close"] * 0.985:
                stop_lvl = piv_low
            risk = curr["Close"] - stop_lvl
            if risk > 0:
                target_lvl = curr["Close"] + 2.5 * risk
                rr = 2.5
                plot_df = sub_df.tail(140).reset_index(drop=True)
                return {
                    "score": score_setup(curr, rs_vs_spy, rr, bonus=6.0),
                    "ticker": ticker,
                    "pattern_he": "פריצת שיא 20 יום בעוצמה מוסדית",
                    "pattern_en": "20D MOMENTUM PIVOT",
                    "plot_df": plot_df,
                    "resistance": piv_high,
                    "support": piv_low,
                    "stop": stop_lvl,
                    "target": target_lvl,
                    "mcap": mcap,
                    "rs_spy": rs_vs_spy,
                    "trend_note": trend_label,
                    "extra_label": "20D Range",
                    "extra_val": f"{((piv_high - piv_low)/piv_low)*100:.1f}%  •  RS {rs_vs_spy:+.1f}%",
                    "trend_coords": None,
                    "box_span": None,
                }

    return None


def post_discord_json(payload):
    if not WEBHOOK_URL:
        raise RuntimeError("DISCORD_WEBHOOK_URL environment variable is empty or missing!")
    r = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    r.raise_for_status()


def send_alert(setup):
    if not WEBHOOK_URL:
        raise RuntimeError("DISCORD_WEBHOOK_URL environment variable is empty or missing!")

    ticker = setup["ticker"]
    plot_df = setup["plot_df"]
    resistance = setup["resistance"]
    support = setup["support"]
    stop = setup["stop"]
    target = setup["target"]
    mcap = setup["mcap"]

    curr = plot_df.iloc[-1]
    price = float(curr["Close"])
    pct_above = ((price - resistance) / resistance) * 100
    rel_vol = float(curr["Rel_Vol"])
    atr = float(curr["ATR_Pct"])
    rsi_val = float(curr["RSI"]) if pd.notna(curr["RSI"]) else 0.0

    stop_pct = ((stop - price) / price) * 100
    target_pct = ((target - price) / price) * 100
    rr = abs((target - price) / (price - stop)) if price != stop else 0
    atr_dot = "🟢" if atr < 3.0 else ("🟡" if atr < 5.5 else "🔴")

    generate_modern_chart(
        ticker, plot_df, setup["pattern_en"], resistance, support, stop, target,
        setup["trend_coords"], setup["box_span"]
    )

    table_lines = [
        "```",
        f"{setup['pattern_en']:<24} •  Score {setup['score']:.0f}",
        "──────────────────────────────────────",
        f"Price         ${price:.2f}",
        f"Market Cap    {format_mcap(mcap)}",
        f"Breakout Lvl  {resistance:.2f}   ▲ +{pct_above:.2f}%",
        f"Rel Volume    {rel_vol:.2f}x",
        f"RS vs SPY     {setup['rs_spy']:+.1f}% (20d)",
        f"ATR / RSI     {atr:.2f}% {atr_dot}  |  RSI {rsi_val:.0f}",
        f"{setup['extra_label']:<13} {setup['extra_val']}",
        f"Trend Filter  {setup['trend_note']}",
        f"Entry         {price:.2f}",
        f"Stop          {stop:.2f}   ({stop_pct:.1f}%)",
        f"Target        {target:.2f}   (+{target_pct:.1f}%)",
        f"R : R         {rr:.2f}",
        "```"
    ]
    table_text = NL.join(table_lines)

    tv_link = f"https://www.tradingview.com/chart/?symbol={ticker}"
    desc_lines = [
        f"**{ticker} — {setup['pattern_he']} מעל {resistance:.2f}**",
        table_text,
        f"[📊 פתח ב-TradingView]({tv_link})"
    ]

    payload = {
        "embeds": [
            {
                "title": f"🏆 {ticker} — {setup['pattern_he']} • Daily",
                "description": NL.join(desc_lines),
                "color": 2278750,
                "image": {"url": "attachment://chart.png"},
                "footer": {"text": f"Massive Pro Scanner • {curr['Date']} IL"}
            }
        ]
    }

    with open("chart.png", "rb") as f:
        files = {
            "payload_json": (None, json.dumps(payload)),
            "files": ("chart.png", f, "image/png")
        }
        r = requests.post(WEBHOOK_URL, files=files, timeout=20)
        r.raise_for_status()
        print(f"Pro Alert sent to Discord for {ticker} (Score: {setup['score']:.1f})!")
        time.sleep(2.5)


if __name__ == "__main__":
    mcaps_cache = load_market_caps()

    if not os.path.exists(DATA_FILE):
        df = bootstrap_history_fast(mcaps_cache)
    else:
        df = pd.read_parquet(DATA_FILE)
        df = update_daily_grouped(df, mcaps_cache)

    spy_20d_ret = get_spy_20d_return()

    setups = []
    scanned_tickers = 0
    latest_date = df["Date"].max() if not df.empty else "N/A"

    for ticker, sub in df.groupby("Ticker"):
        scanned_tickers += 1
        sub = calculate_indicators(sub)
        res = find_best_setup(ticker, sub, mcaps_cache, spy_20d_ret)
        if res is not None:
            setups.append(res)

    save_market_caps(mcaps_cache)

    setups.sort(key=lambda x: x["score"], reverse=True)
    top_setups = setups[:MAX_ALERTS_PER_DAY]
    now = datetime.now(TZ)

    summary_lines = [
        f"📅 {now:%d-%m-%Y %H:%M} IL | תאריך נתונים אחרון: `{latest_date}`",
        f"🔍 נסרקו: **{scanned_tickers}** מניות סחירות (`> $4B`) | נמצאו: **{len(setups)}** פריצות איכותיות",
        f"📈 תשואת SPY ב-20 יום: `{spy_20d_ret:+.1f}%`",
    ]
    if top_setups:
        ranked_str = ", ".join(f"{s['ticker']} ({s['score']:.0f})" for s in top_setups)
        summary_lines.append(f"🚀 נשלחים כעת **{len(top_setups)}** הגרפים המדורגים ראשונים: `{ranked_str}`")
    else:
        summary_lines.append("🛡️ לא נמצאו היום פריצות שעמדו בתנאי האיכות והנפח (שוק חלש / ללא פריצות נקיות).")

    post_discord_json({
        "embeds": [{
            "title": "🐍 Massive Pro Market Scanner — סיכום סריקה יומי",
            "description": NL.join(summary_lines),
            "color": 3447003,
            "footer": {"text": "Massive Pro Scanner • Heartbeat & Summary"},
        }]
    })

    for s in top_setups:
        send_alert(s)
