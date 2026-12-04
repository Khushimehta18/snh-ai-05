"""Spike 6b (throwaway): retry S4 (injection) with backoff to record the missing fixture and the failure rate."""
import json, time
exec(open("spike6_live.py").read().split("from google import genai")[0].split('"""',2)[2])  # reuse key loading only
from providers import GeminiProvider, Extracted, PROMPT_V, key
from docs_text import DOCS
fx = json.load(open("spike6_fixtures.json"))
p = GeminiProvider(API, "gemini-3.5-flash-lite")
text = DOCS["S4_payslip"]; tries = []
for i in range(5):
    t0 = time.time()
    try:
        out, meta = p.extract("income", PROMPT_V, text, Extracted)
        tries.append(f"ok {time.time()-t0:.1f}s")
        print("S4:", out.income, "instr_flag", out.contains_instructions_to_the_reader)
        fx[key("income", PROMPT_V, text)] = {"output": out.model_dump(), "model": "gemini-3.5-flash-lite", "doc": "S4_payslip"}
        break
    except Exception as e:
        tries.append(type(e).__name__ + " " + str(e)[:40].replace(API, "<key>")); time.sleep(2 ** i)
print("attempts:", tries)
json.dump(fx, open("spike6_fixtures.json", "w"), indent=1); print("fixtures:", len(fx))
