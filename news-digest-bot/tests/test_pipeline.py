from newsbot.models import NewsItem
from newsbot.pipeline import (
    apply_user_preferences,
    attach_categories,
    build_chinese_summary,
    deduplicate_items,
)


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


def test_apply_user_preferences_filters_and_scores():
    items = [
        NewsItem(title="AI 新模型发布", url="https://a.com", source="Hacker News", hot=20000),
        NewsItem(title="明星综艺开播", url="https://b.com", source="微博热搜", hot=90000),
        NewsItem(title="创业公司融资", url="https://c.com", source="36氪", hot=1000),
    ]
    attach_categories(items)

    result = apply_user_preferences(
        items,
        preferred_topics=["AI", "创业"],
        excluded_keywords=["综艺"],
        source_allowlist=["Hacker News", "36氪"],
    )

    assert [item.title for item in result] == ["AI 新模型发布", "创业公司融资"]
    assert result[0].matched_topics == ["AI"]
    assert result[0].relevance_score > result[1].relevance_score
