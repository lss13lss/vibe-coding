from donebot.feishu_bridge import parse_feishu_dm_line


def test_parse_feishu_dm_line_extracts_user_and_text() -> None:
    line = (
        "2026-04-09T23:30:21.045+08:00 [feishu] feishu[default]: "
        "Feishu[default] DM from ou_test_user: 完成：飞书联调测试"
    )

    event = parse_feishu_dm_line(line)

    assert event is not None
    assert event.user_id == "ou_test_user"
    assert event.text == "完成：飞书联调测试"
    assert event.message_id.startswith("gateway-log:")
