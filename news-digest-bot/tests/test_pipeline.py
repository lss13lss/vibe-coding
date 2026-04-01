from newsbot.models import NewsItem
from newsbot.pipeline import attach_categories, build_chinese_summary, deduplicate_items


def test_deduplicate_items():
    items = [
        NewsItem(title="AI 发布会", url="https://a.com", source="微博热搜"),
        NewsItem(title="AI 发布会", url="https://a.com", source="百度热搜"),
        NewsItem(title="经济增长", url="https://b.com", source="36氪"),
    ]
    dedup = deduplicate_items(items)
    assert len(dedup) == 2


def test_attach_categories_and_summary():
    items = [
        NewsItem(title="AI 模型更新", url="https://a.com", source="Hacker News"),
        NewsItem(title="基金市场波动", url="https://b.com", source="36氪"),
    ]
    attach_categories(items)
    assert items[0].category == "科技"
    assert items[1].category == "财经"

    text = build_chinese_summary(items, ["微博热搜: timeout"])
    assert "今日热点摘要" in text
    assert "抓取异常来源" in text
