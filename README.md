# AI Debt Monitor — Research Prototype (Phase 0)

## What this is

A research prototype validating the AI Debt Monitor concept from the system
specification, built as simple Python scripts and a flat CSV file rather than
the full production architecture (no database, no Docker, no scheduler, no
API layer). The goal of Phase 0 is to validate the underlying financial logic
and presentation before investing in production infrastructure.

As of Sprint 4, the dashboard is organized research-first, led by a
portfolio-level index called the **AI Debt Stress Index (ADSI)**, rather than
leading with a raw bond table. As of Sprint 5/5B, four bonds have real
SEC-verified issuance data and real manually-entered current market data,
so ADSI now reflects live pilot values rather than "Pending" everywhere.

**`calculations.py` is the single source of truth** for every spread
calculation, Phase 0 Research Band classification, and ADSI calculation in
this project. `main.py`, `app.py`, and `save_snapshot.py` all import their
calculation logic from it rather than each keeping their own copy — this
was a deliberate refactor after `main.py` and `app.py` had drifted (they
briefly used different thresholds and labels for the same underlying
concept). Do not reimplement any of this logic in another file; add it to
`calculations.py` and import it instead.

Three ways to work with the data:

- `python main.py` — the terminal table.
- `streamlit run app.py` — the interactive research dashboard.
- `python save_snapshot.py` — appends the current `bonds.csv` snapshot (for
  bonds with market data entered) to `history.csv`, an append-only
  historical log. See "Recording historical snapshots" below.

All three read `bonds.csv` and use `calculations.py`, so they always agree.

## What it does

1. Reads `bonds.csv` — the approved bond universe (8 primary bonds + 3
   comparison bonds, per the system specification), split into three
   zones: static facts, SEC-verified issuance data, and manually-maintained
   current market data (see "bonds.csv schema" below).
2. Calculates, for each bond, where the inputs are available (via
   `calculations.py`):
   - **Current spread** = current yield to maturity − the 30-Year U.S.
     Treasury yield (see "Fixed Treasury benchmark" below)
   - **Spread expansion** = current spread − spread at issuance
     (an approximation - see "Fixed Treasury benchmark" below)
3. Applies the current Phase 0 Research Bands (see "AI Debt Stress Index"
   below) based only on spread expansion.
4. Presents the result as a terminal table (`main.py`), an interactive
   dashboard (`app.py`), or an appended row in `history.csv`
   (`save_snapshot.py`).

## What it deliberately does NOT do

- It does not fetch or scrape data from SEC EDGAR, FINRA, TradingView, the
  U.S. Treasury, or FRED. SEC issuance data was extracted once by a script
  and manually verified (Sprint 2B); current market data is entered by hand
  after reading a reputable displayed source. See "Why market data is
  manual" below.
- It does not estimate, guess, or infer any missing value. Every missing
  input displays as `Pending`, never a placeholder number.
- It never calculates yield to maturity. Yield is only ever a number that
  was explicitly stated in an SEC filing (`issue_yield_pct`) or explicitly
  read off a market data source by a person (`current_yield_pct`). The only
  calculation this project performs is spread (current yield − Treasury
  yield), a subtraction, not a yield model.
- It does not store history or persist anything **automatically**. Each
  dashboard/table run is a stateless read of the current CSV contents.
  Historical snapshots are only ever created when a person explicitly runs
  `python save_snapshot.py` (see "Recording historical snapshots" below) —
  nothing writes to `history.csv` on its own.

## Dashboard structure (Sprint 4)

The dashboard (`app.py`) is now organized in this order:

1. **Overall AI Debt Stress** — a prominent, color-coded ADSI status
   (STABLE / WATCH / ELEVATED WATCH / STRESS / HIGH STRESS / PENDING) and
   numeric score, plus secondary KPI cards (bonds tracked, issuers tracked,
   SEC data verified, market data entered, ADSI).
2. **Companies Under Stress** — issuer-level cards, worst-bond-status per
   issuer, sorted most to least stressed.
3. **Biggest Changes This Month** — placeholder; no historical snapshots
   exist yet (see below).
4. **Company Stress Heat Map** — a colored grid tile per issuer.
5. **ADSI History** — placeholder; no historical observations exist yet.
6. **Bond Table** — the original filterable table (unchanged columns and
   sidebar filters), now below the research summary sections rather than
   at the top.
7. **Existing charts** — spread expansion bar chart and coupon-vs-maturity
   scatter, placed after the bond table.
8. **Methodology** — updated to explain ADSI, issuer aggregation, and what
   is still a placeholder.

### AI Debt Stress Index (ADSI)

A deliberately simple, transparent Phase 0 research index — not the full
multi-factor issuer credit risk score in the system specification, and
**not a credit rating**.

**Bond-level status** is a **Phase 0 Research Band based on spread
widening since issuance**, recalibrated to be substantially more
conservative after reviewing the first real pilot data (the original
bands flagged investment-grade issuers as "stressed" after only modest
spread widening — judged inappropriate for investment-grade companies in
the current market):

| Spread expansion | Band |
|---|---|
| below 0 bps | Stable |
| 0 to below 50 bps | Watch |
| 50 to below 150 bps | Elevated Watch |
| 150 to below 300 bps | Stress |
| 300 bps or more | High Stress |
| missing data | Pending |

Each band maps to a score: Stable=1, Watch=2, Elevated Watch=3, Stress=4,
High Stress=5.

- **ADSI score** = the average score across bonds with a non-Pending band.
  Pending bonds are excluded from the average entirely — never treated as
  zero.
- **ADSI status** (same bands, portfolio-level): below 1.50 = STABLE,
  below 2.50 = WATCH, below 3.50 = ELEVATED WATCH, below 4.50 = STRESS,
  4.50–5.00 = HIGH STRESS, no valid bonds = PENDING.
- **Issuer-level stress** = the worst (highest-severity) non-Pending band
  among that issuer's tracked bonds; Pending only if every bond for that
  issuer is Pending.

**These are Phase 0 Research Bands based on spread widening since
issuance — they are not credit ratings** and do not consider the many
other factors (leverage, liquidity, business risk, management, industry
conditions) a real rating incorporates.

### Fixed 30-Year Treasury benchmark (Sprint 5B methodology decision)

Starting Sprint 5B, **all current spreads use one fixed benchmark: the
current 30-Year U.S. Treasury yield**, entered manually into every tracked
bond's `treasury_yield_pct`. Bonds are **not** matched to a Treasury
security near their own remaining maturity — this is a deliberate
simplification for speed and a consistent, comparable calculation across
the pilot universe, not an attempt at a precise matched-maturity spread.

- **Current spread** = current yield to maturity − the 30-Year Treasury yield.
- **Issue spread** remains whatever benchmark and spread each bond's own
  original SEC pricing document reported at issuance (a different,
  bond-specific benchmark, matched to that bond's maturity at the time).
- Because current spread and issue spread use two different benchmarks,
  **spread expansion is an approximation**, not a perfectly matched
  benchmark-to-benchmark comparison. It is a directional signal, not a
  precise like-for-like number.
- Yield to maturity itself is still always sourced externally (an SEC
  filing or a market data source) and never calculated internally, with
  or without this benchmark simplification.

With the recalibrated bands above and the four bonds with real market data
entered (Alphabet, Meta, and Oracle 2066 notes, plus CoreWeave's 2031
notes):

- **ADSI: 2.33 / 5.00 — WATCH**
- Alphabet: current spread +121.1 bps, expansion +26.1 bps → **Watch**
- Meta: current spread +193.9 bps, expansion +46.9 bps → **Watch**
- Oracle: current spread +268.2 bps, expansion +73.2 bps → **Elevated Watch**
- CoreWeave: current spread +668.1 bps, expansion **Pending** (no
  SEC-verified issue spread exists for this Rule 144A bond — see Sprint 5's
  notes — so it is correctly excluded from band classification and ADSI,
  not treated as zero or as any other placeholder)

The remaining seven bonds have no market data yet and correctly show
Pending throughout.

### Why "Biggest Changes This Month" and "ADSI History" are placeholders

Both require repeated historical snapshots (e.g. last month's spread vs.
this month's) that `bonds.csv` does not store — it only holds the current
snapshot. Rather than misusing spread expansion *since issuance* (which can
span years) as a stand-in for a monthly figure, both sections display an
explicit "not available yet" message. The code is structured with a
`get_monthly_history()` / `compute_monthly_changes()` pair of functions as a
seam for when real historical snapshots exist — no history storage system
was built in this sprint.

## Why market data is manual

Two earlier feasibility spikes (Sprints 2A and 2C) tested whether current
bond market data (price, yield) could be collected programmatically:

- **FINRA's official Query API** does not expose per-security trade data at
  all — only aggregate/index-level datasets (see Sprint 2A findings).
- **TradingView** does display the needed values on its bond pages, but its
  account/access policy explicitly and categorically prohibits automated
  data collection "regardless of intended purposes" (see Sprint 2C
  findings). Building a scraper against it was deliberately not done.

Given that, current market data is entered by hand into `bonds.csv` from
TradingView or another reputable displayed source, until a data source that
permits programmatic access is identified. This keeps every number in the
dashboard traceable to something a person actually read and typed in, rather
than something scraped in violation of a source's terms.

## calculations.py: the single source of truth

All of the following live in `calculations.py` and nowhere else:

- `calculate_current_spread_bps()` — current spread = current yield to
  maturity − the 30-Year Treasury yield (or a manually entered override).
- `calculate_spread_expansion_bps()` — spread expansion = current spread −
  issue spread.
- `classify_research_band()` — the Phase 0 Research Band for a bond, based
  only on its spread expansion since issuance:

  | Spread expansion | Band |
  |---|---|
  | below 0 bps | Stable |
  | 0 to below 50 bps | Watch |
  | 50 to below 150 bps | Elevated Watch |
  | 150 to below 300 bps | Stress |
  | 300 bps or more | High Stress |
  | missing data | Pending |

  **These are Phase 0 Research Bands based on spread widening since
  issuance — they are NOT credit ratings.**
- `calculate_adsi()` — averages the score (Stable=1 … High Stress=5) of
  every non-Pending band passed to it; Pending bonds are excluded from the
  average entirely, never treated as zero.
- `has_current_market_data()` — whether a bond row has current price/yield
  entered, handling both pandas `NaN` (from `app.py`'s DataFrame) and blank
  strings (from `main.py`/`save_snapshot.py`'s `csv.DictReader` rows).
- The shared vocabulary/constants: `STATUS_LEVELS`, `STATUS_COLORS`,
  `SEVERITY_RANK`, `STATUS_SORT_RANK`, `RISK_SCORE_MAP`,
  `RESEARCH_BANDS_DISCLAIMER`.

`main.py`, `app.py`, and `save_snapshot.py` all import from this module
rather than reimplementing any of it. **Nothing in this project should
ever hardcode a spread formula, a band label, or a threshold outside
`calculations.py`.** This was created specifically because `main.py` and
`app.py` had already drifted once (a band recalibration was applied to
`app.py` but not `main.py`, leaving them briefly disagreeing) — sharing
one module makes that class of bug structurally impossible going forward.

## Recording historical snapshots

`bonds.csv` remains the single manually-maintained **current** snapshot —
nothing in this project ever writes to it automatically. `history.csv` is
a separate, **append-only** historical log, written only by
`save_snapshot.py`.

Workflow:

1. Manually update `bonds.csv` with the latest price/yield read from a
   reputable source (see "Entering current market data" above).
2. Validate the dashboard — run `streamlit run app.py` (or `python main.py`)
   and confirm the numbers look right.
3. Run `python save_snapshot.py`. This reads `bonds.csv`, computes each
   bond's current spread, spread expansion, and Research Band via
   `calculations.py`, and appends one row per bond **that has current
   market data** to `history.csv` under one shared `snapshot_id`
   (`YYYYMMDD_HHMM`, based on when the script runs). Bonds with no market
   data are skipped, not added with blank values.
4. Confirm the printed summary (`snapshot_id`, rows added, issuers
   included, snapshot ADSI) matches what you expect, then check
   `history.csv` to confirm the rows were appended.

Guarantees `save_snapshot.py` enforces:

- **Never modifies `bonds.csv`** — strictly read-only.
- **Never overwrites, edits, or deletes an existing row** in `history.csv`
  — it only ever appends.
- **Refuses to run twice with the same `snapshot_id`** — since
  `snapshot_id` has one-minute granularity, running it twice within the
  same minute prints a `REFUSED` message and writes nothing, rather than
  creating a duplicate snapshot.
- **`snapshot_adsi` is identical across every row of the same snapshot** —
  it is computed once, from every bond in that snapshot, then copied onto
  each row.
- Every value is either taken from `bonds.csv` or computed via
  `calculations.py` — nothing is guessed, and missing values are written
  as blank cells, never invented.

## bonds.csv schema

Three zones of columns, left to right:

**Static facts** (known from the system specification for all 11 bonds):
`issuer`, `security_name`, `coupon_rate_pct`, `maturity_year`,
`primary_or_comparison`.

**SEC-verified issuance data** (populated only after extraction *and*
manual verification against the actual filing — currently three bonds
fully verified, one partial): `cusip`, `isin`, `maturity_date`,
`sec_data_status` (`verified`/`partial`/`pending`), `issue_price_pct`,
`issue_yield_pct`, `issue_spread_bps`, `treasury_benchmark`,
`treasury_benchmark_yield_pct`, `pricing_date`, `settlement_date`,
`aggregate_principal_amount_usd`, `sec_filing_url`.

**Manually-maintained current market data** (blank until someone reads a
source and types the values in): `current_price`, `current_yield_pct`,
`treasury_yield_pct`, `current_spread_bps`, `market_data_timestamp`,
`market_data_source`.

`current_spread_bps` is provided as a column in case a source ever displays
spread directly, but the dashboard does not require it — if left blank, it
is calculated from `current_yield_pct − treasury_yield_pct`, same as before.

`notes` records the verification status of both zones in plain English.

## Data status

SEC issuance data is verified for three bonds (Alphabet 5.750% due 2066,
Meta 6.450% due 2066, Oracle 6.850% due 2066) and partially available for a
fourth (CoreWeave 9.000% due 2031 — a Rule 144A private placement with no
public pricing term sheet; CUSIP, ISIN, issue yield, and issue spread are
not disclosed anywhere and are left blank rather than guessed).

Real current market data (manually read from TradingView on 2026-07-24) is
now entered for all four of those bonds, giving **ADSI: 2.33 / 5.00 —
WATCH**. The remaining seven bonds have no market data yet and correctly
display `Pending` throughout both `main.py` and `app.py`.

`main.py` and `app.py` now both import their calculations from
`calculations.py` and always agree — see "calculations.py: the single
source of truth" below. (Historical note: they briefly disagreed after a
band recalibration was applied only to `app.py`; that drift is what
prompted this refactor and is now structurally prevented.)

## How to run it

```bash
pip install -r requirements.txt

# Terminal table
python main.py

# Interactive dashboard
streamlit run app.py
```

## Entering current market data

To populate current market data for a bond, edit its row in `bonds.csv`:

1. Read the current price and yield to maturity from a reputable displayed
   source (e.g. TradingView) — do not calculate or estimate them.
2. Fill in `current_price` and `current_yield_pct`.
3. Fill in `treasury_yield_pct` with the **current 30-Year U.S. Treasury
   yield** — per the Sprint 5B methodology decision, every tracked bond
   uses this one fixed benchmark rather than a maturity-matched Treasury
   security (see "Fixed 30-Year Treasury benchmark" above).
4. Fill in `market_data_timestamp` (when the source displayed the value) and
   `market_data_source` (e.g. `"TradingView"`).
5. Save the file and re-run `main.py` or refresh the Streamlit app.

## Files in this project

- `calculations.py` — **the single source of truth** for spread
  calculations, Phase 0 Research Bands, and ADSI (see above). No other
  file defines a threshold, band label, or spread formula.
- `app.py` — the Streamlit research dashboard. Contains only UI/rendering
  logic and thin DataFrame plumbing; all calculation/classification is
  delegated to `calculations.py`.
- `main.py` — the terminal table. Previously had its own, independently
  drifted copy of the calculation logic (see "History: why this refactor
  happened" below); now imports everything from `calculations.py` and
  always agrees with `app.py`.
- `save_snapshot.py` — appends the current `bonds.csv` snapshot to
  `history.csv` (see "Recording historical snapshots" above). Also built
  entirely on `calculations.py`.
- `bonds.csv` — the manually-maintained current snapshot (unchanged by
  this refactor; no data was modified).
- `history.csv` — append-only historical log, created the first time
  `save_snapshot.py` is run. Not present until then.
- `sec_test.py`, `alphabet_2066_sec.json` — Sprint 2B's SEC extraction proof.
- `meta_2066_sec.json`, `oracle_2066_sec.json`, `coreweave_2031_sec.json`,
  `sprint5_summary.md` — Sprint 5's SEC extraction outputs.
- `finra_test.py`, `finra_sample.json` — Sprint 2A's FINRA feasibility spike.
- `tradingview_test.py`, `alphabet_2066_tradingview.json` — Sprint 2C's
  TradingView feasibility check (concluded: blocked by source policy, not a
  technical limitation).
- `requirements.txt` — `tabulate` (main.py), `streamlit`, `pandas`, `plotly`
  (app.py). `save_snapshot.py` and `calculations.py` use only the standard
  library plus `pandas`.
- `README.md` — this file.

## History: why this refactor happened

Two real bugs, both caused by the same root problem (duplicated
calculation logic, in two files, drifting apart), motivated moving
everything into `calculations.py`:

1. **The NaN/Pending bug.** `app.py`'s band classifier checked
   `if spread_expansion_bps is None`, but once a pandas column mixes real
   numbers with missing values, pandas silently converts Python `None` to
   float `NaN` — and `NaN is None` is `False` in Python. The check fell
   through to the function's fallback branch (the worst band), so any
   bond with no market data was misclassified as the *worst possible*
   band instead of Pending, once *any* other bond in the sheet had real
   data. This was invisible earlier because every bond was simultaneously
   Pending, so the column never picked up a mixed numeric dtype. Fixed by
   switching to `pd.isna()`.
2. **The label drift.** A later recalibration of the Phase 0 Research
   Bands (renaming Low/Normal/Elevated/High/Critical to Stable/Watch/
   Elevated Watch/Stress/High Stress, and loosening the thresholds) was
   applied to `app.py` but not `main.py`, since they were two independent
   copies of the same logic. `main.py` kept showing the old, more
   sensitive thresholds and labels until this refactor.

`calculations.py` makes both classes of bug structurally impossible going
forward: there is exactly one place spread/band/ADSI logic can be defined,
and `pd.isna()` is used consistently in it, with `has_current_market_data()`
additionally handling the fact that `main.py`/`save_snapshot.py` (plain
`csv.DictReader`) represent blank cells as empty strings, while `app.py`
(pandas) represents them as `NaN` — a mismatch that would otherwise have
been a third instance of the same category of bug.

## Known limitations

- Only three bonds have fully SEC-verified issuance data (Alphabet, Meta,
  Oracle 2066 notes); one is partial (CoreWeave, a Rule 144A private
  placement missing CUSIP/ISIN/yield/spread by nature, not by omission).
  The remaining seven bonds' issuance fields remain blank pending the same
  extraction-and-verification process.
- Only four bonds have current market data entered. The other seven
  correctly display `Pending` throughout — ADSI, Companies Under Stress,
  and the Heat Map only reflect the four pilot bonds so far.
- The fixed 30-Year Treasury benchmark makes spread expansion an
  approximation, not a matched-maturity comparison — by deliberate design,
  not an oversight, but worth remembering when interpreting the numbers.
- ADSI and bond-level status are both intentionally simplistic (spread
  expansion only) and are not a substitute for the full multi-factor risk
  score in the system specification, and are explicitly **not credit
  ratings**.
- "Biggest Changes This Month" and "ADSI History" (in `app.py`) are
  placeholders — `history.csv` now exists as of this refactor via
  `save_snapshot.py`, but neither dashboard section reads from it yet;
  wiring them up is a natural next step, not done in this refactor.
- No automated tests are included, consistent with the Phase 0 directive to
  prioritize speed over enterprise-grade rigor.
- This environment has no internet access to install `streamlit`/`plotly`,
  so `streamlit run app.py` could not be launched end-to-end here. Instead,
  `app.py` was syntax-checked (`py_compile`), and every calculation was
  validated by importing the actual `app.py` module (with
  `streamlit`/`plotly` stubbed out) and running it against the real,
  current `bonds.csv` — confirming all four pilot bonds' bands
  (Alphabet → Watch, Meta → Watch, Oracle → Elevated Watch,
  CoreWeave → Pending), the 2.33/WATCH ADSI score, and the issuer sort
  order exactly. `main.py` was re-run directly and produces identical
  results. `save_snapshot.py` was tested in an isolated copy of the
  project (never touching the real `bonds.csv` or creating a real
  `history.csv`) — confirmed it appends exactly the 4 bonds with market
  data, refuses a duplicate `snapshot_id` within the same minute without
  writing anything, and correctly appends a second, later snapshot without
  disturbing the first. Please run `streamlit run app.py` and
  `python save_snapshot.py` yourself as a final check in your own
  environment.

## Next steps (not part of this refactor — awaiting approval)

- Wire "Biggest Changes This Month" and "ADSI History" in `app.py` up to
  the now-existing `history.csv`.
- Extract and verify SEC issuance data for the remaining 7 bonds.
- Manually enter current market data for the remaining 7 bonds.
- Identify a data source for current market data that permits programmatic
  access, if daily automated collection is ever wanted again.
