"""Check every example in the optional browser demo against the Python helper."""
from datetime import datetime, timedelta, timezone
import itertools
import json
from pathlib import Path
from shutil import which
import subprocess
import unittest

from before_retry import reconcile, example


@unittest.skipUnless(which("node"), "JavaScript comparison requires Node")
class WebExamples(unittest.TestCase):
    def test_every_control_combination(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        baseline = example(now)
        axes = (["present", "receipt", "pending", "absent"],
                ["same", "other", "version"], ["recent", "old", "missing"])
        probes = []
        expected = []
        for original, (signal, scope, age) in itertools.product(baseline["plans"], itertools.product(*axes)):
            plan = original.copy()
            if age == "missing":
                plan["at"] = None
            obs = {k: v for k, v in plan.items() if k not in ("at", "attempt")}
            obs["source"] = "receipt" if signal == "receipt" else "destination"
            obs["state"] = "present" if signal == "receipt" else signal
            obs["ref"] = None if signal == "absent" else "example"
            obs["at"] = (now - timedelta(seconds=3600 if age == "old" else 20)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if scope == "other":
                obs["target"] = "different"
            if scope == "version":
                obs["revision"] = "earlier"
            row = reconcile({"version": 1, "plans": [plan], "observations": [obs]}, now=now)[0]
            probes.append([plan["id"], signal, scope, age])
            expected.append(row["status"])
        js = """
        const {decide, words, cases} = require('./demo.js');
        const probes = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
        console.log(JSON.stringify(probes.map(p => {
          const [status, reason] = decide(...p);
          if (!cases[p[0]]) throw Error('No such case');
          for (const lang of ['pt', 'en']) {
            if (!words[lang].status[status] || !words[lang][reason]?.[1]) throw Error('Missing text');
          }
          return status;
        })));
        """
        raw = subprocess.check_output(["node", "-e", js], input=json.dumps(probes).encode(),
                                      cwd=Path(__file__).parent, timeout=15)
        self.assertEqual(len(expected), 180)
        self.assertEqual(json.loads(raw), expected)
