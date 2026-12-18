# Assistant Runtime SDK - connected apps outside a chat turn
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""list_connected_apps and call_connected_app, which reach AR's
assistant_runtime.api.connected_apps so a FAC site's Flow can use the apps a
user connected in FAC Chat.

Neither raises: AR's refusals and transport failures come back as results, in
the same marker shape FAC already reads from get_user_mcp_servers."""

import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from assistant_runtime_sdk import AssistantRuntimeClient
from assistant_runtime_sdk.async_client import AsyncAssistantRuntimeClient
from assistant_runtime_sdk.base import BaseAssistantRuntimeClient

AR = "https://ar.example.com"
SITE = "https://site.example"

# Shapes returned by assistant_runtime.api.connected_apps (AR #35739).
APPS = {
    "apps": [
        {
            "app": "Notes",
            "error": None,
            "tools": [
                {
                    "name": "find_note",
                    "description": "Find a note",
                    "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}},
                    "read_only": True,
                }
            ],
        },
        {
            "app": "Tracker",
            "error": "Tracker needs reconnecting. Reconnect it from Connections in FAC Chat, then try again.",
            "tools": [],
        },
    ]
}
CALLED = {"status": "success", "content": [{"text": "Note 7: call the supplier"}]}
BUSY = "FAC Cloud is busy right now. Try again in a few seconds."


def _ok(body):
    response = MagicMock()
    response.json.return_value = {"message": body}
    return response


def _refused(status_code, body):
    response = MagicMock()
    response.status_code = status_code
    response.headers = {}
    response.json.return_value = body
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"{status_code} error", response=response
    )
    return response


def _frappe_error(exc_type, message, **extra):
    """The body Frappe sends for an exception thrown in a whitelisted method,
    including the keys the endpoint set on frappe.local.response."""
    return {
        "exc_type": exc_type,
        "_server_messages": json.dumps([json.dumps({"message": message})]),
        **extra,
    }


@pytest.fixture
def client():
    return AssistantRuntimeClient("t", "s", AR, site_url=SITE)


class TestRequests:
    def setup_method(self):
        self.client = BaseAssistantRuntimeClient(ar_url=AR, tenant_id="t", tenant_secret="s")

    def test_list_names_the_tenant_and_user(self):
        assert self.client._prepare_list_connected_apps("u@x") == (
            "connected_apps.list_connected_apps",
            {"tenant_id": "t", "user_id": "u@x"},
        )

    def test_call_sends_the_arguments_as_an_object(self):
        assert self.client._prepare_call_connected_app("u@x", "Notes", "find_note", {"q": "supplier"}) == (
            "connected_apps.call_connected_app",
            {"tenant_id": "t", "user_id": "u@x", "app": "Notes", "tool": "find_note", "arguments": {"q": "supplier"}},
        )

    def test_call_without_arguments_sends_an_empty_object(self):
        _, payload = self.client._prepare_call_connected_app("u@x", "Notes", "find_note", None)
        assert payload["arguments"] == {}

    def test_a_call_may_outlast_ars_own_deadline(self):
        # AR gives a call 480 s plus 15 s of grace before it answers with a timeout.
        assert self.client.CONNECTED_APP_CALL_TIMEOUT > 495


class TestSyncTransport:
    def test_list_posts_signed_json_to_ar_core(self, client):
        with patch("requests.post", return_value=_ok(APPS)) as post:
            result = client.list_connected_apps("u@x")
        assert result == APPS
        args, kwargs = post.call_args
        assert args[0] == f"{AR}/api/method/assistant_runtime.api.connected_apps.list_connected_apps"
        assert kwargs["json"] == {"tenant_id": "t", "user_id": "u@x", "site_url": SITE}
        assert "X-AR-Signature" in kwargs["headers"]

    def test_call_posts_the_arguments_and_waits_past_ars_deadline(self, client):
        with patch("requests.post", return_value=_ok(CALLED)) as post:
            result = client.call_connected_app("u@x", "Notes", "find_note", {"q": "supplier"})
        assert result == CALLED
        args, kwargs = post.call_args
        assert args[0].endswith("assistant_runtime.api.connected_apps.call_connected_app")
        assert kwargs["json"]["arguments"] == {"q": "supplier"}
        assert kwargs["timeout"] == client.CONNECTED_APP_CALL_TIMEOUT

    def test_list_keeps_the_clients_own_timeout(self, client):
        with patch("requests.post", return_value=_ok(APPS)) as post:
            client.list_connected_apps("u@x")
        assert post.call_args.kwargs["timeout"] == client.timeout


class TestSyncFailures:
    def test_unreachable_ar_lists_no_apps_with_the_marker(self, client):
        with patch("requests.post", side_effect=requests.exceptions.ConnectionError("refused")):
            result = client.list_connected_apps("u@x")
        assert result["apps"] == []
        assert result["_ar_unreachable"] is True
        assert result["error"]

    def test_a_timed_out_call_is_an_error_result_with_the_marker(self, client):
        with patch("requests.post", side_effect=requests.exceptions.ReadTimeout("slow")):
            result = client.call_connected_app("u@x", "Notes", "write_note", {})
        assert result["status"] == "error"
        assert result["_ar_unreachable"] is True
        assert result["content"] == [{"text": result["error"]}]

    def test_a_server_error_counts_as_unreachable(self, client):
        with patch("requests.post", return_value=_refused(500, {})):
            result = client.list_connected_apps("u@x")
        assert result["_ar_unreachable"] is True

    def test_unaccepted_terms_carry_ars_error_code(self, client):
        body = _frappe_error("PermissionError", "Accept the terms first", error_code="TERMS_NOT_ACCEPTED")
        with patch("requests.post", return_value=_refused(403, body)):
            result = client.list_connected_apps("u@x")
        assert result == {
            "apps": [],
            "error": "Accept the terms first",
            "error_code": "TERMS_NOT_ACCEPTED",
            "status_code": 403,
        }

    def test_a_refused_admission_carries_the_admission_code(self, client):
        body = _frappe_error("PermissionError", "No seat", admission_code="NO_SEAT")
        with patch("requests.post", return_value=_refused(403, body)):
            result = client.call_connected_app("u@x", "Notes", "find_note", {})
        assert result["error_code"] == "NO_SEAT"
        assert result["content"] == [{"text": "No seat"}]
        assert "_ar_unreachable" not in result

    def test_busy_says_so_and_is_not_unreachable(self, client):
        with patch("requests.post", return_value=_refused(429, _frappe_error("TooManyRequestsError", BUSY))):
            result = client.call_connected_app("u@x", "Notes", "find_note", {})
        assert result["status_code"] == 429
        assert result["error"] == BUSY
        assert "_ar_unreachable" not in result

    def test_an_unknown_user_is_a_refusal(self, client):
        body = _frappe_error("AuthenticationError", "User not found or not active")
        with patch("requests.post", return_value=_refused(401, body)):
            result = client.list_connected_apps("u@x")
        assert result["status_code"] == 401
        assert result["error"] == "User not found or not active"
        assert "_ar_unreachable" not in result


class TestAsync:
    def run(self, method, *args, transport):
        client = AsyncAssistantRuntimeClient("t", "s", AR, site_url=SITE)
        with patch.object(client, "_request_post_json", side_effect=transport) as post:
            result = asyncio.run(getattr(client, method)(*args))
        return client, result, post

    def test_list_mirrors_the_sync_request(self):
        async def answer(*args, **kwargs):
            return APPS

        _, result, post = self.run("list_connected_apps", "u@x", transport=answer)
        assert result == APPS
        assert post.call_args.args == (
            "connected_apps.list_connected_apps",
            {"tenant_id": "t", "user_id": "u@x"},
        )

    def test_call_waits_past_ars_deadline(self):
        async def answer(*args, **kwargs):
            return CALLED

        client, result, post = self.run(
            "call_connected_app", "u@x", "Notes", "find_note", {"q": "s"}, transport=answer
        )
        assert result == CALLED
        assert post.call_args.kwargs["timeout"] == client.CONNECTED_APP_CALL_TIMEOUT

    def test_failures_use_the_same_shapes(self):
        from assistant_runtime_sdk.exceptions import ARAPIError, ARConnectionError

        async def down(*args, **kwargs):
            raise ARConnectionError("Failed to connect")

        _, listed, _ = self.run("list_connected_apps", "u@x", transport=down)
        assert listed == {"apps": [], "error": "Failed to connect", "_ar_unreachable": True}

        async def busy(*args, **kwargs):
            raise ARAPIError(BUSY, status_code=429, response_data={})

        _, called, _ = self.run("call_connected_app", "u@x", "Notes", "find_note", None, transport=busy)
        assert called == {
            "status": "error",
            "content": [{"text": BUSY}],
            "error": BUSY,
            "status_code": 429,
        }

    def test_a_whole_request_timeout_is_a_result_not_a_raise(self):
        # aiohttp's total ClientTimeout raises asyncio.TimeoutError, which the
        # shared helper does not map; a call outlasting 540 s reaches it.
        async def slow(*args, **kwargs):
            raise asyncio.TimeoutError()

        _, called, _ = self.run("call_connected_app", "u@x", "Notes", "write_note", {}, transport=slow)
        assert called["status"] == "error"
        assert called["_ar_unreachable"] is True

        _, listed, _ = self.run("list_connected_apps", "u@x", transport=slow)
        assert listed["apps"] == [] and listed["_ar_unreachable"] is True
