# Four-month roadmap

December 24, 2026 through April 24, 2027. Target one tested improvement per Sunday. Each change should include regression coverage and update the relevant example or documentation. Mark a milestone complete when its tests and usage example pass. Reassess scope as results come in.

**Initial build, December 24** — Daily CSV import, independent USD simulations, next-open moving averages, costs, drawdown and four synthetic datasets in one file.

## Month 1 · Data and strategy architecture

- [ ] Dec 27 — Export a dated fill ledger and reconcile its costs and positions against the P&L curve.
- [ ] Jan 3 — Separate strategy signals from execution. Test a buy-and-hold benchmark.
- [ ] Jan 10 — Add a reusable historical data adapter with offline fixtures and a data quality report.
- [ ] Jan 17 — Add session and gap checks for stock, FX, commodity and crypto calendars.

## Month 2 · Market mechanics

- [ ] Jan 24 — Model stock splits and cash dividends with explicit adjustment settings.
- [ ] Jan 31 — Convert cross-pair forex P&L to USD using timestamped conversion rates. Add bid/ask spreads.
- [ ] Feb 7 — Add dated commodity contracts and explicit rolls. Test gold and crude oil examples.
- [ ] Feb 14 — Add linear crypto futures funding and configurable margin rules.
- [ ] Feb 21 — Support short positions and instrument-specific fees and slippage.

## Month 3 · Portfolio research and validation

- [ ] Feb 28 — Combine asynchronous positions in a shared cash ledger with exposure limits.
- [ ] Mar 7 — Calculate returns, volatility, Sharpe ratios and percentage drawdowns with explicit annualization.
- [ ] Mar 14 — Add seeded Monte Carlo resampling and reproducible risk summaries.
- [ ] Mar 21 — Implement walk-forward evaluation with chronological training and test splits.

## Month 4 · Usability and release

- [ ] Mar 28 — Compare a constrained allocation with an equal-weight portfolio on held-out data.
- [ ] Apr 4 — Build a local dashboard for equity, drawdowns, trades and market filters.
- [ ] Apr 11 — Add offline paper-trading replay and verify that the fills reconcile with backtests.
- [ ] Apr 18 — Run clean-install and end-to-end checks for all four markets. Document limitations and prepare release notes.

**April 24 target** — A reproducible release with tested examples for all four markets. Defer unfinished features if correctness or test coverage needs work. Machine learning and hosted services are follow-up projects. Live trading is outside this plan.
