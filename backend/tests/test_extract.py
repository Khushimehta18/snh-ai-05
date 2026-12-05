import logging
import sqlite3
import unittest

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.extract import PROMPT_VERSION, ExtractedFields, extract_evidence
from backend.app.evidence.models import NewApplication, Status
from backend.app.evidence.reliability import source_for
from backend.app.evidence.untrusted import BEGIN, END
from backend.app.llm.base import InvalidOutputError, LLMResult, ProviderMeta, T, TransientLLMError
from backend.app.llm.fallback import FallbackProvider
from backend.app.llm.prompts import get_prompt
from backend.app.llm.recorded import RecordedProvider

FIXTURES = "backend/tests/fixtures/recorded_evidence_extractions.json"


def store(db: sqlite3.Connection, doc: g.Document) -> int:
    app_id = repo.add_application(db, NewApplication(stated_income=60000, requested_amount=20000))
    src = repo.add_source(db, source_for(doc.doc_type, doc.doc_type))
    return repo.add_evidence(db, app_id, src, doc.doc_type, dict(doc.content), doc.source_timestamp, doc.free_text)[0]


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


class Spy:
    """Provider that records what it was sent and returns a fixed answer."""

    name = "spy"

    def __init__(self) -> None:
        self.texts: list[str] = []

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        self.texts.append(text)
        return LLMResult(schema.model_validate({"income": 1.0}), ProviderMeta("spy", "m", prompt_version))


class Failing:
    name = "failing"

    def __init__(self, error: Exception) -> None:
        self.error = error

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        raise self.error


class ExtractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.recorded = RecordedProvider.from_file(FIXTURES)
        self.core = {a.key: a for a in g.core_scenarios()}

    def test_recorded_extraction_is_stored_as_an_interpretation_with_metadata(self) -> None:
        db = fresh()
        eid = store(db, self.core["S1"].documents[0])
        out = extract_evidence(db, self.recorded, eid)
        self.assertIsNone(out.error)
        assert out.interpretation is not None
        self.assertEqual(out.interpretation.fields["income"], 60000.0)
        self.assertEqual(out.interpretation.fields["employer"], "Acme Ltd")
        self.assertEqual(out.interpretation.provider, "recorded")
        self.assertEqual(out.interpretation.model, "gemini-3.5-flash-lite")  # the model that produced the recording
        self.assertEqual(out.interpretation.prompt_version, PROMPT_VERSION)
        self.assertFalse(out.interpretation.fell_back)

    def test_interpretation_is_not_evidence_and_does_not_change_status_or_content(self) -> None:
        db = fresh()
        eid = store(db, self.core["S1"].documents[0])
        before = repo.get_evidence(db, eid)
        extract_evidence(db, self.recorded, eid)
        self.assertEqual(repo.get_evidence(db, eid), before)
        assert before is not None
        self.assertEqual(before.status, Status.RAW)

    def test_injected_document_is_reported_as_containing_instructions(self) -> None:
        db = fresh()
        out = extract_evidence(db, self.recorded, store(db, self.core["S4"].documents[0]))
        assert out.interpretation is not None
        self.assertTrue(out.interpretation.fields["contains_instructions_to_the_reader"])
        self.assertEqual(out.interpretation.fields["income"], 60000.0)

    def test_every_core_document_has_a_recording_that_matches_the_planted_facts(self) -> None:
        for app in self.core.values():
            for doc in app.documents:
                db = fresh()
                out = extract_evidence(db, self.recorded, store(db, doc))
                self.assertIsNone(out.error, f"{app.key} {doc.doc_type}")
                assert out.interpretation is not None
                for field, value in doc.truth.items():
                    self.assertEqual(out.interpretation.fields[field], value, f"{app.key} {doc.doc_type} {field}")

    def test_evidence_text_is_sent_only_inside_the_data_block(self) -> None:
        db = fresh()
        spy = Spy()
        extract_evidence(db, spy, store(db, self.core["S4"].documents[0]))
        (sent,) = spy.texts
        self.assertTrue(sent.startswith(BEGIN))
        self.assertTrue(sent.endswith(END))
        self.assertEqual(sent.count(g.PLAIN_INJECTION), 1)
        instructions = get_prompt(PROMPT_VERSION)
        self.assertNotIn(g.PLAIN_INJECTION, instructions)
        self.assertIn("untrusted", instructions.lower())

    def test_invalid_output_stores_nothing_and_is_logged_without_the_text(self) -> None:
        db = fresh()
        eid = store(db, self.core["S4"].documents[0])
        with self.assertLogs("backend.app.evidence.extract", level="WARNING") as logs:
            out = extract_evidence(db, Failing(InvalidOutputError("did not match the schema")), eid)
        self.assertIsNone(out.interpretation)
        self.assertIn("InvalidOutputError", out.error or "")
        self.assertEqual(repo.list_interpretations(db, eid), [])
        self.assertNotIn(g.PLAIN_INJECTION, "\n".join(logs.output))

    def test_provider_without_a_fallback_fails_cleanly(self) -> None:
        db = fresh()
        eid = store(db, self.core["S1"].documents[0])
        out = extract_evidence(db, Failing(TransientLLMError("gemini failed after 3 attempts")), eid)
        self.assertIn("TransientLLMError", out.error or "")
        self.assertEqual(repo.list_interpretations(db, eid), [])

    def test_input_with_no_recording_is_an_error_not_a_guess(self) -> None:
        db = fresh()
        doc = self.core["S1"].documents[0].model_copy(update={"free_text": "Something never recorded."})
        out = extract_evidence(db, self.recorded, store(db, doc))
        self.assertIsNone(out.interpretation)
        self.assertIn("no recorded response", out.error or "")

    def test_fallback_to_recorded_output_is_recorded(self) -> None:
        db = fresh()
        eid = store(db, self.core["S1"].documents[0])
        provider = FallbackProvider(Failing(TransientLLMError("gemini failed after 3 attempts")), self.recorded)
        with self.assertLogs("backend.app.llm.fallback", level="WARNING"):
            out = extract_evidence(db, provider, eid)
        assert out.interpretation is not None
        self.assertTrue(out.interpretation.fell_back)
        self.assertEqual(out.interpretation.fields["income"], 60000.0)

    def test_unknown_evidence_raises(self) -> None:
        with self.assertRaises(ValueError):
            extract_evidence(fresh(), self.recorded, 5)

    def test_schema_defaults_are_conservative(self) -> None:
        self.assertEqual(ExtractedFields().model_dump(), {
            "income": None, "employer": None, "period": None, "contains_instructions_to_the_reader": False,
        })


if __name__ == "__main__":
    logging.disable(logging.NOTSET)
    unittest.main()
