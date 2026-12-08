"""The API reference and schema documents must match the code (Issue #226)."""
import unittest
import warnings

from scripts import gen_reference as gen

warnings.filterwarnings("ignore", category=DeprecationWarning)


class ReferenceDocTests(unittest.TestCase):
    def read(self, path: object) -> str:
        return str(path.read_text(encoding="utf-8")).replace("\r\n", "\n")  # type: ignore[attr-defined]

    def test_the_api_reference_matches_the_application(self) -> None:
        self.assertEqual(self.read(gen.API_DOC), gen.api_markdown(), "run: python -m scripts.gen_reference")

    def test_the_schema_document_matches_the_migrations(self) -> None:
        self.assertEqual(self.read(gen.SCHEMA_DOC), gen.schema_markdown(), "run: python -m scripts.gen_reference")

    def test_every_route_and_table_is_present(self) -> None:
        api, schema = self.read(gen.API_DOC), self.read(gen.SCHEMA_DOC)
        spec, _ = gen.openapi_and_schemas()
        for path, operations in spec["paths"].items():
            for method in operations:
                self.assertIn(f"### {method.upper()} `{path}`", api)
        for table in ("application", "evidence", "decision", "audit_event", "outcome", "error_attribution"):
            self.assertIn(f"### {table}", schema)


if __name__ == "__main__":
    unittest.main()
