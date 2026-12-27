"""Daily moving-average simulation with next-open execution."""

import csv
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

MARKETS = ("stock", "forex", "commodity", "crypto_future")
COLUMNS = ("market", "symbol", "units", "multiplier", "date", "open", "close")
ZERO = Decimal(0)


@dataclass(frozen=True)
class Instrument:
    market: str
    symbol: str
    units: Decimal
    multiplier: Decimal = Decimal(1)

    def __post_init__(self):
        if self.market not in MARKETS or not self.symbol.strip():
            raise ValueError("Invalid market or symbol")
        if any(not x.is_finite() or x <= 0 for x in (self.units, self.multiplier)):
            raise ValueError("Units and multiplier must be positive and finite")
        if self.market == "forex" and not self.symbol.upper().endswith("/USD"):
            raise ValueError("Forex symbols must be USD-quoted, e.g. EUR/USD")
        if self.market in ("stock", "forex") and self.multiplier != 1:
            raise ValueError("Use shares or base currency units with multiplier 1")


@dataclass(frozen=True)
class Bar:
    day: date
    open: Decimal
    close: Decimal

    def __post_init__(self):
        if any(not x.is_finite() or x <= 0 for x in (self.open, self.close)):
            raise ValueError("Prices must be positive and finite")


@dataclass(frozen=True)
class Fill:
    """One opening execution. Positive units buy, negative units sell."""

    day: date
    instrument: Instrument
    signed_units: Decimal
    price: Decimal
    cost_usd: Decimal
    position_after: Decimal


@dataclass(frozen=True)
class Result:
    net_pnl: Decimal
    costs: Decimal
    max_drawdown_usd: Decimal
    fills: int
    open_position: bool
    curve: tuple[tuple[date, Decimal], ...]
    ledger: tuple[Fill, ...] = ()


def read_csv(path: str | Path) -> dict[Instrument, list[Bar]]:
    """Read interleaved markets, preserving source order within each series."""
    series = defaultdict(list)
    specs = {}
    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(COLUMNS):
            raise ValueError("Expected header: " + ",".join(COLUMNS))
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("Wrong number of columns")
                market, symbol, units, mult, day, opening, closing = (
                    row[key].strip() for key in COLUMNS
                )
                instrument = Instrument(market, symbol, Decimal(units), Decimal(mult))
                if specs.setdefault((market, symbol), instrument) != instrument:
                    raise ValueError("Position size or multiplier changed within series")
                bar = Bar(date.fromisoformat(day), Decimal(opening), Decimal(closing))
                bars = series[instrument]
                if bars and bar.day <= bars[-1].day:
                    raise ValueError("Dates must increase within each series")
                bars.append(bar)
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"Line {reader.line_num}: {exc}") from exc
    if not series:
        raise ValueError("CSV contains no observations")
    return dict(series)


def backtest(instrument: Instrument, bars: list[Bar], *, fast: int = 2,
             slow: int = 4, cost_bps: Decimal = ZERO) -> Result:
    """Trade long/flat at the open using only completed bars. Mark at the close."""
    if not 0 < fast < slow or len(bars) <= slow:
        raise ValueError("Require 0 < fast < slow < number of bars")
    if not cost_bps.is_finite() or cost_bps < 0:
        raise ValueError("Cost in basis points must be finite and nonnegative")

    short_window, long_window = deque(), deque()
    fast_sum = slow_sum = pnl = costs = peak = drawdown = ZERO
    exposure = instrument.units * instrument.multiplier
    holding = False
    ledger = []
    curve = []
    for i, bar in enumerate(bars):
        if i and bar.day <= bars[i - 1].day:
            raise ValueError("Dates must increase within each series")
        if holding:
            pnl += exposure * (bar.open - bars[i - 1].close)
        target = len(long_window) == slow and fast_sum * slow > slow_sum * fast
        if target != holding:
            cost = bar.open * exposure * cost_bps / 10000
            costs += cost
            pnl -= cost
            ledger.append(Fill(
                day=bar.day,
                instrument=instrument,
                signed_units=instrument.units if target else -instrument.units,
                price=bar.open,
                cost_usd=cost,
                position_after=instrument.units if target else ZERO,
            ))
            holding = target
        if holding:
            pnl += exposure * (bar.close - bar.open)
        peak = max(peak, pnl)
        drawdown = max(drawdown, peak - pnl)
        curve.append((bar.day, pnl))

        short_window.append(bar.close)
        long_window.append(bar.close)
        fast_sum += bar.close
        slow_sum += bar.close
        if len(short_window) > fast:
            fast_sum -= short_window.popleft()
        if len(long_window) > slow:
            slow_sum -= long_window.popleft()

    return Result(pnl, costs, drawdown, len(ledger), holding, tuple(curve), tuple(ledger))
