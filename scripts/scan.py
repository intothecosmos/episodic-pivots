"""scan.py — pull EP candidates from the TradingView scanner and the market regime.

Modes
  premarket : premarket_change >= GAP_MIN and premarket_volume >= PM_VOL_X * ADV30
  regular   : gap (open vs prior close) or change >= GAP_MIN and relative volume >= RVOL_MIN
              (used after 09:30 and for evening dry runs)

Output: list of dict rows with the scanner fields we need, plus a regime dict.
CLI: python scan.py [premarket|regular] [--limit N] → prints JSON.
"""
from __future__ import annotations

import json
import sys

try:
    from tradingview_screener import Query, col
except ImportError:  # package withdrawn from PyPI 2026-12-02 → scanner_frame() posts to the scanner directly
    Query = col = None

import requests

from common import CHROME_UA, now_et
from data_sources import history

GAP_MIN = 8.0          # % — rubric v2 screen
PM_VOL_X = 0.5         # premarket volume ≥ 0.5 × ADV30
RVOL_MIN = 3.0         # regular-session fallback
CAP_MIN = 100e6
PRICE_MIN = 0.5
EXCHANGES = ["NASDAQ", "NYSE", "AMEX"]

COLUMNS = [
    "name", "description", "exchange", "type", "subtype", "sector", "industry",
    "close", "open", "high", "low", "volume", "change", "gap", "change_from_open",
    "premarket_change", "premarket_volume", "premarket_close", "premarket_high", "premarket_low",
    "relative_volume_10d_calc", "relative_volume_intraday|5",
    "average_volume_10d_calc", "average_volume_30d_calc", "average_volume_90d_calc",
    "market_cap_basic", "float_shares_outstanding_current", "total_shares_outstanding",
    "price_52_week_high", "price_52_week_low", "High.All", "High.6M", "High.3M",
    "SMA10", "SMA20", "SMA50", "SMA200", "ATR", "ADR", "Volatility.D",
    "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.Y",
    "earnings_release_date", "earnings_release_next_date",
    "eps_surprise_percent_fq", "revenue_surprise_percent_fq",
    "earnings_per_share_diluted_yoy_growth_fq", "total_revenue_yoy_growth_fq",
    "Value.Traded", "beta_1_year",
]


SCANNER_URL = "https://scanner.tradingview.com/america/scan"
_OPS = {">=": "egreater", "<=": "eless", ">": "greater", "<": "less", "==": "equal", "in": "in_range"}


def _base_conds():
    """The screener universe as plain (field, op, value) triples — package-independent."""
    return [("market_cap_basic", ">=", CAP_MIN),
            ("close", ">=", PRICE_MIN),
            ("exchange", "in", EXCHANGES),
            ("type", "==", "stock"),
            ("subtype", "in", ["common", "foreign-issuer"])]


def _pkg_cond(c):
    f, op, v = c
    return {">=": lambda: col(f) >= v, "<=": lambda: col(f) <= v, ">": lambda: col(f) > v,
            "<": lambda: col(f) < v, "==": lambda: col(f) == v, "in": lambda: col(f).isin(v)}[op]()


def scanner_frame(select: list[str], conds: list[tuple], order: str | None = None, ascending: bool = False,
                  limit: int = 8000):
    """Run one scanner query → DataFrame with a leading `ticker` column (EXCHANGE:SYM) then `select`.
    Uses `tradingview_screener` when installed; otherwise posts the identical JSON to the scanner
    (same endpoint, keyless, same 15-min-delayed snapshot). Returns None on failure."""
    import pandas as pd
    if Query is not None:
        # NB: Query.where() REPLACES the filter list on each call — pass all conditions at once.
        q = Query().select(*select).where(*[_pkg_cond(c) for c in conds]).set_markets("america").limit(limit)
        if order:
            q = q.order_by(order, ascending=ascending)
        n, df = q.get_scanner_data()
        return df
    body = {"columns": select, "markets": ["america"], "range": [0, limit], "options": {"lang": "en"},
            "filter": [{"left": f, "operation": _OPS[op], "right": v} for f, op, v in conds]}
    if order:
        body["sort"] = {"sortBy": order, "sortOrder": "asc" if ascending else "desc"}
    try:
        r = requests.post(SCANNER_URL, json=body, timeout=30, headers={"User-Agent": CHROME_UA, "Accept": "application/json"})
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    rows = [[d["s"]] + d["d"] for d in r.json().get("data", [])]
    return pd.DataFrame(rows, columns=["ticker"] + select)


def scan(mode: str = "premarket", limit: int = 60) -> list[dict]:
    if mode == "premarket":
        conds = _base_conds() + [("premarket_change", ">=", GAP_MIN), ("premarket_volume", ">=", 50_000)]
        order = "premarket_change"
    else:
        conds = _base_conds() + [("change", ">=", GAP_MIN), ("relative_volume_10d_calc", ">=", RVOL_MIN)]
        order = "change"
    df = scanner_frame(COLUMNS, conds, order=order, ascending=False, limit=limit)
    if df is None:
        return []
    rows = []
    for _, r in df.iterrows():
        d = {k: (None if (v is None or (isinstance(v, float) and v != v)) else v)
             for k, v in r.to_dict().items()}
        d["symbol"] = d.get("ticker")  # "NASDAQ:XYZ" from the package (read BEFORE overwriting)
        d["ticker"] = d.get("name")
        if mode == "premarket":
            adv = d.get("average_volume_30d_calc") or 0
            pmv = d.get("premarket_volume") or 0
            d["pm_vol_x_adv"] = round(pmv / adv, 2) if adv else None
            if adv and pmv < PM_VOL_X * adv:
                d["screen_note"] = f"premarket volume {d['pm_vol_x_adv']}x ADV < {PM_VOL_X}x"
        d["scan_mode"] = mode
        d["snapshot_et"] = now_et().strftime("%Y-%m-%d %H:%M")
        rows.append(d)
    return rows


def gate0_rule(c: list[float]) -> dict | None:
    """Rubric Gate 0 on a list of closes (oldest→newest, last = the session being judged):
    SMA10 > SMA20 and both rising vs 3 sessions ago → green, else red. None if < 25 closes.
    The single definition of the rule — regime() (morning brief) and market.py (market.csv) both use it."""
    if len(c) < 25:
        return None
    sma = lambda n, off=0: sum(c[len(c) - n - off:len(c) - off]) / n
    s10, s20, s10p, s20p = sma(10), sma(20), sma(10, 3), sma(20, 3)
    green = s10 > s20 and s10 > s10p and s20 > s20p
    return {"state": "green" if green else "red", "close": c[-1], "sma10": round(s10, 2),
            "sma20": round(s20, 2), "sma10_rising": s10 > s10p, "sma20_rising": s20 > s20p}


def regime(asof=None) -> dict:
    """Gate 0: QQQ 10-day SMA > 20-day SMA, both rising (vs 3 sessions ago). Also SPY.
    Uses completed sessions only: a bar dated `asof` counts only after 16:00 ET."""
    now = now_et()
    asof_iso = (asof or now.date()).isoformat()
    out = {}
    for t in ("QQQ", "SPY"):
        h = history(t)
        if not h:
            out[t] = {"state": "unknown"}
            continue
        rows = [r for r in h["rows"] if r["d"] < asof_iso or (r["d"] == asof_iso and now.hour >= 16)]
        g = gate0_rule([r["c"] for r in rows])
        if not g:
            out[t] = {"state": "unknown"}
            continue
        out[t] = dict(g, asof=rows[-1]["d"])
    q = out.get("QQQ", {})
    out["gate0"] = q.get("state", "unknown")
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "premarket"
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 60
    print(json.dumps({"regime": regime(), "rows": scan(mode, limit)}, indent=1, default=str))
