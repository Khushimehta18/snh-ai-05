"""Spike 1 (throwaway): FastAPI + Pydantic + test client smoke test."""
import sys
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

app = FastAPI()

class Application(BaseModel):
    applicant_id: str
    stated_income: float = Field(gt=0)
    requested_amount: float = Field(gt=0)

@app.post("/decide")
def decide(a: Application):
    return {"decision": "REFER", "echo": a.model_dump()}

c = TestClient(app)
ok = c.post("/decide", json={"applicant_id": "A1", "stated_income": 50000, "requested_amount": 10000})
bad = c.post("/decide", json={"applicant_id": "A1", "stated_income": -5, "requested_amount": 10000})
print("python", sys.version.split()[0])
print("valid request status", ok.status_code, ok.json()["decision"])
print("invalid request status", bad.status_code)
assert ok.status_code == 200 and bad.status_code == 422
print("SPIKE1 PASS")
