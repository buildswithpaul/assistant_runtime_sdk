# Assistant Runtime SDK - the site's own Flow key
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""Request builders and transport for FAC Cloud's site key endpoints
(assistant_runtime_platform.api.site_keys), which live in the platform app,
not in assistant_runtime.api."""

import unittest
from unittest.mock import MagicMock, patch

from assistant_runtime_sdk.async_client import AsyncAssistantRuntimeClient
from assistant_runtime_sdk.base import BaseAssistantRuntimeClient
from assistant_runtime_sdk.client import AssistantRuntimeClient

AR = "https://ar.example.com"


class TestFlowKeyParams(unittest.TestCase):
    def setUp(self):
        self.client = BaseAssistantRuntimeClient(ar_url=AR, tenant_id="t", tenant_secret="s")

    def test_create_targets_the_platform_site_keys_module(self):
        self.assertEqual(
            self.client._prepare_create_flow_key(), ("site_keys.create_site_key", {"tenant_id": "t"})
        )

    def test_revoke_targets_the_platform_site_keys_module(self):
        self.assertEqual(
            self.client._prepare_revoke_flow_key(), ("site_keys.revoke_site_keys", {"tenant_id": "t"})
        )

    def test_the_platform_base_defaults_to_the_platform_app(self):
        self.assertEqual(self.client.platform_api_base, f"{AR}/api/method/assistant_runtime_platform.api")

    def test_the_platform_base_can_be_overridden(self):
        client = BaseAssistantRuntimeClient(
            ar_url=AR, tenant_id="t", tenant_secret="s", platform_api_base="other.api"
        )
        self.assertEqual(client.platform_api_base, f"{AR}/api/method/other.api")

    def test_the_async_client_passes_the_platform_base_on(self):
        # Its __init__ hands the base class its arguments by position.
        client = AsyncAssistantRuntimeClient(
            "t", "s", AR, site_url="https://site.example", platform_api_base="other.api"
        )
        self.assertEqual(client.platform_api_base, f"{AR}/api/method/other.api")
        self.assertEqual(client.site_url, "https://site.example")


class TestFlowKeyTransport(unittest.TestCase):
    def setUp(self):
        self.client = AssistantRuntimeClient(
            ar_url=AR, tenant_id="t", tenant_secret="s", site_url="https://site.example"
        )

    def post(self, method):
        response = MagicMock()
        response.json.return_value = {"message": {"revoked": 1}}
        with patch("requests.post", return_value=response) as post:
            result = getattr(self.client, method)()
        return result, post.call_args

    def test_create_posts_a_signed_form_to_the_platform_app(self):
        result, call = self.post("create_flow_key")
        self.assertEqual(result, {"revoked": 1})
        self.assertEqual(
            call.args[0], f"{AR}/api/method/assistant_runtime_platform.api.site_keys.create_site_key"
        )
        self.assertEqual(call.kwargs["data"], {"tenant_id": "t", "site_url": "https://site.example"})
        self.assertIn("X-AR-Signature", call.kwargs["headers"])

    def test_revoke_posts_a_signed_form_to_the_platform_app(self):
        _result, call = self.post("revoke_flow_key")
        self.assertEqual(
            call.args[0], f"{AR}/api/method/assistant_runtime_platform.api.site_keys.revoke_site_keys"
        )
        self.assertIn("X-AR-Signature", call.kwargs["headers"])
