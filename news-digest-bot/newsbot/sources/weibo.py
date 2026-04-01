from __future__ import annotations

from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup

from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource, SourceError


class WeiboSource(BaseSource):
    name = "微博热搜"
    url = "https://s.weibo.com/top/summary"

    def fetch(self, client: httpx.Client) -> list[NewsItem]:
        try:
            resp = client.get(self.url)
            resp.raise_for_status()
        except Exception as exc:
            raise SourceError(f"fetch failed: {exc}") from exc

        return self.parse_html(resp.text)

    def parse_html(self, html: str) -> list[NewsItem]:
        soup = BeautifulSoup(html, "html.parser")
        rows = soup.select("#pl_top_realtimehot table tbody tr")
        items: list[NewsItem] = []

        for row in rows:
            a = row.select_one("td.td-02 a")
            if not a:
                continue
            title = a.get_text(strip=True)
            if not title or title == "更多热搜":
                continue

            href = a.get("href", "").strip()
            if href.startswith("/"):
                url = f"https://s.weibo.com{href}"
            elif href.startswith("http"):
                url = href
            else:
                url = f"https://s.weibo.com/weibo?q={quote(title)}"

            hot_text = row.select_one("td.td-02 span")
            hot = None
            if hot_text:
                raw = hot_text.get_text(strip=True).replace(",", "")
                if raw.isdigit():
                    hot = int(raw)

            items.append(NewsItem(title=title, url=url, source=self.name, hot=hot))

        return items
