"""Read-only diagnostic regressions; no network, Django, credentials or orders."""
import ast
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("probe_market_data.py").read_text())
namespace = dict(re=re, datetime=datetime, timedelta=timedelta)
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in {"choose_contract", "executor_failures"}], type_ignores=[]), "<probe-functions>", "exec"), namespace)
choose_contract = namespace["choose_contract"]
executor_failures = namespace["executor_failures"]


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 3, 30, tzinfo=timezone.utc)
        self.health = dict(status="market_closed", entries_paused=True, last_error="", last_completed_at=self.now)

    def test_expected_closed_pause_is_healthy(self):
        self.assertEqual(executor_failures([self.health], {"is_open": False}, self.now), [])

    def test_open_or_unknown_clock_cannot_hide_pause(self):
        for clock in ({"is_open": True}, None):
            self.assertIn("executor_entries_paused", executor_failures([self.health], clock, self.now))

    def test_closed_session_preserves_real_errors_and_dead_heartbeat(self):
        row = dict(self.health, last_error="broker timeout", last_completed_at=self.now-timedelta(minutes=5))
        errors = executor_failures([row], {"is_open": False}, self.now)
        self.assertIn("executor_error", errors)
        self.assertIn("executor_heartbeat_stale", errors)
        self.assertIn("executor_entries_paused", errors)
        self.assertEqual(executor_failures([], {"is_open": False}, self.now), ["executor_missing"])

    def contract(self, symbol="QQQ261231P00632000", strike="632", **changes):
        return dict(symbol=symbol, strike_price=strike, expiration_date="2026-12-31",
                    tradable=True, status="active", type="put", underlying_symbol="QQQ", size="100", **changes)

    def test_current_contract_selected_over_expired_and_wrong_underlying(self):
        good = self.contract()
        expired = dict(good, symbol="QQQ261120P00720000", expiration_date="2026-11-20")
        wrong = dict(good, underlying_symbol="SPY")
        near = self.contract("QQQ261231P00631000", "631")
        self.assertEqual(choose_contract([expired, wrong, good, near], "QQQ", self.now.date(), 631.77)["symbol"], good["symbol"])

    def test_no_valid_contract_is_reported_as_failure(self):
        for changes in ({"tradable":False}, {"size":"10"}, {"status":"inactive"}, {"type":"call"}):
            row = dict(self.contract(), **changes)
            with self.assertRaises(ValueError):
                choose_contract([row], "QQQ", self.now.date(), 631.77)


if __name__ == "__main__":
    unittest.main()
