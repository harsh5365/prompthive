import os
import unittest
from unittest.mock import Mock
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.app import create_app
from app.modules.access.entities import Account


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app({"DATABASE_URL": os.getenv("TEST_DATABASE_URL")})
        self.app.state.credits = Mock()
        self.user = Account("issuer", uuid4(), False)
        self.auth = self.app.state.keycloak.authenticate = Mock(return_value=self.user)
        self.client = self.enterContext(TestClient(self.app, raise_server_exceptions=False))
        self.headers = {"Authorization": "Bearer secret"}

    def test_failed_requests_and_redaction(self) -> None:
        record = self.app.state.admin.record_request = Mock()
        response = self.client.get("/me?token=private", headers={"X-Correlation-ID": "invalid"})
        trace = UUID(response.headers["X-Correlation-ID"])
        record.assert_called_once()
        entry = record.call_args.args[0]
        self.assertEqual(entry.correlation_id, trace)
        self.assertEqual(entry.error_code, "sign_in")
        self.assertIsNone(entry.actor_id)
        self.assertNotIn("private", repr(entry))
        self.auth.side_effect = RuntimeError()
        response = self.client.get("/me", headers=self.headers)
        self.assertEqual(response.status_code, 500)
        other = UUID(response.headers["X-Correlation-ID"])
        self.assertNotEqual(trace, other)
        self.assertEqual(record.call_args.args[0].correlation_id, other)
        self.assertEqual(record.call_args.args[0].error_code, "server_error")

    def test_only_known_reasons_are_recorded(self) -> None:
        record = self.app.state.admin.record_request = Mock()
        self.app.state.execution = Mock()
        for message, code in (("Insufficient platform credits.", "insufficient_credits"),
                              ("private error details", "invalid_input")):
            self.app.state.execution.change_key.side_effect = ValueError(message)
            response = self.client.put("/runs/keys/openai", headers={
                **self.headers, "X-Provider-Key": "private-provider-value",
            })
            self.assertEqual(response.status_code, 422)
            self.assertEqual(record.call_args.args[0].error_code, code)
            self.assertNotIn("private", repr(record.call_args))

    def test_database_failure_preserves_response(self) -> None:
        self.app.state.admin.record_request = Mock(side_effect=SQLAlchemyError("private"))
        with self.assertLogs("app.modules.access.audit", level="ERROR") as logs:
            response = self.client.get("/me", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.headers["X-Correlation-ID"], logs.output[0])
        self.assertNotIn("private", logs.output[0])

    @unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "PostgreSQL integration")
    def test_admin_filters_and_denials(self) -> None:
        trace, key = uuid4(), uuid4()
        headers = {**self.headers, "X-Correlation-ID": str(trace)}
        response = self.client.put(f"/admin/grants/{key}?amount=100", headers=headers)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.headers["X-Correlation-ID"], str(trace))
        self.assertEqual(self.client.get("/admin/audit", headers=headers).status_code, 403)
        self.auth.return_value = Account("issuer", uuid4(), True)
        path = f"/admin/audit?correlation_id={trace}&actor_id="
        self.assertEqual(self.client.get(path + str(uuid4()), headers=self.headers).json(), [])
        rows = self.client.get(path + str(self.user.subject), headers=self.headers).json()
        self.assertEqual([r["action"] for r in rows], ["GET /admin/audit", "PUT /admin/grants/{key}"])
        self.assertEqual(rows[1]["target_id"], str(key))
        self.assertEqual(rows[1]["status"], 403)
        self.assertEqual(rows[1]["error_code"], "admin_required")
        self.assertEqual(rows[1]["responsible"], "Administrator")
        self.assertGreaterEqual(rows[1]["duration_ms"], 0)
        self.assertTrue(rows[1]["next_step"])

    @unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "PostgreSQL integration")
    def test_snapshot_pagination(self) -> None:
        trace = uuid4()
        headers = {**self.headers, "X-Correlation-ID": str(trace)}
        self.client.get("/me", headers=headers)
        self.client.get("/admin/users", headers=headers)
        self.auth.return_value = Account("issuer", uuid4(), True)
        path = f"/admin/audit?correlation_id={trace}&limit=1"
        first = self.client.get(path, headers=headers)
        self.assertEqual(first.json()[0]["action"], "GET /admin/users")
        self.assertEqual(first.headers["X-Has-More"], "true")
        snapshot = first.headers["X-Audit-Snapshot"]
        self.client.get("/me", headers=headers)
        frozen = f"{path}&snapshot={snapshot}"
        second = self.client.get(frozen + "&offset=1", headers=headers)
        self.assertEqual(second.json()[0]["action"], "GET /me")
        self.assertEqual(second.headers["X-Has-More"], "false")
        self.assertEqual(self.client.get(frozen, headers=headers).json(), first.json())
        for args in ("show=issues", "search=users", "search=people&matching_actions=GET%20/admin/users"):
            response = self.client.get(frozen + "&" + args, headers=headers)
            self.assertEqual(response.json(), first.json())
            self.assertEqual(response.headers["X-Has-More"], "false")
        self.assertEqual(self.client.get(frozen + "&offset=-1", headers=headers).status_code, 422)

    @unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "PostgreSQL integration")
    def test_dates_counts_and_timeline(self) -> None:
        trace = uuid4()
        headers = {**self.headers, "X-Correlation-ID": str(trace)}
        self.client.get("/me", headers=headers)
        timeline = f"/admin/audit/{trace}/timeline"
        self.assertEqual(self.client.get(timeline, headers=headers).status_code, 403)
        self.auth.side_effect = RuntimeError()
        self.client.get("/me", headers=headers)
        self.auth.side_effect = None
        self.auth.return_value = Account("issuer", uuid4(), True)
        path = f"/admin/audit?correlation_id={trace}&limit=1&summary=true"
        response = self.client.get(path, headers=self.headers)
        self.assertEqual(response.headers["X-Audit-Total"], "3")
        self.assertEqual(response.headers["X-Audit-Success"], "1")
        self.assertEqual(response.headers["X-Audit-Issues"], "2")
        self.assertEqual(response.headers["X-Audit-Attention"], "1")
        day = response.json()[0]["occurred_at"][:10]
        same = self.client.get(path + f"&start={day}&end={day}&show=attention", headers=self.headers)
        self.assertEqual(same.json()[0]["status"], 500)
        self.assertEqual(same.headers["X-Audit-Total"], "3")
        self.assertEqual(self.client.get(path + "&end=2000-01-01", headers=self.headers).json(), [])
        invalid = self.client.get(path + "&start=2025-01-02&end=2025-01-01", headers=self.headers)
        self.assertEqual(invalid.status_code, 422)
        events = self.client.get(timeline, headers=self.headers).raise_for_status().json()
        self.assertEqual([event["status"] for event in events], [200, 403, 500])
