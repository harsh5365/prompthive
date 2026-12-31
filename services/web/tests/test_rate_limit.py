import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from redis.exceptions import RedisError

from app.app import create_app
from app.modules.access import rate_limit
from app.modules.access.entities import Account
from app.modules.access.rate_limit import RateLimiter


class RateLimitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, {"METRICS_PORT": ""}))
        self.app = create_app({
            "API_REQUESTS_PER_MINUTE": 2,
            "RATE_LIMIT_REDIS_URL": None,
            "API_ROUTE_LIMITS": "POST /runs/keys/{provider}/validate=1,GET /admin/models=5",
        })
        self.app.state.keycloak = Mock()
        self.app.state.keycloak.authenticate.return_value = Account("issuer", uuid4(), True)
        self.app.state.credits = Mock()
        self.app.state.admin = Mock()
        self.app.state.admin.analytics.return_value = {}
        self.client = self.enterContext(TestClient(self.app))
        self.headers = {"Authorization": "Bearer token"}

    @patch("app.modules.access.rate_limit.monotonic")
    def test_shared_routes_isolated_accounts_and_reset(self, clock: Mock) -> None:
        clock.return_value = 100
        first = self.client.get("/me", headers=self.headers)
        self.assertEqual(first.headers["X-RateLimit-Remaining"], "1")
        clock.return_value = 115
        second = self.client.get("/admin/analytics", headers=self.headers)
        self.assertEqual(second.headers["X-RateLimit-Remaining"], "0")
        blocked = self.client.get("/me", headers={"Authorization": "Bearer refreshed"})
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.headers["Retry-After"], "45")
        self.app.state.credits.allocate.assert_called_once()
        with patch.object(self.app.state.keycloak, "authenticate",
                          return_value=Account("issuer", uuid4(), False)):
            self.assertEqual(self.client.get("/me", headers=self.headers).status_code, 200)
        clock.return_value = 160
        self.assertEqual(self.client.get("/me", headers=self.headers).status_code, 200)

    def test_failed_auth_separate_from_user_and_docs(self) -> None:
        for status in (401, 401, 429):
            self.assertEqual(self.client.get("/me").status_code, status)
        self.assertEqual(self.client.get("/me", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)

    def test_route_template_and_global_limit(self) -> None:
        self.app.state.execution = Mock()
        first = self.client.post("/runs/keys/openai/validate", headers=self.headers)
        self.assertEqual(first.status_code, 204)
        self.assertEqual(first.headers["X-RateLimit-Route-Remaining"], "0")
        blocked = self.client.post("/runs/keys/anthropic/validate", headers=self.headers)
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.headers["X-RateLimit-Remaining"], "1")
        self.app.state.execution.validate_key.assert_called_once()
        self.assertEqual(self.client.get("/me", headers=self.headers).status_code, 200)
        blocked = self.client.get("/admin/models", headers=self.headers)
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.headers["X-RateLimit-Route-Remaining"], "5")

    def test_decorator_without_overrides(self) -> None:
        app = create_app({
            "API_REQUESTS_PER_MINUTE": 10,
            "API_ROUTE_LIMITS": "",
            "RATE_LIMIT_REDIS_URL": None,
        })
        app.state.keycloak = self.app.state.keycloak
        app.state.execution = Mock()
        with TestClient(app) as client:
            for expected in (204, 204, 204, 204, 204, 429):
                result = client.post("/runs/keys/openai/validate", headers=self.headers)
                self.assertEqual(result.status_code, expected)
                self.assertEqual(result.headers["X-RateLimit-Route-Limit"], "5")
            self.assertEqual(app.state.execution.validate_key.call_count, 5)
            self.assertEqual(result.headers["X-RateLimit-Remaining"], "5")

    def test_invalid_decorator(self) -> None:
        with self.assertRaises(ValueError):
            rate_limit(per_minute=0)

    def test_invalid_route_settings(self) -> None:
        for setting in ("GET /missing=1", "GET /me=0", "GET /me=1,GET /me=2"):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                create_app({"API_ROUTE_LIMITS": setting})

    def test_store_failure(self) -> None:
        with patch.object(self.app.state.rate_limiter, "consume", side_effect=RedisError):
            self.assertEqual(self.client.get("/me", headers=self.headers).status_code, 503)
        self.app.state.credits.allocate.assert_not_called()

    @unittest.skipUnless(os.getenv("RATE_LIMIT_REDIS_URL"), "Redis integration")
    def test_concurrent_instances(self) -> None:
        limiters = [RateLimiter(5, os.environ["RATE_LIMIT_REDIS_URL"]) for _ in range(2)]
        for limiter in limiters:
            self.addCleanup(limiter.close)
        key = f"test:{uuid4()}"
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda i: limiters[i % 2].consume(key, "GET /me", 3), range(20)))
        self.assertEqual(sum(retry == 0 for retry, _ in results), 3)
        for retry, remaining in results:
            if retry:
                self.assertTrue(1 <= retry <= 60)
                self.assertEqual(remaining, [2, 0])
        self.assertEqual(limiters[0].consume(key), (0, [1]))
