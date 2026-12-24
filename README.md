# QuantEngine

Compare a moving-average strategy across stocks, forex, commodities and crypto futures using daily CSV data. The first version runs offline with the Python standard library. Each instrument gets its own simulation and USD profit curve.

## Run the demo

Use Python 3.11 or newer. From the project root, run

```sh
python -m quantengine examples/markets.csv --fast 2 --slow 4 --cost-bps 2
python -m unittest discover -s tests -v
```

The example prices and contract terms are synthetic. With the command above the output is

```text
Market          Symbol       Fills    Net P&L $    Costs $   Max DD $    End
stock           AAPL             2       -10.81       0.81      40.41   flat
forex           EUR/USD          3       -31.54       6.54      39.36   long
commodity       GOLD-DEMO        1       449.92      50.08     200.00   long
crypto_future   BTC-DEMO         2         3.36       0.64       6.00   flat
```

## Bring your own prices

Save the following header in a CSV. Add more than `slow` daily observations per series. Use ascending ISO dates, positive USD prices, and a consistent session convention per instrument. Rows from several markets can be interleaved.

```csv
market,symbol,units,multiplier,date,open,close
stock,AAPL,10,1,2026-03-02,200,201
forex,EUR/USD,10000,1,2026-03-02,1.0900,1.0910
commodity,GOLD-DEMO,1,100,2026-03-02,2500,2501
crypto_future,BTC-DEMO,2,0.01,2026-03-02,80000,80100
```

| Market | Units | Multiplier |
| --- | --- | --- |
| stock | Shares | 1 |
| forex | Base currency units for a pair ending in /USD | 1 |
| commodity | Contracts | Quantity of the underlying per contract |
| crypto_future | Linear contracts | Coins per contract |

Supply your own contract terms. For example, two contracts of 0.01 BTC each gain $2 before costs on a $100 rise while held. Store local price files in the ignored `data/` directory.

## How the simulation works

After the slow window fills, the strategy holds a fixed long position when the fast average exceeds the slow average. Otherwise it stays flat. Signals use completed closes and execute at the next available open. The previous position bears the overnight gap. A fill costs its absolute USD notional times `cost_bps / 10000`. The default is zero.

Net P&L includes open positions marked at the last close. The engine does not force a final sale. Maximum drawdown is the largest decline from a previous daily closing P&L peak, starting at zero. Absolute dollar results depend on position size. The demo uses different exposures.

```python
from decimal import Decimal
from quantengine import backtest, read_csv

for instrument, bars in read_csv("examples/markets.csv").items():
    result = backtest(instrument, bars, cost_bps=Decimal("2"))
    print(instrument.symbol, result.curve[-1])
```

## Scope

This research prototype has no live feeds or order routing. Use consistent, preprocessed series. Splits, dividends, FX conversion, financing, funding, margin, liquidation, futures rolls and negative prices are outside the initial model. Each series runs independently with no shared cash limit.

See the [four-month roadmap](ROADMAP.md) for planned milestones. Licensed under [MIT](LICENSE).
