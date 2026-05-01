# News Digest Bot

一个基于 Python 的每日热点收集与邮件推送工具。

当前默认接入来源：
- 微博热搜
- 百度热搜
- Hacker News
- 36氪

核心能力：
- 多来源抓取热点
- 简单去重与规则分类
- 根据关注主题、排除关键词、来源白名单做个性化筛选
- 生成中文摘要（文本 + HTML）
- 通过 SMTP 邮件发送
- 支持每天定时执行
- 使用 SQLite 记录每次运行、抓取条目和异常来源
- 通过 `.env` 管理配置

## 1. 环境要求

- Python 3.10+
- 可访问目标新闻来源和 SMTP 服务

## 2. 安装依赖

```bash
cd news-digest-bot
python3 -m pip install -r requirements.txt
```

## 3. 配置 `.env`

复制示例文件：

```bash
cp .env.example .env
```

然后编辑 `.env`：

```env
# SMTP config
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SMTP_USE_TLS=true
SMTP_USERNAME=your_email@example.com
SMTP_PASSWORD=your_smtp_password
EMAIL_FROM=your_email@example.com
EMAIL_TO=receiver1@example.com,receiver2@example.com

# Daily send time (24h format)
SEND_TIME=08:00
TIMEZONE=Asia/Shanghai

# Product preferences
DB_PATH=data/newsbot.sqlite3
PREFERRED_TOPICS=AI,创业,科技
EXCLUDED_KEYWORDS=明星,综艺
SOURCE_ALLOWLIST=微博热搜,百度热搜,Hacker News,36氪
```

说明：
- `SMTP_USERNAME` / `SMTP_PASSWORD`：SMTP 登录凭据（通常是邮箱账号 + 授权码）
- `EMAIL_TO`：多个收件人用英文逗号分隔
- `SEND_TIME`：每天发送时间（`HH:MM`，24 小时制）
- `TIMEZONE`：时区，默认 `Asia/Shanghai`
- `DB_PATH`：SQLite 数据库路径，用于记录运行历史
- `PREFERRED_TOPICS`：关注主题，多个用英文逗号分隔；命中后会提高排序
- `EXCLUDED_KEYWORDS`：排除关键词，命中后不会进入简报
- `SOURCE_ALLOWLIST`：来源白名单，留空表示允许所有来源

## 4. 本地运行

### 4.1 单次执行（立即抓取并发送）

```bash
python3 main.py --env-file .env
```

成功后会看到类似输出：

```text
done: sent 42 items, 0 source errors
```

### 4.2 定时执行（常驻进程）

```bash
python3 main.py --env-file .env --schedule
```

该模式会启动 APScheduler，并在 `SEND_TIME` 对应时间每天执行一次。

## 5. 运行测试

```bash
python3 -m pytest -q
```

## 6. 项目结构

```text
news-digest-bot/
├── main.py
├── .env.example
├── requirements.txt
├── README.md
├── newsbot/
│   ├── app.py
│   ├── config.py
│   ├── models.py
│   ├── pipeline.py
│   ├── scheduler.py
│   ├── storage.py
│   ├── sources/
│   │   ├── base.py
│   │   ├── collector.py
│   │   ├── weibo.py
│   │   ├── baidu.py
│   │   ├── hackernews.py
│   │   └── kr36.py
│   └── notifiers/
│       ├── base.py
│       └── email_notifier.py
└── tests/
```

## 7. 如何扩展数据源

新增一个来源推荐步骤：

1. 在 `newsbot/sources/` 下新建文件（例如 `new_source.py`）
2. 继承 `BaseSource` 并实现 `fetch(self, client)`，返回 `list[NewsItem]`
3. 在 `newsbot/sources/__init__.py` 的 `default_sources()` 中注册
4. 补充对应测试（可用 `httpx.MockTransport`）

示例骨架：

```python
from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource


class NewSource(BaseSource):
    name = "新来源"

    def fetch(self, client):
        # 1) 请求数据
        # 2) 解析并转换为 NewsItem
        return [NewsItem(title="示例", url="https://example.com", source=self.name)]
```

## 8. 如何扩展发送渠道

当前通知系统在 `newsbot/notifiers/`，已抽象 `BaseNotifier`。

新增渠道步骤：

1. 新建 notifier（如 `wechat_notifier.py`）
2. 继承 `BaseNotifier` 并实现 `send(subject, text_body, html_body=None)`
3. 在 `newsbot/app.py` 中替换或并行调用
4. 增加该 notifier 的单测

## 9. 注意事项

- 各站点页面结构可能变化，解析规则需要维护。
- 36氪接口字段可能随版本调整，已做基础兼容，但仍建议定期验证。
- 邮箱服务商通常要求 SMTP 授权码，不建议使用账号登录密码。
- 若需要更稳定的生产部署，建议结合 `systemd` / `supervisord` / 容器运行。

## 10. 下一步建议

- 增加抓取重试与退避策略
- 增加本地持久化（避免跨天重复）
- 增加更强的中文摘要能力（可接 LLM）
- 增加多通知渠道（企业微信、飞书、Telegram）
