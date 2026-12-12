"""Fetch a web page and reduce it to plain, normalised text so a stored quote can be
checked against it (S1.5 capability / address evidence).

Normalisation is deliberately small and symmetric (applied to page and quote alike):
HTML entities decoded, tags dropped, Unicode NFKC, curly quotes/dashes/× folded to
ASCII, whitespace collapsed, case folded. Nothing else, so a "found" result means the
words really are on the page.
"""
import html
import re
import unicodedata
from html.parser import HTMLParser
from io import BytesIO

import logging

import httpx
from pypdf import PdfReader

# pypdf logs unsupported font encodings at ERROR level although the text still extracts;
# the quote check itself is the real test, so these notices are silenced.
logging.getLogger("pypdf").setLevel(logging.CRITICAL)

# Some hospital sites refuse requests that do not look like a browser.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-IN,en;q=0.9",
}
_FOLD = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-",
    "×": "x", " ": " ", "​": "",
})


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in {"br", "p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        else:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    p = _Text()
    p.feed(markup)
    p.close()
    return " ".join(p.parts)


def normalise(s: str) -> str:
    s = unicodedata.normalize("NFKC", html.unescape(s)).translate(_FOLD)
    return re.sub(r"\s+", " ", s).strip().casefold()


def pdf_to_text(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    return " ".join(page.extract_text() or "" for page in reader.pages)


def fetch_text(client: httpx.Client, url: str) -> tuple[int, str]:
    """Return (HTTP status, normalised page text). PDFs are read with pypdf."""
    r = client.get(url)
    is_pdf = "pdf" in r.headers.get("content-type", "") or r.content[:5] == b"%PDF-"
    raw = pdf_to_text(r.content) if is_pdf and r.status_code == 200 else html_to_text(r.text)
    return r.status_code, normalise(raw)


def make_client() -> httpx.Client:
    return httpx.Client(follow_redirects=True, timeout=30.0, headers=HEADERS)
