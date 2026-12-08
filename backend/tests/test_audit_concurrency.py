"""Concurrent writers to the audit chain (Issue #205). Found in Phase 9: two audit reads at once gave a 500."""
import functools
import tempfile
import threading
import unittest
import warnings
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.audit.anchor import refresh_after_commit, verify_with_anchor
from backend.app.audit.chain import append_event, list_events, verify_chain
from backend.app.audit.models import NewAuditEvent, Stage
from backend.app.config import Settings
from backend.app.db.connection import session
from backend.app.db.migrate import apply_migrations
from backend.app.evidence.repository import _run
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)
THREADS, EACH = 8, 15


class ConcurrentAppendTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "c.db")
        with session(self.path) as db:
            apply_migrations(db)

    def test_threads_appending_at_once_all_succeed_and_the_chain_verifies(self) -> None:
        errors: list[Exception] = []
        barrier = threading.Barrier(THREADS)

        def work(n: int) -> None:
            try:
                with session(self.path) as db:
                    barrier.wait()
                    for i in range(EACH):
                        event = NewAuditEvent(stage=Stage.READ, payload={"thread": n, "i": i})
                        _run(db, functools.partial(append_event, db, event))
            except Exception as exc:  # noqa: BLE001 - the test reports any failure
                errors.append(exc)

        threads = [threading.Thread(target=work, args=(n,)) for n in range(THREADS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        with session(self.path) as db:
            self.assertEqual(len(list_events(db)), THREADS * EACH)
            result = verify_chain(db)
        self.assertTrue(result.ok)
        self.assertEqual(result.checked, THREADS * EACH)

    def test_threads_refreshing_the_anchor_at_once_leave_it_at_the_head(self) -> None:
        """Found in Phase 11: concurrent refreshes lost updates, so an untouched chain failed verification."""
        anchor = Path(self.path + ".audit-head")
        failed: list[bool] = []
        barrier = threading.Barrier(THREADS)

        def work(n: int) -> None:
            with session(self.path) as db:
                barrier.wait()
                for i in range(EACH):
                    event = NewAuditEvent(stage=Stage.READ, payload={"thread": n, "i": i})
                    _run(db, functools.partial(append_event, db, event))
                    if not refresh_after_commit(db, anchor):
                        failed.append(True)

        threads = [threading.Thread(target=work, args=(n,)) for n in range(THREADS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(failed), 0)
        with session(self.path) as db:
            result = verify_with_anchor(db, anchor)
        self.assertEqual((result.status, result.anchor_sequence), ("ok", THREADS * EACH))

    def test_parallel_audit_reads_through_the_api_do_not_fail(self) -> None:
        settings = Settings(_env_file=None, database_path=self.path)
        with TestClient(create_app(settings)) as client:
            statuses: list[int] = []
            barrier = threading.Barrier(THREADS)

            def read() -> None:
                barrier.wait()
                for _ in range(5):
                    statuses.append(client.get("/audit/verify").status_code)

            threads = [threading.Thread(target=read) for _ in range(THREADS)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(set(statuses), {200})
        self.assertEqual(len(statuses), THREADS * 5)
        with session(self.path) as db:
            self.assertTrue(verify_chain(db).ok)
            self.assertTrue(verify_with_anchor(db, Path(self.path + ".audit-head")).ok)


if __name__ == "__main__":
    unittest.main()
