# Douyin Link Transcriber

本地批量处理抖音分享链接，输出口播文本。

流程：

1. 用 `yt-dlp` 下载抖音视频
2. 用 `ffmpeg` 提取 16k 单声道 wav
3. 用本地 Whisper 转写
4. 输出 `txt` 与 `json`

## 环境

项目根目录虚拟环境：

```bash
./.venv/bin/python -V
```

安装依赖：

```bash
./.venv/bin/python -m pip install -r douyin_transcriber/requirements.txt
```

启动本地网页：

```bash
./.venv/bin/python -m douyin_transcriber.webapp
```

默认地址：

```text
http://127.0.0.1:8765
```

## 用法

单条链接：

```bash
./.venv/bin/python -m douyin_transcriber.cli \
  --url "https://v.douyin.com/xxxxxx/"
```

批量链接：

```bash
./.venv/bin/python -m douyin_transcriber.cli \
  --input /absolute/path/links.txt
```

如果下载受限，可复用本机浏览器登录态：

```bash
./.venv/bin/python -m douyin_transcriber.cli \
  --input /absolute/path/links.txt \
  --cookies-from-browser safari
```

输出目录默认是 [output](./output)。

## 输出

每条视频会生成一个子目录，包含：

- `transcript.txt`
- `script.txt`
- `result.json`
- `source.json`

默认不保留下载的视频和中间音频；调试时可加 `--keep-video --keep-audio`。

## 参数

- `--url`: 单条抖音链接，可重复传入
- `--input`: 文本文件，支持一行一条或逗号分隔
- `--model`: Whisper 模型名，默认 `base`
- `--language`: 指定语言，默认 `zh`
- `--cookies-from-browser`: 例如 `safari`、`chrome`
- `--output-dir`: 输出目录
- `--keep-video`: 保留下载后的视频
- `--keep-audio`: 保留抽出的 wav

## 注意

- 首次转写会下载 Whisper 模型，需要联网。
- 抖音下载成功率和浏览器登录态、链接状态、平台限制有关。
- `transcript.txt` 保留逐段转写结果，`script.txt` 会把分段合并成更适合直接阅读或复制的口播稿。
- 这个版本只做“口播文本提取”，不接飞书、不做大模型分析。
