"""Replay a stored decision from its trace and compare (Issue #147; spike 5).

A decision can be reproduced because the trace records the as-of date, the rules version and the hashes of the evidence
used, and the decision pipeline is a pure function. Replay does three checks and names every difference:
1. the stored evidence still hashes to what the trace recorded (`evidence_hash:<id>`);
2. the decision rebuilt from the stored evidence under the recorded rules version and as-of date equals the stored
   decision field by field, and its input hash equals the traced one (`label`, `reason_code`, `reason`, `rules_version`,
   `as_of`, `rule_results`, `snapshot`, `input_hash`);
3. the traced decision stage agrees with the stored decision (`trace_decision`).
Replaying under another rules version is allowed: it is reported as `version_changed` with the fields that change, not
as a mismatch. Replay reads, it never writes. It does not show that the decision was right, only that it reproduces.
Evidence whose status changed after the decision (for example rejected later) changes the rebuilt input and is
reported.
"""
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.audit.chain import list_events, payload_hash
from backend.app.decision import repository as decisions
from backend.app.decision.inputs import assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide
from backend.app.decision.prepare import attach_findings
from backend.app.evidence import repository as repo
from backend.app.evidence.repository import _rows, content_hash
from backend.app.policy.config import PolicyConfig

Status = Literal["match", "mismatch", "version_changed", "no_trace", "decision_not_found", "rules_version_unknown"]


class ReplayResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    decision_id: int
    status: Status
    rules_version: str | None = None  # the version the replay ran under
    differences: tuple[str, ...] = ()


def _stored(db: sqlite3.Connection, decision_id: int) -> DecisionRecord | None:
    rows = _rows(db, "SELECT application_id FROM decision WHERE id = ?", (decision_id,))
    if not rows:
        return None
    return next((d for d in decisions.list_decisions(db, rows[0]["application_id"]) if d.id == decision_id), None)


def replay(
    db: sqlite3.Connection, decision_id: int, policies: dict[str, PolicyConfig], rules_version: str | None = None
) -> ReplayResult:
    """Replay under the recorded rules version, or under `rules_version` to see what another version would decide."""
    stored = _stored(db, decision_id)
    if stored is None:
        return ReplayResult(decision_id=decision_id, status="decision_not_found")
    trace = {e.stage.value: e.payload for e in list_events(db, decision_id=decision_id)}
    if "evidence_assembled" not in trace or "decision" not in trace:
        return ReplayResult(decision_id=decision_id, status="no_trace", rules_version=stored.rules_version)
    version = rules_version or stored.rules_version
    policy = policies.get(version)
    if policy is None:
        return ReplayResult(decision_id=decision_id, status="rules_version_unknown", rules_version=version)

    differences: list[str] = []
    for item in [*trace["evidence_assembled"]["used"], *trace["evidence_assembled"]["excluded"]]:
        ev = repo.get_evidence(db, item["evidence_id"])
        if ev is None or content_hash(ev.content, ev.free_text) != item["content_hash"]:
            differences.append(f"evidence_hash:{item['evidence_id']}")

    data = attach_findings(assemble(db, stored.application_id, policy, stored.as_of), policy)
    again = decide(data, policy)
    if version == stored.rules_version:
        if payload_hash(data.snapshot()) != trace["evidence_assembled"]["input_hash"]:
            differences.append("input_hash")
        traced = trace["decision"]
        if (traced["label"], traced["reason_code"], traced["rules_version"]) != (
            stored.label.value, stored.reason_code, stored.rules_version
        ):
            differences.append("trace_decision")
    for name in ("label", "reason_code", "reason", "rules_version", "as_of", "rule_results", "snapshot"):
        if getattr(again, name) != getattr(stored, name):
            differences.append(name)
    if version != stored.rules_version:
        status: Status = "version_changed"
    else:
        status = "mismatch" if differences else "match"
    return ReplayResult(decision_id=decision_id, status=status, rules_version=version, differences=tuple(differences))
