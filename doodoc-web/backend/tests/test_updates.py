import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.updates import api as updates_api
from app.updates.feeds import FEEDS, FeedError, fetch_feed, parse_feed
from app.updates.service import UpdatesService

HMRC, TREASURY = FEEDS


def atom(*entries):
    body = "".join(
        f"<entry><id>{i}</id><updated>{when}</updated><link rel='alternate' type='text/html' href='{href}'/>"
        f"<title>{title}</title><summary type='html'>{summary}</summary></entry>"
        for i, when, href, title, summary in entries)
    return f"<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'>{body}</feed>".encode()


NEWS = ("tag:www.gov.uk,2005:/government/news/a", "2026-12-14T11:29:32+00:00",
        "https://www.gov.uk/government/news/a", "Working over Christmas? Check your pay", "Seasonal workers &amp;#39;check&amp;#39; pay")


def test_parse_normalises_entries():
    [i] = parse_feed(atom(NEWS), HMRC)
    assert i["title"] == "Working over Christmas? Check your pay"
    assert i["published"] == "2026-12-14T11:29:32Z" and i["kind"] == "News"
    assert i["source"] == "hmrc" and i["topic"] == "Tax"
    assert "'check'" in i["summary"]                      # double-encoded entities are decoded once for display


def test_offset_dates_become_utc():
    e = ("id1", "2026-10-05T10:24:15+01:00", "https://www.gov.uk/government/publications/x", "T", "s")
    assert parse_feed(atom(e), HMRC)[0]["published"] == "2026-10-05T09:24:15Z"


def test_untrusted_content_is_made_safe():
    bad = [
        ("a", "2026-12-01T00:00:00Z", "javascript:alert(1)", "js link", "x"),                 # not GOV.UK
        ("b", "2026-12-01T00:00:00Z", "https://evil.example/gov.uk/", "other host", "x"),     # not GOV.UK
        ("c", "2026-12-01T00:00:00Z", "http://www.gov.uk/x", "plain http", "x"),              # not https
        ("d", "not-a-date", "https://www.gov.uk/x", "bad date", "x"),
        ("e", "2026-12-01T00:00:00Z", "https://www.gov.uk/government/news/ok", "&lt;b&gt;Bold&lt;/b&gt; &amp;lt;script&amp;gt;alert(1)&amp;lt;/script&amp;gt; title", "&lt;img src=x onerror=alert(1)&gt;hello"),
    ]
    items = parse_feed(atom(*bad), HMRC)
    assert [i["id"] for i in items] == ["e"]
    assert "<" not in items[0]["title"] + items[0]["summary"]
    assert items[0]["summary"] == "hello"


def test_dtd_and_garbage_are_rejected():
    with pytest.raises(FeedError):
        parse_feed(b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'b'>]><feed xmlns='http://www.w3.org/2005/Atom'/>", HMRC)
    with pytest.raises(FeedError):
        parse_feed(b"not xml", HMRC)


def test_only_gov_uk_is_ever_fetched():
    with pytest.raises(FeedError):
        fetch_feed("https://example.com/feed.atom")
    with pytest.raises(FeedError):
        fetch_feed("file:///etc/passwd")


def make(responses):
    calls = []

    def fetch(url):
        calls.append(url)
        r = responses[url] if not callable(responses) else responses(url)
        if isinstance(r, Exception):
            raise r
        return r
    return fetch, calls


def test_first_load_is_not_announced_but_later_new_items_are():
    first = atom(NEWS)
    feed = {HMRC.url: first, TREASURY.url: atom()}
    fetch, _ = make(lambda u: feed[u])
    s = UpdatesService(fetch=fetch)
    assert s.refresh() == []                                  # nothing is "new" on the first load
    feed[HMRC.url] = atom(NEWS, ("tag:x/b", "2026-12-18T09:00:00Z", "https://www.gov.uk/government/news/b", "Fresh announcement", "s"))
    new = s.refresh()
    assert [i["title"] for i in new] == ["Fresh announcement"]
    assert s.refresh() == []                                  # and it is only announced once
    assert [i["title"] for i in s.snapshot()["items"]][0] == "Fresh announcement"   # newest first


def test_a_failing_feed_keeps_the_last_good_data_and_is_reported():
    feed = {HMRC.url: atom(NEWS), TREASURY.url: atom()}
    fetch, _ = make(lambda u: feed[u])
    s = UpdatesService(fetch=fetch)
    s.refresh()
    feed[HMRC.url] = FeedError("boom")
    s.refresh()
    snap = s.snapshot()
    assert snap["unavailable"] == ["hmrc"] and len(snap["items"]) == 1


def test_cache_is_reused_until_it_is_stale():
    now = [1000.0]
    fetch, calls = make(lambda u: atom(NEWS))
    s = UpdatesService(fetch=fetch, ttl=600, clock=lambda: now[0])
    s.ensure_fresh(); n = len(calls)
    s.ensure_fresh(); assert len(calls) == n                 # still fresh
    now[0] += 601
    s.ensure_fresh(); assert len(calls) == 2 * n             # stale: refreshed


def test_source_filter_and_limit():
    feed = {HMRC.url: atom(NEWS), TREASURY.url: atom(("t1", "2026-12-17T00:00:00Z", "https://www.gov.uk/government/news/t", "Budget", "s"))}
    fetch, _ = make(lambda u: feed[u])
    s = UpdatesService(fetch=fetch); s.refresh()
    assert [i["source"] for i in s.snapshot(source="treasury")["items"]] == ["treasury"]
    assert len(s.snapshot(limit=1)["items"]) == 1


def test_api_returns_items_with_licence(monkeypatch):
    feed = {HMRC.url: atom(NEWS), TREASURY.url: atom()}
    fetch, _ = make(lambda u: feed[u])
    monkeypatch.setattr(updates_api, "service", UpdatesService(fetch=fetch))
    updates_api.limiter.hits.clear()
    c = TestClient(app)
    d = c.get("/v1/updates").json()
    assert d["items"][0]["url"].startswith("https://www.gov.uk/") and "Open Government Licence" in d["licence"]
    assert c.get("/v1/updates", params={"source": "nope"}).status_code == 422
    assert c.get("/v1/updates", params={"limit": 0}).status_code == 422


def test_api_is_rate_limited(monkeypatch):
    fetch, _ = make(lambda u: atom())
    monkeypatch.setattr(updates_api, "service", UpdatesService(fetch=fetch))
    updates_api.limiter.hits.clear()
    c = TestClient(app)
    codes = [c.get("/v1/updates").status_code for _ in range(62)]
    assert codes[0] == 200 and codes[-1] == 429
    updates_api.limiter.hits.clear()


def test_irrelevant_gov_uk_items_are_dropped_and_tax_items_kept():
    def e(i, title, summary="s"):
        return (i, "2026-12-10T10:00:00Z", f"https://www.gov.uk/government/news/{i}", title, summary)
    hmrc = parse_feed(atom(
        e("a", "Self Assessment deadline reminder"),                 # relevant
        e("b", "Changes to Class 4 National Insurance for the self-employed"),
        e("c", "Making Tax Digital for Income Tax: what you need to do"),
        e("d", "VAT registration threshold stays the same"),
        e("e", "Working over Christmas? Check your pay"),            # HMRC feed, nothing clearly off-topic
        e("f", "New visa rules for skilled workers"),                # irrelevant
        e("g", "Driving licence photocard renewal"),
        e("h", "Flood defences and environment funding announced"),
        e("i", "Vehicle MOT test changes"),
    ), HMRC)
    assert [i["id"] for i in hmrc] == ["a", "b", "c", "d", "e"]
    treasury = parse_feed(atom(
        e("t1", "Spring Statement date confirmed"),
        e("t2", "Business rates relief extended"),
        e("t3", "UK sanctions on new individuals"),                  # irrelevant
        e("t4", "Government statement on the weather"),              # nothing relevant, not the HMRC feed
    ), TREASURY)
    assert [i["id"] for i in treasury] == ["t1", "t2"]


def test_a_tax_story_is_kept_even_if_it_mentions_an_irrelevant_word():
    e = ("x", "2026-12-10T10:00:00Z", "https://www.gov.uk/government/news/x", "Tax on vehicles and visa fees explained", "s")
    assert [i["id"] for i in parse_feed(atom(e), HMRC)] == ["x"]
