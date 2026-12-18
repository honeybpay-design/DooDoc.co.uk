"""Fetch and normalise official GOV.UK announcements (Atom feeds).

Only the fixed, allow-listed feed URLs below are ever requested, over HTTPS, with a timeout and a size cap.
Feed text is untrusted: HTML is stripped, links must point at www.gov.uk, and nothing is executed.
Content is public sector information published under the Open Government Licence v3.0.
Uses only the standard library (the production image does not ship httpx).
"""
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime

LICENCE = "Contains public sector information licensed under the Open Government Licence v3.0."
ATOM = "{http://www.w3.org/2005/Atom}"
USER_AGENT = "DooDocUpdatesWorker/1.0"
MAX_BYTES = 2_000_000
GOV_PREFIX = "https://www.gov.uk/"


@dataclass(frozen=True)
class Feed:
    key: str
    name: str
    topic: str
    url: str


FEEDS = (
    Feed("hmrc", "HMRC", "Tax", "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=hm-revenue-customs"),
    Feed("treasury", "HM Treasury", "Money", "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=hm-treasury"),
)


class FeedError(Exception):
    pass


def fetch_feed(url: str, timeout: float = 10.0) -> bytes:
    if not url.startswith(GOV_PREFIX):
        raise FeedError("refusing to fetch a non-GOV.UK URL")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/atom+xml"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (https allow-list checked above)
            data = r.read(MAX_BYTES + 1)
    except Exception as e:  # network, TLS, HTTP errors
        raise FeedError(f"could not fetch feed: {e}") from e
    if len(data) > MAX_BYTES:
        raise FeedError("feed too large")
    return data


def _text(s: str | None, limit: int) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or "")))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def _kind(url: str) -> str:
    for part, label in (("/government/news/", "News"), ("/government/publications/", "Publication"),
                        ("/government/speeches/", "Speech"), ("/government/statistics/", "Statistics"),
                        ("/government/consultations/", "Consultation")):
        if part in url:
            return label
    return "Announcement"


def parse_feed(data: bytes, feed: Feed) -> list[dict]:
    # ElementTree does not resolve external entities, but refuse DTDs outright to rule out entity-expansion tricks.
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise FeedError("unexpected DTD in feed")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise FeedError(f"feed is not valid XML: {e}") from e
    items = []
    for e in root.findall(f"{ATOM}entry"):
        link = next((l.get("href", "") for l in e.findall(f"{ATOM}link") if l.get("rel", "alternate") == "alternate"), "")
        uid = (e.findtext(f"{ATOM}id") or "").strip()
        title = _text(e.findtext(f"{ATOM}title"), 220)
        when = e.findtext(f"{ATOM}updated") or e.findtext(f"{ATOM}published") or ""
        if not (uid and title and link.startswith(GOV_PREFIX)):
            continue
        try:
            published = datetime.fromisoformat(when.strip()).astimezone(UTC).isoformat().replace("+00:00", "Z")
        except ValueError:
            continue
        items.append({"id": uid, "title": title, "url": link,
                      "summary": _text(e.findtext(f"{ATOM}summary") or e.findtext(f"{ATOM}content"), 300),
                      "published": published, "source": feed.key, "source_name": feed.name, "topic": feed.topic,
                      "kind": _kind(link)})
    return items
