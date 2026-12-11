/* Headless check: the overview draws all 77 province names at one font size, and a zoom
   into Isan still draws ขอนแก่น at that same uniform size. */
const http = require("http");
const fs = require("fs");
const path = require("path");
const puppeteer = require("/tmp/node_modules/puppeteer-core");

const ROOT = path.resolve(__dirname, "..");
const WEB = path.join(ROOT, "web");
const PORT = 8773;

function serve() {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".ttf": "font/ttf", ".png": "image/png" };
  return http.createServer((req, res) => {
    const url = decodeURIComponent(req.url.split("?")[0]);
    const file = path.join(WEB, url === "/" ? "index.html" : url);
    if (!file.startsWith(WEB) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      res.writeHead(404); res.end(); return;
    }
    res.writeHead(200, { "Content-Type": types[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
    fs.createReadStream(file).pipe(res);
  }).listen(PORT);
}

async function readLabels(page) {
  await page.waitForFunction(() => window.__provinceLabels && window.__provinceLabels.names && window.__provinceLabels.names.length > 0, { timeout: 30000 });
  await new Promise((r) => setTimeout(r, 800));
  return page.evaluate(() => window.__provinceLabels);
}

(async () => {
  const server = serve();
  const names = JSON.parse(fs.readFileSync(path.join(WEB, "data/world.json"), "utf8")).states.map((s) => s.name);
  const browser = await puppeteer.launch({
    executablePath: "/usr/local/bin/google-chrome",
    headless: "new",
    args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
    defaultViewport: { width: 1440, height: 900 },
  });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.evaluateOnNewDocument(() => {
    window.__drawn = [];
    const hook = (Ctor) => {
      if (!Ctor || !Ctor.prototype || Ctor.prototype.__labelHook) return;
      const orig = Ctor.prototype.fillText;
      Ctor.prototype.fillText = function (text, x, y, ...rest) {
        window.__drawn.push({ text: String(text), font: this.font });
        return orig.call(this, text, x, y, ...rest);
      };
      Ctor.prototype.__labelHook = true;
    };
    hook(CanvasRenderingContext2D);
    hook(typeof OffscreenCanvasRenderingContext2D !== "undefined" ? OffscreenCanvasRenderingContext2D : null);
  });
  await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "domcontentloaded", timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  const pxOf = (font) => {
    const m = String(font).match(/(\d+(?:\.\d+)?)px/);
    return m ? Number(m[1]) : null;
  };
  const drawnAt = (drawn, px) => [...new Set(drawn.filter((d) => names.includes(d.text) && pxOf(d.font) === px).map((d) => d.text))];
  const overview = await readLabels(page);
  const drawn = await page.evaluate(() => window.__drawn.filter((d) => d.text.length > 1));
  const overviewDrawn = drawnAt(drawn, overview.px);
  const missing = names.filter((n) => !overview.names.includes(n) || !overviewDrawn.includes(n));
  const extra = overview.names.filter((n) => !names.includes(n));

  await page.evaluate(() => { window.__drawn.length = 0; window.__provinceLabels = null; });
  await page.goto(`http://127.0.0.1:${PORT}/#at=651,547,1.8`, { waitUntil: "domcontentloaded", timeout: 60000 });
  const zoomed = await readLabels(page);
  const zoomDrawn = await page.evaluate(() => window.__drawn.filter((d) => d.text.length > 1));
  const zoomHit = drawnAt(zoomDrawn, zoomed.px);

  const report = {
    errors,
    overview: { listed: overview.names.length, unique: new Set(overview.names).size, px: overview.px, missing, extra, drawnFonts: [String(overview.px)], painted: overviewDrawn.length },
    zoom: { listed: zoomed.names.length, hasKhonKaen: zoomed.names.includes("ขอนแก่น") && zoomHit.includes("ขอนแก่น"), px: zoomed.px, drawnFonts: [String(zoomed.px)], painted: zoomHit.length },
  };
  console.log(JSON.stringify(report));
  await browser.close();
  server.close();
  const ok = !errors.length && missing.length === 0 && extra.length === 0 && overview.names.length === 77
    && new Set(overview.names).size === 77 && overviewDrawn.length === 77
    && zoomed.names.includes("ขอนแก่น") && zoomHit.includes("ขอนแก่น")
    && zoomed.names.every((n) => names.includes(n)) && zoomed.names.length > 1 && zoomed.names.length < 77;
  process.exit(ok ? 0 : 1);
})().catch((err) => { console.error(err); process.exit(1); });
