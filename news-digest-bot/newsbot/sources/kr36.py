from __future__ import annotations

import httpx

from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource, SourceError


class Kr36Source(BaseSource):
    name = "36氪"
    api_url = "https://gateway.36kr.com/api/mis/nav/newsflash/flow"

    def fetch(self, client: httpx.Client) -> list[NewsItem]:
        payload = {
            "partner_id": "web",
            "param": {"siteId": 1, "platformId": 2},
        }
        headers = {"Content-Type": "application/json"}

        try:
            resp = client.post(self.api_url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            raise SourceError(f"fetch failed: {exc}") from exc

        return self.parse_json(data)

    def parse_json(self, data: dict) -> list[NewsItem]:
        # 36kr 返回结构存在版本差异，尽量兼容常见字段。
        item_list = (
            data.get("data", {})
            .get("itemList", [])
        )

        items: list[NewsItem] = []
        for item in item_list:
            template = item.get("templateMaterial", {})
            title = (template.get("widgetTitle") or item.get("title") or "").strip()
            item_id = item.get("itemId") or item.get("id")
            if not title:
                continue
            if item_id:
                url = f"https://www.36kr.com/p/{item_id}"
            else:
                url = "https://www.36kr.com/newsflashes"
            items.append(NewsItem(title=title, url=url, source=self.name))

        return items
