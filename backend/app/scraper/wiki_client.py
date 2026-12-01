# API-first page retrieval, HTML fallback only when permitted, rate limiting, timeouts, caching, and retrieval metadata.
import hashlib
import json
import time
from typing import Optional 
from urllib.parse import quote, urlparse, urlunparse 
from pathlib import Path

import httpx

from app.scraper.config import BACKEND_ROOT, ScraperSettings

MAX_ATTEMPTS = 3
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

class WikiClientError(Exception):
    """The wiki request failed or the response did not contain a page."""

class WikiClient:
    def __init__(
        self,
        settings: ScraperSettings,
        transport: Option[httpx.BaseTransport] = None,  # noqa: UP045
    ) -> None:
        settings.require_contact()
        self.settings = settings
        self._cache_dir = settings.cache_dir if settings.cache_dir.is_absolute() else BACKEND_ROOT / settings.cache_dir 
        self._last_request_at: Optional[float] = None  # noqa: UP045
        self._client = httpx.Client(
            timeout=settings.timeout_seconds,
            headers={"User-Agent": settings.user_agent},
            transport=transport,
            follow_redirects=True,
        )
    
    def close(self) -> None:
        self._client.close()
    
    def __enter__(self) -> "WikiClient":
        return self
    
    def __exit__(self, *exc: object) -> None:
        self.close()
    
    def fetch_parse(self, title: str) -> dict:
        cached = self._read_cache(title)
        if cached is not None:
            return cached
        
        payload = self._request_json(
            self.settings.api_url,
            {
                "action": "parse",
                "page": title,
                "prop": "displaytitle|sections|links|text",
                "format": "json",
                "formatversion": "2",
                "redirects": "1",
                "disableeditsection": "1",
                "maxlag": "5",
            },
        )

        if "error" in payload:
            info = payload["error"].get("info","wiki returned an error")
            raise WikiClientError(info)
        
        if "parse" not in payload:
            raise WikiClientError("response did not include a parsed page")
        
        self._write_cache(title, payload)
        return payload 
    
    def fetch_html(self, title: str) -> str:
        if not self.settings.allow_html_fallback:
            raise WikiClientError("HTML fallback is disabled")
        response = self._send(self.article_url(title))
        return response.text

    def article_url(self, title: str) -> str:
        parsed = urlparse(self.settings.api_url)
        slug = quote(title.replace(" ", "_"), safe="")
        return urlunparse((parsed.scheme, parsed.netloc, f"/index.php/{slug}", "", "", ""))

    def _request_json(self, url: str, params: dict) -> dict:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            response = self._send(url, params)
            try:
                payload = response.json()
            except json.JSONDecodeError as exc:
                raise WikiClientError("response was not JSON") from exc
            if not isinstance(payload, dict):
                raise WikiClientError("response was not a JSON object")
            code = payload.get("error", {}).get("code") if isinstance(payload.get("error"), dict) else None 
            if code == "maxlag" and attempt < MAX_ATTEMPTS:
                continue 
            return payload 
        raise WikiClientError("wiki asked us to wait and did not recover")
    
    def _send(self, url: str, params: Optional[dict] = None) -> httpx.Response:  # noqa: UP045 
        last_error: Optional[Exception] = None  # noqa: UP045
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._wait()
            self._last_request_at = time.monotonic()
            try:
                response = self._client.get(url, params=params)
            except httpx.TransportError as exc:
                last_error = exc
                continue
            if response.status_code in RETRYABLE_STATUS and attempt < MAX_ATTEMPTS:
                self._sleep_for_retry_after(response)
                continue
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise WikiClientError(f"HTTP {response.status_code}") from exc
            return response
        raise WikiClientError("request failed") from last_error

    def _wait(self) -> None:
        if self._last_request_at is None:
            return
        remaining = self.settings.request_delay_seconds - (time.monotonic() - self._last_request_at)
        if remaining > 0:
            time.sleep(remaining)
    
    def _sleep_for_retry_after(self, response: httpx.Response) -> None
        raw = response.headers.get("Retry-After")
        if raw is None:
            return
        try:
            delay = min(float(raw), 60.0)
        except ValueError:
            return
        extra = delay - self.settings.request_delay_seconds
        if extra > 0:
            time.sleep(extra)

    def _cache_path(self, title: str) -> "Path":
        digest = hashlib.sha256(f"{self.settings.api_url}\n{title}".encode()).hexdigest()
        return Path(self._cache_dir) / f"{digest}.json"
    
    def _read_cache(self, title: str) -> Optional[dict]:  # noqa: UP045
        path = self._cache_path(title)

        if not path.isfile():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_cache(self, title: str, payload: dict) -> None:
        path = self._cache_path(title)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")