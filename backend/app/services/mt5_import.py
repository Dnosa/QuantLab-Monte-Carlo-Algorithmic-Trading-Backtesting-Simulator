"""Import MetaTrader 5 Strategy Tester / Trade History reports and generic trade CSV/Excel files.

Supported inputs:
1. MetaTrader 5 Strategy Tester Report (``.xlsx`` or ``.html``/``.htm``, UTF-16 or UTF-8):
   Parses metadata (Expert name, Symbol, Initial Deposit) and reconstructs closed round-trip
   trades from the ``Deals`` section (matching ``in``, ``out``, ``out by``, and ``in/out`` deals
   per symbol in FIFO order, including partial closes, commissions, fees, and swaps).
2. MetaTrader 5 Account Trade History Report (``.xlsx`` or ``.html``/``.htm``):
   Parses closed trades directly from the ``Positions`` section (falling back to ``Deals``),
   extracting initial deposit from ``balance`` deals when ``initial_capital`` is not supplied.
3. Flat closed-trade CSV / Excel tables (``.csv``, ``.txt``, ``.xlsx``):
   Maps standard trade log headers (``entry_time``/``open_time``/``time``, ``exit_time``/``close_time``,
   ``type``/``direction``, ``volume``/``lots``, ``entry_price``, ``exit_price``, ``profit``/``pnl``,
   optional ``commission`` and ``swap``).

Modelling & data integrity rules:
* No trades or prices are ever fabricated. Non-trade rows (``balance``, ``credit``, cancelled
  pending orders) are never counted as trades.
* Closed trades are ordered by ``(exit_time, entry_time)`` (realised settlement order) so
  multi-position / layer EAs work seamlessly in Monte Carlo and the Prop Firm Simulator.
* Equity curve is constructed from actual realised trade P&L resampled to daily UTC marks
  (``timeframe="1d"``) so annualised Sharpe, Sortino, CAGR, and VaR reflect calendar-day returns,
  while ``max_drawdown`` takes the worse of daily and trade-by-trade realised drawdown.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import openpyxl
import pandas as pd

from app.engine.backtest import TradeRecord
from app.engine.metrics import compute_metrics, max_drawdown

MT5_IMPORT_ASSUMPTIONS = [
    "Trades were imported directly from an external trade report (e.g. MetaTrader 5 Strategy Tester or Account History), not simulated bar-by-bar in QuantLab.",
    "Net P&L per trade includes realised gross profit, commission/fees, and swap reported in the file.",
    "Each trade's percentage return is net P&L divided by realised account balance immediately prior to closing.",
    "Equity curve is marked to realised UTC end-of-day balance (1d) for calendar-accurate CAGR, Sharpe, Sortino, and VaR; max drawdown captures intra-day trade-by-trade realised troughs as well.",
    "Intra-trade floating (unrealised) drawdown between entry and exit is not present in trade-only exports.",
]


class MT5ImportError(ValueError):
    """Raised when an uploaded MT5 report or trade log cannot be parsed or validated."""


@dataclass
class ParsedMT5Report:
    strategy_label: str
    symbol: Optional[str]
    source_format: str
    initial_capital: float
    trades: List[TradeRecord]
    equity: pd.Series
    metrics: Dict[str, Any]
    warnings: List[str]


class _HTMLTableRowsParser(HTMLParser):
    """Lightweight stdlib HTML table row extractor (handles MT5 UTF-16/UTF-8 HTML reports)."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: List[List[str]] = []
        self._in_row = False
        self._in_cell = False
        self._cur_row: List[str] = []
        self._cur_cell: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t == "tr":
            self._in_row = True
            self._cur_row = []
        elif t in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cur_cell = []
            # Preserve empty column alignment when MT5 uses colspan only for section banners;
            # data rows use individual <td> cells.

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            text = " ".join("".join(self._cur_cell).replace("\xa0", " ").split())
            self._cur_row.append(text)
            self._in_cell = False
        elif t == "tr" and self._in_row:
            if any(c != "" for c in self._cur_row):
                self.rows.append(self._cur_row)
            self._in_row = False


def _decode_text_bytes(raw: bytes) -> str:
    """Decode UTF-16 (MT5 default HTML/CSV export), UTF-8-SIG, or CP1252 text bytes."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    # Heuristic for BOM-less UTF-16LE
    if len(raw) >= 4 and raw[1] == 0 and raw[3] == 0:
        return raw.decode("utf-16-le", errors="replace")
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _norm_header(val: Any) -> str:
    s = str(val or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def _parse_num(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if np.isfinite(f) else None
    s = str(val).strip()
    if not s:
        return None
    # MT5 formats thousands with spaces: "10 000.00" or "-1 234.56 USD"
    s = s.replace("\xa0", " ").replace("\u202f", " ")
    s = re.sub(r"[A-Za-z$€£¥%]+", "", s).strip()
    # Handle space thousands separators
    s = s.replace(" ", "")
    # If comma used as decimal separator with no dot (e.g. "123,45")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        f = float(s)
        return f if np.isfinite(f) else None
    except ValueError:
        return None


def _parse_ts(val: Any) -> Optional[pd.Timestamp]:
    if val is None:
        return None
    if isinstance(val, pd.Timestamp):
        return val.tz_localize("UTC") if val.tzinfo is None else val.tz_convert("UTC")
    s = str(val).strip()
    if not s:
        return None
    # MT5 uses "2024.05.14 09:30:00" or "2024.05.14 09:30"
    s_norm = re.sub(r"^(\d{4})\.(\d{2})\.(\d{2})", r"\1-\2-\3", s)
    try:
        ts = pd.Timestamp(s_norm)
        if pd.isna(ts):
            return None
        return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    except Exception:
        return None


def _parse_volume(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if f > 0 and np.isfinite(f) else None
    s = str(val).strip()
    # MT5 Orders/Positions sometimes show "0.10 / 0.10" -> take first filled number
    if "/" in s:
        s = s.split("/")[0].strip()
    f = _parse_num(s)
    return f if (f is not None and f > 0) else None


def _rows_from_xlsx(raw: bytes) -> List[List[Any]]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    except Exception as exc:
        raise MT5ImportError(f"Could not read Excel workbook: {exc}") from exc
    ws = wb.active
    rows: List[List[Any]] = []
    for row in ws.iter_rows(values_only=True):
        vals = [v if v is not None else "" for v in row]
        if any(str(v).strip() != "" for v in vals):
            rows.append(list(vals))
    wb.close()
    return rows


def _rows_from_csv(raw: bytes) -> List[List[str]]:
    text = _decode_text_bytes(raw)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    sample = "\n".join(lines[:10])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delim = dialect.delimiter
    except csv.Error:
        delim = "\t" if "\t" in lines[0] else (";" if lines[0].count(";") > lines[0].count(",") else ",")
    reader = csv.reader(lines, delimiter=delim)
    return [row for row in reader if any(c.strip() for c in row)]


def _extract_metadata(rows: Sequence[Sequence[Any]]) -> Dict[str, Any]:
    """Scan top key-value rows of an MT5 report for Expert, Symbol, and Initial Deposit."""
    meta: Dict[str, Any] = {"expert": None, "symbol": None, "initial_deposit": None}
    for row in rows[:45]:
        cells = [str(c).strip() for c in row if str(c).strip() != ""]
        for idx, cell in enumerate(cells[:-1]):
            key = cell.rstrip(":").strip().lower()
            val = cells[idx + 1]
            if key in ("expert", "strategy") and not meta["expert"]:
                meta["expert"] = val
            elif key == "symbol" and not meta["symbol"]:
                meta["symbol"] = val.split()[0]
            elif key in ("initial deposit", "deposit") and meta["initial_deposit"] is None:
                num = _parse_num(val)
                if num is not None and num > 0:
                    meta["initial_deposit"] = num
    return meta


_SECTION_STOP_WORDS = {
    "orders",
    "deals",
    "positions",
    "working_orders",
    "summary",
    "results",
    "exposure",
}


def _is_positions_header(norm: List[str]) -> bool:
    return (
        norm.count("time") >= 2
        and norm.count("price") >= 2
        and "type" in norm
        and "profit" in norm
        and ("position" in norm or "ticket" in norm or "symbol" in norm)
    )


def _is_deals_header(norm: List[str]) -> bool:
    return (
        "deal" in norm
        and "time" in norm
        and "type" in norm
        and "profit" in norm
        and ("direction" in norm or "volume" in norm)
    )


def _parse_mt5_positions_section(rows: Sequence[Sequence[Any]], header_idx: int) -> Tuple[List[TradeRecord], Optional[str]]:
    hdr = [_norm_header(c) for c in rows[header_idx]]
    time_cols = [i for i, h in enumerate(hdr) if h == "time"]
    price_cols = [i for i, h in enumerate(hdr) if h == "price"]
    type_col = hdr.index("type")
    profit_col = hdr.index("profit")
    vol_col = hdr.index("volume") if "volume" in hdr else None
    comm_col = hdr.index("commission") if "commission" in hdr else None
    swap_col = hdr.index("swap") if "swap" in hdr else None
    fee_col = hdr.index("fee") if "fee" in hdr else None
    sym_col = hdr.index("symbol") if "symbol" in hdr else None

    trades: List[TradeRecord] = []
    first_symbol: Optional[str] = None

    for row in rows[header_idx + 1 :]:
        non_empty = [_norm_header(c) for c in row if str(c).strip() != ""]
        if not non_empty:
            continue
        if len(non_empty) == 1 and non_empty[0] in _SECTION_STOP_WORDS:
            break
        if _is_deals_header([_norm_header(c) for c in row]):
            break

        def cell(col: Optional[int]) -> Any:
            return row[col] if (col is not None and col < len(row)) else None

        side_raw = str(cell(type_col) or "").strip().lower()
        if side_raw not in ("buy", "sell", "long", "short"):
            continue

        t_open = _parse_ts(cell(time_cols[0]))
        t_close = _parse_ts(cell(time_cols[1]))
        p_open = _parse_num(cell(price_cols[0]))
        p_close = _parse_num(cell(price_cols[1]))
        gross = _parse_num(cell(profit_col))
        if t_open is None or t_close is None or gross is None:
            continue

        vol = _parse_volume(cell(vol_col)) or 1.0
        comm = _parse_num(cell(comm_col)) or 0.0
        swap = _parse_num(cell(swap_col)) or 0.0
        fee = _parse_num(cell(fee_col)) or 0.0
        comm_cost = abs(comm) + abs(fee)
        net = gross - comm_cost + swap
        direction = 1 if side_raw in ("buy", "long") else -1

        if first_symbol is None and sym_col is not None:
            sym_val = str(cell(sym_col) or "").strip()
            if sym_val:
                first_symbol = sym_val

        trades.append(
            TradeRecord(
                direction=direction,
                entry_time=t_open,
                exit_time=max(t_close, t_open),
                entry_price=p_open if p_open is not None else 0.0,
                exit_price=p_close if p_close is not None else 0.0,
                quantity=vol,
                gross_pnl=gross,
                commission=comm_cost,
                slippage_cost=0.0,
                pnl=net,
                return_pct=0.0,  # populated after sorting by settlement order
                exit_reason="mt5_import",
            )
        )
    return trades, first_symbol


def _parse_mt5_deals_section(
    rows: Sequence[Sequence[Any]], header_idx: int
) -> Tuple[List[TradeRecord], Optional[float], Optional[str]]:
    hdr = [_norm_header(c) for c in rows[header_idx]]
    time_col = hdr.index("time")
    type_col = hdr.index("type")
    profit_col = hdr.index("profit")
    dir_col = hdr.index("direction") if "direction" in hdr else None
    vol_col = hdr.index("volume") if "volume" in hdr else None
    price_col = hdr.index("price") if "price" in hdr else None
    comm_col = hdr.index("commission") if "commission" in hdr else None
    swap_col = hdr.index("swap") if "swap" in hdr else None
    fee_col = hdr.index("fee") if "fee" in hdr else None
    bal_col = hdr.index("balance") if "balance" in hdr else None
    sym_col = hdr.index("symbol") if "symbol" in hdr else None

    # Per-symbol FIFO open lots: symbol -> {1: [[vol, ts, price, comm_cost]], -1: [...]}
    open_books: Dict[str, Dict[int, List[List[Any]]]] = {}
    trades: List[TradeRecord] = []
    initial_deposit: Optional[float] = None
    first_symbol: Optional[str] = None

    def pop_open(sym: str, pos_dir: int, close_vol: float, fallback_ts: pd.Timestamp, fallback_px: float) -> Tuple[pd.Timestamp, float, float]:
        book = open_books.setdefault(sym, {1: [], -1: []})[pos_dir]
        if not book:
            return fallback_ts, fallback_px, 0.0
        rem = close_vol
        matched_vol = 0.0
        weighted_px = 0.0
        entry_comm = 0.0
        earliest_ts: Optional[pd.Timestamp] = None
        while book and rem > 1e-9:
            lot_vol, lot_ts, lot_px, lot_comm = book[0]
            take = min(lot_vol, rem)
            frac = take / lot_vol if lot_vol > 0 else 1.0
            if earliest_ts is None:
                earliest_ts = lot_ts
            weighted_px += take * lot_px
            entry_comm += lot_comm * frac
            matched_vol += take
            rem -= take
            if lot_vol - take <= 1e-9:
                book.pop(0)
            else:
                book[0][0] = lot_vol - take
                book[0][3] = lot_comm * (1.0 - frac)
        avg_px = (weighted_px / matched_vol) if matched_vol > 0 else fallback_px
        return earliest_ts or fallback_ts, avg_px, entry_comm

    for row in rows[header_idx + 1 :]:
        non_empty = [_norm_header(c) for c in row if str(c).strip() != ""]
        if not non_empty:
            continue
        if len(non_empty) == 1 and non_empty[0] in _SECTION_STOP_WORDS:
            break

        def cell(col: Optional[int]) -> Any:
            return row[col] if (col is not None and col < len(row)) else None

        ts = _parse_ts(cell(time_col))
        if ts is None:
            continue

        deal_type = str(cell(type_col) or "").strip().lower()
        gross = _parse_num(cell(profit_col))
        bal = _parse_num(cell(bal_col))

        if deal_type in ("balance", "deposit"):
            if initial_deposit is None:
                cand = bal if (bal is not None and bal > 0) else gross
                if cand is not None and cand > 0:
                    initial_deposit = cand
            continue

        if deal_type not in ("buy", "sell", "long", "short"):
            continue

        sym = str(cell(sym_col) or "DEFAULT").strip() or "DEFAULT"
        if first_symbol is None and sym != "DEFAULT":
            first_symbol = sym

        vol = _parse_volume(cell(vol_col)) or 1.0
        px = _parse_num(cell(price_col)) or 0.0
        comm = _parse_num(cell(comm_col)) or 0.0
        swap = _parse_num(cell(swap_col)) or 0.0
        fee = _parse_num(cell(fee_col)) or 0.0
        comm_cost = abs(comm) + abs(fee)
        direction_str = str(cell(dir_col) or "").strip().lower()
        deal_side = 1 if deal_type in ("buy", "long") else -1

        book = open_books.setdefault(sym, {1: [], -1: []})

        if direction_str == "in":
            book[deal_side].append([vol, ts, px, comm_cost])
        elif direction_str in ("out", "out by"):
            # Closing an existing opposite-side position: sell+out closes long (1), buy+out closes short (-1)
            closed_dir = -deal_side
            e_ts, e_px, e_comm = pop_open(sym, closed_dir, vol, ts, px)
            g = gross if gross is not None else 0.0
            total_comm = e_comm + comm_cost
            net = g - total_comm + swap
            trades.append(
                TradeRecord(
                    direction=closed_dir,
                    entry_time=min(e_ts, ts),
                    exit_time=ts,
                    entry_price=e_px,
                    exit_price=px,
                    quantity=vol,
                    gross_pnl=g,
                    commission=total_comm,
                    slippage_cost=0.0,
                    pnl=net,
                    return_pct=0.0,
                    exit_reason="mt5_import",
                )
            )
        elif direction_str in ("in/out", "inout"):
            # Netting reversal: closes open opposite volume first, opens remainder in deal_side
            closed_dir = -deal_side
            avail_opp = sum(item[0] for item in book[closed_dir])
            close_vol = min(vol, avail_opp) if avail_opp > 0 else vol
            open_rem = max(vol - close_vol, 0.0)
            close_frac = (close_vol / vol) if vol > 0 else 1.0
            e_ts, e_px, e_comm = pop_open(sym, closed_dir, close_vol, ts, px)
            g = gross if gross is not None else 0.0
            exit_comm_part = comm_cost * close_frac
            total_comm = e_comm + exit_comm_part
            net = g - total_comm + swap
            trades.append(
                TradeRecord(
                    direction=closed_dir,
                    entry_time=min(e_ts, ts),
                    exit_time=ts,
                    entry_price=e_px,
                    exit_price=px,
                    quantity=close_vol,
                    gross_pnl=g,
                    commission=total_comm,
                    slippage_cost=0.0,
                    pnl=net,
                    return_pct=0.0,
                    exit_reason="mt5_import",
                )
            )
            if open_rem > 1e-9:
                book[deal_side].append([open_rem, ts, px, comm_cost * (1.0 - close_frac)])
        else:
            # Flat deal row without direction column
            if gross is None:
                continue
            net = gross - comm_cost + swap
            trades.append(
                TradeRecord(
                    direction=deal_side,
                    entry_time=ts,
                    exit_time=ts,
                    entry_price=px,
                    exit_price=px,
                    quantity=vol,
                    gross_pnl=gross,
                    commission=comm_cost,
                    slippage_cost=0.0,
                    pnl=net,
                    return_pct=0.0,
                    exit_reason="mt5_import",
                )
            )

    return trades, initial_deposit, first_symbol


_OPEN_TIME_ALIASES = {"entry_time", "open_time", "opentime", "time_open", "entry_date", "open_date"}
_CLOSE_TIME_ALIASES = {"exit_time", "close_time", "closetime", "time_close", "exit_date", "close_date"}
_ANY_TIME_ALIASES = {"time", "timestamp", "date", "datetime"}
_TYPE_ALIASES = {"direction", "type", "side", "action", "order_type", "cmd"}
_VOL_ALIASES = {"volume", "lots", "lot", "quantity", "qty", "size"}
_OPEN_PX_ALIASES = {"entry_price", "open_price", "openprice", "price_open", "entry_px"}
_CLOSE_PX_ALIASES = {"exit_price", "close_price", "closeprice", "price_close", "exit_px"}
_ANY_PX_ALIASES = {"price", "fill_price"}
_NET_PNL_ALIASES = {"pnl", "net_pnl", "net_profit", "netprofit", "pl", "p_l"}
_GROSS_PROFIT_ALIASES = {"profit", "gross_pnl", "gross_profit"}
_COMM_ALIASES = {"commission", "comm", "fee", "fees"}
_SWAP_ALIASES = {"swap", "financing", "rollover"}
_SYM_ALIASES = {"symbol", "instrument", "pair", "ticker", "asset"}


def _find_col(hdr: Sequence[str], aliases: set[str]) -> Optional[int]:
    for idx, name in enumerate(hdr):
        if name in aliases:
            return idx
    return None


def _parse_flat_trade_table(rows: Sequence[Sequence[Any]]) -> Tuple[List[TradeRecord], Optional[str]]:
    """Parse a generic flat CSV/Excel table of closed trades."""
    header_idx: Optional[int] = None
    for idx, row in enumerate(rows[:25]):
        norm = [_norm_header(c) for c in row]
        has_pnl = any(h in (_NET_PNL_ALIASES | _GROSS_PROFIT_ALIASES) for h in norm)
        has_time = any(h in (_OPEN_TIME_ALIASES | _CLOSE_TIME_ALIASES | _ANY_TIME_ALIASES) for h in norm)
        if has_pnl and has_time:
            header_idx = idx
            break

    if header_idx is None:
        raise MT5ImportError(
            "Could not locate MT5 'Deals'/'Positions' section or a closed-trade table with timestamp and profit/pnl columns."
        )

    hdr = [_norm_header(c) for c in rows[header_idx]]
    # Handle duplicate 'time' / 'price' columns like MT5 CSV exports
    time_indices = [i for i, h in enumerate(hdr) if h == "time"]
    price_indices = [i for i, h in enumerate(hdr) if h == "price"]

    open_t_col = _find_col(hdr, _OPEN_TIME_ALIASES)
    close_t_col = _find_col(hdr, _CLOSE_TIME_ALIASES)
    if open_t_col is None and close_t_col is None:
        if len(time_indices) >= 2:
            open_t_col, close_t_col = time_indices[0], time_indices[1]
        else:
            any_t = _find_col(hdr, _ANY_TIME_ALIASES)
            open_t_col = close_t_col = any_t
    elif open_t_col is None:
        open_t_col = close_t_col
    elif close_t_col is None:
        close_t_col = open_t_col

    open_px_col = _find_col(hdr, _OPEN_PX_ALIASES)
    close_px_col = _find_col(hdr, _CLOSE_PX_ALIASES)
    if open_px_col is None and close_px_col is None:
        if len(price_indices) >= 2:
            open_px_col, close_px_col = price_indices[0], price_indices[1]
        else:
            any_px = _find_col(hdr, _ANY_PX_ALIASES)
            open_px_col = close_px_col = any_px

    type_col = _find_col(hdr, _TYPE_ALIASES)
    vol_col = _find_col(hdr, _VOL_ALIASES)
    net_col = _find_col(hdr, _NET_PNL_ALIASES)
    gross_col = _find_col(hdr, _GROSS_PROFIT_ALIASES)
    comm_col = _find_col(hdr, _COMM_ALIASES)
    swap_col = _find_col(hdr, _SWAP_ALIASES)
    sym_col = _find_col(hdr, _SYM_ALIASES)

    trades: List[TradeRecord] = []
    first_symbol: Optional[str] = None

    for row in rows[header_idx + 1 :]:
        def cell(col: Optional[int]) -> Any:
            return row[col] if (col is not None and col < len(row)) else None

        if type_col is not None:
            raw_t = str(cell(type_col) or "").strip().lower()
            if raw_t in ("balance", "deposit", "credit", "withdrawal", "buy limit", "sell limit", "buy stop", "sell stop"):
                continue
            if raw_t in ("sell", "short", "-1", "s"):
                direction = -1
            elif raw_t in ("buy", "long", "1", "0", "b", ""):
                direction = 1
            else:
                continue
        else:
            direction = 1

        t_open = _parse_ts(cell(open_t_col))
        t_close = _parse_ts(cell(close_t_col))
        if t_open is None and t_close is None:
            continue
        t_open = t_open or t_close
        t_close = max(t_close or t_open, t_open)  # type: ignore[arg-type]

        comm_cost = abs(_parse_num(cell(comm_col)) or 0.0)
        swap_val = _parse_num(cell(swap_col)) or 0.0

        if net_col is not None:
            net_val = _parse_num(cell(net_col))
            if net_val is None:
                continue
            gross_val = net_val + comm_cost - swap_val
        else:
            gross_val = _parse_num(cell(gross_col))
            if gross_val is None:
                continue
            net_val = gross_val - comm_cost + swap_val

        vol = _parse_volume(cell(vol_col)) or 1.0
        p_open = _parse_num(cell(open_px_col)) or 0.0
        p_close = _parse_num(cell(close_px_col)) or p_open

        if first_symbol is None and sym_col is not None:
            sv = str(cell(sym_col) or "").strip()
            if sv:
                first_symbol = sv

        trades.append(
            TradeRecord(
                direction=direction,
                entry_time=t_open,  # type: ignore[arg-type]
                exit_time=t_close,  # type: ignore[arg-type]
                entry_price=p_open,
                exit_price=p_close,
                quantity=vol,
                gross_pnl=gross_val,
                commission=comm_cost,
                slippage_cost=0.0,
                pnl=net_val,
                return_pct=0.0,
                exit_reason="mt5_import",
            )
        )

    return trades, first_symbol


def parse_mt5_upload(
    file_bytes: bytes,
    filename: str,
    *,
    initial_capital: Optional[float] = None,
    strategy_name: Optional[str] = None,
    trading_days_per_year: float = 252.0,
    risk_free_rate: float = 0.0,
) -> ParsedMT5Report:
    """Parse an MT5 Strategy Tester / History report or trade CSV into a QuantLab backtest result."""
    if not file_bytes:
        raise MT5ImportError("Uploaded file is empty")

    ext = Path(filename).suffix.lower()
    if ext == ".xlsx":
        rows = _rows_from_xlsx(file_bytes)
        fmt = "xlsx"
    elif ext in (".html", ".htm"):
        parser = _HTMLTableRowsParser()
        parser.feed(_decode_text_bytes(file_bytes))
        rows = parser.rows
        fmt = "html"
    elif ext in (".csv", ".txt"):
        rows = _rows_from_csv(file_bytes)
        fmt = "csv"
    else:
        raise MT5ImportError(
            f"Unsupported file extension '{ext}'. Export your MT5 report as Excel (.xlsx), HTML (.html), or CSV (.csv)."
        )

    if not rows:
        raise MT5ImportError("No readable table rows found in uploaded file")

    meta = _extract_metadata(rows)
    pos_header_idx: Optional[int] = None
    deals_header_idx: Optional[int] = None
    for idx, row in enumerate(rows):
        norm = [_norm_header(c) for c in row]
        if pos_header_idx is None and _is_positions_header(norm):
            pos_header_idx = idx
        if deals_header_idx is None and _is_deals_header(norm):
            deals_header_idx = idx

    deals_trades: List[TradeRecord] = []
    deals_deposit: Optional[float] = None
    deals_symbol: Optional[str] = None
    if deals_header_idx is not None:
        deals_trades, deals_deposit, deals_symbol = _parse_mt5_deals_section(rows, deals_header_idx)

    pos_trades: List[TradeRecord] = []
    pos_symbol: Optional[str] = None
    if pos_header_idx is not None:
        pos_trades, pos_symbol = _parse_mt5_positions_section(rows, pos_header_idx)

    if pos_trades:
        trades = pos_trades
        source_format = f"mt5_positions_{fmt}"
        symbol = meta["symbol"] or pos_symbol or deals_symbol
    elif deals_trades:
        trades = deals_trades
        source_format = f"mt5_deals_{fmt}"
        symbol = meta["symbol"] or deals_symbol
    else:
        trades, flat_symbol = _parse_flat_trade_table(rows)
        source_format = f"trade_table_{fmt}"
        symbol = meta["symbol"] or flat_symbol

    if len(trades) < 2:
        raise MT5ImportError(
            f"Found {len(trades)} closed trade(s); at least 2 closed trades are required for Monte Carlo and risk simulation."
        )

    cap = initial_capital if (initial_capital is not None and initial_capital > 0) else (
        deals_deposit or meta["initial_deposit"] or 10_000.0
    )
    if cap <= 0:
        raise MT5ImportError("Initial capital must be greater than 0")

    # Sort chronologically by settlement (exit_time, entry_time) for multi-position / layer EAs
    trades.sort(key=lambda t: (t.exit_time, t.entry_time))

    # Compute sequential realised balance & per-trade return_pct
    balance = float(cap)
    step_balances = [balance]
    settled: List[TradeRecord] = []
    for t in trades:
        if balance <= 0:
            raise MT5ImportError(
                f"Realised account balance dropped to <= 0 ({balance:.2f}) during trade replay. "
                f"Check that Initial capital ({cap:,.2f}) matches the account/deposit size used in MT5."
            )
        ret = t.pnl / balance
        if ret <= -1.0:
            raise MT5ImportError(
                f"A single trade lost >= 100% of running balance (P&L {t.pnl:,.2f} on balance {balance:,.2f}). "
                f"Set Initial capital to the actual MT5 starting deposit."
            )
        balance += t.pnl
        step_balances.append(balance)
        settled.append(
            TradeRecord(
                direction=t.direction,
                entry_time=t.entry_time,
                exit_time=t.exit_time,
                entry_price=t.entry_price,
                exit_price=t.exit_price,
                quantity=t.quantity,
                gross_pnl=t.gross_pnl,
                commission=t.commission,
                slippage_cost=t.slippage_cost,
                pnl=t.pnl,
                return_pct=ret,
                exit_reason=t.exit_reason,
            )
        )

    # Build daily UTC realised equity curve starting 1 day before the earliest trade open/close
    first_day = min(settled[0].entry_time, settled[0].exit_time).floor("D") - pd.Timedelta(days=1)
    last_day = settled[-1].exit_time.floor("D")
    daily_index = pd.date_range(first_day, last_day, freq="1D", tz="UTC")
    # End-of-day balance after all trades settled on each UTC date
    eod_events = pd.Series(
        [cap] + step_balances[1:],
        index=[first_day] + [t.exit_time.floor("D") for t in settled],
        dtype=float,
    )
    eod_by_day = eod_events.groupby(level=0).last()
    daily_equity = eod_by_day.reindex(daily_index).ffill()

    metrics = compute_metrics(
        daily_equity,
        settled,
        initial_capital=cap,
        periods_per_year_=trading_days_per_year,
        risk_free_rate=risk_free_rate,
    )
    # Ensure intra-day trade-by-trade realised drawdown is never hidden by same-day recovery
    trade_dd = max_drawdown(np.asarray(step_balances, dtype=float))
    if trade_dd["max_drawdown"] < metrics["max_drawdown"]:
        metrics["max_drawdown"] = trade_dd["max_drawdown"]
        if metrics.get("cagr") is not None and metrics["max_drawdown"] < 0:
            metrics["calmar_ratio"] = float(metrics["cagr"] / abs(metrics["max_drawdown"]))

    warnings: List[str] = []
    if len(settled) < 30:
        warnings.append(f"Only {len(settled)} trades - statistics are not statistically reliable.")
    if initial_capital is None and deals_deposit is None and meta["initial_deposit"] is None:
        warnings.append(
            "Initial deposit was not found in the file; defaulted to $10,000. Re-import with your exact MT5 initial deposit if different."
        )

    clean_stem = Path(filename).stem[:60]
    label = (strategy_name or meta["expert"] or f"mt5_import:{clean_stem}").strip()
    if symbol and symbol.lower() not in label.lower():
        label = f"{label} ({symbol})"

    return ParsedMT5Report(
        strategy_label=label[:100],
        symbol=symbol,
        source_format=source_format,
        initial_capital=cap,
        trades=settled,
        equity=daily_equity,
        metrics=metrics,
        warnings=warnings,
    )
