"""网页抓取工具
用途：用于按 URL 抓取补充上下文（例如课程说明、外部 API 文档等），将 HTML 清洗为纯文本并截取摘要。
注意：此工具仅作为可选增强手段，默认解析深度较浅，遇到需要 JS 渲染的页面需额外处理。
"""

from __future__ import annotations

import re
from typing import Any

import httpx


def fetch_web_context(url: str, max_chars: int = 8_000) -> dict[str, Any]:
    """抓取网页并返回清洗后的文本摘要（JSON 可序列化）。"""

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        html = resp.text

    text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return {
        "url": url,
        "status": "ok",
        "content_excerpt": text[:max_chars],
    }
