"""Reconcile daily results and export simulated executions."""

import csv
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from .engine import ZERO, Bar, Fill, Instrument, Result


def reconcile(instrument: Instrument, bars: list[Bar], result: Result, *,
              cost_bps: Decimal = ZERO) -> None:
    """Replay positions from fills without consulting strategy signals."""
    if not cost_bps.is_finite() or cost_bps < 0:
        raise ValueError("Cost in basis points must be finite and nonnegative")
    if not bars or len(result.curve) != len(bars) or result.fills != len(result.ledger):
        raise ValueError("Inconsistent bar or fill count")

    position = replay_pnl = costs = ZERO
    previous_close = bars[0].open
    pending = iter(result.ledger)
    fill = next(pending, None)
    for bar, (day, pnl) in zip(bars, result.curve):
        if day != bar.day:
            raise ValueError(f"Curve date mismatch on {bar.day}")
        # Preserve the order of Decimal operations even for high-precision fees.
        replay_pnl += position * instrument.multiplier * (bar.open - previous_close)
        if fill is not None and fill.day == day:
            if fill.instrument != instrument or fill.price != bar.open:
                raise ValueError(f"Instrument or opening price mismatch on {day}")
            position += fill.signed_units
            if (abs(fill.signed_units) != instrument.units
                    or position not in (ZERO, instrument.units)
                    or fill.position_after != position):
                raise ValueError(f"Invalid fill position on {day}")
            notional = fill.signed_units * instrument.multiplier * fill.price
            if fill.cost_usd != abs(notional) * cost_bps / 10000:
                raise ValueError(f"Fill cost mismatch on {day}")
            replay_pnl -= fill.cost_usd
            costs += fill.cost_usd
            fill = next(pending, None)

        replay_pnl += position * instrument.multiplier * (bar.close - bar.open)
        previous_close = bar.close
        if replay_pnl != pnl:
            raise ValueError(f"Closing P&L mismatch on {day}")

    if fill is not None:
        raise ValueError(f"Unexpected or out-of-order fill on {fill.day}")
    if (costs != result.costs or bool(position) != result.open_position
            or result.net_pnl != result.curve[-1][1]):
        raise ValueError("Final costs, position or P&L mismatch")


def write_fills(path: str | Path, fills: Iterable[Fill]) -> None:
    """Create a new chronological CSV, retaining unrounded decimal amounts."""
    ordered = sorted(fills, key=lambda f: (f.day, f.instrument.market, f.instrument.symbol))
    with open(path, "x", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("date", "market", "symbol", "side", "signed_units", "multiplier",
                         "price", "cost_usd", "position_after"))
        for fill in ordered:
            spec = fill.instrument
            side = "BUY" if fill.signed_units > 0 else "SELL"
            writer.writerow((fill.day, spec.market, spec.symbol, side, fill.signed_units,
                             spec.multiplier, fill.price, fill.cost_usd, fill.position_after))
