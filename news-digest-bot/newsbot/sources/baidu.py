from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource, SourceError


class BaiduSource(BaseSource):
    name = "百度热搜"
    url = "https://top.baidu.com/board?tab=realtime"

    def fetch(self, client: httpx.Client) -> list[NewsItem]:
        try:
            resp = client.get(self.url)
            resp.raise_for_status()
        except Exception as exc:
            raise SourceError(f"fetch failed: {exc}") from exc

        return self.parse_html(resp.text)

    def parse_html(self, html: str) -> list[NewsItem]:
        soup = BeautifulSoup(html, "html.parser")
        links = soup.select("a.title_dIF3B")
        if not links:
            links = soup.select("a[href*='top.baidu.com']")

        items: list[NewsItem] = []
        for a in links:
            title = a.get_text(strip=True)
            href = a.get("href", "").strip()
            if not title or not href:
                continue
            if href.startswith("//"):
                href = f"https:{href}"
            elif href.startswith("/"):
                href = f"https://top.baidu.com{href}"
            items.append(NewsItem(title=title, url=href, source=self.name))

        # 去重，页面里可能存在重复链接
        dedup: dict[str, NewsItem] = {}
        for item in items:
            dedup.setdefault(item.title, item)

        return list(dedup.values())
