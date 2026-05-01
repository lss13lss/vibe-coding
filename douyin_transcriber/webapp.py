from __future__ import annotations

import argparse
import html
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from douyin_transcriber.cli import load_urls, run_batch


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local web UI for Douyin transcription.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output-dir", type=Path, default=Path("douyin_transcriber/output"))
    return parser.parse_args()


def render_page(form: dict[str, str], result: dict[str, Any] | None = None) -> str:
    status_block = ""
    if result:
        if result["ok"]:
            items = "".join(
                f"<li><strong>{html.escape(item['title'])}</strong><br>{html.escape(item['path'])}</li>"
                for item in result["items"]
            )
            failure_items = "".join(
                f"<li><code>{html.escape(item['url'])}</code><br>{html.escape(item['reason'])}</li>"
                for item in result["failures"]
            )
            status_block = f"""
            <section class="card success">
              <h2>处理完成</h2>
              <p>成功 {result['success_count']} 条，失败 {result['failure_count']} 条。</p>
              <ul>{items or '<li>没有成功结果</li>'}</ul>
              <h3>失败信息</h3>
              <ul>{failure_items or '<li>无</li>'}</ul>
            </section>
            """
        else:
            status_block = f"""
            <section class="card error">
              <h2>处理失败</h2>
              <p>{html.escape(result['message'])}</p>
            </section>
            """

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>抖音口播提取</title>
  <style>
    :root {{
      --bg: #f5efe6;
      --panel: #fffaf3;
      --ink: #1d1b18;
      --muted: #6a6258;
      --accent: #d66b2c;
      --accent-2: #264653;
      --error: #a61e4d;
      --success: #1f7a4c;
      --line: #dbcbb8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(214,107,44,0.18), transparent 28%),
        radial-gradient(circle at bottom right, rgba(38,70,83,0.18), transparent 24%),
        var(--bg);
    }}
    .wrap {{
      max-width: 920px;
      margin: 0 auto;
      padding: 40px 20px 72px;
    }}
    .hero {{
      margin-bottom: 24px;
    }}
    .hero h1 {{
      margin: 0 0 10px;
      font-size: 40px;
      line-height: 1.05;
    }}
    .hero p {{
      margin: 0;
      color: var(--muted);
      font-size: 16px;
    }}
    .card {{
      background: rgba(255, 250, 243, 0.94);
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 22px;
      box-shadow: 0 14px 40px rgba(52, 42, 32, 0.08);
      backdrop-filter: blur(8px);
    }}
    form.card {{
      display: grid;
      gap: 16px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
    }}
    label {{
      display: grid;
      gap: 8px;
      font-size: 14px;
      font-weight: 600;
    }}
    input, textarea {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 12px 14px;
      font: inherit;
      color: var(--ink);
      background: #fff;
    }}
    textarea {{
      min-height: 180px;
      resize: vertical;
    }}
    .checks {{
      display: flex;
      gap: 18px;
      flex-wrap: wrap;
      font-size: 14px;
      color: var(--muted);
    }}
    .checks label {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 500;
    }}
    button {{
      border: 0;
      border-radius: 999px;
      padding: 14px 20px;
      font: inherit;
      font-weight: 700;
      color: #fff;
      background: linear-gradient(135deg, var(--accent), #b94f17);
      cursor: pointer;
    }}
    .hint {{
      color: var(--muted);
      font-size: 13px;
    }}
    .success h2 {{ color: var(--success); }}
    .error h2 {{ color: var(--error); }}
    ul {{
      padding-left: 20px;
      line-height: 1.5;
    }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <section class="hero">
      <h1>抖音链接直转口播文本</h1>
      <p>本地下载视频、抽取音频、Whisper 转写。页面只负责输入参数与展示成功或报错。</p>
    </section>
    <form class="card" method="post" action="/">
      <label>
        抖音链接
        <textarea name="urls" placeholder="一行一个，或直接粘贴包含多个链接的分享文案">{html.escape(form.get("urls", ""))}</textarea>
      </label>
      <div class="grid">
        <label>
          Whisper 模型
          <input name="model" value="{html.escape(form.get('model', 'base'))}" placeholder="base">
        </label>
        <label>
          语言
          <input name="language" value="{html.escape(form.get('language', 'zh'))}" placeholder="zh">
        </label>
        <label>
          浏览器 Cookie
          <input name="cookies_from_browser" value="{html.escape(form.get('cookies_from_browser', 'safari'))}" placeholder="safari / chrome">
        </label>
        <label>
          输出目录
          <input name="output_dir" value="{html.escape(form.get('output_dir', 'douyin_transcriber/output'))}">
        </label>
      </div>
      <div class="checks">
        <label><input type="checkbox" name="keep_video" {"checked" if form.get("keep_video") else ""}>保留视频</label>
        <label><input type="checkbox" name="keep_audio" {"checked" if form.get("keep_audio") else ""}>保留音频</label>
      </div>
      <button type="submit">开始处理</button>
      <div class="hint">如果下载失败，优先尝试保留默认的 <code>safari</code>，复用浏览器登录态。</div>
    </form>
    {status_block}
  </main>
</body>
</html>
"""


class AppHandler(BaseHTTPRequestHandler):
    default_form = {
        "urls": "",
        "model": "base",
        "language": "zh",
        "cookies_from_browser": "safari",
        "output_dir": "douyin_transcriber/output",
    }

    def do_GET(self) -> None:
        self.respond_html(render_page(self.default_form))

    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length).decode("utf-8")
        payload = parse_qs(raw_body)
        form = {
            "urls": payload.get("urls", [""])[0],
            "model": payload.get("model", ["base"])[0].strip() or "base",
            "language": payload.get("language", ["zh"])[0].strip() or "zh",
            "cookies_from_browser": payload.get("cookies_from_browser", [""])[0].strip(),
            "output_dir": payload.get("output_dir", ["douyin_transcriber/output"])[0].strip() or "douyin_transcriber/output",
            "keep_video": "keep_video" if "keep_video" in payload else "",
            "keep_audio": "keep_audio" if "keep_audio" in payload else "",
        }

        try:
            urls = load_urls([form["urls"]], None)
            if not urls:
                raise ValueError("没有解析到有效的抖音链接。")
            results, failures = run_batch(
                urls=urls,
                output_dir=Path(form["output_dir"]),
                model_name=form["model"],
                language=form["language"] or None,
                cookies_from_browser=form["cookies_from_browser"] or None,
                keep_video=bool(form["keep_video"]),
                keep_audio=bool(form["keep_audio"]),
            )
            page = render_page(
                form,
                {
                    "ok": True,
                    "success_count": len(results),
                    "failure_count": len(failures),
                    "items": [
                        {
                            "title": item.title or item.platform_id or item.source_url,
                            "path": item.work_dir,
                        }
                        for item in results
                    ],
                    "failures": [{"url": url, "reason": reason} for url, reason in failures],
                },
            )
        except Exception as exc:
            page = render_page(form, {"ok": False, "message": str(exc)})
        self.respond_html(page)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def respond_html(self, body: str) -> None:
        encoded = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def main() -> int:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), AppHandler)
    print(f"Open http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
