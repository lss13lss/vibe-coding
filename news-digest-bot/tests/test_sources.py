from newsbot.sources.baidu import BaiduSource
from newsbot.sources.collector import SourceCollector
from newsbot.sources.hackernews import HackerNewsSource
from newsbot.sources.kr36 import Kr36Source
from newsbot.sources.weibo import WeiboSource


WEIBO_HTML = """
<div id='pl_top_realtimehot'>
  <table><tbody>
    <tr><td class='td-02'><a href='/weibo?q=1'>测试话题1</a><span>12345</span></td></tr>
    <tr><td class='td-02'><a href='/weibo?q=2'>测试话题2</a></td></tr>
  </tbody></table>
</div>
"""

BAIDU_HTML = """
<div>
  <a class='title_dIF3B' href='/board/123'>百度话题A</a>
  <a class='title_dIF3B' href='/board/123'>百度话题A</a>
  <a class='title_dIF3B' href='https://top.baidu.com/board/234'>百度话题B</a>
</div>
"""

KR36_JSON = {
    "data": {
        "itemList": [
            {"itemId": "123456", "templateMaterial": {"widgetTitle": "36氪快讯A"}},
            {"id": "999", "title": "36氪快讯B"},
        ]
    }
}

HN_JSON = {
    "hits": [
        {"title": "HN A", "url": "https://example.com/a", "points": 100},
        {"story_title": "HN B", "story_url": "https://example.com/b", "points": 10},
    ]
}


def test_weibo_parse_html():
    source = WeiboSource()
    items = source.parse_html(WEIBO_HTML)
    assert len(items) == 2
    assert items[0].title == "测试话题1"
    assert items[0].hot == 12345


def test_baidu_parse_html():
    source = BaiduSource()
    items = source.parse_html(BAIDU_HTML)
    assert len(items) == 2
    assert items[0].title == "百度话题A"


def test_kr36_parse_json():
    source = Kr36Source()
    items = source.parse_json(KR36_JSON)
    assert len(items) == 2
    assert items[0].title == "36氪快讯A"


def test_hn_fetch_from_mock_transport():
    import httpx

    def handler(request):
        return httpx.Response(200, json=HN_JSON)

    transport = httpx.MockTransport(handler)
    source = HackerNewsSource()
    with httpx.Client(transport=transport) as client:
        items = source.fetch(client)
    assert len(items) == 2
    assert items[0].hot == 100


def test_collector_collects_and_records_errors():
    import httpx

    class OkSource:
        name = "ok"

        def fetch(self, client: httpx.Client):
            from newsbot.models import NewsItem

            return [NewsItem(title="ok", url="https://example.com", source="ok")]

    class FailSource:
        name = "fail"

        def fetch(self, client: httpx.Client):
            raise RuntimeError("boom")

    collector = SourceCollector([OkSource(), FailSource()])
    result = collector.run()
    assert len(result.items) == 1
    assert len(result.errors) == 1
    assert "boom" in result.errors[0]
