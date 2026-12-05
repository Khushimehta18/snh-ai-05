"""Evaluate outcome feedback and error attribution on synthetic data (Issue #174).

Writes docs/testing/feedback-evaluation.md; every number in it comes from this script. No network, no model.
    PYTHONPATH=. .venv/bin/python scripts/evaluate_feedback.py

EVERYTHING HERE IS SIMULATED. Outcomes come from a stated rule over the generator's planted facts and the true income,
with a seeded 10 percent flip (`backend/app/feedback/simulate.py`). The numbers test the machinery, not real defaults,
real calibration or real reviewers. Planted labels and true facts are used only to simulate outcomes and to score
attribution. Rerunning gives an identical report.
"""
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from backend.app.audit.chain import verify_chain
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.confidence.metrics import brier
from backend.app.confidence.repository import get_confidence
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.feedback import metrics
from backend.app.feedback.attribute import attribute
from backend.app.feedback.config import load_outcome_rules
from backend.app.feedback.models import NewOutcome, ReportedBy
from backend.app.feedback.outcomes import ingest_outcome
from backend.app.feedback.simulate import FLIP, corrections_for, planted_cases, simulate_outcome
from backend.app.feedback.summary import summarize
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config

SEEDS = (g.FIXTURE_SEED, 7)
COUNT = g.FIXTURE_COUNT
REPORT = Path("docs/testing/feedback-evaluation.md")
AS_OF = date(2026, 12, 5)
V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
POLICIES = {V1.version: V1, V2.version: V2}
CONF, CAL, RULES = load_confidence_config(), load_calibrator_config(), load_outcome_rules()
PENDING_EVERY = 10  # every tenth decision gets no outcome yet, to exercise the pending exclusion


def pct(n: int, d: int) -> str:
    return f"{n} of {d} ({100 * n / d:.0f}%)" if d else "n/a"


def num(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def evaluate(seed: int) -> dict[str, Any]:
    apps = g.generate(seed, COUNT)
    db = connect(":memory:")
    apply_migrations(db)
    rows: list[metrics.Row] = []
    # (decision confidence at decision time, evidence confidence, right)
    prequential: list[tuple[float, float, int]] = []
    primary: Counter[str] = Counter()
    secondary: Counter[str] = Counter()
    wrong_by_label: Counter[str] = Counter()
    pending = 0
    for i, app in enumerate(apps):
        app_id = store_synthetic(db, app)
        decision = run_decision(db, app_id, V2, V2, CONF, CAL, AS_OF)
        if i % PENDING_EVERY == PENDING_EVERY - 1:
            pending += 1
            continue
        out = simulate_outcome(app, decision.label.value, V2, seed)
        conf = get_confidence(db, decision.id)
        assert conf is not None
        new = NewOutcome(
            decision_id=decision.id, observed=out.observed, reported_by=ReportedBy.SIMULATED, simulated=True,
            reported_at="2026-12-06T00:00:00Z",
        )
        got = ingest_outcome(db, new, RULES, CAL, POLICIES, V2, corrections_for(app))
        rows.append(metrics.Row(
            label=decision.label.value, evidence_confidence=conf.evidence_confidence, correct=got.correct
        ))
        prequential.append((conf.decision_confidence, conf.evidence_confidence, int(got.correct)))
        if got.attribution:
            wrong_by_label[decision.label.value] += 1
            primary[got.attribution.primary_cause.value] += 1
            if got.attribution.secondary_cause:
                secondary[got.attribution.secondary_cause.value] += 1
    summary = summarize(db, RULES)
    states = db.execute(
        "SELECT SUM(correct), SUM(total) FROM calibration_state WHERE id IN "
        "(SELECT MAX(id) FROM calibration_state GROUP BY bucket)"
    ).fetchone()
    chain = verify_chain(db)
    outcomes = [p[2] for p in prequential]
    base_running = []
    right = 0
    for k, o in enumerate(outcomes):
        base_running.append(right / k if k else 0.5)
        right += o
    planted = []
    for case in planted_cases(seed):
        pdb = connect(":memory:")
        apply_migrations(pdb)
        pid = store_synthetic(pdb, case.app)
        run_decision(pdb, pid, V2, V2, CONF, CAL, AS_OF)
        record = decisions.list_decisions(pdb, pid)[-1]
        found = attribute(pdb, record, 1, case.observed, False, case.corrections, V2, V2, CAL)
        assert found is not None
        planted.append((case.expected, found.primary_cause, case.visible))
    return {
        "seed": seed, "n": len(apps), "pending": metrics.pending_exclusion(len(apps), len(rows)),
        "accuracy": metrics.accuracy(rows), "calibration": metrics.calibration_before_after(rows, CAL),
        "prequential": {
            "n": len(outcomes), "decision_brier": brier([p[0] for p in prequential], outcomes),
            "evidence_brier": brier([p[1] for p in prequential], outcomes),
            "running_base_brier": brier(base_running, outcomes),
        },
        "primary": primary, "secondary": secondary, "wrong_by_label": wrong_by_label,
        "summary_matches": (summary.with_outcome, summary.pending) == (len(rows), pending),
        "bucket_totals": (int(states[0] or 0), int(states[1] or 0)), "rights": sum(outcomes), "chain": chain,
        "visible": metrics.attribution_accuracy([(e, p) for e, p, v in planted if v]),
        "blind": metrics.attribution_accuracy([(e, p) for e, p, v in planted if not v]),
    }


def render(rows: list[dict[str, Any]]) -> str:
    L = ["# Feedback and Attribution Evaluation", "",
         "Generated by `scripts/evaluate_feedback.py` (Issue #174). Every number below comes from that script and is "
         "**SIMULATED**: outcomes follow a stated rule over the generator's planted facts and the true income, with a "
         f"seeded {int(FLIP * 100)} percent flip. This tests the machinery. It says nothing about real defaults, real "
         "calibration or real reviewers. Rerunning gives an identical report. No network, no model.", "",
         "Decisions are made under `rules-v2`; each outcome goes through the real ingestion path (correctness, "
         "recalibration, attribution, audit events) in one in-memory database per seed, in application order, so each "
         f"decision confidence below was computed before that decision's own outcome. Every {PENDING_EVERY}th decision "
         "is left without an outcome (pending).", ""]
    for r in rows:
        a, c, p, q = r["accuracy"], r["calibration"], r["pending"], r["prequential"]
        L += [f"## Seed {r['seed']} ({r['n']} applications: 5 core scenarios plus {r['n'] - 5} generated)", "",
              f"- Decisions {p.decisions}; with an outcome {p.with_outcome}; **pending and excluded from every metric: "
              f"{p.pending}**. The summary endpoint's counts match: {r['summary_matches']}.",
              f"- Audit chain after all ingestion verifies: {r['chain'].ok} ({r['chain'].checked} events).",
              f"- Final calibration buckets hold {r['bucket_totals'][1]} observations, {r['bucket_totals'][0]} right; "
              f"decisions with an outcome {p.with_outcome}, newest verdicts right {r['rights']} (they must match).", "",
              "### Accuracy of decisions against simulated outcomes", "",
              f"Overall {pct(a.right, a.n)}. By construction about {int(FLIP * 100)} percent of outcomes are flipped, so "
              f"an engine that agreed with the oracle every time would score about {1 - FLIP:.2f}: that is the ceiling "
              "here, not a baseline to beat.", "",
              "| Decision label | n | right | rate |", "|---|---|---|---|"]
        L += [f"| {k} | {v.n} | {v.right} | {num(v.rate)} |" for k, v in a.by_label.items()]
        L += ["", "### Calibration, held out", "",
              f"Fit on {c.fit_n} decisions (even positions), scored on {c.held_n} (odd positions). Fit base rate "
              f"{num(c.fit_base_rate)}. Lower Brier is better.", "",
              "| Forecast | Brier | ECE | Resolution | Noisy |", "|---|---|---|---|---|",
              f"| Evidence confidence (before) | {num(c.before.brier)} | {num(c.before.ece)} | "
              f"{num(c.before.resolution)} | {c.before.noisy} |",
              f"| Per-bucket calibrated (after) | {num(c.after.brier)} | {num(c.after.ece)} | "
              f"{num(c.after.resolution)} | {c.after.noisy} |",
              f"| Constant fit base rate | {num(c.base_rate_brier)} | | 0.000 | |", "",
              f"### Online (each decision's stored confidence, before its own outcome; n {q['n']})", "",
              f"Brier of the stored decision confidence {num(q['decision_brier'])}; of the evidence confidence "
              f"{num(q['evidence_brier'])}; of the running base rate {num(q['running_base_brier'])}.", "",
              "### Attribution of the wrong decisions among these applications", "",
              "No planted cause exists for them, so this is only the distribution the method produced when given the "
              f"simulated true facts. Wrong decisions {sum(r['wrong_by_label'].values())} "
              f"({dict(sorted(r['wrong_by_label'].items()))}); primary causes {dict(sorted(r['primary'].items()))}; "
              f"secondary causes {dict(sorted(r['secondary'].items()))}.", "",
              "### Attribution accuracy on planted wrong decisions", ""]
        v, b = r["visible"], r["blind"]
        L += [f"Visible cases (the method is given the truth it needs): {pct(v.correct, v.n)}; always naming the most "
              f"common planted cause (`{v.baseline_cause}`) would score {pct(v.baseline_correct, v.n)}.", "",
              "| Planted cause | n | attributed correctly |", "|---|---|---|"]
        L += [f"| {k} | {x.n} | {x.right} |" for k, x in v.by_cause.items()]
        L += ["", f"Blind cases (the same S5 shape with no truth supplied): {pct(b.correct, b.n)} correct. The method "
              "cannot see an error it is not told about and says `policy_rule_error`.", ""]
    L += ["## Reading these results", "",
          "- Held-out calibration: compare the after row with the constant base rate. The update fixes miscalibration "
          "and cannot create resolution, so a Brier no better than the base rate, or resolution near zero, is "
          "expected and is reported, not hidden.",
          "- Attribution on visible planted cases is high because the cases were built for each path to work and the "
          "truth is supplied. It does not estimate how well attribution would do on real errors.",
          "- The wrong decisions among the generated applications are mostly the seeded flipped outcomes (about a "
          "tenth of all outcomes by construction), so the cause distribution reflects the simulation, not real errors.",
          "- Not tested: concurrent writers, real reviewers, real outcomes, fairness, large volumes. Calibration "
          "sample sizes are in the tables; the noisy flag says when they are small.", ""]
    return "\n".join(L)


def main() -> int:
    REPORT.write_text(render([evaluate(s) for s in SEEDS]))
    sys.stdout.write(f"wrote {REPORT}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
