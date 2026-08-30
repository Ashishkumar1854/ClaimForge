from __future__ import annotations

import html
import os
import re
import concurrent.futures
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlsplit, urlunsplit

import requests
from dotenv import load_dotenv
from tavily import TavilyClient


load_dotenv()

TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "mkt_tok",
    "ref",
    "ref_src",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
}


@dataclass
class SearchResult:
    title: str
    url: str
    content: str = ""
    score: Optional[float] = None
    published_date: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "content": self.content,
            "score": self.score,
            "published_date": self.published_date,
        }


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs):
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str):
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str):
        if self._skip_depth == 0:
            text = data.strip()
            if text:
                self.parts.append(text)


def normalize_url(url: str) -> str:
    if not url:
        return ""

    parsed = urlsplit(url.strip())
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    path = re.sub(r"/+$", "", parsed.path or "") or "/"

    params = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=False) if key not in TRACKING_PARAMS]
    query = "&".join(f"{key}={value}" for key, value in params)
    return urlunsplit((scheme, netloc, path, query, ""))


def extract_text_from_html(content: str) -> str:
    if not content:
        return ""

    parser = _HTMLTextExtractor()
    try:
        parser.feed(content)
        parser.close()
    except Exception:
        return _collapse_whitespace(html.unescape(re.sub(r"<[^>]+>", " ", content)))

    return _collapse_whitespace(" ".join(parser.parts))


def _collapse_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class TavilySearchProvider:
    # Default per-search timeout in seconds. Keeps each Tavily call bounded so
    # a slow or unresponsive API does not stall the whole pipeline.
    SEARCH_TIMEOUT_SECONDS = 15

    def __init__(self, api_key: Optional[str] = None, client: Optional[TavilyClient] = None) -> None:
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")
        self._client = client
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)

    def search(self, query: str, search_depth: str = "basic", max_results: int = 3) -> List[Dict[str, Any]]:
        if self._client is None:
            if not self.api_key:
                raise RuntimeError("Tavily API key is not configured")
            self._client = TavilyClient(api_key=self.api_key)

        def _do_search():
            return self._client.search(query=query, search_depth=search_depth, max_results=max_results)

        try:
            future = self._executor.submit(_do_search)
            response = future.result(timeout=self.SEARCH_TIMEOUT_SECONDS)
        except concurrent.futures.TimeoutError:
            print(f"[AI][TAVILY_TIMEOUT] query={repr(query[:80])} timeout={self.SEARCH_TIMEOUT_SECONDS}s")
            return []
        except Exception as exc:
            print(f"[AI][TAVILY_ERROR] query={repr(query[:80])} error={exc}")
            raise

        results: List[Dict[str, Any]] = []
        for item in response.get("results", []) or []:
            if not isinstance(item, dict):
                continue
            results.append(
                {
                    "title": item.get("title") or "Unknown",
                    "url": item.get("url") or "",
                    "content": item.get("content") or "",
                    "score": item.get("score"),
                    "published_date": item.get("published_date") or item.get("published_at"),
                    "raw": item,
                }
            )
        return results


def fetch_source_content(url: str, timeout_seconds: int = 2) -> Dict[str, Any]:
    if not url:
        return {
            "status": "failed",
            "error_type": "invalid_url",
            "message": "Missing URL",
            "content": "",
            "content_type": "",
            "final_url": "",
        }

    try:
        response = requests.get(
            url,
            timeout=timeout_seconds,
            headers={
                "User-Agent": "ClaimForge/1.0 (+https://github.com/openai/codex)",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
    except requests.Timeout:
        return {
            "status": "failed",
            "error_type": "timeout",
            "message": "Source fetch timed out",
            "content": "",
            "content_type": "",
            "final_url": "",
        }
    except requests.RequestException as exc:
        return {
            "status": "failed",
            "error_type": "request_error",
            "message": str(exc),
            "content": "",
            "content_type": "",
            "final_url": "",
        }

    content_type = response.headers.get("content-type", "")
    final_url = normalize_url(response.url or url)

    if response.status_code >= 400:
        return {
            "status": "failed",
            "error_type": "http_error",
            "message": f"HTTP {response.status_code}",
            "content": "",
            "content_type": content_type,
            "final_url": final_url,
        }

    if "text/html" in content_type or "application/xhtml+xml" in content_type or not content_type:
        text = extract_text_from_html(response.text)
    else:
        text = _collapse_whitespace(response.text[:2000])

    return {
        "status": "ok",
        "error_type": None,
        "message": "",
        "content": text,
        "content_type": content_type,
        "final_url": final_url,
    }
