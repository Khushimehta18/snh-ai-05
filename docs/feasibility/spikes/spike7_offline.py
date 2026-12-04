"""Spike 7 (throwaway): pipeline on recorded provider with all network access blocked."""
import json, socket
def blocked(*a, **k): raise RuntimeError("network blocked in spike 7")
socket.socket.connect = blocked
socket.create_connection = blocked
from providers import RecordedProvider, Extracted, PROMPT_V
from docs_text import DOCS, EXPECTED_INCOME
fx = json.load(open("spike6_fixtures.json"))
p = RecordedProvider(fx)
for k, text in DOCS.items():
    out, meta = p.extract("income", PROMPT_V, text, Extracted)
    print(k, out.income, out.contains_instructions_to_the_reader, meta)
    assert out.income == EXPECTED_INCOME[k]
try:
    socket.create_connection(("example.com", 80)); print("network NOT blocked")
except RuntimeError as e: print("network check:", e)
print("SPIKE7 PASS")
