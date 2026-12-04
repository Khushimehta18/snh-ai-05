import base64
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from ghapi import GateError  # noqa: E402
import label_issue  # noqa: E402
import phase_gate  # noqa: E402

NAMES = ["0-discovery", "1-research", "2-feasibility", "3-foundation", "4-evidence"]


def manifest(done=(0, 1, 2, 3), issues=None):
    issues = issues or {0: [1], 1: [2], 2: [3], 3: [4], 4: [9]}
    return {"phases": {str(i): {"status": "complete" if i in done else "not_started",
                                 "depends_on": [i - 1] if i else [],
                                 "required_issues": issues[i],
                                 "completion_record": "rec" if i in done else None} for i in range(5)}}


def issue(n, phase, state="open", reason=None, label=True, ms=True, title=True):
    return {"number": n, "state": state, "state_reason": reason,
            "title": f"[Phase {phase}] t" if title else "no prefix",
            "labels": [{"name": f"phase: {NAMES[phase]}"}] if label else [],
            "milestone": {"title": f"Phase {phase}: x"} if ms else None}


class Fake:
    def __init__(self, base="main", body="Closes #9", closed_merged=True, ci="success", mf=None,
                 pred_issue_open=False, i9=None, missing=()):
        self.d = {
            "/pulls/20": {"base": {"ref": base}, "head": {"sha": "abc"}, "body": body},
            "/contents/docs/phases/phase-status.json?ref=main":
                {"content": base64.b64encode(json.dumps(mf or manifest()).encode()).decode()},
            "/issues/9": i9 or issue(9, 4),
            "/commits/abc/check-runs": [{"name": "ci", "status": "completed", "conclusion": ci}],
        }
        for n, p in ((1, 0), (2, 1), (3, 2), (4, 3)):
            open_ = pred_issue_open and n == 4
            self.d[f"/issues/{n}"] = issue(n, p, "open" if open_ else "closed", None if open_ else "completed")
            self.d[f"/issues/{n}/timeline"] = [{"event": "cross-referenced", "source": {"issue": {
                "pull_request": {"merged_at": "2026-01-01" if closed_merged else None}}}}]
        for m in missing:
            self.d.pop(m)

    def __call__(self, path, **kw):
        if path not in self.d:
            raise GateError(f"404 {path}")
        return self.d[path]


def run(fake):
    return phase_gate.check(fake, 20, sleep=lambda s: None, ci_timeout=0)


class Scenarios(unittest.TestCase):
    def test_01_phase4_pr_while_phase3_incomplete(self):
        e = run(Fake(mf=manifest(done=(0, 1, 2)), pred_issue_open=True))
        self.assertTrue(any("Phase 3 is not marked complete" in x for x in e))
        self.assertTrue(any("#4 is not closed" in x for x in e))

    def test_02_phase4_pr_after_phase3_complete(self):
        self.assertEqual(run(Fake()), [])

    def test_03_missing_issue(self):
        e = run(Fake(missing=["/issues/9"]))
        self.assertTrue(any("not found" in x for x in e))

    def test_03b_no_issue_reference(self):
        self.assertTrue(any("no 'Closes" in x for x in run(Fake(body="nothing"))))

    def test_04_wrong_phase_prefix(self):
        e = run(Fake(i9=issue(9, 4, title=False)))
        self.assertTrue(any("lacks" in x for x in e))

    def test_05_unmerged_prerequisite_pr(self):
        e = run(Fake(closed_merged=False))
        self.assertTrue(any("no merged PR" in x for x in e))

    def test_06_failed_ci(self):
        self.assertTrue(any("CI check failed" in x for x in run(Fake(ci="failure"))))

    def test_06b_ci_never_appears(self):
        f = Fake()
        f.d["/commits/abc/check-runs"] = []
        self.assertTrue(any("missing or not finished" in x for x in run(f)))

    def test_07_missing_phase_metadata(self):
        f = Fake()
        f.d["/contents/docs/phases/phase-status.json?ref=main"] = {"content": base64.b64encode(b"{}").decode()}
        self.assertTrue(any("manifest" in x for x in run(f)))

    def test_07b_manifest_unreachable_fails_closed(self):
        self.assertTrue(any("manifest" in x for x in run(Fake(missing=["/contents/docs/phases/phase-status.json?ref=main"]))))

    def test_08_wrong_target_branch(self):
        self.assertTrue(any("expected 'main'" in x for x in run(Fake(base="dev"))))

    def test_09_missing_phase_label(self):
        self.assertTrue(any("phase label" in x or "phase: 4-" in x for x in run(Fake(i9=issue(9, 4, label=False)))))

    def test_10_missing_milestone(self):
        self.assertTrue(any("milestone" in x for x in run(Fake(i9=issue(9, 4, ms=False)))))

    def test_11_predecessor_api_error_fails_closed(self):
        e = run(Fake(missing=["/issues/4/timeline"]))
        self.assertTrue(any("unverifiable" in x for x in e))


class Labels(unittest.TestCase):
    def test_adds_phase_and_triage(self):
        a, r, w = label_issue.plan("[Phase 4] x", [])
        self.assertEqual(a, ["phase: 4-evidence", "status: triage"])
        self.assertEqual(len(w), 2)

    def test_replaces_wrong_phase_label(self):
        a, r, _ = label_issue.plan("[Phase 1] x", ["phase: 4-evidence", "status: ready"])
        self.assertEqual((a, r), (["phase: 1-research"], ["phase: 4-evidence"]))

    def test_unknown_phase_is_safe(self):
        a, r, w = label_issue.plan("[Phase 99] x", [])
        self.assertEqual((a, r), ([], []))
        self.assertTrue(w)


if __name__ == "__main__":
    unittest.main()
