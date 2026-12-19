"""Report generation service: real Excel (.xlsx) and PDF (.pdf) tear sheets from persisted runs."""

import io
import json
from typing import Any, Dict, List, Optional, Sequence

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.models.backtest import BacktestRun
from app.models.monte_carlo import MonteCarloRun
from app.models.prop_firm import SimulationResult
from app.models.trade import Trade


def _fmt_pct(v: Any, digits: int = 2) -> str:
    if v is None:
        return "N/A"
    return f"{float(v) * 100:.{digits}f}%"


def _fmt_num(v: Any, digits: int = 2) -> str:
    if v is None:
        return "N/A"
    return f"{float(v):,.{digits}f}"


def _fmt_money(v: Any) -> str:
    if v is None:
        return "N/A"
    val = float(v)
    return f"-${abs(val):,.2f}" if val < 0 else f"${val:,.2f}"


def _ascii(text: str) -> str:
    """Ensure clean Latin-1 text for core PDF fonts without crashing on unicode glyphs."""
    return (
        text.replace("—", "-")
        .replace("–", "-")
        .replace("→", "->")
        .replace("·", "|")
        .replace("−", "-")
        .encode("latin-1", "replace")
        .decode("latin-1")
    )


def build_excel_report(
    run: BacktestRun,
    trades: Sequence[Trade],
    mc_run: Optional[MonteCarloRun] = None,
    prop_sim: Optional[SimulationResult] = None,
) -> bytes:
    """Build a multi-sheet Excel (.xlsx) workbook for a completed backtest run."""
    wb = Workbook()
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    bold = Font(bold=True)

    res = run.results or {}
    m = res.get("metrics", {})

    # 1. Summary sheet
    ws = wb.active
    ws.title = "Summary"
    ws.append(["QuantLab Backtest Report", ""])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Run ID", str(run.id)])
    ws.append(["Strategy", str(res.get("strategy_type", ""))])
    ws.append(["Parameters", json.dumps(res.get("parameters", {}), sort_keys=True)])
    ws.append(["Timeframe", str(res.get("timeframe", ""))])
    ws.append(["Bars Used", res.get("bars_used", 0)])
    ws.append(["Completed At (UTC)", run.completed_at.isoformat() if run.completed_at else ""])
    ws.append([])

    ws.append(["Metric", "Value"])
    for cell in ws[ws.max_row]:
        cell.font = header_font
        cell.fill = header_fill

    metric_rows = [
        ("Initial Capital", m.get("initial_capital")),
        ("Final Equity", m.get("final_equity")),
        ("Total Return", m.get("total_return")),
        ("CAGR", m.get("cagr")),
        ("Max Drawdown", m.get("max_drawdown")),
        ("Max Drawdown Duration (bars)", m.get("max_drawdown_duration_bars")),
        ("Annualized Volatility", m.get("annualized_volatility")),
        ("Sharpe Ratio", m.get("sharpe_ratio")),
        ("Sortino Ratio", m.get("sortino_ratio")),
        ("Calmar Ratio", m.get("calmar_ratio")),
        ("Number of Trades", m.get("num_trades")),
        ("Win Rate", m.get("win_rate")),
        ("Profit Factor", m.get("profit_factor")),
        ("Expectancy per Trade", m.get("expectancy_per_trade")),
        ("Total Commission", m.get("total_commission")),
        ("Total Slippage Cost", m.get("total_slippage_cost")),
    ]
    for label, val in metric_rows:
        ws.append([label, val if val is not None else "N/A"])

    ws.append([])
    ws.append(["Modelling Assumptions"])
    ws.cell(row=ws.max_row, column=1).font = bold
    for a in res.get("assumptions", []):
        ws.append([a])

    if res.get("warnings"):
        ws.append([])
        ws.append(["Warnings"])
        ws.cell(row=ws.max_row, column=1).font = bold
        for w in res["warnings"]:
            ws.append([w])

    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 48

    # 2. Trades sheet
    ws_trades = wb.create_sheet("Trades")
    trade_headers = [
        "Entry Time (UTC)", "Exit Time (UTC)", "Direction",
        "Entry Price", "Exit Price", "Quantity", "Net PnL", "Commission", "Slippage",
    ]
    ws_trades.append(trade_headers)
    for cell in ws_trades[1]:
        cell.font = header_font
        cell.fill = header_fill
    for t in trades:
        ws_trades.append([
            t.entry_time.isoformat() if t.entry_time else "",
            t.exit_time.isoformat() if t.exit_time else "",
            t.direction.value if hasattr(t.direction, "value") else str(t.direction),
            float(t.entry_price),
            float(t.exit_price) if t.exit_price is not None else None,
            float(t.quantity),
            float(t.pnl),
            float(t.commission),
            float(t.slippage),
        ])

    # 3. Equity Curve sheet
    ws_eq = wb.create_sheet("Equity Curve")
    ws_eq.append(["Timestamp (UTC)", "Equity"])
    for cell in ws_eq[1]:
        cell.font = header_font
        cell.fill = header_fill
    curve = res.get("equity_curve", {})
    for ts, val in zip(curve.get("timestamps", []), curve.get("values", [])):
        ws_eq.append([ts, float(val)])

    # 4. Optional Monte Carlo sheet
    if mc_run and mc_run.results:
        mc = mc_run.results
        ws_mc = wb.create_sheet("Monte Carlo")
        ws_mc.append(["Field", "Value"])
        for cell in ws_mc[1]:
            cell.font = header_font
            cell.fill = header_fill
        ws_mc.append(["Method", mc.get("method")])
        ws_mc.append(["Simulations", mc.get("num_simulations")])
        ws_mc.append(["Probability of Profit", mc.get("probability_of_profit")])
        ws_mc.append(["Probability of Ruin", mc.get("probability_of_ruin")])
        ws_mc.append(["Median Final Equity", mc.get("final_equity", {}).get("percentiles", {}).get("p50")])
        ws_mc.append(["Median Max Drawdown", mc.get("max_drawdown", {}).get("percentiles", {}).get("p50")])

    # 5. Optional Prop Firm sheet
    if prop_sim and prop_sim.data:
        pd_data = prop_sim.data
        ws_pf = wb.create_sheet("Prop Firm")
        ws_pf.append(["Field", "Value"])
        for cell in ws_pf[1]:
            cell.font = header_font
            cell.fill = header_fill
        ws_pf.append(["Profile", pd_data.get("profile", {}).get("name")])
        ws_pf.append(["Historical Replay Status", pd_data.get("historical_replay", {}).get("status")])
        ws_pf.append(["Pass Probability", pd_data.get("monte_carlo", {}).get("pass_probability")])
        ws_pf.append(["Median Days to Pass", pd_data.get("monte_carlo", {}).get("median_days_to_pass")])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_pdf_report(
    run: BacktestRun,
    trades: Sequence[Trade],
    mc_run: Optional[MonteCarloRun] = None,
    prop_sim: Optional[SimulationResult] = None,
) -> bytes:
    """Build a structured PDF tear sheet for a completed backtest run."""
    res = run.results or {}
    m = res.get("metrics", {})

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "QuantLab - Quantitative Backtest Tear Sheet", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 90, 90)
    meta = (
        f"Run ID: {run.id}  |  Strategy: {res.get('strategy_type', '')}  |  "
        f"Timeframe: {res.get('timeframe', '')}  |  Bars: {res.get('bars_used', 0)}"
    )
    pdf.cell(0, 6, _ascii(meta), new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(pdf.epw, 5, _ascii(f"Parameters: {json.dumps(res.get('parameters', {}), sort_keys=True)}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Key Performance Metrics
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Performance & Risk Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)

    pairs = [
        ("Initial Capital", _fmt_money(m.get("initial_capital")), "Final Equity", _fmt_money(m.get("final_equity"))),
        ("Total Return", _fmt_pct(m.get("total_return")), "CAGR", _fmt_pct(m.get("cagr"))),
        ("Max Drawdown", _fmt_pct(m.get("max_drawdown")), "Max DD Duration", f"{m.get('max_drawdown_duration_bars', 0)} bars"),
        ("Sharpe Ratio", _fmt_num(m.get("sharpe_ratio")), "Sortino Ratio", _fmt_num(m.get("sortino_ratio"))),
        ("Calmar Ratio", _fmt_num(m.get("calmar_ratio")), "Ann. Volatility", _fmt_pct(m.get("annualized_volatility"))),
        ("Trades", str(m.get("num_trades", 0)), "Win Rate", _fmt_pct(m.get("win_rate"))),
        ("Profit Factor", _fmt_num(m.get("profit_factor")), "Expectancy / Trade", _fmt_money(m.get("expectancy_per_trade"))),
        ("Total Commission", _fmt_money(m.get("total_commission")), "Total Slippage", _fmt_money(m.get("total_slippage_cost"))),
    ]
    col_w = [45, 48, 45, 48]
    for row in pairs:
        for idx, text in enumerate(row):
            pdf.set_font("Helvetica", "B" if idx % 2 == 0 else "", 9)
            pdf.cell(col_w[idx], 6, _ascii(text), border=1)
        pdf.ln()

    # Historical VaR / CVaR
    var_map = m.get("historical_var_per_bar") or {}
    if var_map:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, "Historical Tail Risk (Per Bar)", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 9)
        for label, w in [("Confidence", 45), ("VaR", 45), ("CVaR", 45)]:
            pdf.cell(w, 6, label, border=1)
        pdf.ln()
        pdf.set_font("Helvetica", "", 9)
        for lvl, v in var_map.items():
            pdf.cell(45, 6, _fmt_pct(float(lvl), 0), border=1)
            pdf.cell(45, 6, _fmt_pct(v.get("var")), border=1)
            pdf.cell(45, 6, _fmt_pct(v.get("cvar")), border=1)
            pdf.ln()

    # Optional Monte Carlo summary
    if mc_run and mc_run.results:
        mc = mc_run.results
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, f"Latest Monte Carlo ({mc.get('num_simulations')} {mc.get('method')} paths)", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(
            0, 6,
            _ascii(
                f"Prob. Profit: {_fmt_pct(mc.get('probability_of_profit'), 1)}  |  "
                f"Prob. Ruin: {_fmt_pct(mc.get('probability_of_ruin'), 1)}  |  "
                f"Median Equity: {_fmt_money(mc.get('final_equity', {}).get('percentiles', {}).get('p50'))}"
            ),
            new_x="LMARGIN", new_y="NEXT",
        )

    # Optional Prop-Firm summary
    if prop_sim and prop_sim.data:
        pd_data = prop_sim.data
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, _ascii(f"Latest Prop-Firm Simulation ({pd_data.get('profile', {}).get('name', '')})"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(
            0, 6,
            _ascii(
                f"Historical Replay: {pd_data.get('historical_replay', {}).get('status')}  |  "
                f"MC Pass Prob.: {_fmt_pct(pd_data.get('monte_carlo', {}).get('pass_probability'), 1)}"
            ),
            new_x="LMARGIN", new_y="NEXT",
        )

    # Recent trades (up to 40 rows to keep PDF crisp)
    if trades:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 11)
        shown = min(len(trades), 40)
        pdf.cell(0, 7, f"Executed Trades (showing {shown} of {len(trades)})", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 8)
        cols = [("Entry (UTC)", 38), ("Exit (UTC)", 38), ("Side", 18), ("Entry Px", 28), ("Exit Px", 28), ("Net PnL", 36)]
        for title, w in cols:
            pdf.cell(w, 6, title, border=1)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for t in trades[:40]:
            pdf.cell(38, 5, _ascii(t.entry_time.strftime("%Y-%m-%d %H:%M") if t.entry_time else ""), border=1)
            pdf.cell(38, 5, _ascii(t.exit_time.strftime("%Y-%m-%d %H:%M") if t.exit_time else ""), border=1)
            side = t.direction.value if hasattr(t.direction, "value") else str(t.direction)
            pdf.cell(18, 5, side.upper(), border=1)
            pdf.cell(28, 5, _fmt_num(t.entry_price, 4), border=1)
            pdf.cell(28, 5, _fmt_num(t.exit_price, 4), border=1)
            pdf.cell(36, 5, _fmt_money(t.pnl), border=1)
            pdf.ln()

    # Warnings & Assumptions
    if res.get("warnings"):
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, "Warnings", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8)
        for w in res["warnings"]:
            pdf.multi_cell(pdf.epw, 5, _ascii(f"- {w}"), new_x="LMARGIN", new_y="NEXT")

    if res.get("assumptions"):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, "Modelling Assumptions", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8)
        for a in res["assumptions"]:
            pdf.multi_cell(pdf.epw, 5, _ascii(f"- {a}"), new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
