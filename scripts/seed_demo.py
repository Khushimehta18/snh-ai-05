"""Seed the demo scenarios S1 to S5 into a running backend through its HTTP API and print the ids as JSON.

Usage: python -I scripts/seed_demo.py http://127.0.0.1:8769 > seed.json
The data is synthetic (backend/app/evidence/generator.py). S2 also gets a `contradicts` edge between the payslip and
the bank statement, and S1 and S5 get simulated outcomes (S5 with the true income, so it is attributed).
Needs the repository root on the path, so run it as `python -m scripts.seed_demo URL` from the root if the import fails.
"""
import json
import os
import sys
from typing import Any

import httpx

from backend.app.evidence import generator as g

AS_OF = "2026-12-05"


def body(app: g.SyntheticApplication) -> dict[str, Any]:
    return {
        "stated_income": app.stated_income,
        "requested_amount": app.requested_amount,
        "documents": [
            {
                "doc_type": d.doc_type, "content": d.content, "free_text": d.free_text,
                "source_timestamp": d.source_timestamp, "source": {"name": d.doc_type, "source_type": d.doc_type},
            }
            for d in app.documents
        ],
    }


def main(base: str) -> int:
    out: dict[str, Any] = {}
    token = os.environ.get("API_TOKEN", "")  # sent as a bearer token when the backend requires one
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with httpx.Client(base_url=base, timeout=30, headers=headers) as c:
        def ok(r: httpx.Response) -> Any:
            r.raise_for_status()
            return r.json()

        for app in g.core_scenarios():
            submitted = ok(c.post("/applications", json=body(app)))
            app_id = submitted["application_id"]
            ok(c.post(f"/applications/{app_id}/verify"))
            if app.key == "S2":
                ids = {e["doc_type"]: e["evidence_id"] for e in submitted["evidence"]}
                ok(c.post(f"/applications/{app_id}/edges", json={
                    "from_evidence_id": ids["payslip"], "to_evidence_id": ids["bank_statement"],
                    "relation": "contradicts", "created_by": "seed_demo",
                }))
            decision = ok(c.post(f"/applications/{app_id}/decision", json={"as_of": AS_OF}))
            out[app.key] = {"application_id": app_id, "decision_id": decision["id"], "label": decision["label"]}
            if app.key == "S1":
                repaid = {"observed": "repaid", "reported_by": "simulated"}
                ok(c.post(f"/decisions/{decision['id']}/outcome", json=repaid))
            if app.key == "S5":
                docs = [{"doc_type": d.doc_type, "income": app.true_income if d.doc_type != "id_document" else None,
                         "source_timestamp": "2026-11-25"} for d in app.documents]
                ok(c.post(f"/decisions/{decision['id']}/outcome", json={
                    "observed": "defaulted", "reported_by": "simulated",
                    "corrections": {"true_income": app.true_income, "true_documents": docs},
                }))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8769"))
