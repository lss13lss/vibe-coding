from newsbot.sources.baidu import BaiduSource
from newsbot.sources.hackernews import HackerNewsSource
from newsbot.sources.kr36 import Kr36Source
from newsbot.sources.weibo import WeiboSource


def default_sources():
    return [WeiboSource(), BaiduSource(), HackerNewsSource(), Kr36Source()]
