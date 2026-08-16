# Sprint 5 — SEC Issuance Data Summary

Pilot set of four bonds: SEC issuance data extracted and verified directly
from official SEC EDGAR filings (or, for CoreWeave, from the SEC filings
that actually exist for that private placement — see note below). Current
market data was deliberately left blank for all four, per this sprint's
scope.

| Issuer | Security | CUSIP | ISIN | Issue Yield | Issue Spread | Treasury Benchmark | Treasury Benchmark Yield |
|---|---|---|---|---|---|---|---|
| Alphabet Inc. | 5.750% Notes due 2066 | 02079KBQ9 | US02079KBQ94 | 5.794% | +95 bps | 4.750% due August 15, 2055 | 4.844% |
| Meta Platforms, Inc. | 6.450% Senior Notes due 2066 | 30303MAL6 | US30303MAL63 | 6.460% | +147 bps | 4.625% due November 15, 2055 | 4.990% |
| Oracle Corporation | 6.850% Notes due 2066 | 68389XEC5 | US68389XEC56 | 6.864% | +195 bps | 4.750% due August 15, 2055 | 4.914% |
| CoreWeave, Inc. | 9.000% Senior Notes due 2031 | *Not disclosed* | *Not disclosed* | *Not disclosed* | *Not disclosed* | *Not disclosed* | *Not disclosed* |

## Note on CoreWeave

The Alphabet, Meta, and Oracle bonds were all SEC-registered public
offerings, each with a public pricing term sheet (Form FWP) stating CUSIP,
ISIN, yield to maturity, and Treasury benchmark spread explicitly.

CoreWeave's 9.000% Senior Notes due 2031 were sold in a **Rule 144A / Regulation S
private placement** to qualified institutional buyers — a fundamentally
different, and much less publicly documented, offering type. No FWP or
424B2 exists for it. CoreWeave's only public SEC filings about this bond
are two 8-Ks (pricing on 2025-07-22, closing on 2025-07-28) and the
governing indenture, none of which state a CUSIP, ISIN, yield to maturity,
Treasury benchmark, or spread. These fields are therefore recorded as
**not disclosed** — left blank in `bonds.csv` and `null` in
`coreweave_2031_sec.json` — rather than guessed, estimated, or derived
(e.g., even though a bond issued exactly at par mathematically has a yield
to maturity equal to its coupon, no filing states this as a "Yield to
Maturity" figure, so it was not recorded as one).

What *was* confirmed for CoreWeave from its 8-Ks: issuer, coupon (9.000%,
matches the previously approved bond), maturity date (February 1, 2031),
aggregate principal amount ($1,750,000,000), issue price (100.000%, from
the explicit "issued at par" language), pricing date, and settlement date.

## Files produced this sprint

- `bonds.csv` — updated in place; the four target bonds' SEC-derived
  columns populated (Alphabet was already complete from Sprint 2B); no
  other rows touched; no current market data added.
- `meta_2066_sec.json` — new SEC extraction file for Meta.
- `oracle_2066_sec.json` — new SEC extraction file for Oracle.
- `coreweave_2031_sec.json` — new SEC extraction file for CoreWeave
  (partial, per the note above).
- `alphabet_2066_sec.json` — unchanged, already produced in Sprint 2B.
- This file (`sprint5_summary.md`).

## Validation performed

- `bonds.csv` re-loaded with `pandas.read_csv` after editing — confirmed
  11 rows preserved, all four target rows show the expected values, and
  no other row's values changed.
- `main.py` re-run — confirms Issue Spread now displays `+95 bps` (Alphabet,
  unchanged), `+147 bps` (Meta), `+195 bps` (Oracle), and correctly
  `Pending` for CoreWeave (since its issue spread was not disclosed).
  Current Yield / Treasury Yield / Risk Level remain `Pending` everywhere,
  as expected, since no current market data was added this sprint.
- `app.py` re-checked with `py_compile` — unaffected (not modified this
  sprint).
