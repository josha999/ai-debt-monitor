"""
AI Debt Monitor - Research Prototype (Phase 0)

calculations.py - the single source of truth for:
- current spread calculation
- spread expansion since issuance
- Phase 0 Research Band classification (bond-level and portfolio-level ADSI)
- the "has this bond got current market data" check

This module exists because bond-level calculation logic previously lived
independently in both app.py and main.py, and had already drifted (main.py
still used the original, more sensitive thresholds/labels after app.py was
recalibrated). Every script in this project (app.py, main.py,
save_snapshot.py) must import from here rather than reimplement any of
this logic, so all three always agree.

Values accepted by every function here may be plain Python `None` (e.g.
from main.py's csv.DictReader-based parsing) or pandas `NaN` (e.g. from
app.py's DataFrame-based parsing) - `pd.isna()` is used throughout because
it correctly treats both as "missing", whereas a plain `is None` check
does not catch pandas NaN (a real bug fixed in Sprint 5B; see below).

Data honesty rules enforced throughout this module:
- Yield to maturity is never calculated here, and never will be. It is
  only ever a value explicitly stated in an SEC filing (issue_yield_pct)
  or explicitly read from a market data source by a person
  (current_yield_pct). This module only ever subtracts already-observed
  yields/spreads from each other - it never estimates a yield.
- Any missing input produces None (never a guessed number), which callers
  render as "Pending".
- ADSI and issuer-level aggregation exclude Pending bonds entirely from
  any average - Pending is never treated as a score of zero.
"""

from __future__ import annotations

from typing import Iterable

import pandas as pd

# ---------------------------------------------------------------------------
# Phase 0 Research Bands - canonical vocabulary, thresholds, and colors
# ---------------------------------------------------------------------------
#
# These are PHASE 0 RESEARCH BANDS based only on spread widening since
# issuance - they are NOT credit ratings. Recalibrated to be far less
# sensitive than the original provisional bands, after review of the first
# real pilot data showed the original thresholds flagging investment-grade
# issuers as "stressed" after only modest, plausibly normal-market spread
# widening (e.g. Oracle at ~73 bps).
#
# Kept in Title Case; uppercased only by callers that explicitly want the
# uppercase display style (e.g. the dashboard's ADSI hero).

STATUS_LEVELS = ["Stable", "Watch", "Elevated Watch", "Stress", "High Stress", "Pending"]

STATUS_COLORS = {
    "Stable": "#2E7D32",
    "Watch": "#8BC34A",
    "Elevated Watch": "#F9A825",
    "Stress": "#EF6C00",
    "High Stress": "#C62828",
    "Pending": "#9E9E9E",
}

# Higher number = worse. Used to pick an issuer's "worst" bond status and
# to sort issuers/statuses from most to least stressed.
SEVERITY_RANK = {"High Stress": 5, "Stress": 4, "Elevated Watch": 3, "Watch": 2, "Stable": 1}

STATUS_SORT_RANK = {
    "High Stress": 0,
    "Stress": 1,
    "Elevated Watch": 2,
    "Watch": 3,
    "Stable": 4,
    "Pending": 5,
}

# Score used for ADSI averaging. Pending is deliberately absent from this
# map - calculate_adsi() relies on that to exclude Pending bonds.
RISK_SCORE_MAP = {"Stable": 1, "Watch": 2, "Elevated Watch": 3, "Stress": 4, "High Stress": 5}

RESEARCH_BANDS_DISCLAIMER = (
    "Phase 0 Research Bands based on spread widening since issuance. "
    "These are NOT credit ratings."
)


# ---------------------------------------------------------------------------
# Bond-level calculations
# ---------------------------------------------------------------------------


def calculate_current_spread_bps(
    current_yield_pct: float | None,
    treasury_yield_pct: float | None,
    manual_current_spread_bps: float | None = None,
) -> float | None:
    """Current spread in bps = current yield minus the Treasury yield, ×100.

    If a manually entered current_spread_bps is supplied (e.g. a source
    displayed a spread directly), it is used as-is and not recalculated.
    Otherwise the spread is derived from current_yield_pct and
    treasury_yield_pct - both already-observed numbers, so this is a
    subtraction, not an estimate.

    Returns None if the required inputs are missing.
    """
    if not pd.isna(manual_current_spread_bps):
        return float(manual_current_spread_bps)
    if pd.isna(current_yield_pct) or pd.isna(treasury_yield_pct):
        return None
    return (float(current_yield_pct) - float(treasury_yield_pct)) * 100


def calculate_spread_expansion_bps(
    current_spread_bps: float | None,
    issue_spread_bps: float | None,
) -> float | None:
    """Spread expansion since issuance = current spread minus spread at issuance.

    This is expansion SINCE ISSUANCE, which may span years - it must never
    be relabeled as a monthly figure by any caller.

    Returns None if either input is missing.
    """
    if pd.isna(current_spread_bps) or pd.isna(issue_spread_bps):
        return None
    return float(current_spread_bps) - float(issue_spread_bps)


def classify_research_band(spread_expansion_bps: float | None) -> str:
    """Phase 0 Research Band, based only on spread expansion since issuance.

    NOT a credit rating. See module docstring for the recalibration
    rationale.
    """
    if pd.isna(spread_expansion_bps):
        return "Pending"
    if spread_expansion_bps < 0:
        return "Stable"
    if spread_expansion_bps < 50:
        return "Watch"
    if spread_expansion_bps < 150:
        return "Elevated Watch"
    if spread_expansion_bps < 300:
        return "Stress"
    return "High Stress"


def _is_missing(value) -> bool:
    """True if value represents "no data", across every representation
    this project's callers use: Python None, pandas NaN, or a blank string
    (what csv.DictReader produces for an empty CSV cell - pd.notna("") is
    True, so pd.isna()/pd.notna() alone are not sufficient for raw
    dict-row callers like main.py and save_snapshot.py)."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return bool(pd.isna(value))


def has_current_market_data(row) -> bool:
    """Whether current market data has been manually entered for this bond.

    `row` may be a pandas Series (app.py, values NaN when blank) or a
    dict-like row such as one produced by csv.DictReader (main.py,
    save_snapshot.py, values "" when blank) - both are handled correctly.
    """
    return not _is_missing(row.get("current_price")) or not _is_missing(row.get("current_yield_pct"))


# ---------------------------------------------------------------------------
# ADSI (AI Debt Stress Index) - portfolio-level aggregation
# ---------------------------------------------------------------------------


def classify_adsi_score(score: float) -> str:
    """Map an average ADSI score (1-5) to the same Phase 0 Research Bands
    used at the bond level. Thresholds are fixed regardless of band label
    recalibrations - only the labels changed when bands were recalibrated.
    """
    if score < 1.5:
        return "Stable"
    if score < 2.5:
        return "Watch"
    if score < 3.5:
        return "Elevated Watch"
    if score < 4.5:
        return "Stress"
    return "High Stress"


def calculate_adsi(research_bands: Iterable[str]) -> tuple[float | None, str]:
    """ADSI score = average of RISK_SCORE_MAP values across bonds with a
    non-Pending research band. Pending bonds are excluded entirely - never
    treated as a score of zero or any other placeholder value.

    Accepts any iterable of band label strings (a pandas Series column, a
    plain Python list, etc.).

    Returns (score, status). score is None and status is "Pending" when no
    bond has a calculable band.
    """
    scores = [RISK_SCORE_MAP[band] for band in research_bands if band in RISK_SCORE_MAP]
    if not scores:
        return None, "Pending"
    score = sum(scores) / len(scores)
    return score, classify_adsi_score(score)


# ---------------------------------------------------------------------------
# Issuer-group Composite ADSI (Hyperscaler / Infrastructure)
# ---------------------------------------------------------------------------
#
# A second, separate ADSI methodology, additive to everything above and
# not a replacement for it. Groups issuers into "Hyperscaler" and
# "Infrastructure" tiers, scores each bond on both its absolute current
# spread level (tier-specific thresholds) and its spread expansion since
# issuance (shared thresholds), blends the two into a Bond Stress Score,
# then aggregates bond -> issuer -> group -> composite.
#
# Missing-data handling follows the same rules as the rest of this module:
# a bond with no computable current spread and/or issue spread does not
# contribute a Bond Stress Score at all (never treated as zero); an issuer
# with no contributing bonds does not contribute an Issuer Score; a group
# with no contributing issuers has no ADSI (None / "PENDING").

ISSUER_GROUPS: dict[str, str] = {
    "Alphabet": "Hyperscaler",
    "Amazon": "Hyperscaler",
    "Meta": "Hyperscaler",
    "Oracle": "Hyperscaler",
    "Broadcom": "Infrastructure",
    "AMD": "Infrastructure",
    "CoreWeave": "Infrastructure",
    "Nvidia": "Infrastructure",
    "Vertiv": "Infrastructure",
    "Marvell": "Infrastructure",
    "Equinix": "Infrastructure",
}


def get_issuer_group(issuer: str) -> str | None:
    """Return "Hyperscaler", "Infrastructure", or None for an unrecognized
    issuer name."""
    return ISSUER_GROUPS.get(issuer)


def classify_absolute_spread_score(current_spread_bps: float | None, issuer_group: str) -> int | None:
    """Absolute Spread Score (1-5), using tier-specific thresholds on the
    bond's current spread level. Returns None if current_spread_bps is
    missing.
    """
    if pd.isna(current_spread_bps):
        return None
    if issuer_group == "Hyperscaler":
        if current_spread_bps < 125:
            return 1
        if current_spread_bps < 200:
            return 2
        if current_spread_bps < 300:
            return 3
        if current_spread_bps < 450:
            return 4
        return 5
    if issuer_group == "Infrastructure":
        if current_spread_bps < 200:
            return 1
        if current_spread_bps < 350:
            return 2
        if current_spread_bps < 500:
            return 3
        if current_spread_bps < 750:
            return 4
        return 5
    raise ValueError(f"Unknown issuer_group: {issuer_group!r}")


def classify_spread_expansion_score(spread_expansion_bps: float | None) -> int | None:
    """Spread Expansion Score (1-5), same thresholds for every issuer.
    Returns None if spread_expansion_bps is missing.
    """
    if pd.isna(spread_expansion_bps):
        return None
    if spread_expansion_bps <= 0:
        return 1
    if spread_expansion_bps < 50:
        return 2
    if spread_expansion_bps < 100:
        return 3
    if spread_expansion_bps < 200:
        return 4
    return 5


def calculate_bond_stress_score(
    absolute_spread_score: int | None, spread_expansion_score: int | None
) -> float | None:
    """Bond Stress Score = 0.60 x Absolute Spread Score + 0.40 x Spread
    Expansion Score. Returns None (not a partial/renormalized score) if
    either component is missing - a Bond Stress Score is only reported
    when both of its inputs are actually known.
    """
    if absolute_spread_score is None or spread_expansion_score is None:
        return None
    return 0.60 * absolute_spread_score + 0.40 * spread_expansion_score


def calculate_issuer_score(bond_stress_scores: Iterable[float | None]) -> float | None:
    """Issuer Score = average Bond Stress Score across that issuer's bonds
    that have a computable score. Bonds with no score are excluded, never
    treated as zero. Returns None if the issuer has no computable bonds.
    """
    scores = [s for s in bond_stress_scores if s is not None]
    if not scores:
        return None
    return sum(scores) / len(scores)


def calculate_group_adsi(issuer_scores: Iterable[float | None]) -> float | None:
    """ADSI-H or ADSI-I = average Issuer Score across a group's issuers
    that have a computable score. Issuers with no score are excluded,
    never treated as zero. Returns None if the group has no computable
    issuers.
    """
    scores = [s for s in issuer_scores if s is not None]
    if not scores:
        return None
    return sum(scores) / len(scores)


def classify_composite_adsi_status(score: float | None) -> str:
    """ADSI Status for the Composite ADSI (and, equivalently, for ADSI-H
    or ADSI-I individually)."""
    if score is None:
        return "PENDING"
    if score < 1.50:
        return "STABLE"
    if score < 2.50:
        return "WATCH"
    if score < 3.50:
        return "ELEVATED"
    if score < 4.50:
        return "STRESS"
    return "HIGH STRESS"


def calculate_composite_adsi(
    adsi_h: float | None, adsi_i: float | None
) -> tuple[float | None, str]:
    """Composite ADSI = 0.50 x ADSI-H + 0.50 x ADSI-I.

    If one group has no computable ADSI, the composite falls back to the
    other group alone (renormalized weighting on the available group)
    rather than inventing a value for the missing one. If neither group
    has a computable ADSI, the composite is None / "PENDING".
    """
    if adsi_h is None and adsi_i is None:
        return None, "PENDING"
    if adsi_h is None:
        score = adsi_i
    elif adsi_i is None:
        score = adsi_h
    else:
        score = 0.50 * adsi_h + 0.50 * adsi_i
    return score, classify_composite_adsi_status(score)


def calculate_composite_adsi_report(bonds: Iterable[dict]) -> dict:
    """End-to-end issuer-group Composite ADSI calculation.

    `bonds` is an iterable of row dicts, each expected to already have
    parsed numeric-or-None values (e.g. a pandas DataFrame row, or a dict
    already run through the same parsing existing callers use) for the
    keys: "issuer", "current_yield_pct", "treasury_yield_pct",
    "issue_spread_bps", and optionally a manual "current_spread_bps"
    override - the same inputs calculate_current_spread_bps() and
    calculate_spread_expansion_bps() already expect. This function calls
    those two existing functions unchanged; it only adds the issuer-group
    scoring layer on top of them.

    Bonds whose issuer is not in ISSUER_GROUPS are ignored. Returns a dict
    with "issuer_scores" (dict of issuer -> Issuer Score or None),
    "adsi_h", "adsi_i", "composite_adsi", and "composite_status".
    """
    issuer_bond_scores: dict[str, list[float]] = {}

    for row in bonds:
        issuer = row.get("issuer")
        group = get_issuer_group(issuer)
        if group is None:
            continue

        current_spread_bps = calculate_current_spread_bps(
            row.get("current_yield_pct"),
            row.get("treasury_yield_pct"),
            row.get("current_spread_bps"),
        )
        spread_expansion_bps = calculate_spread_expansion_bps(
            current_spread_bps, row.get("issue_spread_bps")
        )
        absolute_spread_score = classify_absolute_spread_score(current_spread_bps, group)
        spread_expansion_score = classify_spread_expansion_score(spread_expansion_bps)
        bond_stress_score = calculate_bond_stress_score(absolute_spread_score, spread_expansion_score)

        if bond_stress_score is not None:
            issuer_bond_scores.setdefault(issuer, []).append(bond_stress_score)

    issuer_scores = {
        issuer: calculate_issuer_score(scores) for issuer, scores in issuer_bond_scores.items()
    }

    hyperscaler_scores = [
        score
        for issuer, score in issuer_scores.items()
        if ISSUER_GROUPS.get(issuer) == "Hyperscaler" and score is not None
    ]
    infrastructure_scores = [
        score
        for issuer, score in issuer_scores.items()
        if ISSUER_GROUPS.get(issuer) == "Infrastructure" and score is not None
    ]

    adsi_h = calculate_group_adsi(hyperscaler_scores)
    adsi_i = calculate_group_adsi(infrastructure_scores)
    composite_score, composite_status = calculate_composite_adsi(adsi_h, adsi_i)

    return {
        "issuer_scores": issuer_scores,
        "adsi_h": adsi_h,
        "adsi_i": adsi_i,
        "composite_adsi": composite_score,
        "composite_status": composite_status,
    }
