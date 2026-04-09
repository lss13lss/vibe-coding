# Daily Obsidian Bot

一个最小可用的完成事项记录器：

- 从消息里识别 `完成：xxx`
- 把完成事项写入 SQLite
- 每天零点导出昨天的 Markdown 日报
- 把日报写入 Obsidian 仓库

## 1. 安装依赖

```bash
cd /Users/jiawangliang/vibe\ coding
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -m venv .venv
./.venv/bin/python -m pip install -r ./daily-obsidian-bot/requirements.txt
```

## 2. 配置

复制配置文件：

```bash
cp .env.example .env
```

默认配置已经按你的需求填写：

```env
DATABASE_PATH=./data/completions.db
OBSIDIAN_ROOT=/Users/jiawangliang/konwledge base/lss
DAILY_NOTE_TIME=00:00
TIMEZONE=Asia/Shanghai
OPENCLAW_LOG_PATH=/Users/jiawangliang/.openclaw/logs/gateway.log
OPENCLAW_CONFIG_PATH=/Users/jiawangliang/.openclaw/openclaw.json
```

注意：
- `00:00` 表示次日零点生成前一天的日报
- `2026-04-09` 的日报会写入 `2026-04-09_date.md`

## 3. 记录一条完成事项

```bash
../.venv/bin/python main.py --env-file .env record \
  --text "完成：写完日报机器人" \
  --user-id "your-user-id" \
  --chat-id "your-chat-id" \
  --source "feishu" \
  --message-id "optional-message-id"
```

如果消息没有匹配 `完成：` / `完成:` / `done:` 前缀，会被忽略。

## 4. 手动导出昨天日报

```bash
../.venv/bin/python main.py --env-file .env export-yesterday
```

生成的 Markdown 结构如下：

```md
---
tags: [日报, 工作记录]
date: 2026-04-09
---

# 2026-04-09 日报

## 今日完成
- [09:12] 写完日报机器人

## 备注
- 自动生成于 openclaw
```

## 5. 启动定时任务

```bash
../.venv/bin/python main.py --env-file .env schedule
```

## 6. 启动飞书 watcher

```bash
../.venv/bin/python main.py --env-file .env watch-feishu-log
```

这个进程会监听 OpenClaw 的 `gateway.log`，看到飞书私聊里以 `完成：` 开头的消息时直接落库，并用飞书 API 回一条确认消息，不经过模型。

## 7. 接到 openclaw 的方式

现在不需要再让 agent 调 `record` 了。OpenClaw 只负责把飞书消息写进 `gateway.log`，watcher 会旁路处理：

- 飞书消息进入 OpenClaw
- OpenClaw 把原文写到 `gateway.log`
- watcher 识别 `完成：...`
- 程序写 SQLite
- 程序用飞书 API 回 `已记录：...`

## 8. 测试

```bash
../.venv/bin/python -m pytest -q
```
