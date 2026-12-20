"""Compare a plan with redacted destination observations. Pure, offline and read-only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

SCOPE = ("action", "account", "target", "revision")
ATTEMPTS = ("unknown", "submitted", "failed", "planned")
STATES = ("present", "pending", "absent", "unknown")
MAX_BYTES = 1024 * 1024
MAX_ROWS = 1000
TAG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
ADVICE = {
    "confirmed": "Matching item observed. Do not repeat.",
    "pending": "Check the existing operation later. Do not resubmit.",
    "inspect": "Resolve the conflicting evidence first.",
    "verify": "Look up the exact operation at the destination.",
    "review": "Recheck authority, prior attempts and duplicate protection.",
}


class Invalid(ValueError):
    """Schema errors use fixed labels only. Never include a supplied value."""


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise Invalid("Duplicate JSON field.")
    return dict(pairs)


def _number(_):
    raise Invalid("Only the integer schema version is allowed.")


def decode(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES:
        raise Invalid("Input is larger than 1 MiB.")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique,
                      parse_constant=_number, parse_float=_number)


def _stamp(value):
    if isinstance(value, str) and TIME.fullmatch(value):
        try:
            return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    raise Invalid("Expected a UTC timestamp in YYYY-MM-DDTHH:MM:SSZ format.")


def _row(row, observation):
    fields = {"id", "at", *SCOPE}
    if observation:
        fields.update(("state", "source", "ref"))
    else:
        fields.add("attempt")
    if not isinstance(row, dict) or set(row) != fields:
        raise Invalid("Missing or extra fields.")
    if any(not isinstance(row[k], str) or not TAG.fullmatch(row[k]) for k in ("id", *SCOPE)):
        raise Invalid("Use short opaque labels for id, action, account, target and revision.")
    if not observation:
        if row["attempt"] not in ATTEMPTS:
            raise Invalid("Unsupported attempt.")
    else:
        if row["state"] not in STATES or row["source"] not in ("destination", "receipt"):
            raise Invalid("Unsupported state or source.")
        ref = row["ref"]
        if row["state"] in ("present", "pending"):
            if not isinstance(ref, str) or not TAG.fullmatch(ref):
                raise Invalid("Expected a short reference for present or pending.")
        elif ref is not None:
            raise Invalid("Use null for an absent or unknown reference.")
    stamp = None if not observation and row["at"] is None else _stamp(row["at"])
    return tuple(row[k] for k in SCOPE), stamp


def _compare(plan, scope, at, evidence, now, freshness):
    if at is not None and at > now:
        return "inspect", "future-attempt"
    if not evidence:
        return "verify", "no-observation"
    if any(key != scope for _, key, _ in evidence):
        return "inspect", "scope-mismatch"
    if any(stamp > now for _, _, stamp in evidence):
        return "inspect", "future-observation"
    if at is None:
        return "verify", "missing-attempt-time"
    direct = [(obs, stamp) for obs, _, stamp in evidence if obs["source"] == "destination"]
    if not direct:
        return "verify", "receipt-only"
    fresh = [obs for obs, stamp in direct if stamp >= at and now - stamp <= freshness]
    if not fresh:
        return "verify", "older-than-attempt-or-window"
    # Never resolve disagreement by trusting input order. A different reference
    # may indicate two objects even when only one was seen recently.
    references = {obs["ref"] for obs, _ in direct if obs["ref"] is not None}
    if len(references) > 1:
        return "inspect", "multiple-references"
    if len({obs["state"] for obs in fresh}) != 1:
        return "inspect", "conflicting-observations"
    state = fresh[0]["state"]
    if state == "present":
        return "confirmed", "destination-match"
    if state == "pending":
        return "pending", "destination-pending"
    if state == "unknown":
        return "verify", "inconclusive"
    if references or any(obs["state"] in ("pending", "present") for obs, _, _ in evidence):
        return "inspect", "earlier-signal"
    if plan["attempt"] in ("unknown", "submitted"):
        return "verify", "absence-after-uncertain-attempt"
    return "review", "absence-needs-review"


def reconcile(data: dict, *, now: datetime, max_age: int = 900) -> list[dict]:
    """Return one row per plan in order. Never return permission to execute."""
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise Invalid("A timezone-aware reference time is required.")
    now = now.astimezone(timezone.utc).replace(microsecond=0)
    if type(max_age) is not int or not 1 <= max_age <= 86400:
        raise Invalid("Use a freshness window of 1 to 86400 seconds.")
    if not isinstance(data, dict) or set(data) != {"version", "plans", "observations"}:
        raise Invalid("Expected version, plans and observations.")
    if type(data["version"]) is not int or data["version"] != 1:
        raise Invalid("Expected integer version 1.")
    plans, observations = data["plans"], data["observations"]
    if not isinstance(plans, list) or not 1 <= len(plans) <= MAX_ROWS:
        raise Invalid("Expected 1 to 1000 plans.")
    if not isinstance(observations, list) or len(observations) > MAX_ROWS:
        raise Invalid("Expected 0 to 1000 observations.")
    parsed = []
    ids = set()
    scopes = Counter()
    grouped = defaultdict(list)
    for number, plan in enumerate(plans, 1):
        try:
            scope, at = _row(plan, False)
            if plan["id"] in ids:
                raise Invalid("Duplicate plan id.")
            ids.add(plan["id"])
            scopes[scope] += 1
            parsed.append((plan, scope, at))
        except Invalid as e:
            raise Invalid(f"Plan {number}. {e}") from None
    for number, obs in enumerate(observations, 1):
        try:
            scope, at = _row(obs, True)
            if obs["id"] not in ids:
                raise Invalid("Observation has no corresponding plan.")
            grouped[obs["id"]].append((obs, scope, at))
        except Invalid as e:
            raise Invalid(f"Observation {number}. {e}") from None
    rows = []
    for number, (plan, scope, at) in enumerate(parsed, 1):
        if scopes[scope] > 1:
            status, reason = "inspect", "duplicate-plan"
        else:
            status, reason = _compare(plan, scope, at, grouped[plan["id"]], now,
                                      timedelta(seconds=max_age))
        rows.append({"row": number, "status": status, "reason": reason})
    return rows


def example(now):
    """Synthetic labels only. No API calls, files or account data."""
    def stamp(seconds):
        return (now - timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def plan(name, action, target, revision, attempt):
        return dict(id=name, action=action, account="demo", target=target,
                    revision=revision, attempt=attempt, at=stamp(120))

    def observation(p, state, ref, source="destination", **changes):
        row = {k: p[k] for k in ("id", *SCOPE)}
        row.update(at=stamp(20), source=source, state=state, ref=ref)
        row.update(changes)
        return row

    pr = plan("pr", "propose", "main", "c8", "unknown")
    post = plan("post", "publish", "team", "v2", "submitted")
    file = plan("file", "upload", "folder-1", "v3", "submitted")
    job = plan("job", "render", "queue-A", "clip-1", "unknown")
    note = plan("message", "send", "thread-1", "v1", "failed")
    return {"version": 1, "plans": [pr, post, file, job, note], "observations": [
        observation(pr, "present", "pr-42"),
        observation(post, "present", "ack-3", "receipt"),
        observation(file, "present", "item-2", target="folder-2"),
        observation(job, "pending", "job-8"),
        observation(note, "absent", None),
    ]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="compare five invented examples")
    mode.add_argument("--sample", action="store_true", help="print fresh sample JSON")
    mode.add_argument("--file", metavar="FILE", help="read UTF-8 JSON, or - for standard input")
    parser.add_argument("--json", action="store_true", help="emit row numbers and fixed codes only")
    parser.add_argument("--max-age", type=int, default=900, help="freshness in seconds (1..86400)")
    args = parser.parse_args(argv)
    try:
        if args.file is not None:
            if args.file == "-":
                raw = sys.stdin.buffer.read(MAX_BYTES + 1)
            else:
                path = Path(args.file)
                if not path.is_file():
                    raise Invalid("Expected a local file.")
                with path.open("rb") as f:
                    raw = f.read(MAX_BYTES + 1)
            data = decode(raw)
        now = datetime.now(timezone.utc)
        if args.file is None:
            data = example(now)
        rows = reconcile(data, now=now, max_age=args.max_age)
    except Invalid as e:
        print(str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError, RecursionError):
        print("Cannot read a valid UTF-8 JSON record.", file=sys.stderr)
        return 2
    if args.sample:
        print(json.dumps(data, indent=2))
        return 0
    if args.json:
        print(json.dumps(rows, separators=(",", ":")))
    else:
        labels = ["Pull request", "Social post", "File upload", "Render job", "Message"]
        for row in rows:
            label = labels[row["row"] - 1] if args.demo else "Row " + str(row["row"])
            print(f"{label:14} {row['status']:10} {ADVICE[row['status']]} ({row['reason']})")
    return int(not args.demo and any(r["status"] != "confirmed" for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
