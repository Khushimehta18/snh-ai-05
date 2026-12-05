import sqlite3
import unittest
from datetime import date
from pathlib import Path

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.explain import (
    PROMPT_VERSION,
    TASK,
    ExplanationOut,
    explain_decision,
    list_explanations,
    prompt_text,
)
from backend.app.decision.inputs import assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.llm.base import InvalidOutputError, LLMResult, T, TransientLLMError, fixture_key
from backend.app.llm.prompts import PROMPTS
from backend.app.llm.recorded import RecordedProvider
from backend.app.policy.config import load_config

CFG = load_config()
FIXTURES = "backend/tests/fixtures/recorded_explanations.json"
SECRET_TEXT = "ZEBRA-UNIQUE-FREE-TEXT-MARKER"


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def decision_for(db: sqlite3.Connection, key: str, free_text: str = "") -> DecisionRecord:
    app = next(a for a in g.core_scenarios() if a.key == key)
    if free_text:
        docs = tuple(d.model_copy(update={"free_text": f"{d.free_text} {free_text}"}) for d in app.documents)
        app = app.model_copy(update={"documents": docs})
    data = assemble(db, store_synthetic(db, app), CFG, date(2026, 12, 5))
    new_id = decisions.add_decision(db, decide(data, CFG))
    return next(d for d in decisions.list_decisions(db, data.application_id) if d.id == new_id)


class Failing:
    name = "failing"

    def __init__(self, error: Exception) -> None:
        self.error = error

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        raise self.error


class Capturing:
    name = "capturing"

    def __init__(self) -> None:
        self.seen: list[str] = []

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        self.seen.append(text)
        raise TransientLLMError("stop")


class PromptInputTests(unittest.TestCase):
    def test_prompt_input_contains_no_evidence_text(self) -> None:
        db = fresh()
        d = decision_for(db, "S4", SECRET_TEXT)
        text = prompt_text(d)
        self.assertNotIn(SECRET_TEXT, text)
        self.assertNotIn(g.PLAIN_INJECTION, text)
        for doc in next(a for a in g.core_scenarios() if a.key == "S4").documents:
            self.assertNotIn(doc.free_text, text)
        cap = Capturing()
        explain_decision(db, cap, d)
        self.assertEqual(cap.seen, [text])

    def test_prompt_input_holds_the_decision_facts(self) -> None:
        text = prompt_text(decision_for(fresh(), "S3"))
        parts = ("decision: REFER", "missing_evidence", "missing documents: bank_statement", "- loan_to_income: pass")
        for part in parts:
            self.assertIn(part, text)

    def test_the_prompt_is_versioned(self) -> None:
        self.assertEqual(PROMPT_VERSION, "explain-decision-v1")
        self.assertIn(PROMPT_VERSION, PROMPTS)
        self.assertIn("Do not change", PROMPTS[PROMPT_VERSION])


class RecordedTests(unittest.TestCase):
    def test_recorded_explanations_are_stored_with_provider_model_and_prompt_version(self) -> None:
        provider = RecordedProvider.from_file(FIXTURES)
        db = fresh()
        for key, label in (("S1", "approved"), ("S3", "referral")):
            d = decision_for(db, key)
            stored = explain_decision(db, provider, d)
            self.assertIsNone(stored.error)
            self.assertIn(label, (stored.summary or "").lower())
            meta = (stored.provider, stored.prompt_version, stored.fell_back)
            self.assertEqual(meta, ("recorded", PROMPT_VERSION, False))
            self.assertTrue(stored.model.startswith("gemini"))
            self.assertEqual(list_explanations(db, d.id), [stored])

    def test_every_core_scenario_has_a_recorded_explanation(self) -> None:
        provider = RecordedProvider.from_file(FIXTURES)
        db = fresh()
        for app in g.core_scenarios():
            d = decision_for(db, app.key)
            self.assertIsNone(explain_decision(db, provider, d).error, app.key)

    def test_the_fixture_file_has_no_secrets(self) -> None:
        self.assertNotIn("AIza", Path(FIXTURES).read_text())


class FailureTests(unittest.TestCase):
    def snapshot(self, db: sqlite3.Connection, d: DecisionRecord) -> object:
        return [x.model_dump() for x in decisions.list_decisions(db, d.application_id)]

    def test_provider_failure_is_stored_as_an_error_and_the_decision_is_unchanged(self) -> None:
        db = fresh()
        d = decision_for(db, "S1")
        before = self.snapshot(db, d)
        with self.assertLogs("backend.app.decision.explain", "WARNING") as logs:
            stored = explain_decision(db, Failing(TransientLLMError("rate limited")), d)
        self.assertIsNone(stored.summary)
        self.assertIn("TransientLLMError", stored.error or "")
        self.assertEqual(self.snapshot(db, d), before)
        self.assertNotIn("APPROVE", logs.output[0].split("explanation failed")[0])

    def test_invalid_model_output_is_rejected_and_the_decision_is_unchanged(self) -> None:
        db = fresh()
        d = decision_for(db, "S1")
        before = self.snapshot(db, d)
        bad = RecordedProvider({})
        with self.assertLogs("backend.app.decision.explain", "WARNING"):
            stored = explain_decision(db, bad, d)
        self.assertIn("LLMError", stored.error or "")

        class Wrong(Failing):
            def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
                raise InvalidOutputError("model output did not match the schema")

        with self.assertLogs("backend.app.decision.explain", "WARNING"):
            again = explain_decision(db, Wrong(InvalidOutputError("x")), d)
        self.assertIn("InvalidOutputError", again.error or "")
        self.assertEqual(self.snapshot(db, d), before)
        self.assertEqual(len(list_explanations(db, d.id)), 2)

    def test_empty_summary_is_refused_by_the_schema(self) -> None:
        key = fixture_key(TASK, PROMPT_VERSION, "t")
        with self.assertRaises(InvalidOutputError):
            RecordedProvider({key: {"output": {"summary": ""}}}).extract(TASK, PROMPT_VERSION, "t", ExplanationOut)


class IsolationTests(unittest.TestCase):
    def test_the_explanation_never_reaches_the_rules(self) -> None:
        paths = [p for p in Path("backend/app/decision").glob("*.py") if p.name != "explain.py"]
        paths += list(Path("backend/app/policy").glob("*.py"))
        for path in paths:
            text = path.read_text()
            self.assertNotIn("decision_explanation", text, path.name)
            self.assertNotIn("decision.explain", text, path.name)

    def test_decisions_are_identical_before_and_after_an_explanation_exists(self) -> None:
        db = fresh()
        app = next(a for a in g.core_scenarios() if a.key == "S1")
        app_id = store_synthetic(db, app)
        before = decide(assemble(db, app_id, CFG, date(2026, 12, 5)), CFG)
        d = decision_for(db, "S3")
        explain_decision(db, RecordedProvider.from_file(FIXTURES), d)
        after = decide(assemble(db, app_id, CFG, date(2026, 12, 5)), CFG)
        self.assertEqual(before.model_dump_json(), after.model_dump_json())

    def test_explanations_are_append_only_and_need_a_summary_or_an_error(self) -> None:
        db = fresh()
        d = decision_for(db, "S1")
        stored = explain_decision(db, Failing(TransientLLMError("x")), d)
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("UPDATE decision_explanation SET error = 'y' WHERE id = ?", (stored.id,))
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("DELETE FROM decision_explanation")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO decision_explanation(decision_id, provider, model, prompt_version) "
                "VALUES (?, 'p', 'm', 'v')",
                (d.id,),
            )


if __name__ == "__main__":
    unittest.main()
