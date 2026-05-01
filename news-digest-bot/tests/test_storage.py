import sqlite3

from newsbot.models import NewsItem
from newsbot.storage import DigestStore


def test_record_run_persists_items_and_errors(tmp_path):
    db_path = tmp_path / "newsbot.sqlite3"
    store = DigestStore(str(db_path))
    items = [
        NewsItem(
            title="AI 新模型发布",
            url="https://example.com/a",
            source="Hacker News",
            hot=100,
            category="科技",
            relevance_score=101,
            matched_topics=["AI"],
        )
    ]

    run_id = store.record_run(items, ["百度热搜: timeout"], status="sent")

    with sqlite3.connect(db_path) as conn:
        run = conn.execute("SELECT status, item_count, error_count FROM runs WHERE id = ?", (run_id,)).fetchone()
        item = conn.execute("SELECT title, matched_topics FROM news_items WHERE run_id = ?", (run_id,)).fetchone()
        error = conn.execute("SELECT message FROM source_errors WHERE run_id = ?", (run_id,)).fetchone()

    assert run == ("sent", 1, 1)
    assert item == ("AI 新模型发布", "AI")
    assert error == ("百度热搜: timeout",)
