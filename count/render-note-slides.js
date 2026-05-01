const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const puppeteer = require("puppeteer-core");

const PAGE_MARKER_RE = /^\*\*【图文第\s*(\d+)\s*页：(.+?)】\*\*$/;
const IMAGE_RE = /!\[\[([^\]]+)\]\]/g;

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

function getPreset(name) {
  if (name === "xhs") {
    return {
      name: "xhs",
      pageWidth: 1080,
      pageHeight: 1350,
      viewportWidth: 1080,
      viewportHeight: 1350,
      browserHeight: 88,
      mainPaddingTop: 56,
      mainPaddingBottom: 120,
      contentPadding: "46px 58px 56px",
      coverTitleMarginTop: 42,
      imageMinHeight: 360,
    };
  }

  return {
    name: "phone",
    pageWidth: 1080,
    pageHeight: 1920,
    viewportWidth: 1080,
    viewportHeight: 1920,
    browserHeight: 94,
    mainPaddingTop: 56,
    mainPaddingBottom: 120,
    contentPadding: "54px 58px 74px",
    coverTitleMarginTop: 56,
    imageMinHeight: 560,
  };
}

function stripFrontmatter(markdown) {
  if (!markdown.startsWith("---")) {
    return markdown;
  }

  const endIndex = markdown.indexOf("\n---", 3);
  if (endIndex === -1) {
    return markdown;
  }

  return markdown.slice(endIndex + 4).replace(/^\s+/, "");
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

function normalizeInlineMarkdown(text) {
  return text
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

function tokenize(text) {
  return Array.from(
    new Set(
      (String(text).match(/[\p{Script=Han}A-Za-z0-9]{2,}/gu) || []).filter(
        (token) => token.length >= 2
      )
    )
  );
}

function resolveImagePath(notePath, imageRef) {
  const cleaned = imageRef.split("|")[0].trim();
  const noteDir = path.dirname(notePath);
  const vaultRoot = getVaultRoot(notePath);
  const candidates = [
    path.resolve(noteDir, cleaned),
    path.resolve(vaultRoot, cleaned),
    path.resolve(vaultRoot, "attachments", cleaned),
  ];

  const uniqueCandidates = Array.from(new Set(candidates));
  return uniqueCandidates.find((candidate) => fs.existsSync(candidate)) || null;
}

function splitSentences(text) {
  return normalizeInlineMarkdown(text)
    .split(/[。！？]/)
    .map((part) => part.trim())
    .filter(Boolean);
}

function splitClauses(text) {
  const base = normalizeInlineMarkdown(text).replace(/[。！？]$/g, "");
  return base
    .split(/[，；：]/)
    .map((part) => part.trim())
    .filter((part) => part.length >= 6);
}

function uniqueByNormalized(list) {
  const seen = new Set();
  const result = [];
  for (const item of list) {
    const key = normalizeInlineMarkdown(item).replace(/\s+/g, "");
    if (!key || seen.has(key)) {
      continue;
    }
    seen.add(key);
    result.push(normalizeInlineMarkdown(item));
  }
  return result;
}

function comparableText(text) {
  return normalizeInlineMarkdown(text).replace(/[，。！？；：、\s]/g, "");
}

function isNearDuplicate(a, b) {
  const left = comparableText(a);
  const right = comparableText(b);
  if (!left || !right) {
    return false;
  }
  if (left === right || left.includes(right) || right.includes(left)) {
    return true;
  }

  const leftTokens = new Set(tokenize(a));
  const rightTokens = new Set(tokenize(b));
  if (leftTokens.size === 0 || rightTokens.size === 0) {
    return false;
  }

  let overlap = 0;
  for (const token of leftTokens) {
    if (rightTokens.has(token)) {
      overlap += 1;
    }
  }
  const ratio = overlap / Math.min(leftTokens.size, rightTokens.size);
  return ratio >= 0.7;
}

function takeDistinct(items, limit, blockers = []) {
  const result = [];
  for (const item of items) {
    if (blockers.some((blocker) => isNearDuplicate(item, blocker))) {
      continue;
    }
    if (result.some((existing) => isNearDuplicate(item, existing))) {
      continue;
    }
    result.push(item);
    if (result.length >= limit) {
      break;
    }
  }
  return result;
}

function pickBest(items, scoreFn, limit) {
  return items
    .map((item, index) => ({ item, index, score: scoreFn(item, index) }))
    .sort((a, b) => b.score - a.score || a.index - b.index)
    .slice(0, limit)
    .map((entry) => entry.item);
}

function scoreTextAgainstTokens(text, tokens) {
  let score = 0;
  for (const token of tokens) {
    if (text.includes(token)) {
      score += token.length > 3 ? 3 : 2;
    }
  }
  return score;
}

function parseOralPages(lines) {
  const pages = [];
  let currentPage = null;
  let paragraphBuffer = [];

  const flushParagraph = () => {
    if (!currentPage || paragraphBuffer.length === 0) {
      paragraphBuffer = [];
      return;
    }
    const paragraph = normalizeInlineMarkdown(paragraphBuffer.join(" "));
    if (paragraph) {
      currentPage.oralParagraphs.push(paragraph);
    }
    paragraphBuffer = [];
  };

  for (const line of lines) {
    const trimmed = line.trim();
    const markerMatch = trimmed.match(PAGE_MARKER_RE);

    if (markerMatch) {
      flushParagraph();
      currentPage = {
        number: Number(markerMatch[1]),
        title: markerMatch[2].trim(),
        oralParagraphs: [],
        textParagraphs: [],
        images: [],
      };
      pages.push(currentPage);
      continue;
    }

    if (!currentPage) {
      continue;
    }

    if (!trimmed) {
      flushParagraph();
      continue;
    }

    if (trimmed.startsWith("![[") && trimmed.endsWith("]]")) {
      const imageRef = trimmed.slice(3, -2).trim();
      currentPage.images.push({ ref: imageRef });
      continue;
    }

    paragraphBuffer.push(trimmed);
  }

  flushParagraph();
  return pages;
}

function parseTextVersion(lines, notePath) {
  const paragraphs = [];
  const images = [];
  let paragraphBuffer = [];
  let pendingImages = [];

  const flushParagraph = () => {
    if (paragraphBuffer.length === 0) {
      return;
    }

    const text = normalizeInlineMarkdown(paragraphBuffer.join(" "));
    if (!text) {
      paragraphBuffer = [];
      return;
    }

    const index = paragraphs.length;
    paragraphs.push({ text, index });

    for (const image of pendingImages) {
      image.anchorParagraphIndex = index;
    }
    pendingImages = [];
    paragraphBuffer = [];
  };

  for (const line of lines) {
    const trimmed = line.trim();

    if (!trimmed) {
      flushParagraph();
      continue;
    }

    if (trimmed.startsWith("![[") && trimmed.endsWith("]]")) {
      flushParagraph();
      const imageRef = trimmed.slice(3, -2).trim();
      const resolved = resolveImagePath(notePath, imageRef);
      if (resolved) {
        const image = {
          ref: imageRef,
          path: resolved,
          anchorParagraphIndex:
            paragraphs.length > 0 ? paragraphs.length - 1 : 0,
        };
        images.push(image);
        pendingImages.push(image);
      }
      continue;
    }

    paragraphBuffer.push(trimmed);
  }

  flushParagraph();
  return { paragraphs, images };
}

function attachStructuredImages(pages, notePath) {
  for (const page of pages) {
    page.images = page.images
      .map((image) => {
        const resolved = resolveImagePath(notePath, image.ref);
        if (!resolved) {
          return null;
        }
        return {
          path: resolved,
          caption: page.title,
        };
      })
      .filter(Boolean);
  }
}

function assignTextParagraphsToPages(pages, paragraphs) {
  if (paragraphs.length === 0 || pages.length === 0) {
    return;
  }

  const pageKeywords = pages.map((page) =>
    tokenize(`${page.title} ${page.oralParagraphs.join(" ")}`)
  );

  for (const paragraph of paragraphs) {
    const normalizedPosition =
      pages.length === 1
        ? 0
        : paragraph.index / Math.max(1, paragraphs.length - 1);
    const expectedPageIndex = Math.round(normalizedPosition * (pages.length - 1));

    let bestPageIndex = expectedPageIndex;
    let bestScore = -Infinity;

    for (let i = 0; i < pages.length; i += 1) {
      const keywordScore = scoreTextAgainstTokens(paragraph.text, pageKeywords[i]);
      const distancePenalty = Math.abs(i - expectedPageIndex) * 1.5;
      const score = keywordScore - distancePenalty;
      if (score > bestScore) {
        bestScore = score;
        bestPageIndex = i;
      }
    }

    pages[bestPageIndex].textParagraphs.push(paragraph.text);
  }
}

function assignTextImagesToPages(pages, textVersion) {
  if (textVersion.images.length === 0 || pages.length === 0) {
    return;
  }

  const pageKeywords = pages.map((page) =>
    tokenize(
      `${page.title} ${page.oralParagraphs.join(" ")} ${page.textParagraphs.join(" ")}`
    )
  );

  for (const image of textVersion.images) {
    const paragraphText =
      textVersion.paragraphs[image.anchorParagraphIndex]?.text || "";
    const normalizedPosition =
      pages.length === 1
        ? 0
        : image.anchorParagraphIndex /
          Math.max(1, textVersion.paragraphs.length - 1);
    const expectedPageIndex = Math.round(normalizedPosition * (pages.length - 1));

    let bestPageIndex = expectedPageIndex;
    let bestScore = -Infinity;

    for (let i = 0; i < pages.length; i += 1) {
      const keywordScore = scoreTextAgainstTokens(paragraphText, pageKeywords[i]);
      const distancePenalty = Math.abs(i - expectedPageIndex) * 1.5;
      const score = keywordScore - distancePenalty;
      if (score > bestScore) {
        bestScore = score;
        bestPageIndex = i;
      }
    }

    const exists = pages[bestPageIndex].images.some(
      (pageImage) => pageImage.path === image.path
    );
    if (!exists) {
      pages[bestPageIndex].images.push({
        path: image.path,
        caption: pages[bestPageIndex].title,
      });
    }
  }
}

function buildPageSummary(page, pageIndex, totalPages) {
  const primarySources =
    page.textParagraphs.length > 0 ? page.textParagraphs : page.oralParagraphs;
  const fallbackSources =
    page.textParagraphs.length > 0 ? page.oralParagraphs : page.textParagraphs;
  const sourcePool = uniqueByNormalized([...primarySources, ...fallbackSources]);
  const pageTokens = tokenize(`${page.title} ${sourcePool.join(" ")}`);

  const allSentences = uniqueByNormalized(
    sourcePool.flatMap((paragraph) => splitSentences(paragraph))
  );
  const allClauses = uniqueByNormalized(
    sourcePool.flatMap((paragraph) => splitClauses(paragraph))
  );

  const highlightCandidates = allSentences.length > 0 ? allSentences : allClauses;
  const highlight =
    pickBest(
      highlightCandidates,
      (sentence) =>
        scoreTextAgainstTokens(sentence, pageTokens) +
        (sentence.length >= 18 && sentence.length <= 56 ? 4 : 0) +
        (/不是|而是|因为|所以|但|其实|真正/.test(sentence) ? 2 : 0),
      1
    )[0] || page.title;

  const bulletCandidates = uniqueByNormalized([
    ...allClauses,
    ...allSentences.filter((sentence) => sentence.length <= 34),
  ]);

  const rankedBullets = pickBest(
    bulletCandidates,
    (clause) =>
      scoreTextAgainstTokens(clause, pageTokens) +
      (clause.length >= 10 && clause.length <= 28 ? 3 : 0) +
      (/AI|未来|学习|焦虑|行动|方法|协作/.test(clause) ? 1 : 0),
    8
  );

  const bullets = takeDistinct(
    rankedBullets.filter((bullet) => bullet !== highlight),
    3,
    [highlight]
  );

  const support =
    pickBest(
      allSentences.filter((sentence) => sentence !== highlight),
      (sentence) =>
        scoreTextAgainstTokens(sentence, pageTokens) +
        (sentence.length >= 18 && sentence.length <= 46 ? 2 : 0),
      2
    )[0] || "";
  const intro =
    pickBest(
      allSentences.filter(
        (sentence) => sentence !== highlight && !isNearDuplicate(sentence, highlight)
      ),
      (sentence) =>
        scoreTextAgainstTokens(sentence, pageTokens) +
        (sentence.length >= 22 && sentence.length <= 54 ? 3 : 0),
      1
    )[0] || support || highlight;

  const cardTexts = takeDistinct(
    [
      ...bullets,
      ...allSentences.filter(
        (sentence) =>
          sentence !== highlight &&
          sentence !== intro &&
          sentence.length >= 14 &&
          sentence.length <= 38
      ),
    ],
    page.images.length > 0 ? 2 : 3,
    [highlight, intro]
  );

  const cards = cardTexts.map((text, index) => ({
    index: String(index + 1).padStart(2, "0"),
    text,
  }));

  const layout = chooseLayout(pageIndex, totalPages, page.images.length > 0, cards.length);

  return {
    ...page,
    highlight,
    intro,
    bullets,
    support,
    cards,
    layout,
  };
}

function chooseLayout(pageIndex, totalPages, hasImage, cardCount) {
  if (hasImage) {
    return "layout-image-split";
  }
  if (cardCount >= 2 && pageIndex !== totalPages - 1) {
    return "layout-stack-split";
  }
  return "layout-callout";
}

function parseNote(markdown, notePath) {
  const body = stripFrontmatter(markdown);
  const lines = body.split(/\r?\n/);
  const articleTitle =
    lines.find((line) => /^《.*》$/.test(line.trim()))?.trim() ||
    lines.find((line) => /^#\s+/.test(line.trim()))?.replace(/^#\s+/, "").trim() ||
    path.basename(notePath, ".md");

  const oralStart = lines.findIndex((line) => line.trim() === "## 口播版本：");
  const textStart = lines.findIndex((line) => line.trim() === "## 文字版本");

  if (oralStart === -1) {
    throw new Error("未找到“## 口播版本：”段落，无法按分页标记拆页。");
  }

  const oralLines = lines.slice(
    oralStart + 1,
    textStart === -1 ? undefined : textStart
  );
  const textLines = textStart === -1 ? [] : lines.slice(textStart + 1);

  const pages = parseOralPages(oralLines);
  const textVersion = parseTextVersion(textLines, notePath);
  attachStructuredImages(pages, notePath);
  assignTextParagraphsToPages(pages, textVersion.paragraphs);
  assignTextImagesToPages(pages, textVersion);

  const enrichedPages = pages.map((page, index) =>
    buildPageSummary(page, index, pages.length)
  );

  return {
    articleTitle,
    pages: enrichedPages,
    cover: buildCoverData(articleTitle, enrichedPages, textVersion),
  };
}

function buildCoverData(articleTitle, pages, textVersion) {
  const allText = uniqueByNormalized([
    ...textVersion.paragraphs.map((paragraph) => paragraph.text),
    ...pages.flatMap((page) => page.oralParagraphs),
  ]);
  const allSentences = uniqueByNormalized(allText.flatMap((text) => splitSentences(text)));
  const titleTokens = tokenize(`${articleTitle} ${pages.map((page) => page.title).join(" ")}`);

  const lead =
    pickBest(
      allSentences,
      (sentence, index) =>
        scoreTextAgainstTokens(sentence, titleTokens) +
        (index === 0 ? 3 : 0) +
        (sentence.length >= 18 && sentence.length <= 44 ? 3 : 0),
      1
    )[0] || articleTitle;

  const quote =
    pickBest(
      allSentences.filter((sentence) => sentence !== lead),
      (sentence) =>
        scoreTextAgainstTokens(sentence, titleTokens) +
        (/不是|而是|真正|重要|开始|重新/.test(sentence) ? 3 : 0) +
        (sentence.length >= 20 && sentence.length <= 58 ? 2 : 0),
      1
    )[0] || lead;

  const coverImage = textVersion.images[0]?.path || pages.find((page) => page.images[0])?.images[0]?.path || null;

  return { lead, quote, image: coverImage };
}

function resolveOutlineImage(inputPath, imageValue) {
  if (!imageValue) {
    return null;
  }
  if (path.isAbsolute(imageValue) && fs.existsSync(imageValue)) {
    return imageValue;
  }
  return resolveImagePath(inputPath, imageValue);
}

function loadOutline(outlinePath, inputPath) {
  const raw = JSON.parse(fs.readFileSync(outlinePath, "utf8"));
  const pages = (raw.pages || []).map((page) => ({
    title: page.title,
    intro: page.intro,
    highlight: page.highlight,
    cards: (page.cards || []).map((text, index) => ({
      index: String(index + 1).padStart(2, "0"),
      text: normalizeInlineMarkdown(text),
    })),
    bullets: (page.bullets || []).map((text) => normalizeInlineMarkdown(text)),
    support: page.support ? normalizeInlineMarkdown(page.support) : "",
    layout: page.layout || (page.image ? "layout-image-split" : "layout-stack-split"),
    images: page.image
      ? [
          {
            path: resolveOutlineImage(inputPath, page.image),
            caption: page.imageCaption || page.title,
          },
        ].filter((image) => image.path)
      : [],
  }));

  return {
    articleTitle: raw.articleTitle,
    cover: {
      lead: normalizeInlineMarkdown(raw.cover?.lead || raw.articleTitle),
      quote: normalizeInlineMarkdown(raw.cover?.quote || raw.cover?.lead || raw.articleTitle),
      image: resolveOutlineImage(inputPath, raw.cover?.image),
    },
    pages,
  };
}

function renderBulletList(bullets) {
  return bullets
    .map(
      (bullet) => `
        <div class="bullet-item">
          <span class="bullet-dot"></span>
          <p>${escapeHtml(bullet)}</p>
        </div>
      `
    )
    .join("\n");
}

function renderImageCard(image, large = false) {
  const imageUrl = pathToFileURL(image.path).href;
  return `
    <div class="image-card ${large ? "image-card-large" : ""}">
      <div class="image-wrap">
        <img src="${imageUrl}" alt="${escapeHtml(image.caption || "配图")}" />
      </div>
      <p class="image-caption">${escapeHtml(image.caption || "配图")}</p>
    </div>
  `;
}

function renderCardStack(cards) {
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

function renderBulletListDesktop(bullets) {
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
        <div class="header">
          <div class="brand-mark">lss在AI时代</div>
          <div class="page-no">01</div>
        </div>
        <h1 class="cover-title">${escapeHtml(articleTitle)}</h1>
        <p class="cover-lead">${escapeHtml(cover.lead)}</p>
        <div class="cover-quote">${escapeHtml(cover.quote)}</div>
        ${
          cover.image
            ? `<div class="cover-thumb"><img src="${pathToFileURL(cover.image).href}" alt="封面辅助图" /></div>`
            : ""
        }
      </div>
    </section>
  `;
}

function renderStackSplitSlide(page, displayNumber) {
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="header">
          <div class="brand-mark">lss在AI时代</div>
          <div class="page-no">${displayNumber}</div>
        </div>
        <h2 class="section-title">${escapeHtml(page.title)}</h2>
        <p class="section-intro">${escapeHtml(page.intro)}</p>
        <div class="callout">${escapeHtml(page.highlight)}</div>
        <div class="stack stack-mobile">
          ${renderCardStack(page.cards)}
        </div>
      </div>
    </section>
  `;
}

function renderImageSplitSlide(page, displayNumber) {
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="header">
          <div class="brand-mark">lss在AI时代</div>
          <div class="page-no">${displayNumber}</div>
        </div>
        <h2 class="section-title">${escapeHtml(page.title)}</h2>
        <p class="section-intro">${escapeHtml(page.intro)}</p>
        <div class="image-card image-card-large image-card-mobile">
          <div class="image-wrap">
            <img src="${pathToFileURL(page.images[0].path).href}" alt="${escapeHtml(
              page.images[0].caption || page.title
            )}" />
          </div>
          <p class="image-caption">${escapeHtml(page.highlight)}</p>
        </div>
        <div class="bullets bullets-mobile">
          ${renderBulletListDesktop(page.bullets.slice(0, 3))}
        </div>
      </div>
    </section>
  `;
}

function renderCalloutSlide(page, displayNumber) {
  return `
    <section class="slide">
      <div class="browser">
        <div class="browser-dots"><span></span><span></span><span></span></div>
        <div class="address"></div>
      </div>
      <div class="content">
        <div class="header">
          <div class="brand-mark">lss在AI时代</div>
          <div class="page-no">${displayNumber}</div>
        </div>
        <h2 class="section-title">${escapeHtml(page.title)}</h2>
        <p class="section-intro">${escapeHtml(page.intro)}</p>
        <div class="callout">${escapeHtml(page.highlight)}</div>
        <div class="stack stack-mobile" style="margin-top: 28px;">
          ${renderCardStack(page.cards.length > 0 ? page.cards : [{ index: "01", text: page.support || page.highlight }])}
        </div>
      </div>
    </section>
  `;
}

function renderPage(page, index) {
  const displayNumber = String(index + 2).padStart(2, "0");
  if (page.layout === "layout-image-split") {
    return renderImageSplitSlide(page, displayNumber);
  }
  if (page.layout === "layout-stack-split") {
    return renderStackSplitSlide(page, displayNumber);
  }
  return renderCalloutSlide(page, displayNumber);
}

function buildHtml({ articleTitle, cover, pages, preset }) {
  return `<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>${escapeHtml(articleTitle)}</title>
    <style>
      :root {
        --page-width: ${preset.pageWidth}px;
        --page-height: ${preset.pageHeight}px;
        --paper: #fffdfa;
        --ink: #111111;
        --muted: #726a60;
        --line: rgba(17, 17, 17, 0.08);
        --soft: #f5efe4;
        --soft-2: #efe7d8;
        --cover-top: #171513;
        --cover-bottom: #2a231d;
      }

      * {
        box-sizing: border-box;
      }

      body {
        margin: 0;
        color: var(--ink);
        background:
          radial-gradient(circle at top, rgba(255, 255, 255, 0.5), transparent 24%),
          linear-gradient(180deg, #d6cebf 0%, #cbc2b3 100%);
        font-family: "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC",
          "Source Han Sans SC", sans-serif;
      }

      main {
        padding: ${preset.mainPaddingTop}px 0 ${preset.mainPaddingBottom}px;
      }

      .slide {
        width: var(--page-width);
        height: var(--page-height);
        margin: 0 auto 54px;
        border-radius: 34px;
        overflow: hidden;
        background:
          linear-gradient(180deg, rgba(255, 255, 255, 0.86), rgba(255, 255, 255, 0.97)),
          var(--paper);
        box-shadow: 0 30px 90px rgba(33, 28, 23, 0.18);
        position: relative;
        border: 1px solid rgba(17, 17, 17, 0.06);
      }

      .browser {
        height: ${preset.browserHeight}px;
        padding: 24px 28px;
        display: flex;
        align-items: center;
        gap: 18px;
        border-bottom: 1px solid var(--line);
        background: rgba(255, 255, 255, 0.76);
        backdrop-filter: blur(12px);
      }

      .browser-dots {
        display: flex;
        gap: 10px;
      }

      .browser-dots span {
        width: 14px;
        height: 14px;
        border-radius: 999px;
      }

      .browser-dots span:nth-child(1) {
        background: #ff5f57;
      }

      .browser-dots span:nth-child(2) {
        background: #febc2e;
      }

      .browser-dots span:nth-child(3) {
        background: #28c840;
      }

      .address {
        flex: 1;
        min-width: 0;
        padding: 14px 18px;
        border-radius: 999px;
        border: 1px solid rgba(17, 17, 17, 0.08);
        background: rgba(245, 241, 235, 0.92);
      }

      .content {
        height: calc(100% - ${preset.browserHeight}px);
        padding: ${preset.contentPadding};
        position: relative;
        display: flex;
        flex-direction: column;
      }

      .header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 20px;
      }

      .brand-mark {
        font-size: 28px;
        line-height: 1;
        font-weight: 900;
        letter-spacing: -0.04em;
      }

      .page-no {
        font-size: 22px;
        line-height: 1;
        color: var(--muted);
      }

      .cover {
        background:
          radial-gradient(circle at top left, rgba(255, 255, 255, 0.12), transparent 28%),
          linear-gradient(145deg, var(--cover-top) 0%, var(--cover-bottom) 100%);
        color: #ffffff;
      }

      .cover .browser {
        background: rgba(18, 18, 18, 0.42);
        border-bottom-color: rgba(255, 255, 255, 0.08);
      }

      .cover .browser-dots span {
        background: rgba(255, 255, 255, 0.25);
      }

      .cover .address {
        background: rgba(255, 255, 255, 0.08);
        border-color: rgba(255, 255, 255, 0.08);
      }

      .cover .page-no {
        color: rgba(255, 255, 255, 0.72);
      }

      .cover-title {
        margin: ${preset.coverTitleMarginTop}px 0 0;
        max-width: 820px;
        font-size: 82px;
        line-height: 1.06;
        font-weight: 900;
        letter-spacing: -0.06em;
      }

      .cover-lead {
        margin: 32px 0 0;
        max-width: 860px;
        font-size: 33px;
        line-height: 1.7;
      }

      .cover-quote {
        margin-top: 28px;
        max-width: 760px;
        padding-left: 22px;
        border-left: 5px solid rgba(255, 255, 255, 0.88);
        font-size: 36px;
        line-height: 1.56;
        font-weight: 700;
      }

      .cover-thumb {
        position: absolute;
        right: 58px;
        bottom: 74px;
        width: 280px;
        height: 200px;
        border-radius: 22px;
        overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.14);
        background: rgba(255, 255, 255, 0.08);
        box-shadow: 0 14px 36px rgba(0, 0, 0, 0.18);
      }

      .cover-thumb img {
        width: 100%;
        height: 100%;
        object-fit: cover;
      }

      .section-title {
        margin: 26px 0 0;
        max-width: 820px;
        font-size: 64px;
        line-height: 1.08;
        font-weight: 900;
        letter-spacing: -0.05em;
      }

      .section-intro {
        margin-top: 22px;
        max-width: 760px;
        font-size: 30px;
        line-height: 1.68;
        color: #282828;
      }

      .stack {
        display: grid;
        gap: 18px;
      }

      .stack-mobile {
        margin-top: 28px;
      }

      .card,
      .image-card {
        border: 1px solid var(--line);
        border-radius: 28px;
        background: linear-gradient(180deg, #fbf8f2 0%, #f4ede2 100%);
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
      }

      .card {
        padding: 24px 26px;
      }

      .card .index {
        margin-bottom: 8px;
        font-size: 20px;
        color: var(--muted);
      }

      .card p {
        margin: 0;
        font-size: 29px;
        line-height: 1.62;
        color: #1f1f1f;
      }

      .bullets {
        display: grid;
        gap: 18px;
      }

      .bullets-mobile {
        margin-top: 28px;
      }

      .bullet {
        display: grid;
        grid-template-columns: 18px 1fr;
        gap: 14px;
        align-items: start;
      }

      .dot {
        width: 18px;
        height: 18px;
        border-radius: 999px;
        background: #111111;
        margin-top: 14px;
      }

      .bullet p {
        margin: 0;
        font-size: 29px;
        line-height: 1.66;
        color: #1e1e1e;
      }

      .callout {
        margin-top: 28px;
        max-width: 840px;
        padding-left: 22px;
        border-left: 5px solid #111111;
        font-size: 34px;
        line-height: 1.58;
        font-weight: 760;
      }

      .image-card {
        padding: 18px;
        display: flex;
        flex-direction: column;
        gap: 16px;
        align-self: start;
      }

      .image-card-mobile {
        margin-top: 28px;
      }

      .image-wrap {
        flex: 1;
        min-height: ${preset.imageMinHeight}px;
        border-radius: 20px;
        border: 1px solid rgba(17, 17, 17, 0.07);
        background: #ece5d8;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
      }

      .image-card-large .image-wrap {
        height: 390px;
      }

      .image-wrap img {
        max-width: 100%;
        max-height: 100%;
        object-fit: contain;
      }

      .image-caption {
        font-size: 21px;
        line-height: 1.6;
        color: var(--muted);
      }
    </style>
  </head>
  <body>
    <main>
      ${renderCover(articleTitle, cover)}
      ${pages.map((page, index) => renderPage(page, index)).join("\n")}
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

  throw new Error("未找到可用的 Chrome/Chromium，可手动修改脚本中的浏览器路径。");
}

async function exportPngs(htmlPath, outputDir, preset) {
  const browser = await puppeteer.launch({
    executablePath: findChromePath(),
    headless: "new",
    defaultViewport: {
      width: preset.viewportWidth,
      height: preset.viewportHeight,
      deviceScaleFactor: 2,
    },
    args: ["--no-first-run", "--no-default-browser-check", "--disable-gpu"],
  });

  const page = await browser.newPage();
  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "networkidle0" });

  const slides = await page.$$(".slide");
  for (let i = 0; i < slides.length; i += 1) {
    const fileName = `slide-${String(i + 1).padStart(2, "0")}.png`;
    await slides[i].screenshot({
      path: path.join(outputDir, fileName),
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
  const outlinePath = args.outline ? path.resolve(args.outline) : null;
  const preset = getPreset(args.preset || "phone");
  const outputDir = args["output-dir"]
    ? path.resolve(args["output-dir"])
    : path.resolve(__dirname, "output/首推-mobile");

  if (!fs.existsSync(inputPath)) {
    throw new Error(`输入文件不存在: ${inputPath}`);
  }

  fs.mkdirSync(outputDir, { recursive: true });

  const markdown = fs.readFileSync(inputPath, "utf8");
  const note =
    outlinePath && fs.existsSync(outlinePath)
      ? loadOutline(outlinePath, inputPath)
      : parseNote(markdown, inputPath);
  const html = buildHtml({
    articleTitle: note.articleTitle,
    cover: note.cover,
    pages: note.pages,
    preset,
  });

  const htmlPath = path.join(outputDir, "slides.html");
  fs.writeFileSync(htmlPath, html);

  const slideCount = await exportPngs(htmlPath, outputDir, preset);
  console.log(`Rendered ${slideCount} slides to ${outputDir}`);
  console.log(`HTML: ${htmlPath}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
