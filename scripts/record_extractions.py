"""Record real Gemini answers for the core synthetic scenarios as fixtures for the recorded provider (Issue #83).

Uses the key in the git-ignored .env (never printed) and sends only synthetic text. One call per distinct document,
paced under the free-tier limit of 15 requests per minute. Run from the repository root:
    PYTHONPATH=. .venv/bin/python scripts/record_extractions.py
"""
import json
import sys
import time
from pathlib import Path

from backend.app.config import get_settings
from backend.app.evidence.extract import PROMPT_VERSION, TASK, ExtractedFields
from backend.app.evidence.generator import core_scenarios
from backend.app.evidence.untrusted import wrap_untrusted
from backend.app.llm.base import LLMError, fixture_key
from backend.app.llm.gemini import GeminiProvider

OUT = Path("backend/tests/fixtures/recorded_evidence_extractions.json")


def main() -> int:
    settings = get_settings()
    key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    provider = GeminiProvider(key, settings.llm_model, settings.llm_timeout_seconds)
    fixtures = json.loads(OUT.read_text()) if OUT.exists() else {}
    seen: set[str] = set()
    ok = failed = 0
    for app in core_scenarios():
        for doc in app.documents:
            text = wrap_untrusted(doc.free_text)
            k = fixture_key(TASK, PROMPT_VERSION, text)
            if k in seen or k in fixtures:
                continue
            seen.add(k)
            try:
                result = provider.extract(TASK, PROMPT_VERSION, text, ExtractedFields)
            except LLMError as exc:
                failed += 1
                sys.stdout.write(f"{app.key} {doc.doc_type}: failed ({type(exc).__name__})\n")
                continue
            fixtures[k] = {"output": result.output.model_dump(), "model": result.meta.model, "doc": f"{app.key}_{doc.doc_type}"}
            ok += 1
            time.sleep(5)
    OUT.write_text(json.dumps(fixtures, indent=1, sort_keys=True) + "\n")
    sys.stdout.write(f"recorded {ok}, failed {failed}, total in file {len(fixtures)}, model {settings.llm_model}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
