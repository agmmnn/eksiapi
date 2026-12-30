from __future__ import annotations

import asyncio
import email.utils
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from eksiapi import (
    AsyncEksiClient,
    AsyncMockSession,
    EksiClient,
    MockResponse,
    MockSession,
    RetryPolicy,
)
from eksiapi.formatting import sanitize_payload
from eksiapi.mcp.policy import PreviewStore
from eksiapi.mcp.server import (
    EksiService,
    _configured_min_interval,
    _Throttle,
    create_server,
)
from eksiapi.models import RateLimitInfo, WritePreview
from eksiapi.transport import (
    decode_response,
    request_id_from_headers,
    retry_after_seconds,
)


def test_retry_policy_rejects_non_finite_and_invalid_values() -> None:
    for kwargs in (
        {"max_attempts": 0},
        {"backoff_factor": -1},
        {"max_backoff": -1},
        {"backoff_factor": float("nan")},
        {"backoff_factor": float("inf")},
        {"max_backoff": float("nan")},
        {"max_backoff": float("inf")},
    ):
        with pytest.raises(ValueError):
            RetryPolicy(**kwargs)


def test_retry_policy_delay_handles_non_finite_retry_after() -> None:
    policy = RetryPolicy(backoff_factor=0, max_backoff=4)

    assert policy.delay(1, float("nan")) == 0
    assert policy.delay(1, float("inf")) == 0
    assert policy.delay(1, 10) == 4


def test_retry_after_parsing_handles_invalid_and_http_date_headers() -> None:
    assert retry_after_seconds({"Retry-After": "nan"}) is None
    assert retry_after_seconds({"Retry-After": "inf"}) is None
    assert retry_after_seconds({"Retry-After": "bad"}) is None
    assert retry_after_seconds({"Retry-After": ""}) is None
    assert retry_after_seconds({"Retry-After": "2.5"}) == 2.5

    future = datetime.now(timezone.utc) + timedelta(seconds=30)
    parsed = retry_after_seconds(
        {"retry-after": email.utils.format_datetime(future, usegmt=True)}
    )
    assert parsed is not None
    assert 0 <= parsed <= 31


def test_rate_limit_and_request_id_headers_ignore_bad_values() -> None:
    info = RateLimitInfo.from_headers(
        {
            "X-RateLimit-Limit": "nan",
            "X-RateLimit-Remaining": "inf",
            "X-RateLimit-Reset": "bad",
            "Retry-After": "nan",
        }
    )
    assert info == RateLimitInfo()

    valid = RateLimitInfo.from_headers(
        {
            "x-ratelimit-limit": "60",
            "x-ratelimit-remaining": "59",
            "x-ratelimit-reset": "123.5",
            "retry-after": "3",
        }
    )
    assert valid == RateLimitInfo(60, 59, 123.5, 3)
    assert request_id_from_headers({"x-request-id": None, "request-id": " ok "}) == (
        " ok "
    )
    assert request_id_from_headers({"traceparent": ""}) is None


def test_decode_response_handles_malformed_status_code() -> None:
    class BrokenStatusResponse:
        status_code = "not-a-status"

        def __init__(self) -> None:
            self.headers: dict[str, str] = {}

        def json(self) -> dict[str, Any]:
            return {"Data": {"ok": True}}

    payload, rate_limit, request_id = decode_response(BrokenStatusResponse())

    assert payload == {"Data": {"ok": True}}
    assert rate_limit == RateLimitInfo()
    assert request_id is None


def test_client_rejects_invalid_input_types_and_pages() -> None:
    client = EksiClient(session=MockSession([]))

    with pytest.raises(TypeError, match="must be a string"):
        client.user(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be an integer"):
        client.entry(True)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be an integer"):
        client.entry(1.5)  # type: ignore[arg-type]

    paged_calls = [
        lambda: client.user_entries("nick", page=0),
        lambda: client.user_favorites("nick", page=-1),
        lambda: client.popular(page=0),
        lambda: client.today(page=0),
        lambda: client.notifications(page=0),
        lambda: client.message_thread("nick", page=0),
        lambda: client.trash(page=0),
    ]
    for call in paged_calls:
        with pytest.raises(ValueError, match="greater than zero"):
            call()
    assert client.session.calls == []


def test_async_client_rejects_invalid_pages_without_network() -> None:
    async def run() -> None:
        session = AsyncMockSession([])
        client = AsyncEksiClient(session=session)
        for call in (
            client.user_entries("nick", page=0),
            client.user_favorites("nick", page=0),
            client.popular(page=0),
            client.today(page=0),
            client.notifications(page=0),
            client.message_thread("nick", page=0),
            client.trash(page=0),
        ):
            with pytest.raises(ValueError, match="greater than zero"):
                await call
        assert session.calls == []

    asyncio.run(run())


def test_login_preserves_password_whitespace_sync_and_async() -> None:
    session = MockSession(
        [
            MockResponse(200, {"Data": 1_900_000_000_000}),
            MockResponse(200, {"Data": {"AccessToken": "anon"}}),
            MockResponse(200, {"Data": 1_900_000_000_100}),
            MockResponse(200, {"access_token": "account", "nick": "alice"}),
        ]
    )
    client = EksiClient(session=session)
    client.login("alice", "  pass word  ")
    assert session.calls[-1][2]["data"]["password"] == "  pass word  "

    async def run() -> None:
        async_session = AsyncMockSession(
            [
                MockResponse(200, {"Data": 1_900_000_000_000}),
                MockResponse(200, {"Data": {"AccessToken": "anon"}}),
                MockResponse(200, {"Data": 1_900_000_000_100}),
                MockResponse(200, {"access_token": "account", "nick": "alice"}),
            ]
        )
        async_client = AsyncEksiClient(session=async_session)
        await async_client.login("alice", "  pass word  ")
        assert async_session.calls[-1][2]["data"]["password"] == "  pass word  "

    asyncio.run(run())


def test_sanitize_payload_recursively_removes_cookie_headers() -> None:
    result = sanitize_payload(
        {
            "Cookie": "session=secret",
            "Set-Cookie": ["a=b"],
            "nested": {"data": [{"cookie": "x", "value": 1}]},
        }
    )
    assert result == {"nested": {"data": [{"value": 1}]}}


def test_preview_store_validates_ttl_and_prunes_expired_items() -> None:
    for ttl in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            PreviewStore(ttl=ttl)

    store = PreviewStore(ttl=0.01, secret=b"x" * 32)
    preview = WritePreview("favorite_entry", "1", {"Id": 1}, False, True)
    first = store.issue(preview)
    assert first["preview_token"]
    with pytest.raises(TypeError, match="invalid preview token"):
        store.peek(None)  # type: ignore[arg-type]

    time.sleep(0.02)
    second = store.issue(preview)
    assert second["preview_token"] != first["preview_token"]
    assert len(store._items) == 1


def test_mcp_configuration_rejects_non_finite_values(monkeypatch) -> None:
    with pytest.raises(ValueError, match="finite"):
        _Throttle(float("nan"))
    with pytest.raises(ValueError, match="finite"):
        _Throttle(float("inf"))

    for value in ("nan", "inf"):
        monkeypatch.setenv("EKSI_MCP_MIN_INTERVAL", value)
        with pytest.raises(ValueError, match="finite"):
            _configured_min_interval()
    with pytest.raises(ValueError, match="finite"):
        create_server(
            lambda: EksiClient(session=MockSession([])), min_interval=float("nan")
        )
    with pytest.raises(ValueError, match="finite"):
        create_server(
            lambda: EksiClient(session=MockSession([])),
            min_interval=0,
            preview_ttl=float("nan"),
        )


def test_service_close_is_idempotent_and_client_is_recreated_lazily() -> None:
    created: list[Any] = []

    class FakeClient:
        def __init__(self) -> None:
            self.closed = 0
            created.append(self)

        def ping(self) -> dict[str, Any]:
            return {"Success": True, "Data": "pong"}

        def close(self) -> None:
            self.closed += 1

    service = EksiService(FakeClient, min_interval=0)
    assert service.call("ping") == "pong"
    assert len(created) == 1

    service.close()
    service.close()
    assert created[0].closed == 1

    assert service.call("ping") == "pong"
    assert len(created) == 2


def test_sync_and_async_write_previews_match() -> None:
    calls = [
        ("create_entry", ("t", "c"), {}),
        ("edit_entry", (1, "c"), {}),
        ("delete_entry", (1,), {}),
        ("favorite_entry", (1,), {}),
        ("unfavorite_entry", (1,), {}),
        ("vote_entry", (1, 1), {}),
        ("remove_entry_vote", (1,), {}),
        ("follow_topic", (2,), {}),
        ("unfollow_topic", (2,), {}),
        ("block_user", ("n",), {}),
        ("unblock_user", ("n",), {}),
        ("follow_user", ("n",), {}),
        ("unfollow_user", ("n",), {}),
        ("mute_user", ("n",), {}),
        ("unmute_user", ("n",), {}),
        ("send_message", ("n", "m"), {}),
        ("mark_message_thread_read", ("n",), {}),
        ("add_comment", (1, "c"), {}),
        ("edit_comment", (2, "c"), {}),
        ("delete_comment", (2,), {}),
        ("vote_comment", (2, 1), {"owner_id": 3}),
        ("remove_comment_vote", (2, 1), {}),
        ("save_draft", ("t", "c"), {}),
        ("delete_draft", ("t",), {}),
        ("set_preferences", ({"a": 1},), {}),
        ("set_channel_filters", ({"Filters": ["x"]},), {}),
        ("set_notification_preferences", ({"x": True},), {}),
        ("register_push_notification", ({"Token": "x"},), {}),
        ("unregister_push_notification", ({"Token": "x"},), {}),
        ("set_profile_biography", ("bio",), {}),
        ("remove_profile_biography", (), {}),
        ("add_pinned_entry", (1,), {}),
        ("remove_pinned_entry", (1,), {}),
        ("block_index_titles", ("n",), {}),
        ("unblock_index_titles", ("n",), {}),
        ("delete_message_threads", ([(1, 2)],), {}),
        ("delete_message_archives", ([3],), {}),
        ("archive_message_threads", ([(1, 2)],), {}),
        ("delete_trash_entry", (1,), {}),
        ("empty_trash", (), {}),
        ("restore_trash_entry", (1,), {}),
    ]

    async def run() -> None:
        sync_client = EksiClient(session=MockSession([]))
        async_client = AsyncEksiClient(session=AsyncMockSession([]))
        for name, args, kwargs in calls:
            sync_preview = getattr(sync_client, name)(*args, dry_run=True, **kwargs)
            async_preview = await getattr(async_client, name)(
                *args, dry_run=True, **kwargs
            )
            assert isinstance(sync_preview, WritePreview)
            assert sync_preview == async_preview

    asyncio.run(run())
