import csv
import subprocess
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from quantengine import Bar, Fill, Instrument, backtest, read_csv, reconcile, write_fills

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/markets.csv"
SPEC = Instrument("stock", "TEST", D(3))
BARS = [
    Bar(date(2026, 1, day), D(opening), D(closing))
    for day, (opening, closing) in enumerate([(9, 10), (10, 12), (15, 11), (8, 10)], 1)
]


class LedgerTests(TestCase):
    def test_round_trip_with_gaps_and_fees(self):
        result = backtest(SPEC, BARS, fast=1, slow=2, cost_bps=D(10))
        self.assertEqual(result.ledger, (
            Fill(BARS[2].day, SPEC, D(3), D(15), D("0.045"), D(3)),
            Fill(BARS[3].day, SPEC, D(-3), D(8), D("0.024"), D(0)),
        ))
        self.assertEqual(result.net_pnl, D("-21.069"))
        reconcile(SPEC, BARS, result, cost_bps=D(10))

    def test_high_precision_fees_preserve_daily_rounding(self):
        rate = D("1.234567890123456789012345678")
        for instrument, bars in read_csv(DEMO).items():
            result = backtest(instrument, bars, cost_bps=rate)
            reconcile(instrument, bars, result, cost_bps=rate)

    def test_no_fill_produces_header_only(self):
        bars = [replace(b, close=D(10)) for b in BARS]
        result = backtest(SPEC, bars, fast=1, slow=2)
        self.assertEqual(result.ledger, ())
        reconcile(SPEC, bars, result)
        with TemporaryDirectory() as directory:
            output = Path(directory) / "fills.csv"
            write_fills(output, result.ledger)
            self.assertEqual(len(output.read_text().splitlines()), 1)

    def test_reject_inconsistent_ledger_and_intermediate_curve(self):
        result = backtest(SPEC, BARS, fast=1, slow=2)
        buy, sell = result.ledger
        curve = list(result.curve)
        curve[2] = (BARS[2].day, D(0))
        for changes in (
            {"ledger": (buy,)},
            {"ledger": (replace(buy, position_after=D(0)), sell)},
            {"ledger": (replace(buy, cost_usd=D(1)), sell)},
            {"ledger": (replace(buy, price=D(14)), sell)},
            {"ledger": (sell, buy)},
            {"curve": tuple(curve)},
            {"costs": D(1)},
            {"open_position": True},
            {"net_pnl": D(0)},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                reconcile(SPEC, BARS, replace(result, **changes))

    def test_cli_export_reconciles_unrounded_amounts_for_all_markets(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "fills.csv"
            command = [sys.executable, "-m", "quantengine", str(DEMO), "--cost-bps", "2"]
            baseline = subprocess.check_output(command, cwd=ROOT)
            self.assertEqual(subprocess.check_output(
                command + ["--fills", str(output)], cwd=ROOT), baseline)
            with output.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))

        self.assertEqual(len(rows), 8)
        self.assertEqual(rows, sorted(rows, key=lambda r: (r["date"], r["market"], r["symbol"])))
        for spec, bars in read_csv(DEMO).items():
            with self.subTest(market=spec.market):
                result = backtest(spec, bars, cost_bps=D(2))
                trades = [r for r in rows
                          if (r["market"], r["symbol"]) == (spec.market, spec.symbol)]
                self.assertEqual(len(trades), result.fills)
                position = costs = cash = D(0)
                for row in trades:
                    quantity = D(row["signed_units"])
                    self.assertEqual(row["side"], "BUY" if quantity > 0 else "SELL")
                    self.assertEqual(D(row["multiplier"]), spec.multiplier)
                    position += quantity
                    self.assertEqual(position, D(row["position_after"]))
                    cash -= quantity * D(row["multiplier"]) * D(row["price"])
                    costs += D(row["cost_usd"])
                self.assertEqual(costs, result.costs)
                self.assertEqual(bool(position), result.open_position)
                self.assertEqual(cash + position * spec.multiplier * bars[-1].close - costs,
                                 result.net_pnl)

    def test_cli_preserves_existing_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_bytes(DEMO.read_bytes())
            proc = subprocess.run([sys.executable, "-m", "quantengine", str(path),
                                   "--fills", str(path)], cwd=ROOT, capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, b"")
            self.assertEqual(path.read_bytes(), DEMO.read_bytes())
