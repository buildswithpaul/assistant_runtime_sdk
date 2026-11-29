# Assistant Runtime SDK - connector catalog method tests
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""Request builders and wiring for AR's connector catalog endpoints
(assistant_runtime.api.connectors).

``_build_endpoint_url`` already prepends ``assistant_runtime.api``, so the path
suffix here is ``connectors.<method>``.
"""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from assistant_runtime_sdk import AssistantRuntimeClient
from assistant_runtime_sdk.async_client import AsyncAssistantRuntimeClient
from assistant_runtime_sdk.base import BaseAssistantRuntimeClient

CREDS = {"ar_url": "https://ar.example.com", "tenant_id": "t", "tenant_secret": "s"}


class TestListConnectorsParams(unittest.TestCase):
    def test_targets_the_connectors_module(self):
        client = BaseAssistantRuntimeClient(**CREDS)
        path, params = client._prepare_list_connectors(user_id="u@example.com")
        self.assertEqual(path, "connectors.list_connectors")
        self.assertEqual(params, {"tenant_id": "t", "user_id": "u@example.com"})


class TestBeginConnectorConnectParams(unittest.TestCase):
    def setUp(self):
        self.client = BaseAssistantRuntimeClient(**CREDS)

    def test_targets_the_connectors_module(self):
        path, params = self.client._prepare_begin_connector_connect(
            user_id="u@example.com", connector="google", app_keys=["gmail"]
        )
        self.assertEqual(path, "connectors.begin_connector_connect")
        self.assertEqual(params["tenant_id"], "t")
        self.assertEqual(params["user_id"], "u@example.com")
        self.assertEqual(params["connector"], "google")

    def test_app_keys_are_sent_as_json_text(self):
        _, params = self.client._prepare_begin_connector_connect(
            user_id="u", connector="google", app_keys=["gmail", "drive"]
        )
        self.assertIsInstance(params["app_keys"], str)
        self.assertEqual(json.loads(params["app_keys"]), ["gmail", "drive"])

    def test_api_key_is_omitted_when_none(self):
        # A blank api_key on the wire would make AR treat a key-less connector
        # sign-in as a user-key attempt with an empty key.
        _, params = self.client._prepare_begin_connector_connect(
            user_id="u", connector="google", app_keys=["gmail"]
        )
        self.assertNotIn("api_key", params)

    def test_api_key_is_forwarded_when_supplied(self):
        _, params = self.client._prepare_begin_connector_connect(
            user_id="u", connector="acme", app_keys=["a"], api_key="k-123"
        )
        self.assertEqual(params["api_key"], "k-123")


class TestConnectorMethodWiring(unittest.TestCase):
    def test_sync_list_connectors_is_a_get(self):
        client = AssistantRuntimeClient(**CREDS)
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            m.return_value = {"connectors": []}
            self.assertEqual(client.list_connectors("u"), {"connectors": []})
        self.assertEqual(m.call_args.args[1], "connectors.list_connectors")

    def test_sync_begin_is_a_post_form_and_api_key_is_keyword_only(self):
        client = AssistantRuntimeClient(**CREDS)
        with patch.object(AssistantRuntimeClient, "_request_post_form", autospec=True) as m:
            m.return_value = {"handle": "h"}
            client.begin_connector_connect("u", "google", ["gmail"], api_key="k")
            with self.assertRaises(TypeError):
                client.begin_connector_connect("u", "google", ["gmail"], "k")
        self.assertEqual(m.call_args.args[1], "connectors.begin_connector_connect")
        self.assertEqual(m.call_args.args[2]["api_key"], "k")

    def test_async_methods_use_the_same_builders(self):
        client = AsyncAssistantRuntimeClient(**CREDS)
        with patch.object(
            AsyncAssistantRuntimeClient, "_request_get", new_callable=AsyncMock
        ) as get, patch.object(
            AsyncAssistantRuntimeClient, "_request_post_form", new_callable=AsyncMock
        ) as post:
            get.return_value = {"connectors": []}
            post.return_value = {"handle": "h"}
            asyncio.run(client.list_connectors("u"))
            asyncio.run(client.begin_connector_connect("u", "google", ["gmail"]))
        self.assertEqual(get.call_args.args[0], "connectors.list_connectors")
        self.assertEqual(post.call_args.args[0], "connectors.begin_connector_connect")
        self.assertEqual(json.loads(post.call_args.args[1]["app_keys"]), ["gmail"])
        self.assertNotIn("api_key", post.call_args.args[1])
