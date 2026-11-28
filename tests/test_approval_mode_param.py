# Assistant Runtime SDK - approval_mode Passthrough Tests
# Copyright (C) 2025 Paul Clinton
# AGPL-3.0 License

"""``approval_mode`` on stream_chat: sent when the caller gives one, absent otherwise."""

import inspect
from unittest.mock import patch

import pytest

from assistant_runtime_sdk import AssistantRuntimeClient
from assistant_runtime_sdk.async_client import AsyncAssistantRuntimeClient


def _make_client():
    return AssistantRuntimeClient(
        tenant_id="test-tenant", tenant_secret="test-secret", ar_url="https://ar.example.com"
    )


class _StopStream(Exception):
    """Raised by the patched payload builder to end stream_chat before any HTTP."""


class TestApprovalModePayload:
    def test_the_mode_rides_the_wire_when_given(self):
        payload = _make_client()._prepare_stream_payload(
            session_id="s", message="m", user_id="u", approval_mode=" Auto "
        )
        assert payload["approval_mode"] == "auto"

    def test_the_mode_is_absent_when_omitted(self):
        payload = _make_client()._prepare_stream_payload(session_id="s", message="m", user_id="u")
        assert "approval_mode" not in payload

    def test_a_resume_carries_the_mode_too(self):
        payload = _make_client()._prepare_stream_payload(
            session_id="s",
            message=None,
            user_id="u",
            interrupt_response=[{"interruptId": "i", "response": "yes"}],
            approval_mode="auto",
        )
        assert payload["approval_mode"] == "auto"


class TestApprovalModeParity:
    def test_both_clients_declare_it_keyword_only_and_optional(self):
        sync = inspect.signature(AssistantRuntimeClient.stream_chat).parameters
        asyn = inspect.signature(AsyncAssistantRuntimeClient.stream_chat).parameters

        for parameters in (sync, asyn):
            assert parameters["approval_mode"].default is None
            assert parameters["approval_mode"].kind is inspect.Parameter.KEYWORD_ONLY

    def test_stream_chat_passes_it_to_the_payload(self):
        client = _make_client()
        with patch.object(client, "_prepare_stream_payload", side_effect=_StopStream) as prepare:
            with pytest.raises(_StopStream):
                next(client.stream_chat("s", "m", "u", approval_mode="auto"))
        assert prepare.call_args.kwargs["approval_mode"] == "auto"

    async def test_async_stream_chat_passes_it_to_the_payload(self):
        async with AsyncAssistantRuntimeClient(
            tenant_id="test-tenant", tenant_secret="test-secret", ar_url="https://ar.example.com"
        ) as client:
            with patch.object(client, "_prepare_stream_payload", side_effect=_StopStream) as prepare:
                with pytest.raises(_StopStream):
                    await client.stream_chat("s", "m", "u", approval_mode="auto").__anext__()
        assert prepare.call_args.kwargs["approval_mode"] == "auto"
