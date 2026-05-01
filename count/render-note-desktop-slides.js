const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const puppeteer = require("puppeteer-core");

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i += 1) {
    const current = argv[i];
    if (!current.startsWith("--")) {
      continue;
    }
    const key = current.slice(2);
    const next = argv[i + 1];
    if (!next || next.startsWith("--")) {
      args[key] = true;
      continue;
    }
    args[key] = next;
    i += 1;
  }
  return args;
}

function normalizeInlineMarkdown(text) {
  return String(text)
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/!\[\[([^\]]+)\]\]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getVaultRoot(notePath) {
  let current = path.dirname(notePath);
  while (current !== path.dirname(current)) {
    if (fs.existsSync(path.join(current, "attachments"))) {
      return current;
    }
    current = path.dirname(current);
  }
  return path.dirname(notePath);
}

function resolveImagePath(notePath, imageRef) {
  if (!imageRef) {
    return null;
  }
  if (path.isAbsolute(imageRef) && fs.existsSync(imageRef)) {
    return imageRef;
  }
  const cleaned = imageRef.split("|")[0].trim();
  const noteDir = path.dirname(notePath);
  const vaultRoot = getVaultRoot(notePath);
  const candidates = [
    path.resolve(noteDir, cleaned),
    path.resolve(vaultRoot, cleaned),
    path.resolve(vaultRoot, "attachments", cleaned),
  ];
  return candidates.find((candidate) => fs.existsSync(candidate)) || null;
}

function loadOutline(outlinePath, inputPath) {
  const raw = JSON.parse(fs.readFileSync(outlinePath, "utf8"));
  return {
    articleTitle: raw.articleTitle,
    cover: {
      lead: normalizeInlineMarkdown(raw.cover?.lead || raw.articleTitle),
      quote: normalizeInlineMarkdown(raw.cover?.quote || raw.cover?.lead || raw.articleTitle),
      image: resolveImagePath(inputPath, raw.cover?.image),
    },
    pages: (raw.pages || []).map((page) => ({
      title: normalizeInlineMarkdown(page.title),
      intro: normalizeInlineMarkdown(page.intro || ""),
      highlight: normalizeInlineMarkdown(page.highlight || ""),
      cards: (page.cards || []).map((text, index) => ({
        index: String(index + 1).padStart(2, "0"),
        text: normalizeInlineMarkdown(text),
      })),
      bullets: (page.bullets || []).map((text) => normalizeInlineMarkdown(text)),
      image: resolveImagePath(inputPath, page.image),
      imageCaption: normalizeInlineMarkdown(page.imageCaption || page.highlight || page.title),
      layout: page.image ? "image-split" : page.cards?.length >= 3 ? "stack-split" : "callout",
    })),
  };
}

function renderCards(cards) {
  return cards
    .map(
      (card) => `
        <div class="card">
          <div class="index">${escapeHtml(card.index)}</div>
          <p>${escapeHtml(card.text)}</p>
        </div>
      `
    )
    .join("\n");
}

function renderBullets(bullets) {
  return bullets
    .map(
      (bullet) => `
        <div class="bullet">
          <div class="dot"></div>
          <p>${escapeHtml(bullet)}</p>
        </div>
      `
    )
    .join("\n");
}

function renderCover(articleTitle, cover) {
  return `
    <section class="slide cover">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="topbar">
          <div class="brand">lss在AI时代</div>
          <div class="page-no">01</div>
        </div>
        <div class="cover-grid">
          <div>
            <h1 class="title">${escapeHtml(articleTitle)}</h1>
            <p class="subtitle">${escapeHtml(cover.lead)}</p>
            <div class="quote-box">${escapeHtml(cover.quote)}</div>
          </div>
          ${
            cover.image
              ? `<div class="cover-image-card">
                  <div class="cover-image-wrap">
                    <img src="${pathToFileURL(cover.image).href}" alt="封面辅助图" />
                  </div>
                </div>`
              : ""
          }
        </div>
      </div>
    </section>
  `;
}

function renderStackSplit(page, pageNo) {
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="topbar">
          <div class="brand">lss在AI时代</div>
          <div class="page-no">${pageNo}</div>
        </div>
        <div class="two-col">
          <div class="left-block">
            <h2 class="section-title">${escapeHtml(page.title)}</h2>
            <p class="section-intro">${escapeHtml(page.intro)}</p>
            <div class="callout">${escapeHtml(page.highlight)}</div>
          </div>
          <div class="stack">
            ${renderCards(page.cards)}
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderImageSplit(page, pageNo) {
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="topbar">
          <div class="brand">lss在AI时代</div>
          <div class="page-no">${pageNo}</div>
        </div>
        <div class="two-col">
          <div class="left-block">
            <h2 class="section-title">${escapeHtml(page.title)}</h2>
            <p class="section-intro">${escapeHtml(page.intro)}</p>
            <div class="bullets">
              ${renderBullets(page.bullets.slice(0, 3))}
            </div>
          </div>
          <div class="image-card">
            <div class="image-wrap">
              <img src="${pathToFileURL(page.image).href}" alt="${escapeHtml(page.imageCaption)}" />
            </div>
            <p class="image-caption">${escapeHtml(page.imageCaption)}</p>
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderCallout(page, pageNo) {
  const cards = page.cards.length > 0 ? page.cards : [{ index: "01", text: page.highlight }];
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="topbar">
          <div class="brand">lss在AI时代</div>
          <div class="page-no">${pageNo}</div>
        </div>
        <h2 class="section-title">${escapeHtml(page.title)}</h2>
        <p class="section-intro">${escapeHtml(page.intro)}</p>
        <div class="callout callout-wide">${escapeHtml(page.highlight)}</div>
        <div class="three-col">
          ${renderCards(cards.slice(0, 3))}
        </div>
      </div>
    </section>
  `;
}

function renderPage(page, index) {
  const pageNo = String(index + 2).padStart(2, "0");
  if (page.layout === "image-split" && page.image) {
    return renderImageSplit(page, pageNo);
  }
  if (page.layout === "stack-split") {
    return renderStackSplit(page, pageNo);
  }
  return renderCallout(page, pageNo);
}

function buildHtml(deck) {
  return `<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>${escapeHtml(deck.articleTitle)}</title>
    <style>
      :root {
        --page-width: 1920px;
        --page-height: 1080px;
        --ink: #101010;
        --muted: #77716b;
        --line: rgba(17, 17, 17, 0.08);
        --paper: #fbfaf7;
      }
      * { box-sizing: border-box; }
      body {
        margin: 0;
        background: #d8d2c8;
        color: var(--ink);
        font-family: "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif;
      }
      main { padding: 48px 0 120px; }
      .slide {
        width: var(--page-width);
        height: var(--page-height);
        margin: 0 auto 56px;
        border-radius: 36px;
        overflow: hidden;
        position: relative;
        background: var(--paper);
        box-shadow: 0 28px 90px rgba(18, 18, 18, 0.12);
        border: 1px solid rgba(17, 17, 17, 0.06);
      }
      .browser {
        height: 84px;
        padding: 22px 28px;
        display: flex;
        align-items: center;
        gap: 18px;
        border-bottom: 1px solid var(--line);
        background: rgba(255, 255, 255, 0.78);
        backdrop-filter: blur(12px);
      }
      .browser-dots { display: flex; gap: 10px; }
      .browser-dots span { width: 14px; height: 14px; border-radius: 999px; }
      .browser-dots span:nth-child(1) { background: #ff5f57; }
      .browser-dots span:nth-child(2) { background: #febc2e; }
      .browser-dots span:nth-child(3) { background: #28c840; }
      .address {
        flex: 1;
        min-width: 0;
        padding: 13px 18px;
        border-radius: 999px;
        border: 1px solid rgba(17, 17, 17, 0.08);
        background: rgba(245, 241, 235, 0.92);
      }
      .cover {
        background:
          radial-gradient(circle at top left, rgba(255,255,255,0.08), transparent 28%),
          linear-gradient(135deg, #121213 0%, #0c0c0d 50%, #1a1a1d 100%);
        color: #f8f7f3;
      }
      .cover .browser {
        background: rgba(18,18,18,0.42);
        border-bottom-color: rgba(255,255,255,0.08);
      }
      .cover .address {
        background: rgba(255,255,255,0.08);
        border-color: rgba(255,255,255,0.08);
      }
      .cover .page-no, .cover .subtitle { color: rgba(255,255,255,0.82); }
      .content {
        height: calc(100% - 84px);
        padding: 56px 82px 68px;
        display: flex;
        flex-direction: column;
      }
      .topbar {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        margin-bottom: 34px;
      }
      .brand {
        font-size: 30px;
        font-weight: 800;
        letter-spacing: -0.04em;
      }
      .page-no {
        font-size: 26px;
        font-weight: 700;
        color: var(--muted);
      }
      h1,h2,p { margin: 0; }
      .cover-grid {
        display: grid;
        grid-template-columns: 1.2fr 0.8fr;
        gap: 44px;
        flex: 1;
        align-items: start;
      }
      .title {
        font-size: 92px;
        line-height: 1.02;
        font-weight: 900;
        letter-spacing: -0.06em;
        max-width: 1040px;
      }
      .subtitle {
        margin-top: 28px;
        max-width: 980px;
        font-size: 36px;
        line-height: 1.56;
      }
      .quote-box {
        margin-top: 42px;
        max-width: 980px;
        border-left: 6px solid rgba(255,255,255,0.92);
        padding-left: 28px;
        font-size: 42px;
        line-height: 1.46;
        font-weight: 760;
      }
      .cover-image-card,
      .card,
      .image-card {
        border: 1px solid var(--line);
        border-radius: 28px;
        background: linear-gradient(180deg, #fbf8f2 0%, #f4ede2 100%);
        box-shadow: inset 0 1px 0 rgba(255,255,255,0.72);
      }
      .cover-image-card { padding: 22px; align-self: end; }
      .cover-image-wrap {
        height: 360px;
        border-radius: 22px;
        overflow: hidden;
        background: rgba(255,255,255,0.08);
      }
      .cover-image-wrap img { width: 100%; height: 100%; object-fit: cover; display: block; }
      .two-col {
        display: grid;
        grid-template-columns: 0.94fr 1.06fr;
        gap: 40px;
        flex: 1;
      }
      .left-block { display: flex; flex-direction: column; }
      .section-title {
        font-size: 76px;
        line-height: 1.05;
        font-weight: 900;
        letter-spacing: -0.05em;
        max-width: 860px;
      }
      .section-intro {
        margin-top: 22px;
        max-width: 780px;
        font-size: 29px;
        line-height: 1.7;
        color: #282828;
      }
      .callout {
        margin-top: 28px;
        padding-left: 24px;
        border-left: 6px solid #111111;
        max-width: 1040px;
        font-size: 34px;
        line-height: 1.58;
        font-weight: 760;
      }
      .callout-wide { max-width: 1180px; }
      .stack {
        display: grid;
        gap: 20px;
      }
      .three-col {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 24px;
        margin-top: 34px;
      }
      .card { padding: 28px 30px; }
      .card .index {
        font-size: 20px;
        color: var(--muted);
        margin-bottom: 8px;
      }
      .card p {
        font-size: 28px;
        line-height: 1.62;
        color: #1e1e1e;
      }
      .bullets {
        display: grid;
        gap: 22px;
        margin-top: 30px;
      }
      .bullet {
        display: grid;
        grid-template-columns: 18px 1fr;
        gap: 16px;
        align-items: start;
      }
      .dot {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        background: #111111;
        margin-top: 16px;
      }
      .bullet p {
        font-size: 30px;
        line-height: 1.68;
      }
      .image-card {
        padding: 24px;
        display: flex;
        flex-direction: column;
        gap: 18px;
      }
      .image-wrap {
        flex: 1;
        min-height: 430px;
        border-radius: 22px;
        overflow: hidden;
        background: #e9e1d5;
        border: 1px solid #ddd4c7;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .image-wrap img {
        max-width: 100%;
        max-height: 100%;
        display: block;
        object-fit: contain;
      }
      .image-caption {
        font-size: 21px;
        line-height: 1.62;
        color: #6b655f;
      }
    </style>
  </head>
  <body>
    <main>
      ${renderCover(deck.articleTitle, deck.cover)}
      ${deck.pages.map((page, index) => renderPage(page, index)).join("\n")}
    </main>
  </body>
</html>`;
}

function findChromePath() {
  const candidates = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  throw new Error("未找到可用的 Chrome/Chromium。");
}

async function exportPngs(htmlPath, outputDir) {
  const browser = await puppeteer.launch({
    executablePath: findChromePath(),
    headless: "new",
    defaultViewport: { width: 1920, height: 1080, deviceScaleFactor: 2 },
    args: ["--no-first-run", "--no-default-browser-check", "--disable-gpu"],
  });

  const page = await browser.newPage();
  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "networkidle0" });
  const slides = await page.$$(".slide");
  for (let i = 0; i < slides.length; i += 1) {
    await slides[i].screenshot({
      path: path.join(outputDir, `slide-${String(i + 1).padStart(2, "0")}.png`),
      type: "png",
    });
  }
  await browser.close();
  return slides.length;
}

async function main() {
  const args = parseArgs(process.argv);
  const inputPath = args.input
    ? path.resolve(args.input)
    : "/Users/jiawangliang/konwledge base/lss/02-主题/内容创作/首推.md";
  const outlinePath = args.outline
    ? path.resolve(args.outline)
    : path.resolve(__dirname, "outlines/首推.mobile-outline.json");
  const outputDir = args["output-dir"]
    ? path.resolve(args["output-dir"])
    : path.resolve(__dirname, "output/首推-desktop");

  if (!fs.existsSync(inputPath)) {
    throw new Error(`输入文件不存在: ${inputPath}`);
  }
  if (!fs.existsSync(outlinePath)) {
    throw new Error(`outline 不存在: ${outlinePath}`);
  }

  fs.mkdirSync(outputDir, { recursive: true });
  const deck = loadOutline(outlinePath, inputPath);
  const html = buildHtml(deck);
  const htmlPath = path.join(outputDir, "slides.html");
  fs.writeFileSync(htmlPath, html);
  const count = await exportPngs(htmlPath, outputDir);
  console.log(`Rendered ${count} slides to ${outputDir}`);
  console.log(`HTML: ${htmlPath}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
