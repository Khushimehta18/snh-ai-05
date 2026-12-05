"""Evaluate the audit trail on synthetic data (Issue #151).

Writes docs/testing/audit-evaluation.md; every number in it comes from this script. No network, no model.
    PYTHONPATH=. .venv/bin/python scripts/evaluate_audit.py

Tampering is planted here only to score detection, on a copy in memory with the append-only triggers dropped (an
attacker with file access). The chain gives tamper evidence only: a rewrite of every event and the anchor is not
detected, and nothing here shows that decisions are right. Detection and replay numbers are MEASURED and deterministic.
Timings are MEASURED on one machine, vary between runs, and are listed apart from the rest.
"""
import json
import platform
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Any

import backend.app.decision.run as run_module
from backend.app.audit.anchor import refresh_anchor, verify_with_anchor
from backend.app.audit.chain import list_events, verify_chain
from backend.app.audit.replay import replay
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config

SEEDS = (g.FIXTURE_SEED, 7)
COUNT = g.FIXTURE_COUNT
REPORT = Path("docs/testing/audit-evaluation.md")
AS_OF = date(2026, 12, 5)
V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
POLICIES = {V1.version: V1, V2.version: V2}
CONF, CAL = load_confidence_config(), load_calibrator_config()
TAMPERINGS = ("edit_payload", "delete_middle", "reorder", "overwrite_hash", "truncate_tail")


def build(app: g.SyntheticApplication, version: str = V2.version):  # type: ignore[no-untyped-def]
    db = connect(":memory:")
    apply_migrations(db)
    app_id = store_synthetic(db, app)
    run_decision(db, app_id, POLICIES[version], POLICIES[version], CONF, CAL, AS_OF)
    return db


def tamper(db, kind: str) -> None:  # type: ignore[no-untyped-def]
    db.execute("DROP TRIGGER audit_event_no_update")
    db.execute("DROP TRIGGER audit_event_no_delete")
    if kind == "edit_payload":
        db.execute("UPDATE audit_event SET payload = '{\"x\":1}' WHERE sequence = 3")
    elif kind == "delete_middle":
        db.execute("DELETE FROM audit_event WHERE sequence = 3")
    elif kind == "reorder":
        db.execute("UPDATE audit_event SET id = 1000 WHERE sequence = 2")
    elif kind == "overwrite_hash":
        db.execute("UPDATE audit_event SET record_hash = ? WHERE sequence = 3", ("f" * 64,))
    else:
        db.execute("DELETE FROM audit_event WHERE sequence >= 4")


def evaluate(seed: int) -> dict[str, Any]:
    apps = g.generate(seed, COUNT)
    n = len(apps)
    chain_only = {k: 0 for k in TAMPERINGS}
    with_anchor = {k: 0 for k in TAMPERINGS}
    false_alarms = 0
    replay_match = 0
    replay_other: dict[str, int] = {}
    sizes: list[int] = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "head"
        for app in apps:
            db = build(app)
            path.unlink(missing_ok=True)
            refresh_anchor(db, path)
            events = list_events(db)
            sizes.append(sum(len(json.dumps(e.payload)) for e in events))
            false_alarms += not (verify_chain(db).ok and verify_with_anchor(db, path).ok)
            result = replay(db, 1, POLICIES)
            if result.status == "match":
                replay_match += 1
            else:
                replay_other[result.status] = replay_other.get(result.status, 0) + 1
            db.close()
            for kind in TAMPERINGS:
                db = build(app)
                path.unlink(missing_ok=True)
                refresh_anchor(db, path)
                tamper(db, kind)
                chain_only[kind] += not verify_chain(db).ok
                with_anchor[kind] += not (verify_chain(db).ok and verify_with_anchor(db, path).ok)
                db.close()
    return {"seed": seed, "n": n, "chain_only": chain_only, "with_anchor": with_anchor, "false_alarms": false_alarms,
            "replay_match": replay_match, "replay_other": replay_other, "sizes": sizes}


def timing() -> dict[str, float]:
    """Mean time per decision for the whole run and for the audit part, over the first 100 applications (seed 7)."""
    apps = g.generate(7, 100)
    spent = {"audit": 0.0}
    real = run_module.record

    def timed(db, events):  # type: ignore[no-untyped-def]
        start = time.perf_counter()
        real(db, events)
        spent["audit"] += time.perf_counter() - start

    run_module.record = timed
    total = 0.0
    try:
        for app in apps:
            db = connect(":memory:")
            apply_migrations(db)
            app_id = store_synthetic(db, app)
            start = time.perf_counter()
            run_decision(db, app_id, V2, V2, CONF, CAL, AS_OF)
            total += time.perf_counter() - start
            db.close()
    finally:
        run_module.record = real
    return {"n": len(apps), "decision_ms": 1000 * total / len(apps), "audit_ms": 1000 * spent["audit"] / len(apps)}


def pct(n: int, d: int) -> str:
    return f"{n} of {d} ({100 * n / d:.0f}%)" if d else "n/a"


def render(rows: list[dict[str, Any]], t: dict[str, float]) -> str:
    L = ["# Audit Trail Evaluation", "",
         "Generated by `scripts/evaluate_audit.py` (Issue #151). Every number below comes from that script. "
         "Detection and replay numbers are MEASURED and deterministic (a rerun is identical). Timings are MEASURED on "
         "one machine and vary. No network, no model.", "",
         "Tampering is planted only to score detection, on an in-memory copy with the append-only triggers dropped, as "
         "someone with file access could. The chain gives tamper evidence only. It does not show that a decision was "
         "right, and a rewrite of every event and the anchor is not detected (not planted here).", ""]
    for r in rows:
        n = r["n"]
        L += [f"## Seed {r['seed']} ({n} applications: 5 core scenarios plus {n - 5} generated)", "",
              "| Tampering | Chain alone | Chain with anchor | Baseline (never detects) |", "|---|---|---|---|"]
        for k in TAMPERINGS:
            L.append(f"| {k} | {pct(r['chain_only'][k], n)} | {pct(r['with_anchor'][k], n)} | 0 of {n} (0%) |")
        L += ["", f"- Untampered traces flagged by chain or anchor (false alarms): {pct(r['false_alarms'], n)}.",
              f"- Replay of the stored decision under its recorded rules version matches exactly: "
              f"{pct(r['replay_match'], n)}" + (f"; other statuses: {r['replay_other']}" if r["replay_other"] else "")
              + ".",
              f"- Trace size per decision (payload bytes as JSON, five events): min {min(r['sizes'])}, "
              f"mean {sum(r['sizes']) / n:.0f}, max {max(r['sizes'])}.", ""]
    L += ["## Cost of writing the trace (MEASURED, one machine, varies between runs)", "",
          f"Python {platform.python_version()}, {platform.system()} {platform.machine()}, in-memory SQLite, "
          f"first {t['n']} applications of seed 7 (single process, no anchor file). Method: `perf_counter` around "
          "`run_decision`, and around the audit write inside it.", "",
          f"- Whole decision (assemble, decide, confidence, write): {t['decision_ms']:.2f} ms mean.",
          f"- Audit events (five appends) within it: {t['audit_ms']:.2f} ms mean.", ""]
    L += ["## Reading these results", "",
          "- Chain alone does not detect removal of the newest events; with the anchor it does. Truncation is the only "
          "row where the anchor changes the result, as spike 2 predicted.",
          "- Detection of every other planted edit is by construction of the hashes; the table confirms the code does "
          "what the design says, not that the design resists a determined attacker.",
          "- Not tested: concurrent writers, a crash between commit and anchor write, page-level file edits, a rewrite "
          "of the whole chain plus the anchor, large databases (verification walks the whole chain).", ""]
    return "\n".join(L)


def main() -> int:
    rows = [evaluate(s) for s in SEEDS]
    REPORT.write_text(render(rows, timing()))
    sys.stdout.write(f"wrote {REPORT}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
