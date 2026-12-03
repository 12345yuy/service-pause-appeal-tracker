"""
service_pause_appeal_tracker – pure logic + tiny CLI.

Pure functions (no I/O) are defined first; the I/O helpers follow
after the "# --- I/O ---" marker.
"""

from __future__ import annotations
import json
import argparse
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

# ----------------------------------------------------------------------
# Pure functions (no I/O)
# ----------------------------------------------------------------------


def _parse_iso(iso: str | None) -> Optional[datetime]:
    if not iso:
        return None
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def pause_state(record: Dict[str, Any], now_iso: str) -> str:
    """
    Derive the current state from timestamps only.

    Returns one of:
        'paused' | 'appeal_submitted' | 'lift_expected' |
        'lifted' | 'overdue'
    """
    now = _parse_iso(now_iso)
    paused_at = _parse_iso(record.get("paused_at"))
    appeal_at = _parse_iso(record.get("appeal_at"))
    expected_lift_at = _parse_iso(record.get("expected_lift_at"))
    lifted_at = _parse_iso(record.get("lifted_at"))

    if lifted_at:
        return "lifted"
    if appeal_at and expected_lift_at and now > expected_lift_at:
        return "overdue"
    if appeal_at:
        return "appeal_submitted"
    if expected_lift_at and now > expected_lift_at:
        return "overdue"
    if expected_lift_at:
        return "lift_expected"
    # paused_at is always present for a valid record; otherwise default
    return "paused"


def hours_until_lift(now_iso: str, expected_lift_iso: str | None) -> Optional[float]:
    """
    Hours from now until the expected lift time.
    Returns None if no expected lift is defined.
    """
    now = _parse_iso(now_iso)
    expected = _parse_iso(expected_lift_iso)
    if not expected:
        return None
    delta = expected - now
    return delta.total_seconds() / 3600.0


def due_deferred_actions(record: Dict[str, Any], now_iso: str) -> List[str]:
    """
    Return the list of deferred actions that are due.
    Only when the service is already lifted (state derived from now_iso).
    """
    if pause_state(record, now_iso) == "lifted":
        return list(record.get("deferred_actions", []))
    return []


def summarize_records(records: List[Dict[str, Any]], now_iso: str) -> Dict[str, Any]:
    """
    Produce a summary:
        counts per state, total records, total due deferred actions.
    """
    summary: Dict[str, int] = {}
    due_actions = 0
    for rec in records:
        st = pause_state(rec, now_iso)
        summary[st] = summary.get(st, 0) + 1
        if st == "lifted":
            due_actions += len(rec.get("deferred_actions", []))
    summary["total"] = len(records)
    summary["due_actions"] = due_actions
    return summary


# ----------------------------------------------------------------------
# I/O helpers
# ----------------------------------------------------------------------
# --- I/O ---


def load_records(path: str) -> List[Dict[str, Any]]:
    """Read a JSON file containing a list of records."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def enrich_record(record: Dict[str, Any], now_iso: str) -> Dict[str, Any]:
    """Add derived fields to a single record."""
    enriched = dict(record)  # shallow copy
    enriched["state"] = pause_state(record, now_iso)
    enriched["hours_until_lift"] = hours_until_lift(
        now_iso, record.get("expected_lift_at")
    )
    enriched["due_deferred_actions"] = due_deferred_actions(record, now_iso)
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Track service pauses and appeals."
    )
    parser.add_argument(
        "--records",
        required=True,
        help="Path to JSON file with service pause records.",
    )
    parser.add_argument(
        "--now",
        default=datetime.now(timezone.utc).isoformat(),
        help="Current time in ISO‑8601 (default: now).",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Path to write the enriched JSON output.",
    )
    args = parser.parse_args()

    records = load_records(args.records)
    enriched = [enrich_record(r, args.now) for r in records]
    summary = summarize_records(records, args.now)

    output = {"records": enriched, "summary": summary}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()
