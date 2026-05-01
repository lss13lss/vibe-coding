const path = require("path");
const { spawnSync } = require("child_process");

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

function runNodeScript(scriptPath, scriptArgs) {
  const result = spawnSync(process.execPath, [scriptPath, ...scriptArgs], {
    stdio: "inherit",
  });
  if (result.status !== 0) {
    process.exit(result.status || 1);
  }
}

function main() {
  const args = parseArgs(process.argv);
  const cwd = __dirname;
  const inputPath = args.input
    ? path.resolve(args.input)
    : "/Users/jiawangliang/konwledge base/lss/02-主题/内容创作/首推.md";
  const outlinePath = args.outline
    ? path.resolve(args.outline)
    : path.resolve(cwd, "outlines/首推.mobile-outline.json");

  const phoneOutputDir = args["phone-output-dir"]
    ? path.resolve(args["phone-output-dir"])
    : path.resolve(cwd, "output/首推-mobile");
  const desktopOutputDir = args["desktop-output-dir"]
    ? path.resolve(args["desktop-output-dir"])
    : path.resolve(cwd, "output/首推-desktop");

  runNodeScript(path.resolve(cwd, "render-note-slides.js"), [
    "--input",
    inputPath,
    "--outline",
    outlinePath,
    "--preset",
    "phone",
    "--output-dir",
    phoneOutputDir,
  ]);

  runNodeScript(path.resolve(cwd, "render-note-desktop-slides.js"), [
    "--input",
    inputPath,
    "--outline",
    outlinePath,
    "--output-dir",
    desktopOutputDir,
  ]);
}

main();
