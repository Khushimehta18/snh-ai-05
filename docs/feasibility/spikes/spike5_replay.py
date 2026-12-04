"""Spike 5 (throwaway): replay a stored trace with corrected inputs to attribute an error."""
import copy, json
from common import SCENARIOS, decide, AS_OF, MAX_LTI
a = SCENARIOS["S5"]
trace = {"input": copy.deepcopy(a), "as_of": AS_OF.isoformat(), "result": decide(a)}   # what the audit trail would hold
print("original decision", trace["result"]["decision"])
assert trace["result"]["decision"] == "APPROVE"
outcome = {"decision_id": "S5", "defaulted": True, "true_income": 30000}   # later, observed
stored = json.loads(json.dumps(trace))   # round trip through JSON like a database row

def replay(stored, mutate):
    x = copy.deepcopy(stored["input"]); mutate(x)
    from datetime import date
    return decide(x, as_of=date.fromisoformat(stored["as_of"]))["decision"]

def fix_evidence(x):
    for e in x["evidence"]:
        if e.get("income") is not None: e["income"] = outcome["true_income"]
    x["stated_income"] = outcome["true_income"]
cands = {
  "evidence_wrong_or_stale": lambda x: fix_evidence(x),
  "policy_rule_error": lambda x: None,   # rule replay with the same facts: no change expected
}
res = {k: replay(stored, m) for k, m in cands.items()}
print("replay results", res)
flipped = [k for k, v in res.items() if v != stored["result"]["decision"]]
print("causes that flip the decision:", flipped)
assert flipped == ["evidence_wrong_or_stale"]
print("SPIKE5 PASS")
