"""Evaluate conflict detection and confidence on synthetic data (Issue #128).

Writes docs/testing/confidence-evaluation.md; every number in it comes from this script. No network, no model.
    PYTHONPATH=. .venv/bin/python scripts/evaluate_confidence.py

Planted labels and `true_income` are used only to score. The oracle label is computed here from those facts, apart from
the engine's rules. Outcomes are SIMULATED: the oracle's verdict on whether each decision was correct, flipped with a
seeded 10 percent noise, so the numbers test the machinery, not real calibration.
"""
import platform
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from backend.app.confidence import metrics
from backend.app.confidence.calibrator import bucket_for, decision_confidence, update_counts
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.confidence.evidence import evidence_confidence
from backend.app.confidence.models import CalibrationState
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.pipeline import decide
from backend.app.decision.prepare import prepare_input
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config

SEEDS = (g.FIXTURE_SEED, 7)
COUNT = g.FIXTURE_COUNT
REPORT = Path("docs/testing/confidence-evaluation.md")
AS_OF = date(2026, 12, 5)
FLIP = 0.1
V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
CONF, CAL = load_confidence_config(), load_calibrator_config()
KINDS = (
    ("income_mismatch", "planted income conflict", lambda a: bool(a.labels.conflicts)),
    ("stale", "planted stale document", lambda a: bool(a.labels.stale)),
    ("employer_mismatch", "planted employer mismatch", lambda a: "employer_mismatch" in a.labels.unseen),
)


def oracle_label(app: g.SyntheticApplication) -> str:
    """The right decision from the planted facts and the true income, apart from the engine's rules."""
    if app.labels.missing or app.labels.conflicts or app.labels.stale:
        return "REFER"
    if app.true_income < V2.min_income or app.requested_amount > V2.max_loan_to_income * app.true_income:
        return "REJECT"
    return "APPROVE"


def pct(n: int, d: int) -> str:
    return f"{n} of {d} ({100 * n / d:.0f}%)" if d else "n/a"


def ratio(n: int, d: int) -> str:
    return f"{n / d:.2f}" if d else "n/a"


def evaluate(seed: int) -> dict[str, Any]:
    apps = g.core_scenarios() + g.generate(seed, COUNT)
    n = len(apps)
    kinds: dict[str, set[int]] = {k: set() for k, _, _ in KINDS}
    v1_labels, v2_labels, evid, truth = [], [], [], []
    for i, app in enumerate(apps):
        db = connect(":memory:")
        apply_migrations(db)
        app_id = store_synthetic(db, app)
        d1 = prepare_input(db, app_id, V1, AS_OF)
        d2 = prepare_input(db, app_id, V2, AS_OF)
        for f in d2.findings:
            if f.kind.value in kinds:
                kinds[f.kind.value].add(i)
        v1_labels.append(decide(d1, V1).label.value)
        v2_labels.append(decide(d2, V2).label.value)
        evid.append(evidence_confidence(d2, V2.required_documents, V2.max_document_age_days or 90, CONF))
        truth.append(oracle_label(app))
    detection = []
    for kind, what, planted in KINDS:
        positives = {i for i, a in enumerate(apps) if planted(a)}
        tp = len(positives & kinds[kind])
        fp = len(kinds[kind] - positives)
        fn = len(positives - kinds[kind])
        missed_one_doc = sum(
            1 for i in positives - kinds[kind]
            if sum(1 for d in apps[i].documents if d.doc_type in ("payslip", "bank_statement")) < 2
        )
        detection.append({
            "kind": kind, "what": what, "positives": len(positives), "tp": tp, "fp": fp, "fn": fn,
            "missed_one_doc": missed_one_doc,
        })
    approved_v1 = [i for i, label in enumerate(v1_labels) if label == "APPROVE"]
    approved_v2 = [i for i, label in enumerate(v2_labels) if label == "APPROVE"]

    def planted_among(idx: list[int], attr: str) -> int:
        return sum(1 for i in idx if getattr(apps[i].labels, attr))

    s5 = next(i for i, a in enumerate(apps) if a.key == "S5")
    correct = [v2_labels[i] == truth[i] for i in range(n)]
    outcomes = metrics.simulate_correctness(seed, correct, FLIP).outcomes
    fit = list(range(0, n, 2))
    held = list(range(1, n, 2))
    states: dict[str, CalibrationState] = {}
    for i in fit:
        b = bucket_for(v2_labels[i], evid[i].value, CAL)
        start = states.get(b, CalibrationState(bucket=b, correct=0, total=0, calibrator_version=CAL.version))
        states[b] = update_counts(start, bool(outcomes[i]), CAL.version)
    held_outcomes = [outcomes[i] for i in held]
    uncal = [evid[i].value for i in held]
    cal = [
        decision_confidence(v2_labels[i], evid[i], states.get(bucket_for(v2_labels[i], evid[i].value, CAL)), CAL).value
        for i in held
    ]
    fit_base = sum(outcomes[i] for i in fit) / len(fit)
    return {
        "seed": seed, "n": n, "detection": detection,
        "v1_approved": len(approved_v1), "v1_now_referred": sum(1 for i in approved_v1 if v2_labels[i] == "REFER"),
        "v1_refer": v1_labels.count("REFER"), "v2_refer": v2_labels.count("REFER"),
        "v2_approved": len(approved_v2), "v2_approved_conflict": planted_among(approved_v2, "conflicts"),
        "v2_approved_stale": planted_among(approved_v2, "stale"),
        "v2_approved_employer": sum(1 for i in approved_v2 if "employer_mismatch" in apps[i].labels.unseen),
        "s5_label": v2_labels[s5], "s5_findings": any(s5 in kinds[k] for k in kinds),
        "oracle_agree": sum(correct), "label_counts": Counter(v2_labels),
        "fit_n": len(fit), "held_n": len(held), "fit_base": fit_base,
        "buckets": {b: (s.correct, s.total) for b, s in sorted(states.items())},
        "uncal": metrics.report(uncal, held_outcomes, "simulated"),
        "cal": metrics.report(cal, held_outcomes, "simulated"),
        "fit_base_brier": metrics.brier([fit_base] * len(held), held_outcomes),
    }


def render(rows: list[dict[str, Any]]) -> str:
    L = [
        "# Confidence and Conflict Detection Evaluation", "",
        "Generated by `scripts/evaluate_confidence.py` for Issue #128; every number below comes from that script and "
        f"is **simulated**: synthetic data (generator seeds {SEEDS[0]} and {SEEDS[1]}, {COUNT} generated applications "
        f"each plus the five fixed scenarios), simulated outcomes, no model, no network. Environment: Python "
        f"{platform.python_version()} on {platform.system()}, as-of date {AS_OF.isoformat()}, rules `{V1.version}` and "
        f"`{V2.version}` (status: {V2.status}), evidence confidence `{CONF.version}`, calibrator `{CAL.version}`. The "
        "thresholds, penalties and calibrator settings are proposals pending the contributor's review.", "",
        "## Method", "",
        "Each application is ingested and verified as the API would, then decided under `rules-v1` and `rules-v2`. "
        "Planted labels (`conflicts`, `stale`, `unseen`) and `true_income` are used only to score. The oracle label is "
        "computed here: REFER if a document is missing, or an income conflict or a stale document is planted; otherwise "
        "REJECT if the hard rules fail on the true income; otherwise APPROVE. A decision is 'correct' when it equals the "
        f"oracle label. Simulated outcome = that verdict flipped with probability {FLIP} (seeded). The calibrator is "
        "fitted on the even-numbered applications and every metric is reported on the odd-numbered ones. Detection is "
        "scored per application (a kind is found if any finding of that kind exists).", "",
        "## 1. Detection against planted labels", "",
        "| Seed | Finding kind | Planted | Found (tp) | False alarms (fp) | Missed (fn) | Recall | Precision | "
        "Always-flag precision | Never-flag recall |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        for d in r["detection"]:
            L.append(
                f"| {r['seed']} | {d['kind']} | {d['positives']} | {d['tp']} | {d['fp']} | {d['fn']} | "
                f"{ratio(d['tp'], d['positives'])} | {ratio(d['tp'], d['tp'] + d['fp'])} | "
                f"{ratio(d['positives'], r['n'])} | 0.00 |")
    L += ["", "The always-flag baseline flags every application (recall 1.00, precision equal to the planted share); the "
          "never-flag baseline finds nothing.", ""]
    for r in rows:
        for d in r["detection"]:
            if d["fn"]:
                L.append(f"- Seed {r['seed']}, {d['kind']}: {d['fn']} missed, of which {d['missed_one_doc']} have fewer "
                         "than two income documents, so there is nothing to compare.")
    L += ["", "### Not found, by design or untested", "",
          "- S5 (income overstated consistently across documents): " + "; ".join(
              f"seed {r['seed']}: decision {r['s5_label']}, findings {'yes' if r['s5_findings'] else 'none'}" for r in rows)
          + ". Undetectable by any comparison here.",
          "- Duplicate documents: the generator plants none, so detection is covered by unit tests only and not "
          "evaluated here. The temporal check is also unit-tested only.",
          "- Model-judged contradictions (FR8) are deferred and not evaluated.", "",
          "## 2. Effect on decisions", "",
          "| Seed | v1 APPROVE | of those, REFER under v2 | v1 REFER | v2 REFER | v2 APPROVE with a planted conflict | "
          "with a stale document | with an employer mismatch |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['seed']} | {r['v1_approved']} | {pct(r['v1_now_referred'], r['v1_approved'])} | "
                 f"{pct(r['v1_refer'], r['n'])} | {pct(r['v2_refer'], r['n'])} | {r['v2_approved_conflict']} of "
                 f"{r['v2_approved']} | {r['v2_approved_stale']} of {r['v2_approved']} | "
                 f"{r['v2_approved_employer']} of {r['v2_approved']} |")
    L += ["", "The employer mismatch is a low severity finding that lowers confidence but does not force REFER, so these "
          "approvals are by design.", "",
          "## 3. Confidence on simulated outcomes", "",
          "| Seed | Applications | Oracle agrees with v2 | Fit half | Report half | Fit-half base rate |",
          "|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['seed']} | {r['n']} | {pct(r['oracle_agree'], r['n'])} | {r['fit_n']} | {r['held_n']} | "
                 f"{r['fit_base']:.3f} |")
    L += ["", "Metrics on the report half, with the base-rate baseline beside them. `evidence` is the evidence confidence "
          "used directly as the forecast; `decision` is the calibrated decision confidence. Every report half is below "
          f"{rows[0]['cal'].min_n} forecasts, so all are flagged noisy.", "",
          "| Seed | Forecast | n | Brier | Base-rate Brier (fit half) | Base-rate Brier (this half) | ECE ({} bins) | "
          "Resolution | Noisy |".format(rows[0]["cal"].bin_count), "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        for name in ("uncal", "cal"):
            m = r[name]
            L.append(f"| {r['seed']} | {'evidence' if name == 'uncal' else 'decision'} | {m.n} | {m.brier:.4f} | "
                     f"{r['fit_base_brier']:.4f} | {m.baseline_brier:.4f} | {m.ece:.4f} | {m.resolution:.4f} | "
                     f"{'yes' if m.noisy else 'no'} |")
    beat = sum(1 for r in rows if r["cal"].brier < r["fit_base_brier"])
    better = sum(1 for r in rows if r["cal"].brier < r["uncal"].brier)
    L += ["", f"Reading: the calibrated decision confidence has a lower Brier score than the raw evidence confidence in "
          f"{better} of {len(rows)} seeds and a lower Brier score than the fit-half base-rate forecast in {beat} of "
          f"{len(rows)} seeds. Its resolution is near zero: the calibration step moves the forecasts to the observed "
          "rate but does not tell right decisions from wrong ones, as spike 4 predicted. The raw evidence confidence is "
          "a score, not a probability, so its large ECE is expected.", "",
          "### Calibrator buckets after the fit half (correct / total)", ""]
    for r in rows:
        L.append(f"- Seed {r['seed']}: " + "; ".join(f"{b} {c}/{t}" for b, (c, t) in r["buckets"].items()))
    L += ["", "### Reliability table of the decision confidence (report half, non-empty bins)", "",
          "| Seed | Bin | Count | Mean confidence | Accuracy | Noisy |", "|---|---|---|---|---|---|"]
    for r in rows:
        for b in r["cal"].bins:
            if b.count:
                L.append(f"| {r['seed']} | {b.lower:.1f} to {b.upper:.1f} | {b.count} | {b.mean_confidence:.3f} | "
                         f"{b.accuracy:.3f} | {'yes' if b.noisy else 'no'} |")
    L += ["", "## Limits", "",
          "- Simulated data and simulated outcomes from this project's generator and oracle; the oracle and the "
          "detectors share assumptions (planted conflicts are defined by the same 10 percent tolerance), so detection "
          "recall tests the wiring, not real fraud.",
          "- The report halves are small (under 200 forecasts, flagged noisy) and several bins hold few forecasts; "
          "differences against the baseline of a few thousandths are not evidence of anything.",
          "- Outcomes are flipped with a fixed noise rate, which caps what any forecast can achieve.",
          "- No real outcomes exist, so nothing here shows calibration on real decisions.",
          "- Precision counts findings of the kind on the application; it does not check that the right documents were "
          "named.", ""]
    return "\n".join(L)


def main() -> int:
    rows = [evaluate(s) for s in SEEDS]
    REPORT.write_text(render(rows))
    sys.stdout.write(f"wrote {REPORT}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
