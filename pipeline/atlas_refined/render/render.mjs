// Offline renderer for the Atlas pilot: serves frontend/public (as /campus) and node_modules, drives
// frontend/public/campus/atlas_pilot/render.html in headless Chromium, writes one PNG per camera.
// usage: node render.mjs <job.json>   job = {setup: {...}, cameras: [{name, position, quaternion, fx, fy, cx, cy}], out: dir}
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../");
const require = createRequire(path.join(root, "frontend/package.json"));
const { chromium } = require("playwright");
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".glb": "model/gltf-binary", ".png": "image/png", ".jpg": "image/jpeg", ".spz": "application/octet-stream", ".ktx2": "image/ktx2", ".wasm": "application/wasm" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split("?")[0]);
  let f = null;
  if (u.startsWith("/node_modules/")) f = path.join(root, "frontend", u);
  else if (u.startsWith("/campus/") || u.startsWith("/environment/")) f = path.join(root, "frontend/public", u);
  else if (u.startsWith("/data/") || u.startsWith("/experiments/")) f = path.join(root, u);
  if (!f || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": types[path.extname(f)] || "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;
const local = path.join(root, "qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe");
const browser = await chromium.launch({ ...(process.env.BOUNVERSE_CHROMIUM ? { executablePath: process.env.BOUNVERSE_CHROMIUM } : fs.existsSync(local) ? { executablePath: local } : { channel: "msedge" }), args: ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"], headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
page.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") console.error("[page]", m.text()); });
await page.goto(`http://127.0.0.1:${port}/campus/atlas_pilot/render.html${job.setup.query ? "?" + job.setup.query : ""}`);
await page.waitForFunction(() => window.ready === true);
await page.evaluate((cfg) => window.setup(cfg), job.setup);
fs.mkdirSync(job.out, { recursive: true });
// warm-up: Spark sorts and uploads splats asynchronously after load; the first frames can come out empty
if (job.cameras.length) await page.evaluate(([cam, s]) => window.renderCam(cam, s), [job.cameras[0], 120]);
for (const c of job.cameras) {
  const url = await page.evaluate(([cam, s]) => window.renderCam(cam, s), [c, job.settle || 12]);
  fs.writeFileSync(path.join(job.out, c.name + ".png"), Buffer.from(url.split(",")[1], "base64"));
}
console.log("rendered", job.cameras.length);
await browser.close(); server.close();
