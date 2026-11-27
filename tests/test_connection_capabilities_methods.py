# Assistant Runtime SDK - connection capability method tests
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""
Skills and resource search for connected MCP servers (SDK 1.17.0).

``list_resources``/``read_resource`` take ``server_name`` as the documented
keyword and keep ``server`` as an alias; AR's wire parameter stays ``server``.
``blocked_skills`` is sent JSON-encoded for the same reason as ``blocked_tools``
(see ``test_mcp_methods.py``): a real list survives neither form encoding nor
the HMAC signing on this transport.
"""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import assistant_runtime_sdk
from assistant_runtime_sdk.async_client import AsyncAssistantRuntimeClient
from assistant_runtime_sdk.client import AssistantRuntimeClient

URL = dict(ar_url="https://ar.example.com", tenant_id="t", tenant_secret="s")


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(assistant_runtime_sdk.__version__, "1.17.0")


class TestSyncMethods(unittest.TestCase):
    def setUp(self):
        self.client = AssistantRuntimeClient(**URL)

    def test_list_resources_minimal_omits_optionals(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            self.client.list_resources("u@x.com")
        self.assertEqual(m.call_args.args[1], "resources.list_resources")
        self.assertEqual(m.call_args.args[2], {"tenant_id": "t", "user_id": "u@x.com"})

    def test_list_resources_server_name_sent_as_server(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            self.client.list_resources("u@x.com", server_name="GitHub", cursor="c1", query="q")
        self.assertEqual(
            m.call_args.args[2],
            {"tenant_id": "t", "user_id": "u@x.com", "server": "GitHub", "cursor": "c1", "query": "q"},
        )

    def test_list_resources_legacy_server_alias(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            self.client.list_resources("u@x.com", "GitHub")
        self.assertEqual(m.call_args.args[2]["server"], "GitHub")

    def test_list_resources_alias_conflict_raises(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            with self.assertRaises(ValueError):
                self.client.list_resources("u@x.com", server="A", server_name="B")
        m.assert_not_called()

    def test_list_resources_same_value_both_ok(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            self.client.list_resources("u@x.com", server="A", server_name="A")
        self.assertEqual(m.call_args.args[2]["server"], "A")

    def test_read_resource_params(self):
        with patch.object(AssistantRuntimeClient, "_request_post_json", autospec=True) as m:
            self.client.read_resource("u@x.com", "skill://a/SKILL.md")
        self.assertEqual(m.call_args.args[1], "resources.read_resource")
        self.assertEqual(
            m.call_args.args[2], {"tenant_id": "t", "user_id": "u@x.com", "uri": "skill://a/SKILL.md"}
        )

    def test_read_resource_server_name_and_alias(self):
        for kw in ({"server_name": "GitHub"}, {"server": "GitHub"}):
            with patch.object(AssistantRuntimeClient, "_request_post_json", autospec=True) as m:
                self.client.read_resource("u@x.com", "u://1", **kw)
            self.assertEqual(m.call_args.args[2]["server"], "GitHub")

    def test_read_resource_alias_conflict_raises(self):
        with self.assertRaises(ValueError):
            self.client.read_resource("u@x.com", "u://1", server_name="B", server="A")

    def test_list_skills(self):
        with patch.object(AssistantRuntimeClient, "_request_get", autospec=True) as m:
            self.client.list_skills("u@x.com", "GitHub")
        self.assertEqual(m.call_args.args[1], "users.list_skills")
        self.assertEqual(
            m.call_args.args[2], {"tenant_id": "t", "user_id": "u@x.com", "server_name": "GitHub"}
        )

    def test_set_skill_visibility_json_encodes_list(self):
        with patch.object(AssistantRuntimeClient, "_request_post_form", autospec=True) as m:
            self.client.set_skill_visibility("u@x.com", "GitHub", ["skill://a/SKILL.md"])
        self.assertEqual(m.call_args.args[1], "users.set_skill_visibility")
        self.assertEqual(
            m.call_args.args[2],
            {
                "tenant_id": "t",
                "user_id": "u@x.com",
                "server_name": "GitHub",
                "blocked_skills": '["skill://a/SKILL.md"]',
            },
        )

    def test_set_skill_visibility_empty_list_still_sent(self):
        with patch.object(AssistantRuntimeClient, "_request_post_form", autospec=True) as m:
            self.client.set_skill_visibility("u@x.com", "GitHub", [])
        self.assertEqual(m.call_args.args[2]["blocked_skills"], "[]")


class TestAsyncMethods(unittest.TestCase):
    def setUp(self):
        self.client = AsyncAssistantRuntimeClient(**URL)

    def _run(self, coro):
        return asyncio.run(coro)

    def test_list_resources(self):
        with patch.object(AsyncAssistantRuntimeClient, "_request_get", new_callable=AsyncMock) as m:
            self._run(self.client.list_resources("u@x.com", server_name="GitHub", cursor="c", query="q"))
        self.assertEqual(m.call_args.args[0], "resources.list_resources")
        self.assertEqual(
            m.call_args.args[1],
            {"tenant_id": "t", "user_id": "u@x.com", "server": "GitHub", "cursor": "c", "query": "q"},
        )

    def test_list_resources_alias_conflict_raises(self):
        with self.assertRaises(ValueError):
            self._run(self.client.list_resources("u@x.com", server="A", server_name="B"))

    def test_read_resource_alias(self):
        with patch.object(AsyncAssistantRuntimeClient, "_request_post_json", new_callable=AsyncMock) as m:
            self._run(self.client.read_resource("u@x.com", "u://1", server="GitHub"))
        self.assertEqual(m.call_args.args[0], "resources.read_resource")
        self.assertEqual(m.call_args.args[1]["server"], "GitHub")

    def test_list_skills(self):
        with patch.object(AsyncAssistantRuntimeClient, "_request_get", new_callable=AsyncMock) as m:
            self._run(self.client.list_skills("u@x.com", "GitHub"))
        self.assertEqual(m.call_args.args[0], "users.list_skills")
        self.assertEqual(m.call_args.args[1]["server_name"], "GitHub")

    def test_set_skill_visibility(self):
        with patch.object(AsyncAssistantRuntimeClient, "_request_post_form", new_callable=AsyncMock) as m:
            self._run(self.client.set_skill_visibility("u@x.com", "GitHub", ["skill://a/SKILL.md"]))
        self.assertEqual(m.call_args.args[0], "users.set_skill_visibility")
        self.assertEqual(m.call_args.args[1]["blocked_skills"], '["skill://a/SKILL.md"]')


if __name__ == "__main__":
    unittest.main()
