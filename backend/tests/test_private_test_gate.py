import asyncio
import unittest
import types
from unittest.mock import patch

from private_test import PrivateTestGate, create_app

KEY = "fixture" * 6


class PrivateTestGateTest(unittest.TestCase):
    def call(self, path, *, method="GET", headers=(), scope_type="http"):
        calls, responses = [], []

        async def downstream(scope, receive, send):
            calls.append(scope)

        async def receive():
            raise AssertionError("gate must not read the request body")

        async def send(message):
            responses.append(message)

        scope = {"type": scope_type, "path": path, "method": method, "headers": headers}
        asyncio.run(PrivateTestGate(downstream, KEY)(scope, receive, send))
        return calls, responses

    def test_health_is_public_but_does_not_invoke_api(self):
        calls, responses = self.call("/healthz")
        self.assertEqual([], calls)
        self.assertEqual(200, responses[0]["status"])
        self.assertEqual(404, self.call("/healthz", method="POST")[1][0]["status"])

    def test_unauthorized_requests_cannot_reach_paid_or_read_routes(self):
        for path in ("/api/story/new", "/api/story/action", "/api/duet/new", "/api/scenarios", "/api/setup/capabilities"):
            for headers in ([], [(b"x-statebound-test-key", b"wrong")], [(b"x-statebound-test-key", KEY.encode())] * 2):
                with self.subTest(path=path, headers=len(headers)):
                    calls, responses = self.call(path, method="POST", headers=headers)
                    self.assertEqual([], calls)
                    self.assertEqual(401, responses[0]["status"])

    def test_authorized_requests_forward_device_but_not_gate_key(self):
        calls, responses = self.call("/api/story/action", method="POST", headers=[(b"x-statebound-test-key", KEY.encode()), (b"x-device-id", b"fixture")])
        self.assertEqual([], responses)
        self.assertEqual([(b"x-device-id", b"fixture")], calls[0]["headers"])

    def test_admin_and_api_docs_are_blocked_even_with_key(self):
        for path in ("/api/admin", "/api/admin/settings", "/docs", "/openapi.json"):
            calls, responses = self.call(path, headers=[(b"x-statebound-test-key", KEY.encode())])
            self.assertEqual([], calls)
            self.assertEqual(404, responses[0]["status"])

    def test_startup_without_key_fails_before_loading_app(self):
        with patch.dict('os.environ', {'STATEBOUND_TEST_ACCESS_KEY': ''}):
            with self.assertRaisesRegex(RuntimeError, 'STATEBOUND_TEST_ACCESS_KEY'):
                create_app()

    def test_factory_refuses_a_non_test_database_or_looser_budget(self):
        for settings, expected_error in (
            ({"DB_NAME": "dice_reaction"}, "isolated"),
            ({"DB_NAME": "statebound_private_test", "PROVIDER_GLOBAL_ATTEMPT_MAX": "3"}, "PROVIDER_GLOBAL_ATTEMPT_MAX"),
        ):
            with self.subTest(settings=settings), patch.dict('os.environ', {"STATEBOUND_TEST_ACCESS_KEY": KEY, **settings}, clear=True):
                with self.assertRaisesRegex(RuntimeError, expected_error):
                    create_app()

    def test_factory_sets_budget_before_loading_backend(self):
        import os

        downstream = object()
        with patch.dict('os.environ', {'STATEBOUND_TEST_ACCESS_KEY': KEY, 'DB_NAME': 'statebound_private_test'}, clear=True):
            with patch.dict('sys.modules', {'server': types.SimpleNamespace(app=downstream)}):
                service = create_app()
                self.assertIs(service.downstream, downstream)
                self.assertEqual('2', os.environ['PROVIDER_GLOBAL_ATTEMPT_MAX'])
                self.assertEqual('1', os.environ['PROVIDER_ATTEMPTS_PER_ACTION'])
                self.assertEqual('false', os.environ['MATURE_RENDERER_ENABLED'])

    def test_lifespan_is_forwarded_and_websockets_are_closed(self):
        self.assertEqual(1, len(self.call('', scope_type='lifespan')[0]))
        calls, responses = self.call('/api/story/action', scope_type='websocket')
        self.assertEqual([], calls)
        self.assertEqual('websocket.close', responses[0]['type'])
