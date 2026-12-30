"""Small local performance smoke benchmark for eksiapi hot paths."""

from __future__ import annotations

import argparse
import time

from eksiapi import EksiClient, MockResponse, MockSession
from eksiapi.formatting import sanitize_payload
from eksiapi.mcp.policy import PreviewStore
from eksiapi.models import Entry, Page, Topic, WritePreview


def _timed(label: str, callback) -> None:
    started = time.perf_counter()
    callback()
    elapsed = time.perf_counter() - started
    print(f"{label:<42} {elapsed * 1000:8.2f} ms")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entries", type=int, default=3000)
    parser.add_argument("--previews", type=int, default=500)
    parser.add_argument("--pages", type=int, default=50)
    args = parser.parse_args()
    if args.entries < 1 or args.previews < 1 or args.pages < 1:
        parser.error("counts must be greater than zero")

    entries = [
        {
            "EntryId": index,
            "Content": f"entry {index} <b>bold</b> <a href='/x'>link</a>",
            "Author": {"Id": index, "Nick": f"user{index}"},
            "Title": "a topic",
        }
        for index in range(args.entries)
    ]

    _timed(
        f"sanitize_payload ({args.entries} entries)",
        lambda: sanitize_payload({"Data": {"Entries": entries}}),
    )
    _timed(
        f"Entry.from_mapping ({args.entries} entries)",
        lambda: [Entry.from_mapping(entry) for entry in entries],
    )
    _timed(
        f"Topic.from_mapping ({args.entries} entries)",
        lambda: Topic.from_mapping({"Entries": entries}),
    )
    _timed(
        f"Page.from_payload ({args.entries} entries)",
        lambda: Page.from_payload({"Data": {"Entries": entries, "PageCount": 2}}),
    )

    per_page = max(1, args.entries // args.pages)
    responses = [
        MockResponse(
            200,
            {
                "Data": {
                    "Entries": [
                        {"EntryId": page * per_page + offset}
                        for offset in range(per_page)
                    ],
                    "PageCount": args.pages,
                }
            },
        )
        for page in range(args.pages)
    ]
    client = EksiClient(session=MockSession(responses))
    _timed(
        f"iter_topic_entries ({args.pages}x{per_page})",
        lambda: list(client.iter_topic_entries(1)),
    )

    store = PreviewStore(ttl=30.0, secret=b"b" * 32)
    preview = WritePreview("favorite_entry", "1", {"Id": 1}, False, True)

    def preview_roundtrip() -> None:
        tokens = [
            str(store.issue(preview)["preview_token"]) for _ in range(args.previews)
        ]
        for token in tokens:
            store.peek(token)
            store.consume(token, operation="favorite_entry")

    _timed(f"PreviewStore round-trip ({args.previews})", preview_roundtrip)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
