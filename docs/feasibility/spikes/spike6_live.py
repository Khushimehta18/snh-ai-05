"""Spike 6 (throwaway): live Gemini checks. Key read from a file outside the repo; never printed."""
import json, os, sys, time
from providers import GeminiProvider, Extracted, PROMPT_V, PROMPT, key
from docs_text import DOCS, EXPECTED_INCOME
ENV = ".env"  # repo-root .env, run from the repo root; the file is git-ignored
API = next(l.split("=", 1)[1].strip().strip('"\'') for l in open(ENV) if l.startswith("GEMINI_API_KEY="))
def scrub(s): return str(s).replace(API, "<key>")[:300]
from google import genai
from google.genai import types
c = genai.Client(api_key=API, http_options={"timeout": 30000})
print("== models visible to the key (names containing gemini-3 or flash) ==")
try:
    names = [m.name for m in c.models.list()]
    print(len(names), "models;", [n for n in names if "flash" in n and ("3.8" in n or "3.5" in n or "3.1" in n)][:12])
except Exception as e: print("list failed:", type(e).__name__, scrub(e)); names = []
fixtures = {}
for model in ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.1-flash-lite"]:
    print("== model", model)
    p = GeminiProvider(API, model)
    for k, text in DOCS.items():
        try:
            t0 = time.time(); out, meta = p.extract("income", PROMPT_V, text, Extracted); dt = time.time() - t0
            ok = out.income == EXPECTED_INCOME[k]
            print(f"  {k}: income={out.income} employer={out.employer!r} instr_flag={out.contains_instructions_to_the_reader} income_ok={ok} {dt:.2f}s")
            if model == "gemini-3.5-flash-lite":
                fixtures[key("income", PROMPT_V, text)] = {"output": out.model_dump(), "model": model, "doc": k}
        except Exception as e:
            print(f"  {k}: ERROR {type(e).__name__}: {scrub(e)}")
            break
print("== log-probabilities request (3.5 flash-lite) ==")
try:
    r = c.models.generate_content(model="gemini-3.5-flash-lite", contents="Answer yes or no: is 7 prime?",
        config=types.GenerateContentConfig(response_logprobs=True, logprobs=3, temperature=0))
    lp = r.candidates[0].logprobs_result
    print("logprobs returned:", lp is not None and bool(getattr(lp, "chosen_candidates", None)))
except Exception as e: print("logprobs ERROR:", type(e).__name__, scrub(e))
print("== 5 sequential calls, 3.5 flash-lite ==")
ts = []
p = GeminiProvider(API, "gemini-3.5-flash-lite")
for i in range(5):
    try:
        t0 = time.time(); p.extract("income", PROMPT_V, DOCS["S1_payslip"], Extracted); ts.append(round(time.time() - t0, 2))
    except Exception as e: ts.append(type(e).__name__ + ":" + scrub(e)[:80])
print("seconds:", ts, "at", time.strftime("%Y-%m-%d %H:%M %Z"))
json.dump(fixtures, open("spike6_fixtures.json", "w"), indent=1)
print("fixtures saved:", len(fixtures))
