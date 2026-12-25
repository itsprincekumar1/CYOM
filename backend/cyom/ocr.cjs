const { createWorker } = require("tesseract.js");
const { langPath } = require("@tesseract.js-data/eng");
const fs = require("node:fs");

async function main() {
  const image = fs.readFileSync(0);
  const worker = await createWorker("eng", 1, { langPath, cacheMethod: "none" });
  try {
    const { data } = await worker.recognize(image);
    process.stdout.write(JSON.stringify({ text: data.text, confidence: data.confidence }));
  } finally {
    await worker.terminate();
  }
}
main().catch(() => process.exit(1));
