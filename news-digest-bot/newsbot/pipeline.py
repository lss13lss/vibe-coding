from __future__ import annotations

import re
from collections import defaultdict

from newsbot.models import NewsItem


def normalize_title(title: str) -> str:
    title = title.strip().lower()
    title = re.sub(r"\s+", "", title)
    title = re.sub(r"[【】\[\]()（）:：,，.。!！?？\-]", "", title)
    return title


def deduplicate_items(items: list[NewsItem]) -> list[NewsItem]:
    dedup: dict[str, NewsItem] = {}
    for item in items:
        key = f"{normalize_title(item.title)}|{item.url.strip()}"
        dedup.setdefault(key, item)
    return list(dedup.values())


def classify_item(title: str, source: str) -> str:
    text = f"{title} {source}".lower()
    rules = {
        "科技": ["ai", "芯片", "开源", "hacker news", "编程", "模型", "算法", "科技"],
        "财经": ["融资", "股", "基金", "经济", "财报", "美元", "市场", "kr"],
        "国际": ["美国", "欧洲", "日本", "俄", "乌", "以色列", "国际"],
        "娱乐": ["明星", "电影", "综艺", "演唱会", "娱乐"],
        "社会": ["警方", "通报", "事故", "民生", "社会", "教育", "医疗"],
    }
    for category, keywords in rules.items():
        if any(k in text for k in keywords):
            return category
    return "其他"


def attach_categories(items: list[NewsItem]) -> list[NewsItem]:
    for item in items:
        item.category = classify_item(item.title, item.source)
    return items


def apply_user_preferences(
    items: list[NewsItem],
    preferred_topics: list[str],
    excluded_keywords: list[str],
    source_allowlist: list[str],
) -> list[NewsItem]:
    allowset = {source.lower() for source in source_allowlist}
    excluded = [keyword.lower() for keyword in excluded_keywords]
    topics = [topic.lower() for topic in preferred_topics]

    filtered: list[NewsItem] = []
    for item in items:
        text = f"{item.title} {item.summary} {item.category} {item.source}".lower()
        if allowset and item.source.lower() not in allowset:
            continue
        if any(keyword in text for keyword in excluded):
            continue

        matched = [topic for topic in preferred_topics if topic.lower() in text]
        item.matched_topics = matched
        item.relevance_score = len(matched) * 100 + (item.hot or 0) // 10000
        filtered.append(item)

    if topics:
        return sorted(filtered, key=lambda item: (item.relevance_score, item.hot or 0), reverse=True)
    return sorted(filtered, key=lambda item: (item.hot or 0), reverse=True)


def build_chinese_summary(items: list[NewsItem], errors: list[str]) -> str:
    grouped: dict[str, list[NewsItem]] = defaultdict(list)
    for item in items:
        grouped[item.category].append(item)

    lines: list[str] = []
    lines.append("今日热点摘要：")
    lines.append(f"共收集 {len(items)} 条热点，覆盖 {len({i.source for i in items})} 个来源。")

    if errors:
        lines.append("抓取异常来源：" + "；".join(errors))

    for category in ["科技", "财经", "国际", "社会", "娱乐", "其他"]:
        group = grouped.get(category, [])
        if not group:
            continue
        lines.append(f"\n[{category}] {len(group)} 条")
        for idx, item in enumerate(group[:8], start=1):
            hot = f"（热度:{item.hot}）" if item.hot is not None else ""
            matched = f"（关注:{'、'.join(item.matched_topics)}）" if item.matched_topics else ""
            lines.append(f"{idx}. {item.title}{hot}{matched} - {item.source}")

    return "\n".join(lines)


def build_html_digest(items: list[NewsItem], errors: list[str]) -> str:
    grouped: dict[str, list[NewsItem]] = defaultdict(list)
    for item in items:
        grouped[item.category].append(item)

    parts = [
        "<html><body>",
        "<h2>今日热点摘要</h2>",
        f"<p>共收集 {len(items)} 条热点，覆盖 {len({i.source for i in items})} 个来源。</p>",
    ]
    if errors:
        parts.append(f"<p><b>抓取异常来源：</b>{'；'.join(errors)}</p>")

    for category in ["科技", "财经", "国际", "社会", "娱乐", "其他"]:
        group = grouped.get(category, [])
        if not group:
            continue
        parts.append(f"<h3>{category}（{len(group)}）</h3><ol>")
        for item in group[:8]:
            hot = f"（热度:{item.hot}）" if item.hot is not None else ""
            matched = f"（关注:{'、'.join(item.matched_topics)}）" if item.matched_topics else ""
            parts.append(f"<li><a href='{item.url}'>{item.title}</a>{hot}{matched} - {item.source}</li>")
        parts.append("</ol>")

    parts.append("</body></html>")
    return "".join(parts)
