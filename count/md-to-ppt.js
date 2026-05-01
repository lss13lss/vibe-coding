const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const PptxGenJS = require("pptxgenjs");

function parseArgs(argv) {
  const options = {};

  for (let i = 0; i < argv.length; i += 1) {
    const current = argv[i];
    if (!current.startsWith("--")) {
      continue;
    }

    const key = current.slice(2);
    const next = argv[i + 1];
    if (!next || next.startsWith("--")) {
      options[key] = true;
      continue;
    }

    options[key] = next;
    i += 1;
  }

  return options;
}

function ensureOutputDir(filePath) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
}

function resolveMaybeRelativePath(inputPath, baseDir) {
  if (!inputPath) {
    return "";
  }

  if (path.isAbsolute(inputPath)) {
    return inputPath;
  }

  return path.resolve(baseDir, inputPath);
}

function tryParseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function normalizeDeck(deck) {
  const slides = Array.isArray(deck.slides) ? deck.slides : [];

  return {
    deckTitle: String(deck.deckTitle || "未命名演示"),
    deckSubtitle: String(deck.deckSubtitle || ""),
    themeTone: String(deck.themeTone || "clean editorial"),
    slides: slides
      .map((slide, index) => ({
        title: String(slide.title || `第 ${index + 1} 页`),
        summary: String(slide.summary || ""),
        bullets: Array.isArray(slide.bullets)
          ? slide.bullets.map((item) => String(item)).filter(Boolean).slice(0, 4)
          : [],
        visualHint: String(slide.visualHint || ""),
        images: Array.isArray(slide.images)
          ? slide.images
              .map((image) => ({
                path: String(image?.path || "").trim(),
                alt: String(image?.alt || ""),
                caption: String(image?.caption || ""),
                layout: String(image?.layout || "auto"),
                fit: String(image?.fit || "auto"),
              }))
              .filter((image) => image.path)
              .slice(0, 3)
          : [],
      }))
      .filter((slide) => slide.title || slide.summary || slide.bullets.length > 0)
      .slice(0, 12),
  };
}

function loadDeckFromOutline(outlinePath) {
  const raw = fs.readFileSync(outlinePath, "utf8");
  const parsed = tryParseJson(raw);

  if (!parsed) {
    throw new Error(`Outline JSON 无法解析: ${outlinePath}`);
  }

  const deck = normalizeDeck(parsed);
  if (deck.slides.length === 0) {
    throw new Error("Outline JSON 至少需要一页 slides。");
  }

  return deck;
}

function getImageDimensions(imagePath) {
  try {
    const output = execFileSync(
      "sips",
      ["-g", "pixelWidth", "-g", "pixelHeight", imagePath],
      { encoding: "utf8" }
    );
    const widthMatch = output.match(/pixelWidth:\s+(\d+)/);
    const heightMatch = output.match(/pixelHeight:\s+(\d+)/);

    if (!widthMatch || !heightMatch) {
      return null;
    }

    return {
      width: Number(widthMatch[1]),
      height: Number(heightMatch[1]),
    };
  } catch {
    return null;
  }
}

function getContainRect(box, imageSize) {
  if (!imageSize || !imageSize.width || !imageSize.height) {
    return box;
  }

  const imageRatio = imageSize.width / imageSize.height;
  const boxRatio = box.w / box.h;

  if (imageRatio > boxRatio) {
    const height = box.w / imageRatio;
    return {
      x: box.x,
      y: box.y + (box.h - height) / 2,
      w: box.w,
      h: height,
    };
  }

  const width = box.h * imageRatio;
  return {
    x: box.x + (box.w - width) / 2,
    y: box.y,
    w: width,
    h: box.h,
  };
}

function addFittedImage(slide, imagePath, box, fit = "auto") {
  const imageSize = getImageDimensions(imagePath);
  const shouldCrop = fit === "crop";

  if (shouldCrop) {
    slide.addImage({
      path: imagePath,
      x: box.x,
      y: box.y,
      w: box.w,
      h: box.h,
    });
    return;
  }

  const rect = getContainRect(box, imageSize);
  slide.addImage({
    path: imagePath,
    x: rect.x,
    y: rect.y,
    w: rect.w,
    h: rect.h,
  });
}

function addImageFrame(slide, box) {
  slide.addShape("roundRect", {
    x: box.x,
    y: box.y,
    w: box.w,
    h: box.h,
    rectRadius: 0.08,
    fill: { color: "F3EFE7" },
    line: { color: "E1DBCF", pt: 1 },
  });
}

function resolveSlideImages(slideData, outlineDir) {
  return slideData.images
    .map((image) => ({
      ...image,
      resolvedPath: resolveMaybeRelativePath(image.path, outlineDir),
    }))
    .filter((image) => fs.existsSync(image.resolvedPath));
}

function fitText(slide, text, options) {
  slide.addText(text, {
    ...options,
    fit: "shrink",
    margin: 0,
  });
}

function addCoverSlide(pptx, deck) {
  const slide = pptx.addSlide();

  slide.background = { color: "F4F1EA" };
  slide.addShape(pptx.ShapeType.rect, {
    x: 0.6,
    y: 0.55,
    w: 12.1,
    h: 6.35,
    fill: { color: "1A1A1A" },
    line: { color: "1A1A1A" },
    radius: 0.12,
  });
  fitText(slide, deck.deckTitle, {
    x: 1,
    y: 1.35,
    w: 9.2,
    h: 1.9,
    color: "FFFFFF",
    fontSize: 30,
    bold: true,
    fontFace: "Aptos Display",
  });
  fitText(slide, deck.deckSubtitle || "", {
    x: 1,
    y: 3.55,
    w: 7.8,
    h: 1.2,
    color: "D6D6D6",
    fontSize: 15,
    fontFace: "Aptos",
  });
  if (deck.slides[0]?.summary) {
    slide.addShape(pptx.ShapeType.line, {
      x: 1,
      y: 4.95,
      w: 0,
      h: 1.1,
      line: { color: "FFFFFF", pt: 1.5 },
    });
    fitText(slide, deck.slides[0].summary, {
      x: 1.2,
      y: 4.95,
      w: 8.8,
      h: 0.95,
      color: "F2F0EA",
      fontSize: 18,
      bold: true,
      fontFace: "Aptos Display",
    });
  }
}

function renderEditorialNote(slide, text) {
  addImageFrame(slide, {
    x: 7.25,
    y: 1.15,
    w: 4.8,
    h: 4.9,
  });

  fitText(slide, text || " ", {
    x: 7.55,
    y: 1.55,
    w: 4.05,
    h: 2.2,
    color: "2E2E2E",
    fontSize: 16,
    bold: true,
    fontFace: "Aptos Display",
  });
}

function renderImagePanel(slide, images) {
  const panelX = 7.25;
  const panelY = 1.15;
  const panelW = 4.8;
  const panelH = 4.9;

  addImageFrame(slide, {
    x: panelX,
    y: panelY,
    w: panelW,
    h: panelH,
  });

  if (images.length === 1) {
    const image = images[0];
    const box = { x: 7.55, y: 1.45, w: 4.2, h: 3.1 };
    addFittedImage(slide, image.resolvedPath, box, image.fit);

    if (image.caption) {
      fitText(slide, image.caption, {
        x: 7.55,
        y: 4.75,
        w: 4.0,
        h: 0.7,
        color: "666666",
        fontSize: 10.5,
        fontFace: "Aptos",
      });
    }
    return;
  }

  if (images.length === 2) {
    const boxes = [
      { x: 7.55, y: 1.45, w: 4.2, h: 1.95 },
      { x: 7.55, y: 3.68, w: 4.2, h: 1.95 },
    ];

    images.slice(0, 2).forEach((image, imageIndex) => {
      addFittedImage(slide, image.resolvedPath, boxes[imageIndex], image.fit);
    });
    return;
  }

  const boxes = [
    { x: 7.55, y: 1.45, w: 2.0, h: 1.7 },
    { x: 9.75, y: 1.45, w: 2.0, h: 1.7 },
    { x: 8.65, y: 3.38, w: 2.0, h: 1.7 },
  ];

  images.slice(0, 3).forEach((image, imageIndex) => {
    addFittedImage(slide, image.resolvedPath, boxes[imageIndex], image.fit);
  });
}

function addContentSlide(pptx, slideData, index, total, outlineDir) {
  const slide = pptx.addSlide();
  const resolvedImages = resolveSlideImages(slideData, outlineDir);

  slide.background = { color: "FCFBF8" };
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.45,
    y: 0.45,
    w: 12.43,
    h: 6.6,
    rectRadius: 0.12,
    fill: { color: "FFFFFF" },
    line: { color: "DDD6CA", pt: 1 },
  });

  slide.addText(String(index + 1).padStart(2, "0"), {
    x: 11.55,
    y: 0.8,
    w: 0.7,
    h: 0.3,
    align: "right",
    color: "8A847B",
    fontSize: 12,
    bold: true,
    fontFace: "Aptos",
  });

  fitText(slide, slideData.title, {
    x: 0.95,
    y: 0.9,
    w: 6,
    h: 0.85,
    color: "171717",
    fontSize: 24,
    bold: true,
    fontFace: "Aptos Display",
  });

  fitText(slide, slideData.summary, {
    x: 0.95,
    y: 1.9,
    w: 5.9,
    h: 1.3,
    color: "444444",
    fontSize: 14,
    fontFace: "Aptos",
  });

  slideData.bullets.forEach((bullet, bulletIndex) => {
    slide.addShape(pptx.ShapeType.ellipse, {
      x: 1,
      y: 3.63 + bulletIndex * 0.72,
      w: 0.09,
      h: 0.09,
      fill: { color: "171717" },
      line: { color: "171717", pt: 0.5 },
    });

    fitText(slide, bullet, {
      x: 1.18,
      y: 3.48 + bulletIndex * 0.72,
      w: 5.45,
      h: 0.48,
      color: "222222",
      fontSize: 13,
      fontFace: "Aptos",
    });
  });

  if (resolvedImages.length > 0) {
    renderImagePanel(slide, resolvedImages);
  } else {
    renderEditorialNote(slide, slideData.visualHint);
  }

  fitText(slide, `${index + 1} / ${total}`, {
    x: 10.6,
    y: 6.45,
    w: 1.1,
    h: 0.2,
    color: "8A847B",
    fontSize: 11,
    fontFace: "Aptos",
  });
}

async function createPpt(deck, outputPath, outlineDir) {
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.author = "Codex";
  pptx.company = "Codex";
  pptx.subject = deck.deckSubtitle || deck.deckTitle;
  pptx.title = deck.deckTitle;
  pptx.lang = "zh-CN";
  pptx.theme = {
    headFontFace: "Aptos Display",
    bodyFontFace: "Aptos",
    lang: "zh-CN",
  };

  addCoverSlide(pptx, deck);
  deck.slides.slice(1).forEach((slideData, index) => {
    addContentSlide(pptx, slideData, index + 1, deck.slides.length, outlineDir);
  });

  ensureOutputDir(outputPath);
  await pptx.writeFile({ fileName: outputPath });
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const outlineArg = args.outline || args.input || args.i;

  if (!outlineArg) {
    console.error("Usage: node md-to-ppt.js --outline <deck-outline.json> [--output <file.pptx>]");
    process.exit(1);
  }

  const outlinePath = path.resolve(process.cwd(), outlineArg);
  const outlineDir = path.dirname(outlinePath);
  const baseName = path.basename(outlinePath, path.extname(outlinePath));
  const outputPath = path.resolve(process.cwd(), args.output || args.o || `output/${baseName}.pptx`);
  const deck = loadDeckFromOutline(outlinePath);

  await createPpt(deck, outputPath, outlineDir);

  console.log(`Outline: ${outlinePath}`);
  console.log(`PPT: ${outputPath}`);
  console.log("Mode: Codex outline render");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
