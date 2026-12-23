"""Download REAL historical OHLC(V) data from Yahoo Finance into QuantLab-ready CSV files.

Usage (from backend/):   python scripts/download_market_data.py [--out ../data/market_data]
Requires:                pip install yfinance        (see requirements-tools.txt)

Principles
* Prices are written as the provider returned them, rounded only to the instrument's real quote precision
  (this removes float32 representation noise such as 1.0679197311401367) and with timestamps converted to UTC.
  Rows with a missing price are dropped (never filled); nothing is invented.
* Yahoo has no volume for FX, so FX files have no volume column (QuantLab treats it as optional).
* Every file is validated with QuantLab's own upload validator and recorded in MANIFEST.json together
  with its source, fetch time and validation outcome.

Data limits of the free Yahoo endpoint (not QuantLab limits):
  15m -> last ~60 days | 1h -> last ~730 days | 1d -> full history
Gold is COMEX futures (GC=F, continuous front month: roll gaps, daily maintenance break) - NOT spot XAUUSD.
Personal / research use only; check Yahoo's terms before any commercial use. For broker-accurate data
(spreads, your broker's session times) export bars from MetaTrader 5 instead.
"""

import argparse
import json
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make `app` importable

warnings.filterwarnings("ignore")

# name -> (Yahoo symbol, description)
UNIVERSE = {
    "GOLD-GCF": ("GC=F", "COMEX Gold futures, continuous front month (USD/oz) - not spot XAUUSD"),
    "EURUSD": ("EURUSD=X", "Euro / US Dollar"),
    "GBPUSD": ("GBPUSD=X", "British Pound / US Dollar"),
    "USDJPY": ("USDJPY=X", "US Dollar / Japanese Yen"),
    "AUDUSD": ("AUDUSD=X", "Australian Dollar / US Dollar"),
    "USDCAD": ("USDCAD=X", "US Dollar / Canadian Dollar"),
    "USDCHF": ("USDCHF=X", "US Dollar / Swiss Franc"),
    "NZDUSD": ("NZDUSD=X", "New Zealand Dollar / US Dollar"),
    "EURGBP": ("EURGBP=X", "Euro / British Pound"),
    "EURJPY": ("EURJPY=X", "Euro / Japanese Yen"),
    "GBPJPY": ("GBPJPY=X", "British Pound / Japanese Yen"),
}

# QuantLab timeframe -> (yfinance interval, history period the provider allows)
TIMEFRAMES = {
    "1d": ("1d", "max"),
    "1h": ("1h", "730d"),
    "15m": ("15m", "60d"),
}


def fetch(symbol: str, interval: str, period: str, retries: int = 3) -> pd.DataFrame:
    import yfinance as yf

    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            df = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=False)
            if df is not None and not df.empty:
                return df
            last_err = RuntimeError("provider returned no data")
        except Exception as exc:  # network / rate limit
            last_err = exc
        time.sleep(2 * attempt)
    raise RuntimeError(f"{symbol} {interval}: {last_err}")


def quote_decimals(name: str) -> int:
    """Typical quote precision: JPY pairs 3 dp, other FX 5 dp, gold futures 2 dp."""
    if name.startswith("GOLD"):
        return 2
    return 3 if "JPY" in name else 5


def to_quantlab_frame(raw: pd.DataFrame, keep_volume: bool, decimals: int) -> tuple[pd.DataFrame, int]:
    """Convert provider output to QuantLab columns (UTC timestamps). Returns (frame, dropped_rows).

    Yahoo returns float32-derived values (e.g. 1.0679197311401367). Prices are rounded to the instrument's
    real quote precision to strip that representation noise; rounding is monotonic, so it can never reorder
    a candle's open/high/low/close.
    """
    idx = pd.DatetimeIndex(raw.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    out = pd.DataFrame(
        {
            "timestamp": idx,
            "open": raw["Open"].to_numpy(dtype=float).round(decimals),
            "high": raw["High"].to_numpy(dtype=float).round(decimals),
            "low": raw["Low"].to_numpy(dtype=float).round(decimals),
            "close": raw["Close"].to_numpy(dtype=float).round(decimals),
        }
    )
    if keep_volume:
        out["volume"] = raw["Volume"].to_numpy(dtype=float)
    before = len(out)
    out = out.dropna(subset=["open", "high", "low", "close"])  # never fill missing prices
    out = out.sort_values("timestamp").reset_index(drop=True)
    return out, before - len(out)


def repair_ohlc_envelope(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Widen high/low just enough to contain the candle's own open and close. Returns (frame, rows_changed).

    Open/close are kept as provided. A candle's high can never be below its open/close (nor its low above),
    so a violation means the high/low are the wrong figures; this restores the invariant without inventing
    any new price outside the range the candle itself already reports.
    """
    out = df.copy()
    hi = out[["open", "high", "low", "close"]].max(axis=1)
    lo = out[["open", "high", "low", "close"]].min(axis=1)
    changed = int(((hi != out["high"]) | (lo != out["low"])).sum())
    out["high"], out["low"] = hi, lo
    return out, changed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "data" / "market_data"))
    ap.add_argument("--only", nargs="*", help="Restrict to these names, e.g. --only EURUSD GOLD-GCF")
    ap.add_argument("--timeframes", nargs="*", default=list(TIMEFRAMES), choices=list(TIMEFRAMES))
    ap.add_argument(
        "--repair-ohlc", action="store_true",
        help="For files the validator rejects for OHLC inconsistencies, ALSO write a separate *_repaired.csv in which "
             "high/low are widened to include the candle's own open/close (raw file is left untouched; the number of "
             "modified rows is recorded in MANIFEST.json).",
    )
    args = ap.parse_args()

    from app.services.market_data import validate_ohlcv_data  # QuantLab's own upload validator

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    names = [n for n in UNIVERSE if not args.only or n in args.only]

    for name in names:
        symbol, desc = UNIVERSE[name]
        for tf in args.timeframes:
            interval, period = TIMEFRAMES[tf]
            entry = {"name": name, "provider": "Yahoo Finance (yfinance)", "symbol": symbol,
                     "description": desc, "timeframe": tf, "requested_period": period}
            try:
                raw = fetch(symbol, interval, period)
                has_volume = bool((raw["Volume"] > 0).any())
                df, dropped = to_quantlab_frame(raw, keep_volume=has_volume, decimals=quote_decimals(name))
                path = out_dir / f"{name}_{tf}.csv"
                csv_df = df.copy()
                csv_df["timestamp"] = csv_df["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                csv_df.to_csv(path, index=False)

                # Validate exactly as the Market Data upload would
                _, status, report, cleaned = validate_ohlcv_data(pd.read_csv(path))
                entry.update(
                    file=path.name, rows=int(len(df)), rows_dropped_missing_price=int(dropped),
                    start=df["timestamp"].min().isoformat(), end=df["timestamp"].max().isoformat(),
                    has_volume=has_volume, validation_status=status.value,
                    validation_issues=[f"{i['code']}: {i['message']}" for i in report["issues"]],
                    fetched_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                )
                print(f"OK   {path.name:22} {len(df):7,} rows  {df['timestamp'].min():%Y-%m-%d} -> "
                      f"{df['timestamp'].max():%Y-%m-%d}  validation={status.value}")

                if args.repair_ohlc and status.value == "invalid":
                    rep, modified = repair_ohlc_envelope(df)
                    rpath = out_dir / f"{name}_{tf}_repaired.csv"
                    rcsv = rep.copy()
                    rcsv["timestamp"] = rcsv["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                    rcsv.to_csv(rpath, index=False)
                    _, rstatus, rreport, _ = validate_ohlcv_data(pd.read_csv(rpath))
                    manifest.append({
                        **entry, "file": rpath.name, "rows": int(len(rep)), "repaired_from": path.name,
                        "rows_modified_high_low_widened": int(modified),
                        "start": rep["timestamp"].min().isoformat(), "end": rep["timestamp"].max().isoformat(),
                        "validation_status": rstatus.value,
                        "validation_issues": [f"{i['code']}: {i['message']}" for i in rreport["issues"]],
                    })
                    print(f"OK   {rpath.name:22} {len(rep):7,} rows  repaired {modified} candle(s) "
                          f"({modified / len(rep):.2%})  validation={rstatus.value}")
            except Exception as exc:
                entry.update(error=str(exc))
                print(f"FAIL {name}_{tf}: {exc}")
            manifest.append(entry)
            time.sleep(0.5)  # be polite to the provider

    # Merge with any existing manifest so partial runs don't erase earlier entries
    manifest_path = out_dir / "MANIFEST.json"
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
        except ValueError:
            old = []
        new_files = {m.get("file") or f"{m['name']}_{m['timeframe']}.csv" for m in manifest}
        manifest = [m for m in old if m.get("file") not in new_files] + manifest
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ok = sum(1 for m in manifest if "error" not in m)
    print(f"\n{ok}/{len(manifest)} files recorded in {manifest_path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
