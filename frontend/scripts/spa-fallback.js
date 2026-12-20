import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dist = path.resolve(__dirname, "..", "dist");
const index = path.join(dist, "index.html");

if (!fs.existsSync(index)) {
  console.error("Missing dist/index.html; run the build first.");
  process.exit(1);
}

fs.copyFileSync(index, path.join(dist, "404.html"));
console.log("SPA fallback written to dist/404.html");