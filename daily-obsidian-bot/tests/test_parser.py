from donebot.parser import parse_completion_text


def test_parse_completion_text_supports_chinese_prefix() -> None:
    assert parse_completion_text("完成：写完日报") == "写完日报"


def test_parse_completion_text_supports_english_prefix() -> None:
    assert parse_completion_text("done: shipped login fix") == "shipped login fix"


def test_parse_completion_text_ignores_other_messages() -> None:
    assert parse_completion_text("今天做了日报") is None
