"""Record real Gemini explanations of the core synthetic decisions as fixtures for the recorded provider (Issue #104).

Uses the key in the git-ignored .env (never printed) and sends only structured decision facts from synthetic
applications. About five calls, paced under the free-tier limit. Run from the repository root:
    PYTHONPATH=. .venv/bin/python scripts/record_explanations.py
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

from backend.app.config import get_settings
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.explain import PROMPT_VERSION, TASK, ExplanationOut, prompt_text
from backend.app.decision.inputs import assemble
from backend.app.decision.pipeline import decide
from backend.app.evidence.generator import core_scenarios
from backend.app.evidence.seed import store_synthetic
from backend.app.llm.base import LLMError, fixture_key
from backend.app.llm.gemini import GeminiProvider
from backend.app.policy.config import load_config

OUT = Path("backend/tests/fixtures/recorded_explanations.json")


def main() -> int:
    settings = get_settings()
    key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    provider = GeminiProvider(key, settings.llm_model, settings.llm_timeout_seconds)
    config = load_config()
    db = connect(":memory:")
    apply_migrations(db)
    fixtures = json.loads(OUT.read_text()) if OUT.exists() else {}
    ok = failed = 0
    for app in core_scenarios():
        data = assemble(db, store_synthetic(db, app), config, date(2026, 12, 5))
        decision_id = decisions.add_decision(db, decide(data, config))
        record = next(d for d in decisions.list_decisions(db, data.application_id) if d.id == decision_id)
        text = prompt_text(record)
        k = fixture_key(TASK, PROMPT_VERSION, text)
        if k in fixtures:
            continue
        try:
            result = provider.extract(TASK, PROMPT_VERSION, text, ExplanationOut)
        except LLMError as exc:
            failed += 1
            sys.stdout.write(f"{app.key}: failed ({type(exc).__name__})\n")
            continue
        doc = f"{app.key}_{record.label.value}"
        fixtures[k] = {"output": result.output.model_dump(), "model": result.meta.model, "doc": doc}
        ok += 1
        time.sleep(5)
    OUT.write_text(json.dumps(fixtures, indent=1, sort_keys=True) + "\n")
    sys.stdout.write(f"recorded {ok}, failed {failed}, total in file {len(fixtures)}, model {settings.llm_model}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
