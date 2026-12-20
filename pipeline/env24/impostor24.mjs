// Step 24A impostor baker driver: serves the project like atlas_refined/render/render.mjs and drives
// frontend/public/campus/atlas_pilot/impostor24.html.  usage: node impostor24.mjs <job.json>
// job = {items: [{url, tile, views, elevationDeg, halfExtent, centreY, out_albedo, out_normal}]}
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../");
const require = createRequire(path.join(root, "frontend/package.json"));
const { chromium } = require("playwright");
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const types = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".glb": "model/gltf-binary", ".png": "image/png", ".jpg": "image/jpeg", ".wasm": "application/wasm" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split("?")[0]); let f = null;
  if (u.startsWith("/node_modules/")) f = path.join(root, "frontend", u);
  else if (u.startsWith("/campus/")) f = path.join(root, "frontend/public", u);
  else if (u.startsWith("/experiments/") || u.startsWith("/data/")) f = path.join(root, u);
  if (!f || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": types[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const local = path.join(root, "qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe");
const browser = await chromium.launch({ ...(fs.existsSync(local) ? { executablePath: local } : { channel: "msedge" }), args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"], headless: true });
const page = await browser.newPage({ viewport: { width: 512, height: 512 } });
page.on("console", (m) => { if (m.type() === "error") console.error("[page]", m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/campus/atlas_pilot/impostor24.html`);
await page.waitForFunction(() => window.ready === true);
for (const it of job.items) {
  const r = await page.evaluate((c) => window.bake(c), it);
  fs.writeFileSync(it.out_albedo, Buffer.from(r.albedo.split(",")[1], "base64"));
  fs.writeFileSync(it.out_normal, Buffer.from(r.normal.split(",")[1], "base64"));
  console.log("baked", path.basename(it.out_albedo));
}
await browser.close(); server.close();
