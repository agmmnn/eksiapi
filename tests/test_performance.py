from __future__ import annotations

import time

from eksiapi import EksiClient, MockResponse, MockSession
from eksiapi.formatting import sanitize_payload
from eksiapi.mcp.policy import PreviewStore
from eksiapi.models import Page, Topic, WritePreview


def _entries(count: int) -> list[dict[str, object]]:
    return [
        {
            "EntryId": index,
            "Content": f"entry {index} with <b>html</b> and <a href='x'>link</a>",
            "Author": {"Id": index, "Nick": f"user{index}"},
            "Title": "a topic",
        }
        for index in range(count)
    ]


def test_large_payload_formatting_and_typed_models_are_fast() -> None:
    entries = _entries(3000)
    started = time.perf_counter()
    cleaned = sanitize_payload({"Data": {"Entries": entries}})
    formatted_elapsed = time.perf_counter() - started

    started = time.perf_counter()
    topic = Topic.from_mapping({"Id": 1, "Title": "topic", "Entries": entries})
    page = Page.from_payload({"Data": {"Entries": entries, "PageCount": 2}})
    model_elapsed = time.perf_counter() - started

    assert len(cleaned["Data"]["Entries"]) == 3000
    assert len(topic.entries) == 3000
    assert len(page.items) == 3000
    assert formatted_elapsed < 5.0
    assert model_elapsed < 5.0


def test_pagination_iterator_handles_many_pages_linearly() -> None:
    pages = 50
    per_page = 100
    responses = [
        MockResponse(
            200,
            {
                "Data": {
                    "Entries": [
                        {"EntryId": page * per_page + offset}
                        for offset in range(per_page)
                    ],
                    "PageCount": pages,
                }
            },
        )
        for page in range(pages)
    ]
    client = EksiClient(session=MockSession(responses))

    started = time.perf_counter()
    items = list(client.iter_topic_entries(1))
    elapsed = time.perf_counter() - started

    assert len(items) == pages * per_page
    assert items[0]["EntryId"] == 0
    assert items[-1]["EntryId"] == pages * per_page - 1
    assert elapsed < 5.0


def test_preview_store_handles_many_previews_quickly() -> None:
    store = PreviewStore(ttl=30.0, secret=b"p" * 32)
    preview = WritePreview("favorite_entry", "1", {"Id": 1}, False, True)

    started = time.perf_counter()
    tokens = [str(store.issue(preview)["preview_token"]) for _ in range(500)]
    for token in tokens:
        store.peek(token)
        store.consume(token, operation="favorite_entry")
    elapsed = time.perf_counter() - started

    assert len(store._items) == 0
    assert elapsed < 5.0
