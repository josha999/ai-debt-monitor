"""
AI Debt Monitor - Research Prototype (Phase 0)

The Streamlit research dashboard. All spread/band/ADSI calculation logic
lives in calculations.py (the single source of truth shared with main.py
and save_snapshot.py) - this file is UI/rendering only, plus the thin
DataFrame plumbing needed to call those shared functions row-by-row.

No database, no scheduler, no API layer, no data provider abstraction, no
history storage system beyond the append-only history.csv written by
save_snapshot.py. This still reads one local CSV file each time the app
runs or is refreshed.

Data honesty rules (enforced by calculations.py, used throughout here):
- Yield to maturity is never calculated here - it is either a value
  verified from an SEC filing (issue_yield_pct) or a value someone
  manually read off a market data source (current_yield_pct).
- current_spread_bps = current_yield_pct - treasury_yield_pct is a plain
  subtraction (not a yield estimate), calculated only when both inputs are
  present, unless bonds.csv already has a manually entered value.
- Any missing input displays as "Pending", never a guessed number.
- ADSI and issuer-level stress are calculated ONLY from bonds with a
  non-Pending research band. Pending bonds are excluded from the average,
  never treated as a score of zero or any other placeholder number.
- "Biggest Changes This Month" and "ADSI History" both require historical
  snapshots - see save_snapshot.py / history.csv. Both sections say so
  explicitly rather than reusing spread-expansion-since-issuance (a
  different, non-monthly quantity) to fake a monthly figure.

Run with:
    streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import calculations as calc

BONDS_CSV_PATH = Path(__file__).parent / "bonds.csv"

# Read-only. app.py never writes to history.csv - it is append-only and
# owned by save_snapshot.py.
HISTORY_CSV_PATH = Path(__file__).parent / "history.csv"

# Local aliases into calculations.py's shared constants, kept short for
# readability in the render functions below. calculations.py is the single
# source of truth for these - do not redefine them here.
STATUS_LEVELS = calc.STATUS_LEVELS
STATUS_COLORS = calc.STATUS_COLORS
SEVERITY_RANK = calc.SEVERITY_RANK
STATUS_SORT_RANK = calc.STATUS_SORT_RANK
RESEARCH_BANDS_DISCLAIMER = calc.RESEARCH_BANDS_DISCLAIMER

# calc.classify_composite_adsi_status() (the issuer-group Composite ADSI
# methodology) uses a different status vocabulary than the bond-level
# Phase 0 Research Bands ("ELEVATED" vs "Elevated Watch", uppercase
# throughout, etc). This is a display-only color mapping onto that
# vocabulary - it reuses calc.STATUS_COLORS's actual color values and adds
# no new thresholds or classification logic of its own.
COMPOSITE_ADSI_STATUS_COLORS = {
    "STABLE": STATUS_COLORS["Stable"],
    "WATCH": STATUS_COLORS["Watch"],
    "ELEVATED": STATUS_COLORS["Elevated Watch"],
    "STRESS": STATUS_COLORS["Stress"],
    "HIGH STRESS": STATUS_COLORS["High Stress"],
    "PENDING": STATUS_COLORS["Pending"],
}


# ---------------------------------------------------------------------------
# Data loading and bond-level calculation (unchanged from Sprint 3)
# ---------------------------------------------------------------------------


def load_bonds(csv_path: str) -> pd.DataFrame:
    """Read bonds.csv. Re-read on every rerun so the dashboard always
    reflects the latest file contents."""
    return pd.read_csv(csv_path)


def build_enriched_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    """Add every derived column the dashboard needs, leaving missing inputs
    as None/NaN (never guessed) rather than skipping rows.

    All financial calculation and classification logic is delegated to
    calculations.py - this function only wires DataFrame rows into those
    shared, plain-value functions.
    """
    df = raw.copy()
    df["current_spread_bps_calc"] = df.apply(
        lambda r: calc.calculate_current_spread_bps(
            r.get("current_yield_pct"), r.get("treasury_yield_pct"), r.get("current_spread_bps")
        ),
        axis=1,
    )
    df["spread_expansion_bps"] = df.apply(
        lambda r: calc.calculate_spread_expansion_bps(
            r["current_spread_bps_calc"], r.get("issue_spread_bps")
        ),
        axis=1,
    )
    df["risk_level"] = df["spread_expansion_bps"].apply(calc.classify_research_band)
    df["market_data_status"] = df.apply(
        lambda r: "Entered" if calc.has_current_market_data(r) else "Pending", axis=1
    )
    df["sec_data_status_label"] = df["sec_data_status"].fillna("pending").str.capitalize()
    return df


# ---------------------------------------------------------------------------
# ADSI (AI Debt Stress Index) - portfolio-level aggregation
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ADSI (AI Debt Stress Index) - portfolio-level aggregation
# ---------------------------------------------------------------------------
#
# calculate_adsi() and its classification thresholds live in
# calculations.py (calc.calculate_adsi). This dashboard calls it directly
# on the "risk_level" column - see main() below.


# ---------------------------------------------------------------------------
# Issuer-level aggregation ("Companies Under Stress" / heat map)
# ---------------------------------------------------------------------------


def aggregate_issuer_stress(df: pd.DataFrame, issuer_scores: dict[str, float | None]) -> pd.DataFrame:
    """One row per issuer, using the ADSI 2.0 Issuer Score and status
    (calc.calculate_composite_adsi_report / calc.classify_composite_adsi_status)
    - not the legacy "worst bond Research Band" logic.

    `issuer_scores` is the "issuer_scores" dict already computed by
    calc.calculate_composite_adsi_report() in main(); this function does
    not recompute or reimplement any scoring itself.

    Sorted most-to-least stressed by Issuer Score (highest first), ties
    broken alphabetically by issuer name, with issuers that have no
    computable Issuer Score ("Pending") sorted last.
    """
    rows = []
    for issuer, group in df.groupby("issuer", sort=False):
        issuer_score = issuer_scores.get(issuer)
        rows.append(
            {
                "issuer": issuer,
                "issuer_group": calc.get_issuer_group(issuer),
                "issuer_score": issuer_score,
                "status": calc.classify_composite_adsi_status(issuer_score),
                "bonds_tracked": len(group),
                "bonds_with_market_data": int((group["market_data_status"] == "Entered").sum()),
            }
        )
    result = pd.DataFrame(rows)
    result = result.sort_values(
        by=["issuer_score", "issuer"], ascending=[False, True], na_position="last", kind="stable"
    ).reset_index(drop=True)
    return result


# ---------------------------------------------------------------------------
# Formatting helpers - every one of these renders "Pending" for missing data
# ---------------------------------------------------------------------------


def fmt_pct(value) -> str:
    return "Pending" if pd.isna(value) else f"{float(value):.2f}%"


def fmt_bps(value) -> str:
    if pd.isna(value):
        return "Pending"
    value = float(value)
    return f"{value:+.0f} bps" if value != 0 else "0 bps"


def fmt_price(value) -> str:
    return "Pending" if pd.isna(value) else f"{float(value):.3f}"


def fmt_text(value) -> str:
    return "Pending" if pd.isna(value) or str(value).strip() == "" else str(value)


def status_badge_html(status: str, font_size: str = "0.85rem") -> str:
    """A small colored pill with the status name always shown as text
    (never color/emoji alone), for use inside markdown cards."""
    color = STATUS_COLORS.get(status, STATUS_COLORS["Pending"])
    return (
        f"<span style='display:inline-block; padding:0.15rem 0.6rem; "
        f"border-radius:1rem; background-color:{color}; color:#fff; "
        f"font-size:{font_size}; font-weight:600;'>{status}</span>"
    )


def composite_status_badge_html(status: str, font_size: str = "0.85rem") -> str:
    """Same visual treatment as status_badge_html, but colored using the
    ADSI 2.0 / Composite ADSI status vocabulary (STABLE / WATCH / ELEVATED
    / STRESS / HIGH STRESS / PENDING) via COMPOSITE_ADSI_STATUS_COLORS,
    for issuer-level (not bond-level) status."""
    color = COMPOSITE_ADSI_STATUS_COLORS.get(status, COMPOSITE_ADSI_STATUS_COLORS["PENDING"])
    return (
        f"<span style='display:inline-block; padding:0.15rem 0.6rem; "
        f"border-radius:1rem; background-color:{color}; color:#fff; "
        f"font-size:{font_size}; font-weight:600;'>{status}</span>"
    )


# ---------------------------------------------------------------------------
# Section 1: Overall AI Debt Stress (ADSI hero)
# ---------------------------------------------------------------------------


def _render_primary_composite_card(title: str, score: float | None, status: str) -> None:
    """The large, primary Composite ADSI card. Same visual treatment the
    single Overall ADSI hero used to have - larger than the secondary
    ADSI-H / ADSI-I cards below it."""
    color = COMPOSITE_ADSI_STATUS_COLORS.get(status, COMPOSITE_ADSI_STATUS_COLORS["PENDING"])
    score_display = f"{score:.2f} / 5.00" if score is not None else "Pending"

    st.markdown(
        f"""
        <div style='padding:1.1rem 1.75rem; border-radius:0.9rem;
                    background-color:{color}22; border:2px solid {color};
                    margin-bottom:0.6rem; display:flex; align-items:baseline;
                    justify-content:space-between; flex-wrap:wrap; gap:0.5rem;'>
          <div>
            <div style='font-size:1rem; text-transform:uppercase;
                        letter-spacing:0.08em; color:{color}; font-weight:700;
                        opacity:0.85;'>
              {title}
            </div>
            <div style='font-size:2.1rem; font-weight:800; color:{color};
                        line-height:1.1; margin-top:0.15rem;'>
              {status}
            </div>
          </div>
          <div style='font-size:3.75rem; color:{color}; font-weight:800;
                      white-space:nowrap; line-height:1.05;'>
            {score_display}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_composite_adsi_card(column, title: str, score: float | None, status: str) -> None:
    """One secondary Composite-ADSI-methodology KPI card (Hyperscalers /
    Infrastructure), smaller than the primary Composite ADSI card above.
    Rendering only - score and status are always values already computed
    by calculations.py."""
    color = COMPOSITE_ADSI_STATUS_COLORS.get(status, COMPOSITE_ADSI_STATUS_COLORS["PENDING"])
    score_display = f"{score:.2f} / 5.00" if score is not None else "Pending"

    column.markdown(
        f"""
        <div style='padding:1.1rem 1.25rem; border-radius:0.9rem;
                    background-color:{color}22; border:2px solid {color};
                    margin-bottom:0.3rem;'>
          <div style='font-size:0.8rem; text-transform:uppercase;
                      letter-spacing:0.08em; color:{color}; font-weight:700;
                      opacity:0.85;'>
            {title}
          </div>
          <div style='font-size:2.1rem; font-weight:800; color:{color};
                      line-height:1.1; margin-top:0.15rem;'>
            {status}
          </div>
          <div style='font-size:1.15rem; color:{color}; font-weight:700;
                      margin-top:0.2rem;'>
            {score_display}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_overall_adsi(
    adsi_h: float | None,
    adsi_h_status: str,
    adsi_i: float | None,
    adsi_i_status: str,
    composite_score: float | None,
    composite_status: str,
) -> None:
    """Composite ADSI KPI section: the issuer-group Composite ADSI
    (calc.calculate_composite_adsi_report / calc.calculate_composite_adsi)
    as the large, primary card, with its Hyperscalers (ADSI-H) and
    Infrastructure (ADSI-I) components as smaller secondary cards below
    it. All scores and statuses are passed in already computed by
    calculations.py - this function only renders them.
    """
    _render_primary_composite_card("Composite ADSI", composite_score, composite_status)

    col1, col2 = st.columns(2)
    _render_composite_adsi_card(col1, "Hyperscalers (ADSI-H)", adsi_h, adsi_h_status)
    _render_composite_adsi_card(col2, "Infrastructure (ADSI-I)", adsi_i, adsi_i_status)


# ---------------------------------------------------------------------------
# Section 2: Companies Under Stress
# ---------------------------------------------------------------------------


def render_companies_under_stress(issuer_df: pd.DataFrame) -> None:
    st.subheader("Issuer Stress Rank")
    st.caption(
        "Each issuer's Issuer Score and status come from the ADSI 2.0 "
        "issuer-group Composite ADSI methodology (calculations.py) - the "
        "average Bond Stress Score across that issuer's bonds with "
        "current market data - not the bond-level Research Band. Issuers "
        "with no bond market data yet show as Pending."
    )

    columns_per_row = 3
    rows_of_issuers = [
        issuer_df.iloc[i : i + columns_per_row] for i in range(0, len(issuer_df), columns_per_row)
    ]
    for chunk in rows_of_issuers:
        cols = st.columns(columns_per_row)
        for col, (_, issuer_row) in zip(cols, chunk.iterrows()):
            color = COMPOSITE_ADSI_STATUS_COLORS.get(
                issuer_row["status"], COMPOSITE_ADSI_STATUS_COLORS["PENDING"]
            )
            score_display = (
                "Pending" if pd.isna(issuer_row["issuer_score"]) else f"{issuer_row['issuer_score']:.2f}"
            )
            group_display = issuer_row["issuer_group"] or "Unclassified"
            col.markdown(
                f"""
                <div style='padding:1rem 1.1rem; border-radius:0.6rem;
                            background-color:{color}14; border:1px solid {color};
                            margin-bottom:0.75rem;'>
                  <div style='display:flex; justify-content:space-between;
                              align-items:center; margin-bottom:0.2rem;'>
                    <div style='font-size:1.1rem; font-weight:700;'>{issuer_row['issuer']}</div>
                    {composite_status_badge_html(issuer_row['status'], font_size="0.8rem")}
                  </div>
                  <div style='font-size:0.75rem; color:#9aa0a6; margin-bottom:0.6rem;'>
                    {group_display}
                  </div>
                  <div style='display:flex; gap:1.5rem; border-top:1px solid {color}33;
                              padding-top:0.5rem;'>
                    <div>
                      <div style='font-size:1.3rem; font-weight:700;'>{score_display}</div>
                      <div style='font-size:0.75rem; color:#9aa0a6;'>Issuer score</div>
                    </div>
                    <div>
                      <div style='font-size:1.3rem; font-weight:700;'>{issuer_row['bonds_tracked']}</div>
                      <div style='font-size:0.75rem; color:#9aa0a6;'>Bonds tracked</div>
                    </div>
                    <div>
                      <div style='font-size:1.3rem; font-weight:700;'>
                        {issuer_row['bonds_with_market_data']}/{issuer_row['bonds_tracked']}
                      </div>
                      <div style='font-size:0.75rem; color:#9aa0a6;'>With market data</div>
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# Section 3: Biggest Changes This Month
# ---------------------------------------------------------------------------


def get_monthly_history() -> pd.DataFrame | None:
    """Read history.csv (read-only - never written to here) and return
    every historical bond-level observation that has a valid (non-missing)
    spread_expansion_bps, with the columns needed to identify each bond
    and compare it over time: snapshot_date, issuer, security_name,
    cusip, isin, spread_expansion_bps.

    Returns None if history.csv is missing, empty, or contains no row
    with a valid spread_expansion_bps.
    """
    if not HISTORY_CSV_PATH.exists():
        return None
    try:
        raw = pd.read_csv(HISTORY_CSV_PATH)
    except (pd.errors.EmptyDataError, OSError):
        return None
    if raw.empty:
        return None

    required_columns = {
        "snapshot_date",
        "issuer",
        "security_name",
        "cusip",
        "isin",
        "spread_expansion_bps",
    }
    if not required_columns.issubset(raw.columns):
        return None

    valid = raw.dropna(subset=["spread_expansion_bps"]).copy()
    if valid.empty:
        return None

    valid["snapshot_date"] = pd.to_datetime(valid["snapshot_date"], errors="coerce")
    valid = valid.dropna(subset=["snapshot_date"])
    if valid.empty:
        return None

    return valid[
        ["snapshot_date", "issuer", "security_name", "cusip", "isin", "spread_expansion_bps"]
    ].reset_index(drop=True)


def _bond_identity(row: pd.Series) -> str:
    """Stable identifier for a bond across snapshots: ISIN if present,
    else CUSIP, else issuer + security_name. Never used to compare two
    different bonds against each other."""
    isin = row.get("isin")
    if isinstance(isin, str) and isin.strip():
        return f"isin:{isin.strip()}"
    cusip = row.get("cusip")
    if isinstance(cusip, str) and cusip.strip():
        return f"cusip:{cusip.strip()}"
    return f"issuer_security:{row.get('issuer', '')}|{row.get('security_name', '')}"


def compute_monthly_changes(history_df: pd.DataFrame | None) -> pd.DataFrame | None:
    """For each bond, compare its latest valid spread_expansion_bps
    observation against the immediately preceding valid observation for
    that same bond. Bonds with fewer than two valid observations are
    excluded - never backfilled or compared against a different bond.

    Returns the up-to-5 bonds with the largest absolute change, sorted by
    abs(change_bps) descending. Returns None if no bond has at least two
    valid observations.
    """
    if history_df is None or history_df.empty:
        return None

    working = history_df.copy()
    working["bond_id"] = working.apply(_bond_identity, axis=1)

    rows = []
    for _bond_id, group in working.groupby("bond_id", sort=False):
        ordered = group.sort_values("snapshot_date")
        if len(ordered) < 2:
            continue
        latest = ordered.iloc[-1]
        previous = ordered.iloc[-2]
        rows.append(
            {
                "issuer": latest["issuer"],
                "security_name": latest["security_name"],
                "previous_spread_expansion_bps": previous["spread_expansion_bps"],
                "latest_spread_expansion_bps": latest["spread_expansion_bps"],
                "change_bps": latest["spread_expansion_bps"] - previous["spread_expansion_bps"],
            }
        )

    if not rows:
        return None

    result = pd.DataFrame(rows)
    result["_abs_change_bps"] = result["change_bps"].abs()
    result = (
        result.sort_values("_abs_change_bps", ascending=False)
        .head(5)
        .drop(columns="_abs_change_bps")
        .reset_index(drop=True)
    )
    return result


def render_biggest_changes_this_month() -> None:
    st.subheader("Biggest Changes Since Previous Snapshot")
    changes_df = compute_monthly_changes(get_monthly_history())

    if changes_df is None:
        st.info(
            "Not enough historical data yet. A bond needs at least two "
            "historical snapshots with a valid spread expansion figure "
            "before it can appear here."
        )
        return

    st.caption(
        "Bonds ranked by the largest absolute change in spread expansion "
        "since issuance, comparing each bond's latest historical snapshot "
        "to its immediately preceding one. Positive = spread widening "
        "(deterioration); negative = spread tightening (improvement). "
        "Bonds with fewer than two historical observations are not shown."
    )

    display_df = pd.DataFrame(
        {
            "Issuer": changes_df["issuer"],
            "Bond": changes_df["security_name"],
            "Previous spread expansion": changes_df["previous_spread_expansion_bps"].apply(fmt_bps),
            "Latest spread expansion": changes_df["latest_spread_expansion_bps"].apply(fmt_bps),
            "Change": changes_df["change_bps"].apply(fmt_bps),
        }
    )
    st.dataframe(display_df, use_container_width=True, hide_index=True)



# ---------------------------------------------------------------------------
# Section 5: ADSI History (placeholder - no history yet)
# ---------------------------------------------------------------------------


def load_adsi_history() -> pd.DataFrame | None:
    """Read history.csv (read-only - never written to here) and return one
    row per snapshot_id with a complete ADSI 2.0 observation
    (snapshot_date, snapshot_adsi_composite, snapshot_adsi_h,
    snapshot_adsi_i), sorted chronologically.

    history.csv has one row per bond per snapshot, but
    snapshot_adsi_h/_i/_composite are identical across every bond row for
    a given snapshot_id (see save_snapshot.py), so the first row per
    snapshot_id is enough - no aggregation happens here.

    Snapshots missing any of the three ADSI 2.0 fields (e.g. the legacy
    2026-07-24 snapshot, saved before this methodology existed) are
    dropped, never backfilled or estimated. Returns None if history.csv
    is missing, empty, or contains no snapshot with a complete
    observation.
    """
    if not HISTORY_CSV_PATH.exists():
        return None
    try:
        raw = pd.read_csv(HISTORY_CSV_PATH)
    except (pd.errors.EmptyDataError, OSError):
        return None
    if raw.empty:
        return None

    required_columns = {
        "snapshot_id",
        "snapshot_date",
        "snapshot_adsi_composite",
        "snapshot_adsi_h",
        "snapshot_adsi_i",
    }
    if not required_columns.issubset(raw.columns):
        return None

    per_snapshot = raw.drop_duplicates(subset="snapshot_id", keep="first")
    valid = per_snapshot.dropna(
        subset=["snapshot_adsi_composite", "snapshot_adsi_h", "snapshot_adsi_i"]
    ).copy()
    if valid.empty:
        return None

    valid["snapshot_date"] = pd.to_datetime(valid["snapshot_date"], errors="coerce")
    valid = valid.dropna(subset=["snapshot_date"]).sort_values("snapshot_date")
    if valid.empty:
        return None

    return valid[
        ["snapshot_date", "snapshot_adsi_composite", "snapshot_adsi_h", "snapshot_adsi_i"]
    ].reset_index(drop=True)


def render_adsi_history() -> None:
    st.subheader("ADSI History")
    history_df = load_adsi_history()

    if history_df is None:
        st.info("No historical ADSI observations are available yet.")
        st.caption("Future versions will show how AI credit stress changes over time.")
        return

    chart_df = history_df.rename(
        columns={
            "snapshot_adsi_composite": "Composite ADSI",
            "snapshot_adsi_h": "Hyperscalers (ADSI-H)",
            "snapshot_adsi_i": "Infrastructure (ADSI-I)",
        }
    ).melt(id_vars="snapshot_date", var_name="Series", value_name="ADSI Score")

    fig = px.line(
        chart_df,
        x="snapshot_date",
        y="ADSI Score",
        color="Series",
        markers=True,
        labels={"snapshot_date": "Snapshot date", "ADSI Score": "ADSI Score (1-5)"},
        title="ADSI 2.0 history",
    )
    st.plotly_chart(fig, use_container_width=True)

    if len(history_df) == 1:
        st.caption(
            "Only one ADSI 2.0 snapshot has been saved so far - additional "
            "snapshots are needed to establish a trend."
        )


# ---------------------------------------------------------------------------
# Section 6: Bond Table (moved below research summary sections)
# ---------------------------------------------------------------------------


def render_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("Filters")

    issuers = sorted(df["issuer"].unique())
    selected_issuers = st.sidebar.multiselect("Issuer", issuers, default=issuers)

    maturity_years = sorted(df["maturity_year"].unique())
    min_year, max_year = int(min(maturity_years)), int(max(maturity_years))
    selected_range = st.sidebar.slider(
        "Maturity year range", min_year, max_year, (min_year, max_year)
    )

    universe_options = ["primary", "comparison"]
    selected_universe = st.sidebar.multiselect(
        "Bond type", universe_options, default=universe_options
    )

    filtered = df[
        df["issuer"].isin(selected_issuers)
        & df["maturity_year"].between(selected_range[0], selected_range[1])
        & df["primary_or_comparison"].isin(selected_universe)
    ]
    return filtered


def render_bond_table(df: pd.DataFrame) -> None:
    st.subheader("Bond Table")
    st.caption(f"'Risk level' column: {RESEARCH_BANDS_DISCLAIMER}")

    display_df = pd.DataFrame(
        {
            "Issuer": df["issuer"],
            "Bond": df["security_name"],
            "Type": df["primary_or_comparison"],
            "CUSIP": df["cusip"].apply(fmt_text),
            "Coupon": df["coupon_rate_pct"].apply(lambda v: f"{float(v):.3f}%"),
            "Maturity": df["maturity_year"],
            "Issue yield": df["issue_yield_pct"].apply(fmt_pct),
            "Issue spread": df["issue_spread_bps"].apply(fmt_bps),
            "Current price": df["current_price"].apply(fmt_price),
            "Current yield": df["current_yield_pct"].apply(fmt_pct),
            "Current spread": df["current_spread_bps_calc"].apply(fmt_bps),
            "Spread expansion": df["spread_expansion_bps"].apply(fmt_bps),
            "Risk level": df["risk_level"],
            "SEC data": df["sec_data_status_label"],
            "Market data": df["market_data_status"],
        }
    )
    st.dataframe(display_df, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Existing charts (unchanged logic, moved after research summary sections)
# ---------------------------------------------------------------------------


def render_charts(df: pd.DataFrame) -> None:
    st.subheader("Charts")

    chart_df = df[df["spread_expansion_bps"].notna()].copy()
    if chart_df.empty:
        st.info(
            "No bonds have both current yield and Treasury yield entered yet, "
            "so spread expansion cannot be charted. This is expected until "
            "market data is manually entered in bonds.csv."
        )
    else:
        chart_df["label"] = chart_df["issuer"] + " " + chart_df["security_name"]
        fig = px.bar(
            chart_df.sort_values("spread_expansion_bps"),
            x="spread_expansion_bps",
            y="label",
            orientation="h",
            color="risk_level",
            color_discrete_map=STATUS_COLORS,
            labels={"spread_expansion_bps": "Spread expansion (bps)", "label": "Bond"},
            title="Spread expansion since issuance",
        )
        st.plotly_chart(fig, use_container_width=True)

    coupon_fig = px.scatter(
        df,
        x="maturity_year",
        y="coupon_rate_pct",
        color="primary_or_comparison",
        hover_data=["issuer", "security_name"],
        labels={
            "maturity_year": "Maturity year",
            "coupon_rate_pct": "Coupon (%)",
            "primary_or_comparison": "Bond type",
        },
        title="Approved bond universe: coupon vs. maturity",
    )
    st.plotly_chart(coupon_fig, use_container_width=True)


# ---------------------------------------------------------------------------
# Section 7: Methodology
# ---------------------------------------------------------------------------


def render_methodology() -> None:
    st.subheader("Methodology")
    with st.expander("How the numbers on this page are calculated", expanded=False):
        st.markdown(
            """
**ADSI** stands for **AI Debt Stress Index** - this prototype's provisional,
portfolio-level research signal.

**Current spread (bps)** = current yield to maturity − the 30-Year U.S.
Treasury yield, ×100.

Starting Sprint 5B, this prototype deliberately uses **one fixed
benchmark for every tracked bond**: the current 30-Year U.S. Treasury
yield, entered manually into `treasury_yield_pct`. Bonds are **not**
matched to a Treasury security near their own remaining maturity - this
is a simplification made for speed and a consistent, comparable
calculation across the whole pilot universe, not an attempt at a precise
matched-maturity spread. Can also be entered directly as
`current_spread_bps` in `bonds.csv` if a source displays spread itself;
otherwise calculated only when both yield inputs have been manually
entered. Otherwise shown as *Pending*.

**Spread expansion (bps)** = current spread − spread at issuance.
The **issue spread** is whatever benchmark and spread were reported in
that bond's own original SEC pricing document at the time of issuance -
each bond's own issuance benchmark, not the fixed 30-Year Treasury used
for current spread. **Because the two sides of this subtraction use
different benchmarks, spread expansion here is an approximation, not a
perfectly matched benchmark-to-benchmark comparison.** It is a directional
signal (is this bond's financing premium wider or narrower than at
issuance?), not a precise like-for-like number. Calculated only when both
the current spread and the SEC-verified issue spread are available. This
is also a since-issuance figure, not a monthly one - see "Biggest Changes
This Month" below.

**Bond-level status** — a Phase 0 Research Band, based only on spread
expansion since issuance. **These are NOT credit ratings.** They are a
provisional, single-factor signal built to validate this prototype's
concept, recalibrated after reviewing the first real pilot data to be
far less sensitive than the original thresholds (which flagged
investment-grade issuers as "stressed" after only modest spread
widening):

| Spread expansion | Band |
|---|---|
| below 0 bps | Stable |
| 0 to below 50 bps | Watch |
| 50 to below 150 bps | Elevated Watch |
| 150 to below 300 bps | Stress |
| 300 bps or more | High Stress |
| missing data | Pending |

**Issuer-level stress** = the worst (highest-severity) non-Pending band
among that issuer's tracked bonds. If every bond for an issuer is
Pending, the issuer's status is Pending.

**ADSI score** = the average of all available (non-Pending) bond scores,
mapped Stable=1, Watch=2, Elevated Watch=3, Stress=4, High Stress=5.
Pending bonds are excluded from the average entirely - they are never
treated as a score of zero. If no bond has a calculable band, ADSI is
Pending.

**ADSI classification** (same Phase 0 Research Bands, portfolio-level):

| ADSI score | Status |
|---|---|
| 1.00 to below 1.50 | STABLE |
| 1.50 to below 2.50 | WATCH |
| 2.50 to below 3.50 | ELEVATED WATCH |
| 3.50 to below 4.50 | STRESS |
| 4.50 to 5.00 | HIGH STRESS |
| no valid bond scores | PENDING |

Issuer-group Composite ADSI methodology (calculations.py): each
bond's Absolute Spread Score and Spread Expansion Score blend
into a Bond Stress Score, averaged up to an Issuer Score, then a
Hyperscaler / Infrastructure group ADSI, then the Composite ADSI.

**These bands are Phase 0 Research Bands based on spread widening since
issuance - they are not credit ratings, and are not a substitute for one.**
A rating agency's assessment considers many factors (business risk,
leverage, liquidity, management, industry conditions, and more) that this
prototype does not model. This framework looks at exactly one thing:
how much a bond's spread over a single fixed Treasury benchmark has moved
since it was issued.

**Monthly history** is not available yet. "Biggest Changes This Month" and
"ADSI History" both require repeated historical snapshots, which this
prototype does not yet store - they display an explicit placeholder
instead of reusing since-issuance spread expansion as a substitute.

None of the above is the full multi-factor issuer credit risk score
described in the system specification (leverage, CapEx/FCF, financing
dependence, AI ROI visibility). It is a deliberately simple, transparent
Phase 0 research framework meant to validate the concept.

**Data sources**
- *SEC issuance data* (coupon, maturity, CUSIP/ISIN, issue price/yield/spread,
  Treasury benchmark at issuance) is extracted from official SEC EDGAR
  pricing term sheets (Form FWP) and verified against the filing before
  being entered. Currently verified for three bonds (Alphabet, Meta,
  Oracle 2066 notes); one bond (CoreWeave 2031 notes) was a Rule 144A
  private placement with no public pricing term sheet, so several fields
  remain unavailable rather than guessed.
- *Current market data* (current price, current yield, and the fixed
  30-Year Treasury yield) is entered **manually** by reading a reputable
  displayed source (e.g. TradingView) and typing the values into
  `bonds.csv`. This prototype does not scrape, automate, or
  programmatically collect this data - see project notes on why
  TradingView's terms of service rule that out.

**What is never done here**
- Yield to maturity is never calculated from a price, and never
  calculated internally under any circumstance. It is only ever a value
  that was explicitly stated in a filing (`issue_yield_pct`) or explicitly
  displayed by an external market data source and typed in by hand
  (`current_yield_pct`).
- No missing value is ever estimated or guessed, and Pending observations
  are never treated as zero. Missing inputs are always shown as *Pending*.
            """
        )


def render_footer_notes(df: pd.DataFrame) -> None:
    pending_market = int((df["market_data_status"] == "Pending").sum())
    if pending_market > 0:
        st.warning(
            f"{pending_market} of {len(df)} bonds are awaiting manual current "
            "market data entry in bonds.csv. Their current yield, current "
            "spread, spread expansion, and risk level display as Pending "
            "until that data is entered, and they are excluded from ADSI "
            "and issuer stress calculations."
        )


def render_branding_footer() -> None:
    history_df = load_adsi_history()
    if history_df is not None and not history_df.empty:
        latest_snapshot_date = history_df["snapshot_date"].max().strftime("%d %b %Y")
    else:
        latest_snapshot_date = "Not available"

    st.divider()
    st.markdown(
        f"""
        <div style='font-size:0.85rem; color:#9aa0a6; line-height:1.7;'>
          <strong>Created and maintained by</strong><br>
          Josh Dhokerker<br>
          Product Strategy &bull; AI &bull; Capital Markets<br><br>
          LinkedIn: <a href='https://www.linkedin.com/in/joshuadhokerker/' target='_blank'>https://www.linkedin.com/in/joshuadhokerker/</a><br>
          Email: <a href='mailto:josha1000@gmail.com'>josha1000@gmail.com</a><br><br>
          Latest Snapshot: {latest_snapshot_date}
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# KPI cards (secondary to the Overall ADSI hero)
# ---------------------------------------------------------------------------


def render_kpi_cards(df: pd.DataFrame) -> None:
    total_bonds = len(df)
    issuer_count = df["issuer"].nunique()
    sec_verified_count = int((df["sec_data_status"] == "verified").sum())
    market_entered_count = int((df["market_data_status"] == "Entered").sum())

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Bonds tracked", total_bonds)
    col2.metric("Issuers tracked", issuer_count)
    col3.metric("SEC data verified", f"{sec_verified_count} / {total_bonds}")
    col4.metric("Market data entered", f"{market_entered_count} / {total_bonds}")


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------


def main() -> None:
    st.set_page_config(page_title="AI Debt Monitor - Research Prototype", layout="wide")
    st.title("AI Debt Monitor")
    st.caption("Tracking credit-market signals across AI infrastructure and hyperscalers.")
    st.caption(
        "Research prototype (Phase 0, Sprint 4) - tracking AI-related corporate "
        "bond issuance and credit stress via the AI Debt Stress Index (ADSI)."
    )

    raw_df = load_bonds(str(BONDS_CSV_PATH))
    df = build_enriched_dataframe(raw_df)

    # Issuer-group Composite ADSI (calculations.py is the single source of
    # truth for this whole pipeline: bond scores -> issuer scores ->
    # ADSI-H / ADSI-I -> Composite ADSI). issuer_scores is also what
    # aggregate_issuer_stress() uses for the ADSI 2.0 Issuer Score/status
    # shown in Companies Under Stress and the heat map.
    composite_adsi_inputs = df[
        ["issuer", "current_yield_pct", "treasury_yield_pct", "issue_spread_bps", "current_spread_bps"]
    ].to_dict("records")
    composite_report = calc.calculate_composite_adsi_report(composite_adsi_inputs)
    issuer_scores = composite_report["issuer_scores"]
    adsi_h = composite_report["adsi_h"]
    adsi_i = composite_report["adsi_i"]
    composite_score = composite_report["composite_adsi"]
    composite_status = composite_report["composite_status"]
    adsi_h_status = calc.classify_composite_adsi_status(adsi_h)
    adsi_i_status = calc.classify_composite_adsi_status(adsi_i)

    issuer_df = aggregate_issuer_stress(df, issuer_scores)

    # 1. Overall AI Debt Stress
    render_overall_adsi(adsi_h, adsi_h_status, adsi_i, adsi_i_status, composite_score, composite_status)
    render_kpi_cards(df)
    st.divider()

    # 2. Issuer Stress Rank
    render_companies_under_stress(issuer_df)
    st.divider()

    # 3. Biggest Changes Since Previous Snapshot
    render_biggest_changes_this_month()
    st.divider()

    # 4. History placeholder
    render_adsi_history()
    st.divider()

    # 6. Bond Table (with existing sidebar filters) + existing charts
    filtered_df = render_filters(df)
    render_bond_table(filtered_df)
    st.divider()
    render_charts(filtered_df)
    st.divider()

    # 7. Methodology
    render_methodology()
    st.divider()

    render_footer_notes(df)
    render_branding_footer()


if __name__ == "__main__":
    main()
