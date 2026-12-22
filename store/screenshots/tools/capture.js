// Snimanje raw ekrana PALLAS aplikacije za Play Store (1080x2400) preko Edge headless (playwright-core).
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { chromium } = require('playwright-core');

const PALLAS = 'C:/dev/universal-agent/builds/pallas';
const TMP = path.join(process.env.TEMP || '.', 'pallas_play_shots');
const DB = path.join(TMP, 'pallas_play.db');
const SRC = path.join(PALLAS, 'store', 'screenshots', 'src');
const LOG = path.join(TMP, 'capture_log.txt');
const PORT = 5000;
const BASE = `http://127.0.0.1:${PORT}`;

fs.mkdirSync(SRC, { recursive: true });
fs.writeFileSync(LOG, '');
const log = (...a) => fs.appendFileSync(LOG, a.join(' ') + '\n');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let DatabaseSync = null;
try { DatabaseSync = require('node:sqlite').DatabaseSync; } catch (e) { log('node:sqlite unavailable:', e.message); }
const db = DatabaseSync ? new DatabaseSync(DB, { readOnly: true }) : null;
function correctIndex(taskId) {
  if (!db) throw new Error('node:sqlite not available');
  const row = db.prepare('SELECT correct_index FROM zadaci WHERE id = ?').get(taskId);
  if (!row) throw new Error('task not found in DB: ' + taskId);
  return row.correct_index;
}

async function waitHealth() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(BASE + '/health');
      if (r.ok) return true;
    } catch (e) { /* retry */ }
    await sleep(250);
  }
  throw new Error('server did not start');
}

const S = (page, fn, arg) => page.evaluate(fn, arg);
const getState = (page) => page.evaluate(() => {
  const d = document.querySelector('[x-data]') && document.querySelector('[x-data]')._x_dataStack && document.querySelector('[x-data]')._x_dataStack[0];
  if (!d) return null;
  return { view: d.view, mode: d.mode, activeTab: d.activeTab, loading: d.loading, answered: d.answered, testActive: d.testActive, testFinished: d.testFinished,
           testIndex: d.testIndex, testRunId: d.testRunId, task: d.task ? { id: d.task.id, category: d.task.category, difficulty: d.task.difficulty } : null,
           memoryPhase: d.memoryPhase, hasResult: !!d.result, isCorrect: d.result ? d.result.is_correct : null,
           estimatedIQ: d.estimatedIQ, testScore: d.testScore, testMaxScore: d.testMaxScore };
});

async function waitReady(page, timeout = 20000) {
  await page.waitForFunction(() => {
    const el = document.querySelector('[x-data]');
    const d = el && el._x_dataStack && el._x_dataStack[0];
    if (!d) return false;
    const optBtns = [...document.querySelectorAll('button')].filter((b) => b.offsetParent && !b.disabled && b.querySelector('span') && /^[A-D]$/.test((b.querySelector('span').textContent || '').trim()));
    return !d.loading && d.task && !d.answered && d.memoryPhase !== 'study' && optBtns.length === 4;
  }, null, { timeout });
}

async function clickOption(page, index) {
  return page.evaluate((i) => {
    const btns = [...document.querySelectorAll('button')].filter((b) => b.offsetParent && !b.disabled && b.querySelector('span') && /^[A-D]$/.test((b.querySelector('span').textContent || '').trim()));
    if (btns.length !== 4) throw new Error('option buttons not found: ' + btns.length);
    btns[i].click();
    return true;
  }, index);
}

async function shot(page, name) {
  const file = path.join(SRC, name + '.png');
  await page.screenshot({ path: file, type: 'png' });
  log('shot', name, fs.statSync(file).size);
}

(async () => {
  // 1) server na kopiji baze s demo podacima
  const py = path.join(PALLAS, '.venv', 'Scripts', 'python.exe');
  const srv = spawn(py, ['api.py'], { cwd: PALLAS, env: { ...process.env, DB_PATH: DB }, stdio: 'ignore', windowsHide: true });
  log('server pid', srv.pid, 'db', DB);
  let browser;
  try {
    await waitHealth();
    log('server up');
    browser = await chromium.launch({ channel: 'msedge', headless: true });
    const context = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, locale: 'en-US' });
    const page = await context.newPage();
    page.on('dialog', async (dlg) => { log('DIALOG:', dlg.message()); await dlg.dismiss(); });
    page.on('pageerror', (e) => log('PAGEERROR:', e.message));

    // login kroz UI
    await page.goto(BASE + '/login', { waitUntil: 'networkidle' });
    await page.fill('input[type=email]', 'you@example.com');
    await page.fill('input[type=password]', 'lozinka123');
    await page.click('button[type=submit]');
    await page.waitForURL(BASE + '/', { timeout: 15000 });
    await page.waitForFunction(() => { const el = document.querySelector('[x-data]'); const d = el && el._x_dataStack && el._x_dataStack[0]; return d && d.email && d.view; }, null, { timeout: 15000 });
    await page.waitForTimeout(900);

    // 02) Dashboard (pocetni ekran)
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.activeTab = 'train'; d.mode = 'practice'; d.view = 'dashboard'; await d.refreshProgress(); document.querySelector('main').scrollTop = 0; });
    await page.waitForTimeout(700);
    await shot(page, '02-dashboard');

    // 01) IQ Test start screen (Choose your test)
    await S(page, () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.mode = 'test'; d.testActive = false; d.testFinished = false; d.testRunId = null; d.view = 'train'; d.activeTab = 'train'; document.querySelector('main').scrollTop = 0; });
    await page.waitForTimeout(600);
    await shot(page, '01-iq-test-start');

    // 03/04) Quick test kroz UI: 12 tocno, 3 netocno (indeksi 5, 10, 12) -> score 79/105, IQ 127
    const wrongAt = new Set([5, 10, 12]);
    await S(page, () => document.querySelector('[x-data]')._x_dataStack[0].startTest('quick'));
    for (let i = 0; i < 15; i++) {
      await waitReady(page);
      const st = await getState(page);
      log('q', i, st.task.category, 'L' + st.task.difficulty, 'id', st.task.id);
      if (i === 2) {
        await S(page, () => { document.querySelector('main').scrollTop = 0; });
        await page.waitForTimeout(250);
        await shot(page, '03-test-question');
      }
      const c = correctIndex(st.task.id);
      const ans = wrongAt.has(i) ? (c + 1) % 4 : c;
      await clickOption(page, ans);
      const prevId = st.task.id;
      await page.waitForFunction((pid) => {
        const d = document.querySelector('[x-data]')._x_dataStack[0];
        if (d.testFinished) return true;
        return !d.loading && !d.answered && d.task && d.task.id !== pid;
      }, prevId, { timeout: 25000 });
    }
    await page.waitForFunction(() => document.querySelector('[x-data]')._x_dataStack[0].testFinished === true, null, { timeout: 15000 });
    await page.waitForTimeout(1100);
    await S(page, () => { document.querySelector('main').scrollTop = 0; });
    const fin = await getState(page);
    log('test finished:', JSON.stringify({ iq: fin.estimatedIQ, score: fin.testScore, max: fin.testMaxScore }));
    await shot(page, '04-test-result');

    // 05) Practice + objasnjenje (matrice, bez LLM-a) + 06) AI Coach chat
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.mode = 'practice'; d.activeTab = 'train'; d.view = 'train'; d.testActive = false; d.testFinished = false; d.answered = false; d.result = null; d.category = 'matrices'; d.manualDifficulty = 4; });
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; await d.selectCategory('matrices'); });
    await waitReady(page);
    let st = await getState(page);
    log('practice task:', st.task.category, 'L' + st.task.difficulty, 'id', st.task.id);
    await clickOption(page, correctIndex(st.task.id));
    await page.waitForFunction(() => { const d = document.querySelector('[x-data]')._x_dataStack[0]; return d.answered && d.result; }, null, { timeout: 20000 });
    await page.waitForTimeout(400);
    // skrolaj da se vidi objasnjenje (The Rule + explanation + Ask PALLAS)
    await S(page, () => {
      const main = document.querySelector('main');
      const rule = [...document.querySelectorAll('span')].find((s) => s.textContent.trim() === 'The Rule:');
      if (rule) { rule.scrollIntoView({ block: 'start' }); main.scrollTop -= 60; }
    });
    await page.waitForTimeout(400);
    await shot(page, '05-practice-explained');

    await S(page, () => { document.querySelector('[x-data]')._x_dataStack[0].openChat(); });
    await page.waitForTimeout(500);
    // pravi AI odgovor (1 LLM poziv) za autentican chat screenshot; u slucaju greske vrati se na suggestions prikaz
    try {
      const chat = await S(page, async () => {
        const d = document.querySelector('[x-data]')._x_dataStack[0];
        await d.sendChat("What's the general strategy for this type of problem?");
        return d.chatMessages.map((m) => ({ role: m.role, content: (m.content || '').slice(0, 400) }));
      });
      log('chat messages:', JSON.stringify(chat));
      const last = chat[chat.length - 1];
      const looksOk = last && last.role === 'assistant' && last.content.length > 40 && !/unavailable|Connection error|Something went wrong/i.test(last.content);
      if (!looksOk) {
        log('chat fallback -> clearing messages');
        await S(page, () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.chatMessages = []; d.chatInput = ''; });
      }
    } catch (e) { log('chat error:', e.message); }
    await page.waitForTimeout(500);
    await shot(page, '06-ai-coach');
    await S(page, () => { document.querySelector('[x-data]')._x_dataStack[0].showChat = false; });

    // 07) Working memory - study phase
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.answered = false; d.result = null; d.category = 'working_memory'; document.querySelector('main').scrollTop = 0; });
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; await d.selectCategory('working_memory'); });
    await page.waitForFunction(() => { const d = document.querySelector('[x-data]')._x_dataStack[0]; return d.task && d.task.category === 'working_memory' && d.memoryPhase === 'study' && !d.loading; }, null, { timeout: 15000 });
    await page.waitForTimeout(250);
    await shot(page, '07-memory-study');
    // prekini study timer (nema potrebe cekati)
    await S(page, () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; if (d.memoryTimer) clearInterval(d.memoryTimer); });

    // 08) Progress tab
    await S(page, async () => { const d = document.querySelector('[x-data]')._x_dataStack[0]; d.activeTab = 'progress'; d.view = 'dashboard'; await d.refreshProgress(); document.querySelector('main').scrollTop = 0; });
    await page.waitForTimeout(800);
    await shot(page, '08-progress');

    log('ALL CAPTURES DONE');
  } catch (e) {
    log('FATAL:', e.stack || e.message);
  } finally {
    if (browser) await browser.close().catch(() => {});
    try { srv.kill(); } catch (e) { /* ignore */ }
  }
})();
