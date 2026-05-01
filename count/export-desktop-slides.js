const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

async function main() {
  const chromePath =
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  const htmlPath = path.resolve(__dirname, "desktop-slides.html");
  const outputDir =
    "/Users/jiawangliang/Desktop/desktop-slides-png/ai-relearning-desktop";

  fs.mkdirSync(outputDir, { recursive: true });

  const browser = await puppeteer.launch({
    executablePath: chromePath,
    headless: "new",
    defaultViewport: {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 2,
    },
    args: ["--no-first-run", "--no-default-browser-check", "--disable-gpu"],
  });

  const page = await browser.newPage();
  await page.goto(`file://${htmlPath}`, { waitUntil: "networkidle0" });

  const slides = await page.$$(".slide");
  for (let i = 0; i < slides.length; i += 1) {
    const fileName = `slide-${String(i + 1).padStart(2, "0")}.png`;
    await slides[i].screenshot({
      path: path.join(outputDir, fileName),
      type: "png",
    });
  }

  await browser.close();
  console.log(`Exported ${slides.length} slides to ${outputDir}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
