from __future__ import annotations

from typing import Any

import requests


USER_AGENT = (
    "EvidenceFirstOnePager/0.1 "
    "(take-home project; contact: repository maintainer)"
)


class HttpClient:
    def __init__(self, timeout: float = 10.0, max_bytes: int = 2_000_000):
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept-Language": "en-US,en;q=0.8",
            }
        )

    def get_json(self, url: str, **kwargs: Any) -> dict[str, Any]:
        response = self.session.get(url, timeout=self.timeout, **kwargs)
        response.raise_for_status()
        return response.json()

    def get_text(self, url: str) -> tuple[str, str]:
        response = self.session.get(
            url,
            timeout=self.timeout,
            allow_redirects=True,
            stream=True,
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").casefold()
        if content_type and not any(
            supported in content_type for supported in ("html", "text/plain", "xhtml")
        ):
            raise ValueError(f"Unsupported content type: {content_type}")
        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_content(chunk_size=65_536):
            size += len(chunk)
            if size > self.max_bytes:
                raise ValueError("Page exceeded the 2 MB download limit.")
            chunks.append(chunk)
        response._content = b"".join(chunks)
        response.encoding = response.encoding or response.apparent_encoding
        return response.text, response.url

