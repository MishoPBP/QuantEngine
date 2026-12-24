from datetime import date
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from quantengine import Bar, Instrument, backtest, read_csv


def prices(*pairs):
    return [Bar(date(2026, 1, i), D(o), D(c)) for i, (o, c) in enumerate(pairs, 1)]


STOCK = Instrument("stock", "TEST", D(1))
SAMPLE = prices((9, 10), (10, 12), (15, 11), (8, 10))


def run(spec=STOCK, bars=SAMPLE, cost="0"):
    return backtest(spec, bars, fast=1, slow=2, cost_bps=D(cost))


class SimulationTests(TestCase):
    def test_uses_next_open_and_charges_overnight_gap(self):
        result = run()
        self.assertEqual([v for _, v in result.curve], [0, 0, -4, -7])
        self.assertEqual(result.max_drawdown_usd, 7)
        self.assertEqual(result.fills, 2)
        self.assertFalse(result.open_position)

    def test_fees_on_both_fills(self):
        result = run(cost="10")
        self.assertEqual(result.costs, D("0.023"))
        self.assertEqual(result.net_pnl, D("-7.023"))

    def test_mark_open_contract_at_final_close(self):
        spec = Instrument("commodity", "METAL", D(2), D(100))
        result = run(spec, SAMPLE[:3])
        self.assertTrue(result.open_position)
        self.assertEqual(result.fills, 1)
        self.assertEqual(result.net_pnl, -800)

    def test_fractional_crypto_exposure(self):
        spec = Instrument("crypto_future", "BTC", D(2), D("0.01"))
        self.assertEqual(run(spec).net_pnl, D("-0.14"))

    def test_forex_base_units(self):
        spec = Instrument("forex", "EUR/USD", D(10000))
        bars = prices(("1", "1"), ("1", "1.01"), ("1.02", "1.0201"))
        self.assertEqual(run(spec, bars).net_pnl, D("1"))

    def test_no_crossover(self):
        self.assertEqual(run(bars=prices((3, 3), (3, 3), (3, 2))).fills, 0)

    def test_reject_invalid_data(self):
        for bad in ("0", "-1", "NaN", "Infinity"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                prices((1, bad))
        with self.assertRaises(ValueError):
            Instrument("forex", "USD/JPY", D(1000))
        with self.assertRaises(ValueError):
            run(cost="-1")
        with self.assertRaises(ValueError):
            run(bars=SAMPLE[:2])
        with self.assertRaises(ValueError):
            run(bars=SAMPLE[::-1])

    def test_all_demo_markets(self):
        data = read_csv(Path(__file__).resolve().parents[1] / "examples/markets.csv")
        observed = {s.market: backtest(s, b).net_pnl for s, b in data.items()}
        self.assertEqual(observed, {"stock": -10, "forex": -25,
                                    "commodity": 500, "crypto_future": 4})

    def test_reject_ambiguous_input(self):
        header = "market,symbol,units,multiplier,date,open,close\n"
        row = "stock,X,1,1,2026-01-01,5,6\n"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.csv"
            for raw in ("", header, header + row * 2, header + row + "stock,X",
                        header + row + "stock,X,2,1,2026-01-02,6,7"):
                path.write_text(raw)
                with self.subTest(csv=raw), self.assertRaises(ValueError):
                    read_csv(path)
