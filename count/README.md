# Codex Outline -> PPT 简易版

这个版本按你选的方案 1 来做：

1. 你把 Markdown 笔记给 Codex
2. Codex 在会话里直接整理成 `outline.json`
3. 本地脚本只负责把 `outline.json` 渲染成 `.pptx`

这样不需要在脚本里配置 `OPENAI_API_KEY`。

现在这套流程已经支持在 `outline.json` 里给每页配置图片素材，脚本会把图片放进右侧视觉区域，并根据图片比例自动用 `contain` 方式适配大小。

默认模板现在偏向“最终成品页”，不再默认输出这些制作性标签：

- 不显示封面的工具标识
- 不显示 `要点`
- 不显示 `素材`
- 不显示 `可视化提示`

也就是说，模板现在默认优先生成更干净、可直接展示的页面，而不是带有设计说明感的中间产物。

## 安装

```bash
npm install
```

## Outline 结构

脚本读取一个固定结构的 JSON：

```json
{
  "deckTitle": "标题",
  "deckSubtitle": "副标题",
  "themeTone": "clean editorial",
  "slides": [
    {
      "title": "封面标题",
      "summary": "一句总结",
      "bullets": ["要点 1", "要点 2"],
      "visualHint": "视觉提示",
      "images": [
        {
          "path": "./assets/example.png",
          "caption": "图片说明，可选",
          "fit": "contain"
        }
      ]
    }
  ]
}
```

可以参考 [deck-outline.example.json](/Users/jiawangliang/vibe coding/count/deck-outline.example.json)。

## 图片字段

每页 `images` 最多支持 3 张图，常用字段如下：

```json
{
  "images": [
    {
      "path": "./assets/example.png",
      "caption": "这是一张页面截图",
      "fit": "contain"
    }
  ]
}
```

说明：

- `path`：必填。支持相对路径，默认相对于 `outline.json` 所在目录解析。
- `caption`：可选。单张图时会显示在图片下方。
- `fit`：可选。当前推荐使用 `contain`，会智能按比例缩放，避免拉伸变形。

当前排版行为：

- 1 张图：显示为右侧主图
- 2 张图：上下双图
- 3 张图：右侧三宫格
- 没有图片：把 `visualHint` 作为右侧编辑型说明块渲染，但不再显示“可视化提示”标题

## Markdown 里怎么写图片

当前脚本直接读取的是 `outline.json`，不是原始 Markdown。

如果你给我 Markdown，我可以按下面两种方式把它整理成支持图片的 outline：

1. 标准 Markdown 图片语法

```md
![课代表立正和刘嘉教授对话截图](./assets/liu-jia-talk.png)
```

2. 更稳定的显式写法

```md
图片：
- 路径：./assets/liu-jia-talk.png
- 说明：课代表立正和刘嘉教授对话截图
- 适配：contain
```

推荐做法：

- 最好明确写哪一页放哪张图
- 截图类素材默认用 `contain`
- 如果是一页 2 到 3 张图，我会按网格自动排
- 如果你不希望出现任何说明性文案，就不要把设计指令写进 `summary` 或 `visualHint`，把它们写成最终想展示给观众看的句子

也就是说，你可以直接在 Markdown 里插图；在生成前，我会把这些图片信息转成 `outline.json` 里的 `images` 字段，再运行脚本。

## 使用

先让 Codex 生成一个 outline 文件，比如 `./deck-outline.json`，然后运行：

```bash
node md-to-ppt.js --outline ./deck-outline.json
```

也可以指定输出路径：

```bash
node md-to-ppt.js \
  --outline ./deck-outline.json \
  --output ./output/deck.pptx
```

## 推荐工作流

你每次只需要做两步：

1. 把 Markdown 文件路径发给 Codex，或者让我直接读取内容
2. 让我生成 `deck-outline.json`，然后运行脚本导出 PPT

## 后续你可以怎么改

- 调整 [md-to-ppt.js](/Users/jiawangliang/vibe coding/count/md-to-ppt.js) 里的 `addCoverSlide()` 和 `addContentSlide()`，替换版式
- 在 outline 里增加图片地址、章节类型、图表类型，再扩展渲染逻辑
- 后面如果你想再自动化，也可以把“Codex 产 outline”这一步换成 API
