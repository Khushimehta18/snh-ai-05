import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.app.db.connection import MIGRATIONS_DIR, DatabaseError, connect, make_append_only
from backend.app.db.migrate import apply_migrations


class MigrationTests(unittest.TestCase):
    def test_fresh_database_gets_schema(self) -> None:
        db = connect(":memory:")
        on_disk = sorted(p.name for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertEqual(apply_migrations(db), on_disk)
        db.execute("INSERT INTO smoke(note) VALUES ('x')")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM smoke").fetchone()[0], 1)

    def test_rerun_applies_nothing(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        self.assertEqual(apply_migrations(db), [])
        count = db.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0]
        self.assertEqual(count, len(list(MIGRATIONS_DIR.glob("*.sql"))))

    def test_failed_migration_rolls_back_and_raises(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "0001_a.sql").write_text("CREATE TABLE a(id INTEGER);")
            (Path(d) / "0002_bad.sql").write_text("CREATE TABLE b(id INTEGER); THIS IS NOT SQL;")
            db = connect(":memory:")
            with self.assertRaisesRegex(DatabaseError, "0002_bad.sql"):
                apply_migrations(db, Path(d))
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertIn("a", names)
            self.assertNotIn("b", names)
            self.assertEqual([r[0] for r in db.execute("SELECT name FROM schema_version")], ["0001_a.sql"])

    def test_missing_migration_on_disk_is_an_error(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(DatabaseError, "missing from disk"):
                apply_migrations(db, Path(d))

    def test_duplicate_number_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "0001_a.sql").write_text("SELECT 1;")
            (Path(d) / "0001_b.sql").write_text("SELECT 1;")
            with self.assertRaisesRegex(DatabaseError, "duplicate"):
                apply_migrations(connect(":memory:"), Path(d))


class AppendOnlyTests(unittest.TestCase):
    def test_update_and_delete_blocked_insert_allowed(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        make_append_only(db, "smoke")
        db.execute("INSERT INTO smoke(note) VALUES ('a')")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("UPDATE smoke SET note='b'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("DELETE FROM smoke")

    def test_bad_table_name_rejected(self) -> None:
        with self.assertRaises(DatabaseError):
            make_append_only(connect(":memory:"), "x; DROP TABLE y")

    def test_unopenable_path_gives_clear_error(self) -> None:
        with self.assertRaises(DatabaseError):
            connect("/nonexistent-dir/x/y.db")


if __name__ == "__main__":
    unittest.main()
