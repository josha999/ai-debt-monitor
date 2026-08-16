"""
AI Debt Monitor - Research Prototype (Phase 0)

save_snapshot.py - reads the current bonds.csv snapshot and appends one
row per bond (that has current market data) to history.csv.

bonds.csv remains the single manually-maintained CURRENT snapshot - this
script never writes to it. history.csv is APPEND-ONLY with respect to
snapshot data: this script never edits or deletes an existing snapshot
row's values. The one exception is the one-time, value-preserving schema
migration described below, which only rewrites column layout, never a
recorded number.

All spread/score/ADSI calculations use calculations.py - the same module
app.py and main.py use - so a saved snapshot always agrees with what the
dashboard displayed at the moment it was saved. This script does not
reimplement any spread, score, or aggregation formula itself; it only
parses bonds.csv rows, calls calculations.py, and formats the results for
history.csv.

Each snapshot row records:

- the bond's identifying/static fields (issuer, issuer_group,
  security_name, cusip, isin)
- the bond's current market inputs, taken as-is from bonds.csv
  (current_price, current_yield_pct, treasury_benchmark)
- the bond's calculated spread fields (treasury_yield_pct,
  current_spread_bps, issue_spread_bps, spread_expansion_bps)
- the issuer-group Composite ADSI methodology's bond/issuer-level scores
  (absolute_spread_score, spread_expansion_score, bond_stress_score,
  issuer_score)
- that snapshot's group-level Composite ADSI figures (snapshot_adsi_h,
  snapshot_adsi_i, snapshot_adsi_composite, and their *_status labels)

There is no other, legacy bond-level ADSI figure and no research_band
column - the issuer-group Composite ADSI methodology is the only ADSI
this script records.

Snapshot-policy note on the Composite ADSI: calculations.py's
calculate_composite_adsi() falls back to whichever single group ADSI is
available if the other is missing, so that the *live dashboard* always
shows its best current estimate. A saved historical snapshot is held to a
stricter completeness standard: if either ADSI-H or ADSI-I cannot be
computed for a given snapshot, snapshot_adsi_composite is recorded as
PENDING rather than as a single-group estimate, so that history.csv never
contains a "Composite" figure that was actually only one group. This is a
recording-policy decision made in this script, not a change to the
weighted-average formula itself, which is still calculated by
calculations.py whenever both groups are available.

Schema migration note: an earlier version of this script wrote history.csv
with a different (older) set of columns. Before appending a new snapshot,
this script checks the existing header. If it does not already match the
current schema, the file is rewritten once with the current header:
every existing row is preserved and every value that has a same-named
column in the new schema is carried over unchanged; columns that are new
in this schema (e.g. issuer_group, treasury_benchmark, and every score/
ADSI column added by this sprint) are written blank for those older rows,
since they cannot be safely reconstructed from what was originally saved.
No historical row is ever deleted, and no carried-over value is ever
altered.

Run with:
    python save_snapshot.py
"""

import csv
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import calculations as calc

BONDS_CSV_PATH = Path(__file__).parent / "bonds.csv"
HISTORY_CSV_PATH = Path(__file__).parent / "history.csv"

HISTORY_COLUMNS = [
    "snapshot_id",
    "snapshot_date",
    "snapshot_timestamp",
    "issuer",
    "issuer_group",
    "security_name",
    "cusip",
    "isin",
    "current_price",
    "current_yield_pct",
    "treasury_benchmark",
    "treasury_yield_pct",
    "current_spread_bps",
    "issue_spread_bps",
    "spread_expansion_bps",
    "absolute_spread_score",
    "spread_expansion_score",
    "bond_stress_score",
    "issuer_score",
    "snapshot_adsi_h",
    "snapshot_adsi_i",
    "snapshot_adsi_composite",
    "snapshot_adsi_h_status",
    "snapshot_adsi_i_status",
    "snapshot_adsi_composite_status",
    "market_data_source",
    "notes",
]


def parse_optional_float(value: str) -> float | None:
    """Convert a CSV field to a float, or None if it is blank. Never
    invents a value - a blank field stays a blank (missing) value."""
    value = (value or "").strip()
    if value == "":
        return None
    return float(value)


def load_bonds(csv_path: Path) -> list[dict[str, Any]]:
    """Read bonds.csv into a list of raw row dictionaries. Read-only -
    this script never writes back to bonds.csv."""
    with csv_path.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        return list(reader)


def migrate_history_schema(history_path: Path) -> None:
    """Rewrite history.csv to the current HISTORY_COLUMNS schema if its
    existing header does not already match it.

    Every existing row is preserved. For each old row, any column whose
    name also exists in HISTORY_COLUMNS is carried over unchanged; any
    column that is new in this schema (not present in the old header) is
    written blank for that row, since it cannot be safely reconstructed
    from what was originally saved. No row is ever dropped, added, or
    reordered, and no carried-over value is ever changed. If the file
    does not exist yet, or its header already matches HISTORY_COLUMNS,
    nothing is done.
    """
    if not history_path.exists():
        return

    with history_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if not rows:
        return

    existing_header = rows[0]
    if existing_header == HISTORY_COLUMNS:
        return

    old_data_rows = rows[1:]
    migrated_rows = [
        {column: old_row.get(column, "") for column in HISTORY_COLUMNS}
        for old_row in (dict(zip(existing_header, data_row)) for data_row in old_data_rows)
    ]

    with history_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_COLUMNS)
        writer.writeheader()
        writer.writerows(migrated_rows)


def build_snapshot_row(raw_row: dict[str, Any], snapshot_id: str, snapshot_timestamp: str) -> dict[str, Any] | None:
    """Compute one bond's snapshot row using calculations.py, or return
    None if the bond has no current market data (such bonds are not added
    to history.csv at all).

    Values in the returned dict are kept as raw Python types (float / int
    / None / str), not yet formatted for CSV - "issuer_score" and the
    "snapshot_adsi_*" fields are filled in later by main() once every
    bond in the snapshot is known, and formatting to CSV strings happens
    last, in format_row_for_csv().
    """
    if not calc.has_current_market_data(raw_row):
        return None

    issuer = raw_row.get("issuer", "")
    issuer_group = calc.get_issuer_group(issuer)

    current_yield_pct = parse_optional_float(raw_row.get("current_yield_pct", ""))
    treasury_yield_pct = parse_optional_float(raw_row.get("treasury_yield_pct", ""))
    issue_spread_bps = parse_optional_float(raw_row.get("issue_spread_bps", ""))
    manual_current_spread_bps = parse_optional_float(raw_row.get("current_spread_bps", ""))
    current_price = parse_optional_float(raw_row.get("current_price", ""))

    current_spread_bps = calc.calculate_current_spread_bps(
        current_yield_pct, treasury_yield_pct, manual_current_spread_bps
    )
    spread_expansion_bps = calc.calculate_spread_expansion_bps(current_spread_bps, issue_spread_bps)

    # Issuer-group Composite ADSI bond-level scores. absolute_spread_score
    # needs a known issuer_group (its thresholds are tier-specific), so it
    # is only computed when the issuer is recognized by calculations.py.
    absolute_spread_score = None
    if issuer_group is not None:
        absolute_spread_score = calc.classify_absolute_spread_score(current_spread_bps, issuer_group)
    spread_expansion_score = calc.classify_spread_expansion_score(spread_expansion_bps)
    bond_stress_score = calc.calculate_bond_stress_score(absolute_spread_score, spread_expansion_score)

    return {
        "snapshot_id": snapshot_id,
        "snapshot_date": None,  # filled in with the dashed YYYY-MM-DD form by main()
        "snapshot_timestamp": snapshot_timestamp,
        "issuer": issuer,
        "issuer_group": issuer_group,
        "security_name": raw_row.get("security_name", ""),
        "cusip": raw_row.get("cusip", "") or "",
        "isin": raw_row.get("isin", "") or "",
        "current_price": current_price,
        "current_yield_pct": current_yield_pct,
        "treasury_benchmark": raw_row.get("treasury_benchmark", "") or "",
        "treasury_yield_pct": treasury_yield_pct,
        "current_spread_bps": current_spread_bps,
        "issue_spread_bps": issue_spread_bps,
        "spread_expansion_bps": spread_expansion_bps,
        "absolute_spread_score": absolute_spread_score,
        "spread_expansion_score": spread_expansion_score,
        "bond_stress_score": bond_stress_score,
        "issuer_score": None,  # filled in by main() once every issuer's bonds are known
        "snapshot_adsi_h": None,  # filled in by main()
        "snapshot_adsi_i": None,  # filled in by main()
        "snapshot_adsi_composite": None,  # filled in by main()
        "snapshot_adsi_h_status": None,  # filled in by main()
        "snapshot_adsi_i_status": None,  # filled in by main()
        "snapshot_adsi_composite_status": None,  # filled in by main()
        "market_data_source": raw_row.get("market_data_source", "") or "",
        "notes": raw_row.get("notes", "") or "",
    }


def format_row_for_csv(row: dict[str, Any]) -> dict[str, str]:
    """Convert one fully-populated raw snapshot row into the string values
    csv.DictWriter should write. Missing (None) values become a blank
    field - never a guessed or placeholder number."""

    def blank_if_none(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float):
            return str(round(value, 4))
        return str(value)

    return {column: blank_if_none(row.get(column)) for column in HISTORY_COLUMNS}


def existing_snapshot_ids(history_path: Path) -> set[str]:
    """Read the snapshot_id column of an existing history.csv, if any.
    Used only to detect and prevent duplicate snapshot_id values - never
    to modify or delete existing rows."""
    if not history_path.exists():
        return set()
    with history_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return {row["snapshot_id"] for row in reader}


def append_rows(history_path: Path, rows: list[dict[str, str]]) -> None:
    """Append rows to history.csv, writing a header only if the file is
    new. Never truncates, rewrites, or reorders existing rows."""
    file_exists = history_path.exists()
    with history_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)


def compute_issuer_scores(snapshot_rows: list[dict[str, Any]]) -> dict[str, float | None]:
    """Issuer Score per issuer represented in this snapshot, via
    calculations.calculate_issuer_score(). Bonds without a computable
    bond_stress_score do not contribute (never treated as zero)."""
    bond_stress_scores_by_issuer: dict[str, list[float]] = {}
    for row in snapshot_rows:
        if row["bond_stress_score"] is None:
            continue
        bond_stress_scores_by_issuer.setdefault(row["issuer"], []).append(row["bond_stress_score"])

    return {
        issuer: calc.calculate_issuer_score(scores) for issuer, scores in bond_stress_scores_by_issuer.items()
    }


def compute_group_adsi(issuer_scores: dict[str, float | None], group: str) -> float | None:
    """ADSI-H or ADSI-I for this snapshot, via
    calculations.calculate_group_adsi(). Issuers with no computable Issuer
    Score, or not belonging to `group`, do not contribute."""
    scores_in_group = [
        score
        for issuer, score in issuer_scores.items()
        if calc.get_issuer_group(issuer) == group and score is not None
    ]
    return calc.calculate_group_adsi(scores_in_group)


def compute_composite_adsi(adsi_h: float | None, adsi_i: float | None) -> tuple[float | None, str]:
    """Composite ADSI for this snapshot.

    Uses calculations.calculate_composite_adsi() for the actual 0.50/0.50
    blend whenever both ADSI-H and ADSI-I are available. If either is
    missing, this snapshot records the composite as PENDING rather than
    the single-group fallback calculate_composite_adsi() would otherwise
    return - see the module docstring for why. This is a snapshot
    recording-policy choice, not a reimplementation of the blend formula.
    """
    if adsi_h is None or adsi_i is None:
        return None, "PENDING"
    return calc.calculate_composite_adsi(adsi_h, adsi_i)



def derive_snapshot_metadata(raw_rows: list[dict[str, Any]]) -> tuple[str, str, str]:
    """Derive the shared snapshot metadata from the newest market-data
    timestamp in bonds.csv, rather than from the time this script happens
    to be run.

    This keeps historical charts aligned to when the quoted market data
    was observed. Each bond's exact market_data_timestamp remains in
    bonds.csv; the shared snapshot timestamp is the latest observation in
    the batch.

    Expected timestamp examples include:
        2026-08-14 23:16 GMT+3

    If no parseable market-data timestamp exists, fall back to the local
    execution time rather than inventing an as-of date.
    """
    candidates: list[tuple[datetime, str]] = []

    for row in raw_rows:
        raw_ts = (row.get("market_data_timestamp", "") or "").strip()
        match = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})", raw_ts)
        if not match:
            continue
        parsed = datetime.strptime(
            f"{match.group(1)} {match.group(2)}:{match.group(3)}",
            "%Y-%m-%d %H:%M",
        )
        candidates.append((parsed, raw_ts))

    if candidates:
        latest_dt, latest_raw_ts = max(candidates, key=lambda item: item[0])
        snapshot_id = latest_dt.strftime("%Y%m%d_%H%M")
        snapshot_date = latest_dt.strftime("%Y-%m-%d")
        snapshot_timestamp = latest_raw_ts
        return snapshot_id, snapshot_date, snapshot_timestamp

    now = datetime.now().astimezone()
    return (
        now.strftime("%Y%m%d_%H%M"),
        now.strftime("%Y-%m-%d"),
        now.isoformat(timespec="seconds"),
    )

def main() -> None:
    migrate_history_schema(HISTORY_CSV_PATH)

    raw_rows = load_bonds(BONDS_CSV_PATH)
    snapshot_id, snapshot_date, snapshot_timestamp = derive_snapshot_metadata(raw_rows)

    if snapshot_id in existing_snapshot_ids(HISTORY_CSV_PATH):
        print(
            f"REFUSED: snapshot_id '{snapshot_id}' already exists in "
            f"{HISTORY_CSV_PATH.name}. Nothing was written - history.csv "
            "is append-only and snapshot_id values must be unique. Wait "
            "at least one minute (snapshot_id has minute granularity) and "
            "run this script again."
        )
        return

    snapshot_rows = []
    for raw_row in raw_rows:
        row = build_snapshot_row(raw_row, snapshot_id, snapshot_timestamp)
        if row is not None:
            row["snapshot_date"] = snapshot_date
            snapshot_rows.append(row)

    if not snapshot_rows:
        print(
            "No bonds currently have market data entered in bonds.csv - "
            "nothing to snapshot. history.csv was not modified."
        )
        return

    # Issuer-group Composite ADSI: issuer_score -> ADSI-H / ADSI-I ->
    # Composite. Every step below delegates its actual math to
    # calculations.py; this function only routes each bond's already
    # computed bond_stress_score to the right issuer and group.
    issuer_scores = compute_issuer_scores(snapshot_rows)
    adsi_h = compute_group_adsi(issuer_scores, "Hyperscaler")
    adsi_i = compute_group_adsi(issuer_scores, "Infrastructure")
    adsi_h_status = calc.classify_composite_adsi_status(adsi_h)
    adsi_i_status = calc.classify_composite_adsi_status(adsi_i)
    composite_score, composite_status = compute_composite_adsi(adsi_h, adsi_i)

    for row in snapshot_rows:
        row["issuer_score"] = issuer_scores.get(row["issuer"])
        row["snapshot_adsi_h"] = adsi_h
        row["snapshot_adsi_i"] = adsi_i
        row["snapshot_adsi_composite"] = composite_score
        row["snapshot_adsi_h_status"] = adsi_h_status
        row["snapshot_adsi_i_status"] = adsi_i_status
        row["snapshot_adsi_composite_status"] = composite_status

    formatted_rows = [format_row_for_csv(row) for row in snapshot_rows]
    append_rows(HISTORY_CSV_PATH, formatted_rows)

    issuers_included = sorted({row["issuer"] for row in snapshot_rows})

    print("\nSnapshot saved.\n")
    print(f"  snapshot_id            : {snapshot_id}")
    print(f"  rows added             : {len(snapshot_rows)}")
    print(f"  issuers included       : {', '.join(issuers_included)}")
    print(f"  ADSI-H                 : {adsi_h:.2f} ({adsi_h_status})" if adsi_h is not None else "  ADSI-H                 : Pending")
    print(f"  ADSI-I                 : {adsi_i:.2f} ({adsi_i_status})" if adsi_i is not None else "  ADSI-I                 : Pending")
    print(
        f"  Composite ADSI         : {composite_score:.2f} ({composite_status})"
        if composite_score is not None
        else f"  Composite ADSI         : {composite_status}"
    )
    print(f"\nAppended to {HISTORY_CSV_PATH.name}. bonds.csv was not modified.\n")


if __name__ == "__main__":
    main()
