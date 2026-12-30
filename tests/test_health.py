from __future__ import annotations

import pytest

from eksiapi.health import _time_summary, main


class FakeClient:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def today(self, page=1):
        return {"Topics": [{"Title": "bugün", "MatchedCount": 12}]}

    def popular(self, page=1):
        return {"Topics": [{"Title": "popüler", "FullCount": 8}]}

    def entry(self, entry_id):
        return {
            "Title": "pena",
            "Entries": [{"Id": entry_id, "Author": {"Nick": "ssg"}}],
        }

    def user(self, nick):
        return {
            "UserInfo": {"UserIdentifier": {"Nick": nick}, "EntryCounts": {"Total": 3}}
        }

    def channel_list(self):
        return {"AllChannels": [{"Name": "gündem"}]}

    def server_time(self):
        return 1786111200000


def test_health_reports_compact_success(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        "eksiapi.health.EksiClient.anonymous", lambda **_kwargs: FakeClient()
    )

    assert main(["--user", "alice", "--entry-id", "42"]) == 0
    output = capsys.readouterr().out
    assert "6/6 kontrol başarılı" in output
    assert "pena · @ssg · #42" in output
    assert "@alice · 3 entry" in output


def test_time_summary_is_timezone_data_independent() -> None:
    # 1786111200000 ms = 2026-08-07 14:00:00 UTC = 17:00:00 Istanbul (UTC+3).
    assert _time_summary(1786111200000) == "07.08.2026 17:00"
    assert _time_summary("1786111200000") == "07.08.2026 17:00"


@pytest.mark.parametrize(
    "value",
    [None, "bad", float("nan"), float("inf"), float("-inf"), 10**30, -(10**30)],
)
def test_time_summary_handles_invalid_or_out_of_range_values(value) -> None:
    rendered = _time_summary(value)

    assert isinstance(rendered, str)
    assert len(rendered) <= 58


@pytest.mark.parametrize("value", ["nan", "inf", "0", "-1"])
def test_health_rejects_invalid_timeout(value) -> None:
    with pytest.raises(SystemExit):
        main(["--timeout", value])


def test_health_continues_after_one_failed_check(monkeypatch, capsys) -> None:
    class PartiallyBrokenClient(FakeClient):
        def server_time(self):
            raise RuntimeError("server time unavailable")

    monkeypatch.setattr(
        "eksiapi.health.EksiClient.anonymous",
        lambda **_kwargs: PartiallyBrokenClient(),
    )

    assert main([]) == 1
    output = capsys.readouterr().out
    assert "❌ server time" in output
    assert "5/6 kontrol başarılı" in output
