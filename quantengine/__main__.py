"""Run one independent backtest per instrument in a CSV file."""

import argparse
from decimal import Decimal, InvalidOperation

from .engine import backtest, read_csv
from .ledger import reconcile, write_fills


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="Daily prices in QuantEngine CSV format")
    parser.add_argument("--fast", type=int, default=2)
    parser.add_argument("--slow", type=int, default=4)
    parser.add_argument("--cost-bps", default="0", help="One-way cost in basis points")
    parser.add_argument("--fills", metavar="PATH", help="Export verified fills to a new CSV")
    args = parser.parse_args()
    try:
        cost = Decimal(args.cost_bps)
        results = []
        for spec, bars in read_csv(args.csv).items():
            result = backtest(spec, bars, fast=args.fast, slow=args.slow, cost_bps=cost)
            if args.fills is not None:
                reconcile(spec, bars, result, cost_bps=cost)
            results.append((spec, result))
        if args.fills is not None:
            write_fills(args.fills, (fill for _, r in results for fill in r.ledger))
    except (OSError, InvalidOperation, ValueError) as exc:
        parser.error(str(exc))

    print(f"{'Market':15} {'Symbol':12} {'Fills':>5} {'Net P&L $':>12} "
          f"{'Costs $':>10} {'Max DD $':>10} {'End':>6}")
    for spec, r in results:
        print(f"{spec.market:15} {spec.symbol:12} {r.fills:5} {r.net_pnl:12.2f} "
              f"{r.costs:10.2f} {r.max_drawdown_usd:10.2f} "
              f"{'long' if r.open_position else 'flat':>6}")


if __name__ == "__main__":
    main()
