// Sastavi finalne Play Store screenshotove (1080x2400) s natpisima od raw snimki.
const fs = require('fs');
const path = require('path');
const http = require('http');
const { chromium } = require('playwright-core');

const PALLAS = 'C:/dev/universal-agent/builds/pallas';
const SHOTS = path.join(PALLAS, 'store', 'screenshots');
const SRC = path.join(SHOTS, 'src');
const BUILD = path.join(SHOTS, 'build');
const PORT = 5075;
const LOG = path.join(process.env.TEMP || '.', 'pallas_play_shots', 'compose_log.txt');
fs.writeFileSync(LOG, '');
const log = (...a) => fs.appendFileSync(LOG, a.join(' ') + '\n');

const SLIDES = [
  { key: '01-iq-test-start', h: 'Discover your IQ in 15 minutes', s: 'Quick 15-min or Full 30-min adaptive test' },
  { key: '02-dashboard', h: '5 skills. One adaptive trainer.', s: 'Sequences · Analogies · Matrices · Memory · Speed' },
  { key: '03-test-question', h: 'Questions that adapt to you', s: 'Difficulty rises when you answer right — and drops after a mistake' },
  { key: '04-test-result', h: 'Get your estimated IQ', s: 'Score, history and a full review of every question' },
  { key: '05-practice-explained', h: 'Every answer, explained', s: 'The rule behind the solution — not just right or wrong' },
  { key: '06-ai-coach', h: 'Ask the AI Coach why', s: 'Step-by-step help whenever you are stuck' },
  { key: '07-memory-study', h: 'Train memory and speed', s: 'Working memory, processing speed and more' },
  { key: '08-progress', h: 'Track every level, 1 to 10', s: 'Accuracy, practice days and your personal best' },
];

const esc = (t) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function html({ key, h, s }) {
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>${esc(h)}</title>
<style>
  @font-face { font-family:'Nunito'; font-weight:400 800; font-display:block; src:url('../../../static/vendor/fonts/nunito-latin-ext.woff2') format('woff2'); }
  @font-face { font-family:'Nunito'; font-weight:400 800; font-display:block; src:url('../../../static/vendor/fonts/nunito-latin.woff2') format('woff2'); }
  * { margin:0; padding:0; box-sizing:border-box; }
  html, body { width:1080px; height:2400px; overflow:hidden; }
  body { font-family:'Nunito',sans-serif; color:#fff; background:linear-gradient(160deg,#ec4899 0%,#f43f5e 100%); position:relative; }
  .blob1 { position:absolute; width:760px; height:760px; border-radius:50%; right:-300px; top:-280px; background:rgba(255,255,255,.09); }
  .blob2 { position:absolute; width:520px; height:520px; border-radius:50%; left:-260px; top:1180px; background:rgba(255,255,255,.07); }
  .dots { position:absolute; inset:0; background-image:radial-gradient(rgba(255,255,255,.15) 2px, transparent 2px); background-size:34px 34px; opacity:.55;
          -webkit-mask-image:linear-gradient(180deg, rgba(0,0,0,.9) 0%, transparent 42%); mask-image:linear-gradient(180deg, rgba(0,0,0,.9) 0%, transparent 42%); }
  .wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; padding:74px 50px 0; }
  .brand { display:flex; align-items:center; gap:13px; font-size:24px; font-weight:800; letter-spacing:3px; text-transform:uppercase; opacity:.88; }
  .brand i { width:12px; height:12px; border-radius:50%; background:#fff; display:inline-block; }
  h1 { margin-top:26px; font-size:84px; font-weight:800; line-height:1.05; letter-spacing:-.5px; text-align:center; max-width:960px; text-shadow:0 4px 0 rgba(190,24,93,.22); }
  .sub { margin-top:20px; font-size:35px; font-weight:700; line-height:1.25; text-align:center; color:#ffe4ef; max-width:930px; }
  .phone { margin-top:46px; width:800px; background:#fff; border-radius:78px; padding:14px; box-shadow:0 36px 64px rgba(110,10,48,.45); }
  .screen { width:772px; height:1716px; border-radius:64px; overflow:hidden; background:#f7f8fa; }
  .screen img { display:block; width:772px; height:1716px; }
  .foot { position:absolute; bottom:42px; left:0; right:0; text-align:center; font-size:26px; font-weight:800; letter-spacing:1.6px; text-transform:uppercase; opacity:.8; }
</style></head>
<body>
  <div class="dots"></div><div class="blob1"></div><div class="blob2"></div>
  <div class="wrap">
    <div class="brand"><i></i>PALLAS · Cognitive trainer</div>
    <h1>${esc(h)}</h1>
    <div class="sub">${esc(s)}</div>
    <div class="phone"><div class="screen"><img src="../src/${key}.png" alt=""></div></div>
  </div>
  <div class="foot">pallas · iq test &amp; adaptive brain training</div>
</body></html>`;
}

const MIME = { '.html': 'text/html; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.css': 'text/css', '.js': 'text/javascript' };
const server = http.createServer((req, res) => {
  try {
    const u = decodeURIComponent(req.url.split('?')[0]);
    const ROOT = path.resolve(PALLAS);
    const fp = path.resolve(ROOT, '.' + u);
    if (!fp.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
    if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(fp).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(fp).pipe(res);
  } catch (e) { res.writeHead(500); res.end(String(e)); }
});

(async () => {
  fs.mkdirSync(BUILD, { recursive: true });
  for (const sl of SLIDES) fs.writeFileSync(path.join(BUILD, sl.key + '.html'), html(sl), 'utf8');
  await new Promise((r) => server.listen(PORT, '127.0.0.1', r));
  let browser;
  try {
    browser = await chromium.launch({ channel: 'msedge', headless: true });
    const ctx = await browser.newContext({ viewport: { width: 1080, height: 2400 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    for (const sl of SLIDES) {
      await page.goto(`http://127.0.0.1:${PORT}/store/screenshots/build/${sl.key}.html`, { waitUntil: 'networkidle' });
      await page.evaluate(() => document.fonts.ready);
      const imgOk = await page.evaluate(() => { const i = document.querySelector('.screen img'); return i.complete && i.naturalWidth > 0; });
      await page.waitForTimeout(150);
      const out = path.join(SHOTS, sl.key + '.jpg');
      await page.screenshot({ path: out, type: 'jpeg', quality: 92 });
      log('composed', sl.key, 'imgOk=' + imgOk, fs.statSync(out).size);
    }
    log('ALL COMPOSED');
  } catch (e) {
    log('FATAL:', e.stack || e.message);
  } finally {
    if (browser) await browser.close().catch(() => {});
    server.close();
  }
})();
