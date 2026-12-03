import sys
import os
import unittest
from datetime import datetime, timedelta, timezone

# Ensure the src package is importable when tests are run from the project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

from src.service_pause_appeal_tracker import (
    pause_state,
    hours_until_lift,
    due_deferred_actions,
    summarize_records,
)


def iso(dt: datetime) -> str:
    """Helper to produce UTC ISO strings without microseconds."""
    return dt.replace(tzinfo=timezone.utc).replace(microsecond=0).isoformat()


class TestPureFunctions(unittest.TestCase):
    def setUp(self):
        # Fixed reference point for all tests
        self.now = datetime(2023, 1, 1, 12, 0, tzinfo=timezone.utc)

    # 1. paused with no extra dates
    def test_state_paused(self):
        rec = {"service": "example-cloud", "paused_at": iso(self.now - timedelta(hours=2))}
        self.assertEqual(pause_state(rec, iso(self.now)), "paused")

    # 2. appeal submitted but no expected lift yet
    def test_state_appeal_submitted(self):
        rec = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=1)),
            "appeal_at": iso(self.now - timedelta(hours=20)),
        }
        self.assertEqual(pause_state(rec, iso(self.now)), "appeal_submitted")

    # 3. lift expected and still in future
    def test_state_lift_expected(self):
        rec = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=1)),
            "expected_lift_at": iso(self.now + timedelta(hours=5)),
        }
        self.assertEqual(pause_state(rec, iso(self.now)), "lift_expected")

    # 4. overdue past expected lift without appeal
    def test_state_overdue_no_appeal(self):
        rec = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=2)),
            "expected_lift_at": iso(self.now - timedelta(hours=1)),
        }
        self.assertEqual(pause_state(rec, iso(self.now)), "overdue")

    # 5. overdue past expected lift with appeal already submitted
    def test_state_overdue_with_appeal(self):
        rec = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=2)),
            "appeal_at": iso(self.now - timedelta(days=1, hours=12)),
            "expected_lift_at": iso(self.now - timedelta(hours=2)),
        }
        self.assertEqual(pause_state(rec, iso(self.now)), "overdue")

    # 6. lifted overrides everything
    def test_state_lifted(self):
        rec = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=3)),
            "appeal_at": iso(self.now - timedelta(days=2)),
            "expected_lift_at": iso(self.now - timedelta(days=1)),
            "lifted_at": iso(self.now - timedelta(hours=1)),
        }
        self.assertEqual(pause_state(rec, iso(self.now)), "lifted")

    # 7. due_deferred_actions only when lifted
    def test_due_deferred_actions(self):
        rec_lifted = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=3)),
            "lifted_at": iso(self.now - timedelta(hours=1)),
            "deferred_actions": ["restart", "reconfigure"],
        }
        rec_not_lifted = {
            "service": "example-cloud",
            "paused_at": iso(self.now - timedelta(days=3)),
            "expected_lift_at": iso(self.now + timedelta(hours=2)),
            "deferred_actions": ["restart"],
        }
        self.assertListEqual(due_deferred_actions(rec_lifted, iso(self.now)), ["restart", "reconfigure"])
        self.assertListEqual(due_deferred_actions(rec_not_lifted, iso(self.now)), [])

    # 8. hours_until_lift positive, None when missing
    def test_hours_until_lift(self):
        expected = self.now + timedelta(hours=4, minutes=30)
        rec = {"expected_lift_at": iso(expected)}
        hrs = hours_until_lift(iso(self.now), rec["expected_lift_at"])
        self.assertAlmostEqual(hrs, 4.5, places=2)

        self.assertIsNone(hours_until_lift(iso(self.now), None))

    # 9. summarize_records counts and due_actions total
    def test_summarize_records(self):
        records = [
            {"service": "a", "paused_at": iso(self.now - timedelta(hours=5))},  # paused
            {
                "service": "b",
                "paused_at": iso(self.now - timedelta(days=1)),
                "expected_lift_at": iso(self.now + timedelta(hours=2)),
            },  # lift_expected
            {
                "service": "c",
                "paused_at": iso(self.now - timedelta(days=2)),
                "appeal_at": iso(self.now - timedelta(days=1)),
                "expected_lift_at": iso(self.now + timedelta(hours=1)),
            },  # appeal_submitted
            {
                "service": "d",
                "paused_at": iso(self.now - timedelta(days=3)),
                "lifted_at": iso(self.now - timedelta(hours=1)),
                "deferred_actions": ["action1", "action2"],
            },  # lifted
        ]
        summary = summarize_records(records, iso(self.now))
        self.assertEqual(summary["paused"], 1)
        self.assertEqual(summary["lift_expected"], 1)
        self.assertEqual(summary["appeal_submitted"], 1)
        self.assertEqual(summary["lifted"], 1)
        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["due_actions"], 2)


if __name__ == "__main__":
    unittest.main()
