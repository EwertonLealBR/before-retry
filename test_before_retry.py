import copy
from datetime import datetime, timedelta, timezone
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import before_retry as br


NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def stamp(age):
    return (NOW - timedelta(seconds=age)).strftime("%Y-%m-%dT%H:%M:%SZ")


def sample():
    data = br.example(NOW)
    return {"version": 1, "plans": data["plans"][:1], "observations": data["observations"][:1]}


class SkillFile(unittest.TestCase):
    def test_skill_starts_with_a_plain_utf8_fence_and_uses_lf(self):
        raw = Path(__file__).with_name("SKILL.md").read_bytes()
        self.assertTrue(raw.startswith(b"---\n"))
        self.assertNotIn(b"\r", raw)
        front, fence, body = raw.decode("utf-8")[4:].partition("\n---\n")
        self.assertTrue(fence)
        self.assertIn("name: before-retry", front.splitlines())
        self.assertTrue(any(line.startswith("description: ") and line[13:].strip()
                            for line in front.splitlines()))
        self.assertTrue(body.strip())


class Reconciliation(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.plan = self.data["plans"][0]
        self.obs = self.data["observations"][0]

    def outcome(self, **kwargs):
        return br.reconcile(self.data, now=NOW, **kwargs)[0]["status"]

    def test_five_examples_in_input_order(self):
        data = br.example(NOW)
        before = copy.deepcopy(data)
        rows = br.reconcile(data, now=NOW)
        self.assertEqual([r["row"] for r in rows], [1, 2, 3, 4, 5])
        self.assertEqual([r["status"] for r in rows],
                         ["confirmed", "verify", "inspect", "pending", "review"])
        self.assertEqual(data, before)

    def test_missing_is_not_absent(self):
        self.data["observations"].clear()
        for attempt in br.ATTEMPTS:
            self.plan["attempt"] = attempt
            self.assertEqual(self.outcome(), "verify")

    def test_receipt_alone_never_sufficient(self):
        self.obs.update(source="receipt")
        for attempt, state in itertools.product(br.ATTEMPTS, br.STATES):
            self.plan["attempt"] = attempt
            self.obs.update(state=state, ref="item" if state in ("present", "pending") else None)
            self.assertEqual(self.outcome(), "verify")

    def test_destination_states(self):
        for attempt in br.ATTEMPTS:
            self.plan["attempt"] = attempt
            for state, outcome in [("unknown", "verify"), ("pending", "pending"),
                                   ("present", "confirmed"), ("absent", "review")]:
                self.obs.update(state=state, ref="item" if state in ("present", "pending") else None)
                if state == "absent" and attempt in ("submitted", "unknown"):
                    outcome = "verify"
                self.assertEqual(self.outcome(), outcome)

    def test_exact_scope_including_case(self):
        for key in br.SCOPE:
            old = self.obs[key]
            self.obs[key] = old.upper()
            self.assertEqual(self.outcome(), "inspect")
            self.obs[key] = old

    def test_freshness_boundaries(self):
        self.plan["at"] = stamp(1000)
        self.obs["at"] = stamp(900)
        self.assertEqual(self.outcome(), "confirmed")
        self.assertEqual(self.outcome(max_age=899), "verify")
        self.obs["at"] = stamp(1001)
        self.assertEqual(self.outcome(max_age=3600), "verify")
        self.obs["at"] = self.plan["at"]
        self.assertEqual(self.outcome(max_age=1000), "confirmed")

    def test_timezone_independent_now(self):
        offset = timezone(timedelta(hours=-4))
        rows = br.reconcile(self.data, now=NOW.astimezone(offset))
        self.assertEqual(rows, br.reconcile(self.data, now=NOW))
        with self.assertRaises(br.Invalid):
            br.reconcile(self.data, now=NOW.replace(tzinfo=None))

    def test_future_times(self):
        self.obs["at"] = stamp(-1)
        self.assertEqual(self.outcome(), "inspect")
        self.plan["at"] = stamp(-2)
        self.data["observations"] = []
        self.assertEqual(self.outcome(), "inspect")

    def test_missing_time_never_backdated(self):
        self.plan["at"] = None
        for attempt in br.ATTEMPTS:
            self.plan["attempt"] = attempt
            self.assertEqual(self.outcome(), "verify")
            self.assertEqual(br.reconcile(self.data, now=NOW)[0]["reason"], "missing-attempt-time")
        self.obs["at"] = None
        with self.assertRaises(br.Invalid):
            self.outcome()

    def test_old_positive_signal_and_new_absence(self):
        self.plan["attempt"] = "failed"
        self.data["observations"].append(dict(self.obs, ref=None, state="absent"))
        self.obs["at"] = stamp(1500)
        self.assertEqual(self.outcome(), "inspect")
        self.obs["source"] = "receipt"
        self.assertEqual(self.outcome(), "inspect")

    def test_fresh_disagreement_has_no_last_writer(self):
        fresh = [self.obs, dict(self.obs, state="pending"),
                 dict(self.obs, ref=None, state="absent")]
        for order in itertools.permutations(fresh):
            self.data["observations"] = list(order)
            self.assertEqual(self.outcome(), "inspect")

    def test_repeated_observation_and_two_objects(self):
        self.data["observations"].append(dict(self.obs))
        self.assertEqual(self.outcome(), "confirmed")
        self.obs.update(ref="second")
        self.assertEqual(self.outcome(), "inspect")
        self.obs.update(at=stamp(1600))
        self.assertEqual(self.outcome(), "inspect")

    def test_two_plans_for_same_action(self):
        self.data["plans"].append(dict(self.plan, id="new-id"))
        self.assertEqual([r["status"] for r in br.reconcile(self.data, now=NOW)],
                         ["inspect", "inspect"])

    def test_wrong_account_in_receipt_is_not_ignored(self):
        self.data["observations"].append(dict(self.obs, account="other", source="receipt"))
        self.assertEqual(self.outcome(), "inspect")

    def test_unmatched_or_duplicate_identifiers(self):
        self.obs["id"] = "another"
        with self.assertRaises(br.Invalid):
            self.outcome()
        self.data["plans"].append(dict(self.plan))
        with self.assertRaises(br.Invalid):
            self.outcome()

    def test_strict_input(self):
        for value in (True, None, "1", 2, 1.0):
            with self.assertRaises(br.Invalid):
                br.reconcile(dict(self.data, version=value), now=NOW)
        for field, value in (("attempt", "complete"), ("account", "alice@example.invalid"),
                             ("target", "https://example.invalid?name=x"), ("revision", None),
                             ("at", "2026-02-29T00:00:00Z"), ("at", "2026-01-01"),
                             ("extra", "field"), ("id", "a"*97)):
            with self.assertRaises(br.Invalid):
                br.reconcile(dict(self.data, plans=[dict(self.plan, **{field: value})]), now=NOW)
        for row in (dict(self.obs, ref=None), dict(self.obs, state="absent"),
                    dict(self.obs, source="cache"), dict(self.obs, state=[])):
            with self.assertRaises(br.Invalid):
                br.reconcile(dict(self.data, observations=[row]), now=NOW)

    def test_sizes_and_window(self):
        for age in (True, 0, -1, 86401, 10.5):
            with self.assertRaises(br.Invalid):
                self.outcome(max_age=age)
        for records in (dict(self.data, plans=[]), dict(self.data, plans=[self.plan]*1001),
                        dict(self.data, observations=[self.obs]*1001)):
            with self.assertRaises(br.Invalid):
                br.reconcile(records, now=NOW)
        with self.assertRaises(br.Invalid):
            br.decode(b" " * (br.MAX_BYTES + 1))


class CommandLine(unittest.TestCase):
    @staticmethod
    def run_cli(*args, raw=b""):
        return subprocess.run([sys.executable, "-B", str(Path(br.__file__).resolve()), *args],
                              input=raw, capture_output=True, timeout=10)

    def test_examples_and_exit_codes(self):
        self.assertEqual(self.run_cli("--demo").returncode, 0)
        result = self.run_cli("--sample")
        self.assertEqual(result.returncode, 0)
        mixed = self.run_cli("--file", "-", "--json", raw=result.stdout)
        self.assertEqual(mixed.returncode, 1)
        self.assertEqual(len(json.loads(mixed.stdout)), 5)
        data = json.loads(result.stdout)
        data["plans"] = data["plans"][:1]
        data["observations"] = data["observations"][:1]
        self.assertEqual(self.run_cli("--file", "-", raw=json.dumps(data).encode()).returncode, 0)

    def test_path_with_spaces_is_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "dados de teste.json"
            data = self.run_cli("--sample").stdout
            target.write_bytes(b"\xef\xbb\xbf"+data)
            result = self.run_cli("--file", str(target))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(target.read_bytes(), b"\xef\xbb\xbf"+data)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_no_supplied_values_in_reports_and_data_errors(self):
        data = sample()
        for label in ("PRIVATE-MARKER", "PRIVATE-MARKER!"):
            data["plans"][0]["account"] = label
            for extra in ([], ["--json"]):
                result = self.run_cli("--file", "-", *extra, raw=json.dumps(data).encode())
                self.assertIn(result.returncode, (1, 2))
                self.assertNotIn(b"PRIVATE-MARKER", result.stdout+result.stderr)

    def test_invalid_json_is_not_a_partial_report(self):
        for raw in (b'{"a":1,"a":2}', b'{"x":Infinity}', b'{"version":1.0}',
                    b'{"y":NaN}', b"["*1500, b"\xff", b"[]"):
            result = self.run_cli("--file", "-", "--json", raw=raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"Traceback", result.stderr)

    def test_no_live_actions(self):
        with patch("socket.socket", side_effect=AssertionError), \
             patch("subprocess.Popen", side_effect=AssertionError), \
             patch("builtins.open", side_effect=AssertionError):
            rows = br.reconcile(br.example(NOW), now=NOW)
            self.assertEqual(len(rows), 5)


if __name__ == "__main__":
    unittest.main()
