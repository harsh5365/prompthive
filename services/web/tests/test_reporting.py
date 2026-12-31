"""Run against a migrated database using the provisioned Grafana login."""

import os
import unittest

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.database import create_database


@unittest.skipUnless(os.getenv("TEST_REPORTING_URL"), "Grafana PostgreSQL integration")
class ReportingTests(unittest.TestCase):
    def test_view_only_access(self) -> None:
        engine = create_database(os.environ["TEST_REPORTING_URL"])
        self.addCleanup(engine.dispose)
        with engine.connect() as db:
            self.assertEqual(db.scalar(text("SELECT current_user")), "reporting")
            for view in ("activity", "balances", "executions", "revisions", "settlements",
                         "deliveries", "engagement", "indexing"):
                db.execute(text(f"SELECT * FROM analytics.{view} LIMIT 1"))
            for statement in (
                "UPDATE analytics.balances SET amount=0 WHERE false",
                "SELECT * FROM analytics.event LIMIT 0",
                "SELECT * FROM analytics.audit_log LIMIT 0",
                "SELECT * FROM execution.run LIMIT 0",
                "SELECT * FROM execution.provider_key LIMIT 0",
                "SELECT * FROM prompts.version LIMIT 0",
                "SELECT * FROM delivery.email LIMIT 0",
            ):
                with self.subTest(statement=statement):
                    with self.assertRaises(ProgrammingError) as error, db.begin_nested():
                        db.execute(text(statement))
                    self.assertEqual(error.exception.orig.sqlstate, "42501")
