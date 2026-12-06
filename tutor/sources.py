"""Where information comes from: the student's PDF notes and the web."""
import io
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from rank_bm25 import BM25Plus

from . import config
from .errors import TutorError

STOPWORDS = set("""a an and are as at be been being between by can could define describe detail
did do does explain for from give had has have how i in into is it its me mean meaning
of on or please should show tell than that the their them there these they this those
to us use used uses using was we were what when where which who why will with would
you your about example examples difference work works""".split())


@dataclass
class Source:
    id: str
    kind: str          # "notes" or "web"
    title: str
    text: str
    page: int | None = None
    url: str = ""

    @property
    def label(self) -> str:
        if self.kind == "notes":
            return f"{self.title}, page {self.page}"
        return self.title or self.url


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).lower())
    # Drop filler words and treat simple plurals as the same word.
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOPWORDS]


def open_pdf(data: bytes) -> PdfReader:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise TutorError("This PDF is password protected. Upload an unlocked copy.")
        len(reader.pages)      # fails here if the file is damaged
        return reader
    except TutorError:
        raise
    except Exception as exc:
        raise TutorError("This file could not be read. Check that it is a valid PDF.") from exc


def read_pdf(data: bytes, first: int = 1, last: int | None = None) -> list[tuple[int, str]]:
    """Return (page number, text) for the chosen pages that have selectable text."""
    reader = open_pdf(data)
    try:
        pages = []
        for number in range(first, min(last or len(reader.pages), len(reader.pages)) + 1):
            page = reader.pages[number - 1]
            text = (page.extract_text() or "").replace("-\n", "").strip()
            if text:
                pages.append((number, text))
    except Exception as exc:
        raise TutorError("This file could not be read. Check that it is a valid PDF.") from exc
    if not pages:
        raise TutorError("No selectable text found. Scanned or photo-only PDFs are not supported.")
    return pages


class NoteLibrary:
    """Stores note chunks and finds the ones that best match a question (BM25)."""

    def __init__(self):
        self.files: dict[str, list[tuple[int, str]]] = {}
        self._chunks: list[tuple[str, int, str]] = []
        self._index = None
        self._tokens: list[list[str]] = []

    def add_pdf(self, name: str, data: bytes) -> int:
        self.files[name] = read_pdf(data)
        self._rebuild()
        return len(self.files[name])

    def clear(self) -> None:
        self.files.clear()
        self._rebuild()

    def _rebuild(self) -> None:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP)
        self._chunks = [(name, page, piece)
                        for name, pages in self.files.items()
                        for page, text in pages
                        for piece in splitter.split_text(text)]
        self._tokens = [tokenize(chunk[2]) or ["_"] for chunk in self._chunks]
        self._index = BM25Plus(self._tokens) if self._chunks else None

    def search(self, query: str, k: int = config.NOTE_CHUNKS) -> list[Source]:
        words = set(tokenize(query))
        if not self._index or not words:
            return []
        scores = self._index.get_scores(list(words))
        # Keep only chunks that share a meaningful share of the question's words.
        needed = 1 if len(words) < 3 else 2
        matches = [i for i, toks in enumerate(self._tokens) if len(words & set(toks)) >= needed]
        best = sorted(matches, key=lambda i: scores[i], reverse=True)[:k]
        return [Source(f"N{n}", "notes", self._chunks[i][0], self._chunks[i][2], page=self._chunks[i][1])
                for n, i in enumerate(best, start=1)]

    def page_sources(self, name: str, first: int, last: int) -> tuple[list[Source], list[int]]:
        """Pages for summarising. Also returns pages left out because of the size limit."""
        sources, skipped, used = [], [], 0
        for page, text in self.files.get(name, []):
            if not first <= page <= last:
                continue
            room = config.SUMMARY_CHAR_LIMIT - used
            if skipped or (len(text) > room and sources):
                skipped.append(page)
                continue
            if len(text) > room:      # a single very long page: use its first part
                text = text[:room]
            used += len(text)
            sources.append(Source(f"N{len(sources) + 1}", "notes", name, text, page=page))
        return sources, skipped


def is_trusted(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    for domain in config.TRUSTED_DOMAINS:
        if domain.startswith("."):
            if host.endswith(domain):
                return True
        elif host == domain or host.endswith("." + domain):
            return True
    return False


class WebSearcher:
    """Searches the web with Tavily."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def search(self, query: str, k: int = config.WEB_RESULTS) -> list[Source]:
        if not self.api_key:
            raise TutorError("Add your Tavily API key in the sidebar to search the web.")
        try:
            from tavily import TavilyClient
            response = TavilyClient(api_key=self.api_key).search(
                query=query[:390], search_depth="basic", max_results=k + 3,
                exclude_domains=config.BLOCKED_DOMAINS, timeout=30)
        except Exception as exc:
            name = type(exc).__name__
            if "Key" in name or "Unauthorized" in name:
                raise TutorError("Tavily rejected the API key. Check it in the sidebar.") from exc
            if "Limit" in name:
                raise TutorError("The Tavily free search limit has been reached.") from exc
            if "Forbidden" in name:
                raise TutorError("Tavily refused the request. Check your free credits.") from exc
            raise TutorError("Web search failed. Check your internet connection and try again.") from exc

        results = [r for r in response.get("results", [])
                   if str(r.get("url", "")).startswith(("https://", "http://")) and r.get("content")]
        results.sort(key=lambda r: (is_trusted(r["url"]), r.get("score", 0)), reverse=True)
        return [Source(f"W{n}", "web", str(r.get("title") or r["url"]),
                       str(r["content"])[:config.WEB_TEXT_LIMIT], url=r["url"])
                for n, r in enumerate(results[:k], start=1)]
