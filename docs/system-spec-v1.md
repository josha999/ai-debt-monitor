# AI Debt Monitor — System Specification v1.0

**Status:** Approved design baseline  
**Date:** 2026-07-26  
**Primary build environment:** Claude Code  
**Primary language:** Python  
**Application type:** Daily-updated research dashboard  
**Data frequency:** End-of-day / latest available business day  
**Initial scope:** Seven issuers, eight primary bonds, three comparison bonds

---

## 1. Purpose

AI Debt Monitor is a research system designed to test whether the corporate bond market identifies changes in the economics and credit risk of the AI investment cycle before the equity market reacts.

The system will track long-dated debt issued by major hyperscalers and AI-infrastructure companies, compare current financing conditions with conditions at issuance, and combine company-level credit signals into a market-level indicator.

The central hypothesis is:

> Persistent widening in credit spreads, especially after controlling for Treasury yields and general credit-market conditions, may indicate that credit investors are becoming less confident in the economic return, financing sustainability, or balance-sheet impact of the AI capital-investment cycle.

The system is not intended to estimate default probability alone. For highly rated issuers, it should detect deterioration in financial flexibility, funding costs, free-cash-flow coverage, and market confidence before solvency risk becomes material.

---

## 2. Version 1 Scope

### 2.1 Primary issuers

#### Hyperscalers
- Alphabet
- Amazon
- Meta

#### AI Infrastructure
- Oracle
- Broadcom
- AMD
- CoreWeave

Microsoft is excluded from version 1 because its available long-dated bond is not sufficiently connected to the current AI investment cycle.

### 2.2 Primary bonds

| Issuer | Primary security |
|---|---|
| Alphabet | 5.500% due 2046 |
| Alphabet | 5.750% due 2066 |
| Amazon | 6.250% due 2066 |
| Meta | 6.450% due 2066 |
| Oracle | 6.850% due 2066 |
| Broadcom | 5.200% due 2035 |
| AMD | 4.393% due 2052 |
| CoreWeave | 9.000% due 2031 |

### 2.3 Comparison bonds

Comparison bonds will be stored and updated but excluded from the headline ADSI calculation unless explicitly enabled.

| Issuer | Comparison security |
|---|---|
| Amazon | 5.550% due 2065 |
| Meta | 5.625% due 2055 |
| Oracle | 6.100% due 2065 |

### 2.4 Explicit exclusions from v1

- Real-time or intraday data
- Portfolio trading or order execution
- Default-probability modeling
- Full option-adjusted spread calculation from a complete spot curve
- Automated extraction of every bond issued by an issuer
- Automated NLP classification of use of proceeds
- Mobile application
- User accounts and multi-user permissions
- Paid data-vendor integration
- Prediction model claiming bond-market causality over equities

---

## 3. Core Research Questions

1. Are AI-related issuers increasing debt issuance volume or frequency?
2. Are company-level credit spreads widening relative to matched U.S. Treasury yields?
3. Is spread widening company-specific or explained by the broader investment-grade or high-yield market?
4. Which issuers are paying the highest incremental AI-related financing premium?
5. Is CapEx growing faster than free cash flow and operating cash flow?
6. Are debt, interest expense, or financing commitments rising faster than EBITDA?
7. Does bond-market deterioration precede equity-price declines, estimate revisions, or valuation compression?
8. Can a combined AI Debt Stress Index identify a turning point in the AI investment cycle?

---

## 4. Design Principles

### 4.1 Source transparency

Every externally sourced observation must store:

- source name
- source URL or document accession
- retrieval timestamp
- observation date
- parser version
- whether the value is raw, derived, estimated, or manually verified

### 4.2 Raw data is immutable

Raw downloaded files and responses must never be overwritten. Transformations create new normalized records.

### 4.3 Reproducibility

Every calculated metric must be reproducible from stored inputs. The system must not store only the final spread or score without preserving the source yield and benchmark rate.

### 4.4 Graceful degradation

The dashboard must remain usable when one source fails. Missing TRACE data must not prevent company financials, Treasury data, or issue metadata from updating.

### 4.5 No false precision

Stale or illiquid bond observations must be clearly labeled. A calculated spread based on an old trade must not be presented as a current market quote.

### 4.6 Separate facts from research classifications

Official terms such as coupon, maturity, size, and stated use of proceeds are facts. Fields such as AI relevance and risk classification are internal research judgments and must be labeled accordingly.

---

## 5. Data Architecture

The data model contains eight principal tables:

1. `issuers`
2. `bonds`
3. `bond_market_daily`
4. `treasury_curve_daily`
5. `credit_market_daily`
6. `issuer_financials_quarterly`
7. `issuer_guidance_events`
8. `alerts`

Supporting tables:

9. `data_sources`
10. `ingestion_runs`
11. `metric_definitions`
12. `index_daily`
13. `equity_market_daily`
14. `documents`

Recommended database for v1: **PostgreSQL**.

For local development, SQLite may be used temporarily, but production schemas and migrations should target PostgreSQL from the start.

---

## 6. Database Schema

## 6.1 `issuers`

One record per company.

| Field | Type | Required | Description |
|---|---|---:|---|
| `issuer_id` | UUID | yes | Internal primary key |
| `legal_name` | text | yes | Legal issuer name |
| `display_name` | text | yes | Dashboard name |
| `ticker` | text | no | Equity ticker |
| `cik` | text | no | SEC CIK, zero-padded |
| `tier` | enum | yes | `hyperscaler`, `ai_infrastructure` |
| `industry` | text | no | Internal category |
| `ai_exposure` | enum | yes | `direct`, `high`, `indirect` |
| `credit_profile` | enum | yes | `investment_grade`, `high_yield`, `unrated` |
| `active` | boolean | yes | Included in system |
| `created_at` | timestamp | yes | Audit field |
| `updated_at` | timestamp | yes | Audit field |

The `ai_exposure` field is retained because it describes the issuer rather than the reason a particular bond was selected.

---

## 6.2 `bonds`

One record per bond series.

| Field | Type | Required | Description |
|---|---|---:|---|
| `bond_id` | UUID | yes | Internal primary key |
| `issuer_id` | UUID | yes | Foreign key |
| `cusip` | text | no | Nine-character CUSIP |
| `isin` | text | no | Twelve-character ISIN |
| `security_name` | text | yes | Standardized label |
| `coupon_rate` | numeric | yes | Annual coupon percentage |
| `coupon_type` | enum | yes | Initially `fixed` |
| `issue_date` | date | yes | Settlement or issue date |
| `maturity_date` | date | yes | Legal maturity |
| `issue_size_usd` | numeric | no | Original principal amount |
| `issue_price` | numeric | no | Price as percentage of par |
| `issue_yield_pct` | numeric | no | Yield at issuance |
| `issue_spread_bps` | numeric | no | Spread stated at issuance |
| `benchmark_security` | text | no | Treasury benchmark stated in pricing document |
| `benchmark_yield_at_issue_pct` | numeric | no | Benchmark yield at issuance |
| `seniority` | text | no | Senior unsecured, secured, etc. |
| `offering_type` | enum | yes | `registered`, `144a`, `exchange`, `other` |
| `primary_or_comparison` | enum | yes | `primary`, `comparison` |
| `include_in_adsi` | boolean | yes | Headline index inclusion |
| `stated_use_of_proceeds` | text | no | Conservative summary from filing |
| `use_of_proceeds_document_id` | UUID | no | Source document |
| `prospectus_document_id` | UUID | no | Main prospectus/term sheet |
| `rating_sp` | text | no | Rating at latest observation |
| `rating_moodys` | text | no | Rating at latest observation |
| `rating_fitch` | text | no | Rating at latest observation |
| `rating_date` | date | no | Rating observation date |
| `active` | boolean | yes | Continue daily tracking |
| `created_at` | timestamp | yes | Audit field |
| `updated_at` | timestamp | yes | Audit field |

A `selection_reason` field is not required in v1.

---

## 6.3 `bond_market_daily`

One record per bond per market date.

| Field | Type | Required | Description |
|---|---|---:|---|
| `bond_id` | UUID | yes | Foreign key |
| `market_date` | date | yes | Observation date |
| `last_trade_price` | numeric | no | Last eligible trade |
| `last_trade_yield_pct` | numeric | no | Reported or calculated yield |
| `evaluated_price` | numeric | no | Optional evaluated price |
| `evaluated_yield_pct` | numeric | no | Optional evaluated yield |
| `selected_price` | numeric | no | Price chosen by quality rules |
| `selected_yield_pct` | numeric | no | Yield chosen by quality rules |
| `yield_source` | text | no | TRACE, evaluated source, manual |
| `trade_count_1d` | integer | no | Number of eligible trades |
| `volume_usd_1d` | numeric | no | Eligible reported volume |
| `trade_count_30d` | integer | no | Rolling value |
| `volume_usd_30d` | numeric | no | Rolling value |
| `trading_days_30d` | integer | no | Days containing eligible trades |
| `trade_count_90d` | integer | no | Rolling value |
| `volume_usd_90d` | numeric | no | Rolling value |
| `trading_days_90d` | integer | no | Days containing eligible trades |
| `days_since_last_trade` | integer | no | Staleness |
| `treasury_benchmark_years` | numeric | no | Exact/interpolated tenor |
| `treasury_yield_pct` | numeric | no | Matched Treasury yield |
| `raw_spread_bps` | numeric | no | Corporate yield minus Treasury yield |
| `issue_spread_change_bps` | numeric | no | Raw spread minus issue spread |
| `market_adjusted_spread_bps` | numeric | no | Company spread less broad-market spread |
| `spread_change_1d_bps` | numeric | no | Daily difference |
| `spread_change_5d_bps` | numeric | no | Five-business-day difference |
| `spread_change_20d_bps` | numeric | no | Approximately one month |
| `spread_change_ytd_bps` | numeric | no | Since prior year-end |
| `spread_zscore_60d` | numeric | no | Rolling standardized signal |
| `spread_zscore_252d` | numeric | no | Available after sufficient history |
| `liquidity_score` | numeric | no | 0–100 |
| `data_quality_score` | numeric | yes | 0–100 |
| `is_stale` | boolean | yes | Determined by rules |
| `source_id` | UUID | no | Source reference |
| `ingestion_run_id` | UUID | yes | Audit trail |
| `created_at` | timestamp | yes | Audit field |

Primary key: (`bond_id`, `market_date`).

---

## 6.4 `treasury_curve_daily`

| Field | Type | Required |
|---|---|---:|
| `market_date` | date | yes |
| `tenor_months` | integer | yes |
| `par_yield_pct` | numeric | yes |
| `source_id` | UUID | yes |
| `ingestion_run_id` | UUID | yes |

Store all available official Treasury tenors, not only 10-year and 30-year values.

---

## 6.5 `credit_market_daily`

Broad credit-market controls.

| Field | Type | Description |
|---|---|---|
| `market_date` | date | Observation date |
| `series_code` | text | FRED or source series |
| `series_name` | text | Human-readable label |
| `value` | numeric | Raw value |
| `unit` | text | Percent, basis points, index |
| `source_id` | UUID | Source |
| `ingestion_run_id` | UUID | Audit trail |

Initial series:

- ICE BofA U.S. Corporate Index OAS
- ICE BofA AAA U.S. Corporate Index OAS
- ICE BofA Single-A U.S. Corporate Index OAS
- ICE BofA BBB U.S. Corporate Index OAS
- ICE BofA U.S. High Yield Index OAS
- ICE BofA BB U.S. High Yield Index OAS
- ICE BofA Single-B U.S. High Yield Index OAS
- Optional maturity-bucket corporate yield/OAS series

The system must store the upstream series code in configuration rather than hard-code it in transformation logic.

---

## 6.6 `issuer_financials_quarterly`

One record per issuer per fiscal quarter.

| Field | Type | Required | Description |
|---|---|---:|---|
| `issuer_id` | UUID | yes | Foreign key |
| `fiscal_year` | integer | yes | Issuer fiscal year |
| `fiscal_quarter` | text | yes | Q1–Q4/FY |
| `period_end_date` | date | yes | Reporting period end |
| `filing_date` | date | yes | SEC filing date |
| `currency` | text | yes | Normally USD |
| `revenue` | numeric | no | Reported |
| `operating_income` | numeric | no | Reported |
| `ebitda_reported` | numeric | no | Only if reported |
| `ebitda_calculated` | numeric | no | Transparent internal calculation |
| `operating_cash_flow` | numeric | no | Cash from operations |
| `capex` | numeric | no | Capital expenditures |
| `free_cash_flow` | numeric | no | Operating cash flow minus CapEx |
| `cash_and_equivalents` | numeric | no | Period end |
| `short_term_investments` | numeric | no | Period end |
| `gross_debt` | numeric | no | Short- and long-term debt |
| `net_debt` | numeric | no | Gross debt less defined liquidity |
| `interest_expense` | numeric | no | Period amount |
| `debt_to_ebitda` | numeric | no | Prefer trailing twelve months |
| `net_debt_to_ebitda` | numeric | no | TTM |
| `ebitda_to_interest` | numeric | no | TTM interest coverage |
| `fcf_to_interest` | numeric | no | TTM |
| `capex_to_revenue` | numeric | no | Period |
| `capex_growth_yoy_pct` | numeric | no | Comparable period |
| `fcf_growth_yoy_pct` | numeric | no | Comparable period |
| `data_center_spend` | numeric | no | Only when separately disclosed |
| `purchase_commitments` | numeric | no | Relevant commitments |
| `lease_liabilities` | numeric | no | Optional |
| `source_document_id` | UUID | yes | Filing |
| `data_quality_score` | numeric | yes | 0–100 |
| `ingestion_run_id` | UUID | yes | Audit |

Primary key: (`issuer_id`, `period_end_date`).

### Financial definition rules

- `capex`: cash paid for property and equipment, including finance-lease additions only if the issuer consistently reports them and the field is clearly labeled.
- `free_cash_flow`: operating cash flow minus cash CapEx. Store issuer-reported FCF separately if later added.
- `gross_debt`: current debt plus long-term debt.
- `net_debt`: gross debt minus cash and cash equivalents. Short-term investments may be deducted only under a documented issuer-level policy.
- `EBITDA`: reported EBITDA takes priority. Otherwise calculate operating income plus depreciation and amortization using traceable XBRL facts.
- Ratios should use trailing-twelve-month values when possible.

---

## 6.7 `issuer_guidance_events`

Captures management statements and guidance that cannot be represented as standard financial facts.

| Field | Type | Description |
|---|---|---|
| `event_id` | UUID | Primary key |
| `issuer_id` | UUID | Foreign key |
| `event_date` | date | Announcement/call date |
| `event_type` | enum | `capex_guidance`, `funding`, `data_center`, `ai_roi`, `rating`, `other` |
| `period_referenced` | text | Fiscal year/quarter |
| `metric_name` | text | Example: expected CapEx |
| `lower_value` | numeric | Optional |
| `upper_value` | numeric | Optional |
| `unit` | text | USD, percent, etc. |
| `statement_summary` | text | Paraphrase, not long quotation |
| `sentiment` | enum | `positive`, `neutral`, `negative`, `mixed` |
| `source_document_id` | UUID | Filing/transcript/release |
| `manual_reviewed` | boolean | Required before dashboard display |

In v1 this table may be manually populated after source documents are identified.

---

## 6.8 `equity_market_daily`

Required for future lead/lag research, even if not displayed initially.

| Field | Type |
|---|---|
| `issuer_id` | UUID |
| `market_date` | date |
| `close_price` | numeric |
| `adjusted_close` | numeric |
| `daily_return_pct` | numeric |
| `return_5d_pct` | numeric |
| `return_20d_pct` | numeric |
| `realized_volatility_20d` | numeric |
| `market_cap` | numeric |
| `source_id` | UUID |

---

## 6.9 `index_daily`

Stores headline and sub-index results.

| Field | Type | Description |
|---|---|---|
| `market_date` | date | Observation |
| `index_code` | text | `ADSI`, `ADSI_HYPER`, `ADSI_INFRA` |
| `index_value` | numeric | Standardized index |
| `raw_component_value` | numeric | Before display transformation |
| `coverage_pct` | numeric | Weight with valid observations |
| `constituent_count` | integer | Valid bonds |
| `methodology_version` | text | Example `1.0` |
| `status` | enum | `final`, `partial`, `stale` |
| `ingestion_run_id` | UUID | Audit |

---

## 6.10 `documents`

| Field | Type | Description |
|---|---|---|
| `document_id` | UUID | Primary key |
| `issuer_id` | UUID | Optional |
| `document_type` | enum | 424B2, FWP, 10-Q, 10-K, 8-K, rating release, etc. |
| `accession_number` | text | SEC accession if applicable |
| `filing_date` | date | Filing date |
| `period_end_date` | date | Optional |
| `source_url` | text | Canonical source |
| `local_path` | text | Raw-file location |
| `sha256` | text | Integrity/deduplication |
| `retrieved_at` | timestamp | Download time |
| `parser_version` | text | Parser used |
| `parse_status` | enum | pending, success, partial, failed |

---

## 7. Data Sources and Acquisition

## 7.1 SEC EDGAR

Use for:

- Prospectuses and final prospectus supplements
- Free-writing prospectuses and pricing term sheets
- CUSIP and ISIN
- Coupon, maturity, issue size and issue price
- Yield and spread at issuance
- Stated use of proceeds
- 10-K, 10-Q and selected 8-K filings
- XBRL financial facts

Implementation:

- Use `data.sec.gov/submissions/CIK##########.json` for filing indexes.
- Use Company Facts and filing XBRL instances for financial extraction.
- Download the original filing document for every value that requires documentary evidence.
- Send a descriptive `User-Agent` with project name and contact email.
- Implement caching, retry logic and request throttling.
- Do not scrape SEC search-result HTML when an official API or filing index is available.

Important distinction:

EDGAR APIs make submissions and extracted XBRL facts accessible, but bond terms contained in prospectus text may still require document parsing and manual validation.

---

## 7.2 FINRA TRACE / Fixed Income API

Use for:

- Corporate bond transaction records
- Last eligible trade
- Trade count
- Reported volume
- Trade-derived yield where available
- Liquidity measurements

Architecture requirement:

`TraceProvider` must be an interface with replaceable implementations:

```text
TraceProvider
├── FinraApiProvider
├── FinraFileProvider
├── ManualCsvProvider
└── MockTraceProvider
```

Reason:

Programmatic access to FINRA Fixed Income API datasets may require access credentials and is governed by specific terms. Therefore the project must not assume anonymous unrestricted API access.

Initial implementation sequence:

1. Build the interface and database ingestion contract.
2. Build `ManualCsvProvider` using an agreed CSV schema.
3. Build `MockTraceProvider` for tests.
4. Add `FinraApiProvider` after credentials and dataset access are confirmed.
5. Retain the ability to replace FINRA with a licensed vendor later.

### Eligible trade filtering

The parser must preserve raw trade records before filtering. Derived daily data should exclude, where identifiable:

- cancelled or corrected trades superseded by later records
- non-secondary transactions
- trades without usable price
- trades identified as out-of-sequence when they would misrepresent the closing market
- duplicate disseminations

Filtering rules must be configuration-driven and documented after the actual FINRA dataset fields are inspected.

---

## 7.3 U.S. Treasury

Use the official Daily Treasury Par Yield Curve Rates.

Store every published tenor daily. The official curve is a par yield curve, not a corporate-bond-matched zero-coupon curve.

For v1, calculate benchmark yield using linear interpolation between adjacent Treasury par tenors based on the bond’s remaining maturity.

Example:

```text
Bond remaining maturity: 24.0 years
Treasury 20Y: 4.60%
Treasury 30Y: 4.80%

Interpolated benchmark:
4.60% + (24 - 20) / (30 - 20) × (4.80% - 4.60%)
= 4.68%
```

This metric must be labeled **raw Treasury spread**, not OAS.

For maturities above the longest published tenor, use the 30-year Treasury rate and set:

```text
benchmark_method = "30y_cap"
```

Do not extrapolate beyond 30 years in v1.

---

## 7.4 FRED / ICE BofA series

Use as broad-market controls, not as a substitute for company bond spreads.

The values are useful for:

- separating issuer-specific stress from market-wide credit widening
- building rating-matched relative-spread measures
- displaying macro context
- ADSI robustness checks

The relevant series and history availability must be verified during implementation. Series retention limits can change; therefore data should be downloaded and stored daily rather than fetched only on demand.

---

## 7.5 Equity data

A pluggable `EquityProvider` should support daily adjusted closing prices.

Possible v1 providers may include a free source or manually supplied CSV. The architecture must not make ADSI dependent on equity-data availability.

---

## 8. Bond Yield Selection

The daily bond yield is selected in this order:

1. Reliable evaluated end-of-day yield, if an approved provider is configured.
2. Yield based on the most recent eligible same-day TRACE trade.
3. Volume-weighted median yield from same-day eligible trades.
4. Previous valid observation carried forward only for display, never treated as a new market observation.

Store both:

- `observation_market_date`
- `last_actual_trade_date`

If a value is carried forward, `is_stale = true`.

### Staleness thresholds

Initial defaults:

| Credit profile | Warning | Critical |
|---|---:|---:|
| Investment grade | more than 3 business days | more than 7 business days |
| High yield / CoreWeave | more than 2 business days | more than 5 business days |

Stale observations are excluded from daily spread-change calculations and index calculations unless index coverage would otherwise fall below the minimum. Any fallback must be labeled.

---

## 9. Spread Calculations

## 9.1 Raw Treasury spread

```text
raw_spread_bps =
(selected_yield_pct - interpolated_treasury_yield_pct) × 100
```

Example:

```text
Bond yield: 6.15%
Matched Treasury yield: 4.70%
Raw spread: 145 bps
```

## 9.2 Spread expansion since issuance

```text
issue_spread_change_bps =
raw_spread_bps - issue_spread_bps
```

This is the primary intuitive dashboard metric.

Interpretation:

- Positive: financing-risk premium has widened since issuance.
- Negative: the bond trades at a tighter spread than at issuance.
- Zero: unchanged.

The dashboard must not compare current raw spread to issuance spread if the issuance metric was calculated using a materially different convention without labeling the methodological difference.

## 9.3 Market-adjusted spread

Two versions should be calculated.

### Change-adjusted version

```text
issuer_excess_change_bps =
change_in_bond_spread_bps
- change_in_relevant_market_OAS_bps
```

### Level-relative version

```text
market_adjusted_spread_bps =
raw_spread_bps
- relevant_market_OAS_bps
```

The change-adjusted version is preferred for alerts.

Rating mapping:

| Issuer rating | Broad control |
|---|---|
| AAA/AA | AAA or broad IG, depending on series availability |
| A | Single-A |
| BBB | BBB |
| BB | BB High Yield |
| B | Single-B High Yield |
| Unrated | Broad HY plus separate issuer-specific warning |

Use the median available public rating to assign the control bucket. If ratings disagree across investment-grade/high-yield boundaries, use the lower rating and flag `split_rating = true`.

---

## 10. Liquidity Score

The liquidity score is a 0–100 research-quality measure, not a market-risk score.

Proposed v1 calculation:

```text
Liquidity Score =
30% trade-frequency component
+ 30% volume component
+ 20% recency component
+ 20% price-dispersion component
```

### Components

#### Trade frequency
Percentile rank of `trading_days_30d / available_business_days_30d`.

#### Volume
Log-scaled percentile rank of 30-day reported volume among tracked bonds.

#### Recency
- 100 if traded today
- 85 if last trade was one business day ago
- 65 if two days ago
- 40 if three to five days ago
- 10 if older

#### Price dispersion
Lower dispersion around the daily median receives a higher score. Only calculate when enough trades exist.

Until adequate history is available, calculate liquidity using absolute rule thresholds and mark:

```text
liquidity_method = "provisional_v1"
```

Liquidity score affects data quality and ADSI weight, but it must never be interpreted as issuer credit quality.

---

## 11. Data Quality Score

Each daily bond observation receives a 0–100 score.

Suggested deductions:

| Condition | Deduction |
|---|---:|
| No same-day trade | −15 |
| Last trade older than warning threshold | −20 |
| Last trade older than critical threshold | −40 |
| Yield calculated from price rather than supplied | −5 |
| Missing CUSIP or unresolved identifier | −20 |
| Benchmark curve date mismatch | −20 |
| Only one small trade | −10 |
| Corrected/manual observation | −10 |
| Source unavailable and value carried forward | −30 |

Minimum quality for normal dashboard display: 60.  
Minimum quality for ADSI inclusion: 70.

---

## 12. AI Debt Stress Index — ADSI

## 12.1 Objective

ADSI should show whether credit stress across the tracked AI financing universe is increasing relative to each bond’s own normal behavior and the broader credit market.

It must not be a simple average of yields or spread levels. A high-yield issuer such as CoreWeave would dominate such an index for structural reasons.

## 12.2 Constituent signal

For each bond:

```text
company_signal_i,t =
0.60 × zscore(change in raw spread over 20 business days)
+ 0.25 × zscore(issuer excess spread change over 20 business days)
+ 0.15 × zscore(issue spread expansion level)
```

Initial z-score lookback:

- preferred: 252 valid observations
- fallback: 60 valid observations
- minimum: 40 valid observations

Winsorize each z-score to the interval `[-3, +3]`.

### Why these components?

- Twenty-day raw spread change detects current deterioration.
- Market-adjusted change distinguishes issuer stress from broad credit repricing.
- Expansion from issuance anchors the signal to the financing conditions under which the debt entered the market.

## 12.3 Bond weights

Base rule:

- Every issuer receives equal total weight.
- Alphabet’s two primary bonds split Alphabet’s issuer weight equally.
- Within an issuer, weights may later be adjusted by liquidity.

With seven issuers:

```text
issuer base weight = 1 / 7
```

Alphabet:

```text
2046 bond weight = 1 / 14
2066 bond weight = 1 / 14
```

Other issuers:

```text
bond weight = 1 / 7
```

Quality adjustment:

```text
effective_weight =
base_weight × min(1, data_quality_score / 80)
```

Re-normalize valid effective weights to sum to 1.

This prevents Alphabet from receiving double issuer weight simply because two maturities are tracked.

## 12.4 Index calculation

```text
ADSI_raw_t =
Σ effective_weight_i,t × company_signal_i,t
```

Display transformation:

```text
ADSI_t = 50 + 10 × ADSI_raw_t
```

Interpretation:

| ADSI | Interpretation |
|---:|---|
| below 35 | unusually favorable/tight credit conditions |
| 35–45 | improving |
| 45–55 | neutral |
| 55–65 | moderate stress |
| 65–75 | high stress |
| above 75 | exceptional stress |

These thresholds are provisional and must be recalibrated after collecting history.

## 12.5 Sub-indices

- `ADSI_HYPER`: Alphabet, Amazon, Meta
- `ADSI_INFRA`: Oracle, Broadcom, AMD, CoreWeave

The headline dashboard must show all three because stress may emerge first in leveraged AI infrastructure while hyperscaler credit remains stable.

## 12.6 Minimum coverage

- Final index: at least 80% effective weight available.
- Partial index: 60%–79.99%.
- No publication: below 60%.

---

## 13. Issuer Credit Risk Score

Separate from ADSI, each issuer receives a slower-moving 0–100 risk score.

Higher means greater risk.

Proposed weights:

| Component | Weight |
|---|---:|
| Current spread and spread trend | 30% |
| Leverage and interest coverage | 20% |
| CapEx versus free cash flow | 20% |
| Dependence on external financing | 15% |
| AI ROI visibility and management guidance | 15% |

### Initial component design

#### Credit market component
- spread percentile
- 20-day and 60-day spread changes
- issue-spread expansion
- rating-matched excess spread

#### Leverage component
- gross debt / TTM EBITDA
- net debt / TTM EBITDA
- EBITDA / TTM interest
- FCF / TTM interest

#### Investment burden
- CapEx / revenue
- CapEx growth
- CapEx / operating cash flow
- FCF margin
- multi-quarter FCF deterioration

#### External financing dependence
- debt issuance over trailing 12 months
- debt maturity schedule
- cash/CapEx coverage
- committed purchases and leases when disclosed

#### AI ROI visibility
Initially manual and evidence-based:
- explicit monetization metrics
- backlog or contracted revenue
- utilization commentary
- AI revenue guidance
- repeated upward CapEx guidance without proportional revenue/FCF visibility

The score should not be automated until the manual rubric is tested.

---

## 14. Alerts

Alerts are created only from valid observations.

### 14.1 Bond-market alerts

| Code | Rule |
|---|---|
| `SPREAD_1D` | Raw spread widens ≥15 bps in one business day |
| `SPREAD_5D` | Raw spread widens ≥25 bps in five business days |
| `SPREAD_20D` | Raw spread widens ≥35 bps in 20 business days |
| `ZSCORE_60D` | Spread z-score ≥2.0 |
| `ISSUE_EXPANSION` | Spread is ≥50 bps wider than at issuance |
| `MARKET_DIVERGENCE` | Issuer spread widens ≥25 bps more than rating control over 20 days |
| `LIQUIDITY_DROP` | Liquidity score falls by ≥25 points over 20 days |
| `STALE_DATA` | No eligible trade beyond critical threshold |

Thresholds are configurable.

### 14.2 Financial alerts

| Code | Rule |
|---|---|
| `CAPEX_FCF_GAP` | TTM CapEx growth exceeds TTM FCF growth by ≥25 percentage points |
| `FCF_NEGATIVE` | TTM free cash flow turns negative |
| `LEVERAGE_STEPUP` | Debt/EBITDA rises ≥0.5x year over year |
| `INTEREST_COVERAGE` | EBITDA/interest falls below issuer-specific threshold |
| `NEW_DEBT` | New material bond issuance detected |
| `CAPEX_GUIDANCE_UP` | Management raises CapEx guidance |
| `RATING_ACTION` | Downgrade, negative outlook or watch placement |

### 14.3 Cross-market alerts

| Code | Rule |
|---|---|
| `BOND_EQUITY_DIVERGENCE` | 20-day spread widens materially while equity return is positive |
| `CREDIT_LEADS_EQUITY` | Spread deterioration persists for a configured period before equity weakness |
| `INFRA_HYPER_DIVERGENCE` | ADSI Infrastructure exceeds ADSI Hyperscaler by ≥15 points |

The application should create alerts in the database and display them. External email/Telegram notifications are deferred.

---

## 15. Lead/Lag Research Module

This is an analytical module, not part of the daily production score in the first release.

### Initial tests

For each issuer and for ADSI:

1. Calculate changes in bond spread over 5, 20 and 60 business days.
2. Calculate future equity returns over 5, 20 and 60 business days.
3. Measure Spearman and Pearson correlations.
4. Run simple regressions:
   - future equity return on prior spread change
   - future equity volatility on prior spread change
5. Compare results before and after controlling for:
   - NASDAQ/S&P 500 return
   - broad investment-grade OAS change
   - Treasury-yield change
6. Use rolling windows to avoid relying on one full-period relationship.

No causal claim should be made from correlation alone.

---

## 16. Daily Pipeline

Recommended execution time: after U.S. market close, when all selected sources for the day are likely available.

### Pipeline stages

```text
1. start_ingestion_run
2. fetch_treasury_curve
3. fetch_credit_market_indices
4. fetch_trace_transactions
5. fetch_equity_prices
6. normalize_raw_data
7. select_daily_bond_observations
8. interpolate_treasury_benchmarks
9. calculate_spreads
10. calculate_liquidity_and_quality
11. calculate_rolling_metrics
12. calculate_ADSI_and_subindices
13. evaluate_alert_rules
14. run_validation_checks
15. publish_dashboard_snapshot
16. close_ingestion_run
```

### Quarterly pipeline

```text
1. check_new_SEC_filings
2. download_new_10Q_or_10K
3. extract_XBRL_facts
4. calculate_TTM_metrics
5. identify_guidance_documents
6. queue_manual_review
7. refresh_issuer_credit_scores
```

### New issuance pipeline

```text
1. detect relevant 424B / FWP / 8-K filing
2. download documents
3. parse security terms
4. compare identifiers against existing bonds
5. create review candidate
6. require manual approval before universe inclusion
```

---

## 17. Scheduler and Reliability

Recommended v1:

- GitHub Actions for a small hosted prototype, or
- cron/systemd on a persistent server, or
- a cloud scheduler invoking a container job.

The scheduling layer must be independent from business logic.

### Retry policy

- Network failure: exponential backoff, maximum five attempts.
- Source returns no current observation: record `no_data`, not `failed`.
- Parsing error: retain raw file and open a validation issue.
- Partial pipeline: calculate only metrics whose dependencies are valid.

### Idempotency

Running the same market date twice must update or upsert derived records without duplicating raw files or observations.

---

## 18. Application Architecture

Recommended repository:

```text
ai-debt-monitor/
├── README.md
├── pyproject.toml
├── .env.example
├── docker-compose.yml
├── alembic.ini
├── config/
│   ├── bonds.yaml
│   ├── issuers.yaml
│   ├── data_sources.yaml
│   ├── alerts.yaml
│   └── metric_definitions.yaml
├── data/
│   ├── raw/
│   ├── staging/
│   └── exports/
├── docs/
│   ├── system-spec-v1.md
│   ├── methodology.md
│   ├── data-dictionary.md
│   └── source-register.md
├── src/ai_debt_monitor/
│   ├── config.py
│   ├── db/
│   │   ├── models.py
│   │   ├── session.py
│   │   └── migrations/
│   ├── providers/
│   │   ├── sec.py
│   │   ├── treasury.py
│   │   ├── fred.py
│   │   ├── trace/
│   │   │   ├── base.py
│   │   │   ├── finra_api.py
│   │   │   ├── csv_provider.py
│   │   │   └── mock.py
│   │   └── equity/
│   ├── parsers/
│   │   ├── prospectus.py
│   │   ├── xbrl.py
│   │   └── trace.py
│   ├── services/
│   │   ├── spreads.py
│   │   ├── treasury_interpolation.py
│   │   ├── liquidity.py
│   │   ├── data_quality.py
│   │   ├── adsi.py
│   │   ├── risk_score.py
│   │   └── alerts.py
│   ├── pipelines/
│   │   ├── daily.py
│   │   ├── quarterly.py
│   │   └── issuance.py
│   ├── api/
│   │   └── main.py
│   └── dashboard/
│       └── app.py
└── tests/
    ├── unit/
    ├── integration/
    ├── fixtures/
    └── golden/
```

### Recommended stack

- Python 3.12+
- PostgreSQL
- SQLAlchemy 2
- Alembic
- Pydantic
- httpx
- pandas or Polars
- FastAPI
- Plotly Dash or Streamlit for v1 dashboard
- pytest
- Ruff
- mypy
- Docker Compose

Recommendation: use **Streamlit** for the first research dashboard because development speed is more important than a highly customized front end. Keep calculations outside Streamlit so the UI can later be replaced.

---

## 19. Dashboard v1

### 19.1 Overview page

- ADSI headline number and daily/weekly/monthly change
- ADSI Hyperscaler
- ADSI Infrastructure
- current alert count by severity
- index history chart
- constituent heat map
- spread-expansion ranking
- data coverage and staleness indicator

### 19.2 Bond table

Columns:

- issuer
- bond
- yield
- matched Treasury yield
- raw spread
- issue spread
- expansion since issue
- 1-day/5-day/20-day spread change
- liquidity score
- data quality
- last trade date
- rating
- primary/comparison status

### 19.3 Issuer page

- selected bond spread history
- comparison bond history if applicable
- stock price versus inverted credit spread
- CapEx, FCF and debt
- leverage and interest coverage
- recent filings and guidance events
- issuer risk score and component breakdown

### 19.4 Methodology page

Must explain:

- raw spread versus OAS
- issue-spread expansion
- ADSI methodology
- data sources
- stale data treatment
- index coverage
- limitations

---

## 20. Seed Data Requirements

The first seed file should include the approved primary and comparison bonds.

Required seed fields:

```yaml
issuer:
security_name:
coupon_rate:
issue_date:
maturity_date:
cusip:
isin:
issue_size_usd:
issue_price:
issue_yield_pct:
issue_spread_bps:
benchmark_security:
offering_type:
primary_or_comparison:
include_in_adsi:
rating_sp:
rating_moodys:
rating_fitch:
stated_use_of_proceeds:
prospectus_url:
pricing_document_url:
verification_status:
```

Any unresolved identifier or term must be stored as `null` with:

```yaml
verification_status: pending
```

Never guess a CUSIP, ISIN, rating or issue spread.

---

## 21. Validation Rules

### Identifier validation

- CUSIP length: 9
- ISIN length: 12
- U.S. ISIN generally begins with `US`
- unique CUSIP among active bonds
- unique ISIN among active bonds

### Term validation

- issue date precedes maturity
- coupon between 0% and 20% for the current universe
- issue price between 50 and 150
- issue yield between 0% and 25%
- issue size positive
- primary ADSI bond must have an issuer and maturity

### Market validation

- selected yield must be positive unless explicitly reviewed
- price changes above configured thresholds are flagged
- Treasury curve date cannot be after market date
- if current spread changes by more than 100 bps in one day, require review
- data-source timestamps must be stored

### Financial validation

- balance-sheet fields use period-end values
- cash-flow and income fields use period amounts
- quarterly and year-to-date facts must not be mixed
- TTM calculations must use non-overlapping quarters
- amended filings supersede prior extracted values but do not delete them

---

## 22. Testing Strategy

### Unit tests

- Treasury interpolation
- raw spread calculation
- issue-spread expansion
- market-adjusted spread
- staleness
- liquidity score
- data-quality score
- ADSI weights
- Alphabet split-weight treatment
- missing-data handling
- alert thresholds

### Integration tests

- SEC submissions fetch
- Treasury XML/CSV ingestion
- FRED ingestion
- manual TRACE CSV import
- database migrations
- complete daily pipeline using fixtures

### Golden-file tests

Store representative raw source documents and expected parsed outputs for:

- one registered investment-grade bond
- one Rule 144A/high-yield bond
- one SEC 10-Q
- one Treasury-rate response
- one TRACE transaction file

### Acceptance test

A single command should:

1. initialize the database
2. load seed issuers and bonds
3. ingest fixture data
4. calculate spreads and ADSI
5. open a functioning dashboard
6. show no unhandled exceptions

---

## 23. Security and Configuration

Never commit:

- API credentials
- FINRA credentials
- database passwords
- contact email secrets
- licensed raw datasets

Use environment variables and `.env.example`.

Every HTTP provider must define:

- timeout
- retry count
- user agent
- rate limit
- cache behavior

Raw filing documents are public, but licensed FINRA or vendor data must be stored and used according to the applicable agreement.

---

## 24. Observability

Each ingestion run must record:

- start and end time
- target market date
- provider status
- downloaded record count
- inserted/updated count
- warning count
- error count
- software version or git commit
- final status

Recommended logs: structured JSON.

Dashboard health panel:

- last successful daily run
- last successful Treasury update
- last successful TRACE update
- stale bond count
- index coverage
- unresolved validation issues

---

## 25. Implementation Phases

### Phase 1 — Foundation

- repository
- configuration
- PostgreSQL
- SQLAlchemy models
- Alembic migrations
- issuer and bond seed files
- tests and code quality tools

### Phase 2 — Public-source ingestion

- SEC filing discovery
- document registry
- Treasury ingestion
- FRED credit-index ingestion
- raw-file storage

### Phase 3 — Bond market adapter

- TRACE provider interface
- manual CSV importer
- raw transaction normalization
- daily market-observation selection
- liquidity and staleness

### Phase 4 — Metrics

- Treasury interpolation
- spreads
- expansion from issuance
- market adjustment
- rolling changes and z-scores
- ADSI and sub-indices

### Phase 5 — Company financials

- XBRL extraction
- issuer-specific mapping
- quarterly and TTM calculations
- manual guidance workflow

### Phase 6 — Dashboard

- overview
- bond table
- issuer pages
- methodology
- health/data-quality page

### Phase 7 — Alerts and research

- alert engine
- bond/equity divergence
- lead/lag analysis
- periodic research exports

---

## 26. Definition of Done for v1

Version 1 is complete when:

1. All approved bonds exist in the database with verified static terms or clearly marked unresolved fields.
2. Treasury and broad credit-market data update automatically each business day.
3. A TRACE-compatible data adapter can import daily bond transactions.
4. The system calculates selected yield, matched Treasury yield, raw spread and spread expansion.
5. Liquidity and data-quality scores are displayed.
6. ADSI and both sub-indices are calculated with coverage rules.
7. Quarterly company financials are stored for every issuer.
8. The dashboard displays overview, bonds, issuers, methodology and system health.
9. Alerts are persisted and visible.
10. All core calculations have unit tests.
11. Every displayed metric can be traced to its raw source.
12. The application can be launched locally through documented commands.

---

## 27. Known Limitations

- Raw Treasury spread is not a true option-adjusted spread.
- Long-duration bonds can be highly rate-sensitive even after simple Treasury matching.
- Sparse TRACE trading may make individual daily observations noisy.
- Reported TRACE volume can be capped or otherwise disseminated according to applicable rules.
- Ratings may lag market pricing.
- “Use of proceeds” language is often broad and may not prove that debt directly funded AI infrastructure.
- Company CapEx is not always separately attributable to AI.
- CoreWeave is structurally different from investment-grade hyperscalers.
- The short initial history of 2026 bonds limits z-score reliability.
- Lead/lag relationships may change across market regimes.

The dashboard must expose these limitations rather than hide them.

---

## 28. Approved Methodological Decisions

- Exclude Microsoft from v1.
- Track two Alphabet bonds but give Alphabet one total issuer weight.
- Use the latest approved 2026 bonds for Amazon, Meta and Oracle.
- Track Broadcom 2035 as its relevant longest recent issue.
- Retain older Amazon, Meta and Oracle bonds as comparison securities.
- Focus on spread expansion rather than absolute yield.
- Build a daily rather than real-time system.
- Use equal issuer weights in ADSI v1.
- Adjust weights for data quality.
- Keep TRACE integration modular.
- Preserve static metadata, daily market data and quarterly company data in separate tables.
- Build the first implementation in Claude Code from this specification.

---

## 29. Official Source Register

- SEC EDGAR APIs and developer documentation:
  - https://www.sec.gov/search-filings/edgar-application-programming-interfaces
  - https://data.sec.gov/
- FINRA Fixed Income data and API:
  - https://www.finra.org/finra-data/fixed-income
  - https://developer.finra.org/node/1171
  - https://developer.finra.org/specific-terms-fixed-income-data
- U.S. Treasury interest-rate statistics and feeds:
  - https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics
  - https://home.treasury.gov/treasury-daily-interest-rate-xml-feed
- FRED credit-spread series:
  - https://fred.stlouisfed.org/release?rid=209

---

## 30. Immediate Next Deliverable

The next deliverable is **Claude Code Build Prompt 01 — Foundation and Database**.

It should instruct Claude Code to:

- create the repository structure
- initialize Python tooling
- configure PostgreSQL and Docker Compose
- implement the first database models and migrations
- create issuer and bond YAML seed files
- add validation
- implement unit tests
- generate setup documentation
- avoid inventing unresolved bond identifiers
- stop before building external data ingestion or the dashboard
