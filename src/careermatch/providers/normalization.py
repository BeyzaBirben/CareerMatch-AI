import re
import unicodedata
from collections.abc import Iterable
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from typing import Any

from pydantic import HttpUrl, TypeAdapter, ValidationError

from careermatch.contracts.validation import ApplicationUrl, UtcDatetime
from careermatch.schemas import DescriptionQuality, EmploymentType, WorkMode

INPUT_LIMIT = 200_000
BLOCK = {
    "p",
    "div",
    "section",
    "article",
    "br",
    "ul",
    "ol",
    "hr",
    "tr",
    "blockquote",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
}
HIDDEN = {"script", "style", "iframe", "object", "template", "noscript", "svg"}
MARKUP = re.compile(r"<\s*/?\s*(?:[A-Za-z][A-Za-z0-9:-]*\b|!)")
URL = TypeAdapter(ApplicationUrl)
DATE = TypeAdapter(UtcDatetime)
WORK_MODES = {
    "remote": WorkMode.REMOTE,
    "hybrid": WorkMode.HYBRID,
    "onsite": WorkMode.ONSITE,
    "on-site": WorkMode.ONSITE,
}
EMPLOYMENT = {
    "full-time": EmploymentType.FULL_TIME,
    "full time": EmploymentType.FULL_TIME,
    "permanent full-time": EmploymentType.FULL_TIME,
    "fulltime": EmploymentType.FULL_TIME,
    "part-time": EmploymentType.PART_TIME,
    "part time": EmploymentType.PART_TIME,
    "contract": EmploymentType.CONTRACT,
    "intern": EmploymentType.INTERNSHIP,
    "internship": EmploymentType.INTERNSHIP,
}


class JobHtml(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden: list[str] = []
        self.pending_bullet = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden:
            if tag == "li":
                self.parts.append("\n")
                self.pending_bullet = True
            elif tag in BLOCK:
                self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden:
            if self.hidden[-1] == tag:
                self.hidden.pop()
        elif tag in BLOCK or tag == "li":
            self.parts.append("\n")
            if tag == "li":
                self.pending_bullet = False

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            if self.pending_bullet:
                if not data.strip():
                    return
                self.parts.append("- ")
                self.pending_bullet = False
            self.parts.append(data)


def plain(value: str) -> str:
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    value = "".join(
        c for c in value if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Cs"}
    )
    return "\n".join(" ".join(line.split()) for line in value.splitlines() if line.strip())


def sanitize(value: str, *, html: bool = True) -> tuple[str, bool]:
    partial = len(value) > INPUT_LIMIT
    value = value[:INPUT_LIMIT]
    if not html:
        return plain(unescape(value)), partial
    if not MARKUP.search(value):
        for _ in range(2):
            decoded = unescape(value)
            if decoded == value:
                break
            value = decoded
            if MARKUP.search(value):
                break
    if MARKUP.search(value):
        parser = JobHtml()
        parser.feed(value)
        parser.close()
        value = "".join(parser.parts)
    return plain(value), partial


def description(
    sections: Iterable[tuple[str, bool]],
    cap: int,
    *,
    fragment: bool = False,
) -> tuple[str, DescriptionQuality]:
    blocks = []
    seen = set()
    partial = fragment
    size = 0
    for value, truncated in sections:
        partial |= truncated
        key = " ".join(value.split()).casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        blocks.append(value)
        size += len(value) + (2 if len(blocks) > 1 else 0)
        if size > cap:
            partial = True
            break
    text = "\n\n".join(blocks)[:cap].rstrip()
    quality = DescriptionQuality.SNIPPET if partial else DescriptionQuality.FULL
    return text, quality if text else DescriptionQuality.MISSING


def optional_string(value: Any, limit: int = 500) -> str | None:
    if isinstance(value, str):
        return " ".join(plain(value[:limit]).split()) or None
    return None


def posting_url(value: Any) -> HttpUrl:
    if not isinstance(value, str) or len(value) > 2083:
        raise ValueError("Invalid posting URL.")
    url = URL.validate_python(value)
    if url.scheme != "https":
        raise ValueError("Posting URL requires HTTPS.")
    return url


def timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or len(value) > 64 or "T" not in value:
        return None
    try:
        return DATE.validate_python(value)
    except ValidationError:
        return None
