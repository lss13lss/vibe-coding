from __future__ import annotations

import httpx

from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource, SourceError


class HackerNewsSource(BaseSource):
    name = "Hacker News"
    api_url = "https://hn.algolia.com/api/v1/search?tags=front_page"

    def fetch(self, client: httpx.Client) -> list[NewsItem]:
        try:
            resp = client.get(self.api_url)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            raise SourceError(f"fetch failed: {exc}") from exc

        hits = data.get("hits", [])
        items: list[NewsItem] = []
        for hit in hits:
            title = (hit.get("title") or hit.get("story_title") or "").strip()
            url = (hit.get("url") or hit.get("story_url") or "").strip()
            if not title or not url:
                continue
            hot = hit.get("points")
            items.append(NewsItem(title=title, url=url, source=self.name, hot=hot))

        return items
