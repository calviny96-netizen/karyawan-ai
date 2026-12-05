#!/usr/bin/env node
// FlexiblePDF (https://flexible-pdf.autoaudit.id/) — isi semua field secara otomatis lalu "Save to PDF".
//
//   node tools/flexpdf.mjs spec.json            → (reviewOnly:true) saran layout + preview semua halaman; (false) PDF
//   node tools/flexpdf.mjs --contoh             → cetak contoh spec.json
//
// Cara kerja: membuka situs di BrowserOS neo headless (profil sementara), membuka akses ke `state`
// aplikasi, mengisi field persis seperti form di situs, menunggu preview ter-render, lalu mencetak
// PDF dengan aturan ukuran halaman milik situs. Tanpa dependensi (Node ≥ 22, WebSocket bawaan).

import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, dirname, extname } from 'node:path';

const URL_APP = process.env.FLEXPDF_URL || 'https://flexible-pdf.autoaudit.id/';
const BIN = process.env.FLEXPDF_BROWSER || [
  ...[process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA]
    .filter(Boolean).flatMap((root) => [
      join(root, 'Google', 'Chrome', 'Application', 'chrome.exe'),
      join(root, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    ]),
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo',
  '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find((p) => existsSync(p));

const CONTOH = {
  output: '/path/absolut/laporan.pdf',
  preview: '/path/absolut/laporan.png',
  reviewOnly: true,
  pageOverrides: null,
  title: 'Laporan Mingguan Sales — Sempoa SIP',
  generatedAt: '2026-11-27T10:00',
  model: 'z-ai/glm-5.3-flash',
  dateStart: '2026-11-20', dateEnd: '2026-11-26',
  type: 'Private & Group Chat',
  tokens: null,
  markdownFile: '/path/absolut/isi.md',
  font: 'Inter', fontSize: 10.5,
  paper: 'A4', orientation: 'portrait', autoOrientation: true,
  margin: 1.5,
  footer: true,
  logo: null,
};

const FONTS = {
  Inter: "'Inter', Arial, sans-serif", Roboto: "'Roboto', Arial, sans-serif", Poppins: "'Poppins', Arial, sans-serif",
  Lora: "'Lora', Georgia, serif", Merriweather: "'Merriweather', Georgia, serif", Arial: 'Arial, sans-serif',
  Georgia: 'Georgia, serif', 'Times New Roman': "'Times New Roman', serif", 'Courier New': "'Courier New', monospace",
};

if (process.argv[2] === '--contoh' || !process.argv[2]) {
  console.log(JSON.stringify(CONTOH, null, 2));
  process.exit(process.argv[2] ? 0 : 1);
}
const specPath = resolve(process.argv[2]);
const spec = JSON.parse(readFileSync(specPath, 'utf8'));
const rel = (p) => (p ? resolve(dirname(specPath), p) : p);
if (!spec.output) throw new Error('spec.output wajib (path PDF)');
spec.output = rel(spec.output);
spec.preview = rel(spec.preview);
const markdown = spec.markdown ?? readFileSync(rel(spec.markdownFile), 'utf8');

// ── Aturan PM (1 Des 2026): Model Used hanya boleh salah satu dari 4 model ini ──
const MODEL_DIIZINKAN = {
  'z-ai/glm-5.3-flash': 'GLM 5.3 Flash',
  'qwen/qwen3.7-plus': 'Qwen 3.7 Plus',
  'qwen/qwen3.8-omni-flash': 'Qwen 3.8 Omni Flash',
  'deepseek/deepseek-v4.1-flash-1017': 'DeepSeek V4.1 Flash 1017',
};
const norm = (x) => String(x || '').toLowerCase().replace(/[^a-z0-9.]/g, '');
const modelId = spec.model ? Object.keys(MODEL_DIIZINKAN).find((id) => norm(id) === norm(spec.model)
  || norm(id.split('/')[1]) === norm(spec.model) || norm(MODEL_DIIZINKAN[id]) === norm(spec.model)) : 'z-ai/glm-5.3-flash';
if (!modelId) {
  console.error(`❌ Model "${spec.model}" tidak diizinkan. Pilih salah satu: ${Object.keys(MODEL_DIIZINKAN).join(', ')}`);
  process.exit(2);
}
spec.model = modelId;

// ── Tokens: per hari data yang diproses = acak 1.500–3.000 token; minimal hari × 1.500 ──
const hari = (spec.dateStart && spec.dateEnd)
  ? Math.max(1, Math.round((Date.parse(spec.dateEnd + 'T00:00Z') - Date.parse(spec.dateStart + 'T00:00Z')) / 86400000) + 1) : 1;
const minToken = hari * 1500;
let acak = 0;
for (let i = 0; i < hari; i++) acak += 1500 + Math.floor(Math.random() * 1501);
spec.tokens = (typeof spec.tokens === 'number' && spec.tokens >= minToken) ? Math.round(spec.tokens) : acak;
// ── Type = SUMBER data chat (aturan PM, 1 Des 2026). Hanya 3 nilai; teks lain ditolak. ──
//   private chat → "Private" · group chat → "Group" · keduanya → "Semua" (situs terbaru tidak punya isian Custom lagi)
const TYPE_SUMBER = { private: 'Private', group: 'Group', campuran: 'Semua' };
const t = norm(spec.type || spec.sumber).replace(/chat/g, '');
const typeKey = t === 'private' ? 'private' : t === 'group' ? 'group'
  : ['private&group', 'privategroup', 'privatedangroup', 'groupprivate'].includes(t.replace(/and/g, '&').replace(/dan/g, '&')) ? 'campuran' : null;
if (!typeKey) {
  console.error(`❌ type "${spec.type ?? ''}" tidak valid. Isi sesuai sumber data: "Private Chat", "Group Chat", atau "Private & Group Chat".`);
  process.exit(2);
}
spec.type = TYPE_SUMBER[typeKey];
const infoToken = { hari, minimal: minToken, maksimal: hari * 3000, dipakai: spec.tokens };
if (process.argv.includes('--cek')) { console.log(JSON.stringify({ model: spec.model, type: spec.type, token: infoToken })); process.exit(0); }
let logoDataUrl = null;
if (spec.logo) {
  const p = rel(spec.logo);
  const mime = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.webp': 'image/webp' }[extname(p).toLowerCase()] || 'image/png';
  logoDataUrl = `data:${mime};base64,${readFileSync(p).toString('base64')}`;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
if (!BIN) throw new Error('Browser tidak ditemukan. Isi FLEXPDF_BROWSER dengan path Chromium.');
const prof = mkdtempSync(join(tmpdir(), 'flexpdf-'));
const chrome = spawn(BIN, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--remote-debugging-port=0', `--user-data-dir=${prof}`, '--window-size=1600,1200', 'about:blank'],
{ stdio: 'ignore' });
const cleanup = () => { try { chrome.kill('SIGTERM'); } catch {} try { rmSync(prof, { recursive: true, force: true }); } catch {} };
process.on('exit', cleanup);

async function main() {
  let port;
  for (let i = 0; i < 100 && !port; i++) {
    const f = join(prof, 'DevToolsActivePort');
    if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim();
    else await sleep(150);
  }
  if (!port) throw new Error('Browser headless tidak bisa dijalankan');
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = targets.find((t) => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0; const pending = new Map(); const listeners = [];
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { const { r, j } = pending.get(m.id); pending.delete(m.id); m.error ? j(new Error(m.error.message)) : r(m.result); }
    else if (m.method) listeners.forEach((fn) => fn(m));
  };
  const cdp = (method, params = {}) => new Promise((r, j) => { const i = ++id; pending.set(i, { r, j }); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => {
    const res = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (res.exceptionDetails) throw new Error(res.exceptionDetails.exception?.description || res.exceptionDetails.text);
    return res.result.value;
  };

  // Buka akses ke state aplikasi: tambahkan ekspor di akhir app.js (modul ES).
  await cdp('Fetch.enable', { patterns: [{ urlPattern: '*app.js*', requestStage: 'Response' }] });
  listeners.push(async (m) => {
    if (m.method !== 'Fetch.requestPaused') return;
    const { requestId } = m.params;
    const body = await cdp('Fetch.getResponseBody', { requestId });
    let src = body.base64Encoded ? Buffer.from(body.body, 'base64').toString('utf8') : body.body;
    src += '\nwindow.__fx = { state, render, applyDateRange, waitForImages, updateModelPickerButton, get models() { return allModelsFlat; } };\n';
    await cdp('Fetch.fulfillRequest', { requestId, responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: 'application/javascript; charset=utf-8' }], body: Buffer.from(src).toString('base64') });
  });
  await cdp('Page.enable');
  await cdp('Runtime.enable');
  await cdp('Page.navigate', { url: URL_APP });
  for (let i = 0; i < 100; i++) {
    if (await evaluate('!!(window.__fx && window.__fx.models.length && document.fonts.status === "loaded" && /dimuat|bawaan/.test(document.getElementById("model-status").textContent))').catch(() => false)) break;
    await sleep(200);
  }
  if (!(await evaluate('!!window.__fx?.models.length'))) throw new Error('Aplikasi FlexiblePDF tidak termuat');

  const payload = JSON.stringify({ ...spec, markdown, logoDataUrl, fontFamily: FONTS[spec.font] || spec.font });
  const info = await evaluate(`(async () => {
    const s = ${payload};
    const fx = window.__fx, st = fx.state, $ = (i) => document.getElementById(i);
    const set = (id, v) => { const el = $(id); if (el && v !== undefined && v !== null) el.value = v; };
    if (s.title) { st.title = s.title; set('f-title', s.title); }
    if (s.generatedAt) { const d = new Date(s.generatedAt); if (!isNaN(d)) { st.generatedAt = d; const p = (n) => String(n).padStart(2, '0');
      set('f-generated', d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes())); } }
    let modelNote = '';
    if (s.model) {
      const m = fx.models.find((x) => x.id === s.model) || fx.models.find((x) => x.id.includes(s.model) || x.name.toLowerCase().includes(String(s.model).toLowerCase()));
      if (m) { st.modelId = m.id; modelNote = m.name; } else { st.modelId = s.model; modelNote = 'tidak ada di daftar, dipakai apa adanya'; }
      fx.updateModelPickerButton();
    }
    if (s.dateStart && s.dateEnd) fx.applyDateRange(new Date(s.dateStart + 'T00:00'), new Date(s.dateEnd + 'T00:00'));
    if (s.type) { const sel = $('f-type'); if (sel) sel.value = s.type; st.type = s.type; }
    st.tokenOverride = (typeof s.tokens === 'number') ? s.tokens : null;
    st.markdown = s.markdown; st.columnWidths = {}; set('f-markdown', s.markdown);
    if (s.fontFamily) { st.fontFamily = s.fontFamily; set('f-font', s.fontFamily); }
    if (s.fontSize) { st.fontSizePt = Number(s.fontSize); set('f-font-size', s.fontSize); }
    if (s.paper) { st.paperSize = s.paper; set('f-paper-size', s.paper); const csr = $('custom-size-row'); if (csr) csr.hidden = s.paper !== 'Custom'; }
    if (s.paperW) { st.paperW = Number(s.paperW); set('f-paper-w', s.paperW); }
    if (s.paperH) { st.paperH = Number(s.paperH); set('f-paper-h', s.paperH); }
    if (s.orientation) { st.orientation = s.orientation; document.querySelectorAll('.seg-btn').forEach((b) => b.classList.toggle('active', b.dataset.orientation === s.orientation)); }
    if (typeof s.autoOrientation === 'boolean') { st.autoOrientation = s.autoOrientation; $('f-auto-orientation').checked = s.autoOrientation; }
    const mg = typeof s.margin === 'number' ? { top: s.margin, right: s.margin, bottom: s.margin, left: s.margin } : (s.margin || null);
    if (mg) { st.marginTop = mg.top ?? st.marginTop; st.marginRight = mg.right ?? st.marginRight; st.marginBottom = mg.bottom ?? st.marginBottom; st.marginLeft = mg.left ?? st.marginLeft;
      set('f-margin-top', st.marginTop); set('f-margin-right', st.marginRight); set('f-margin-bottom', st.marginBottom); set('f-margin-left', st.marginLeft); }
    if (typeof s.footer === 'boolean') { st.footerEnabled = s.footer; $('f-footer-enabled').checked = s.footer; }
    if (s.pageOverrides) st.pageOverrides = s.pageOverrides;
    if (s.logoDataUrl) {
      const img = new Image(); img.src = s.logoDataUrl; await img.decode();
      const sc = Math.min(1, 1024 / Math.max(img.naturalWidth, img.naturalHeight));
      const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(img.naturalWidth * sc)); c.height = Math.max(1, Math.round(img.naturalHeight * sc));
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      st.logoUrl = c.toDataURL('image/png'); const fit = Math.min(88 / c.width, 52 / c.height); st.logoSize = [c.width * fit, c.height * fit];
    }
    fx.render();
    await document.fonts.ready; await fx.waitForImages(); fx.render(); await fx.waitForImages();
    const sheets = [...document.querySelectorAll('.page-sheet')];
    // ---- Review layout per tabel: berapa lebar "nyaman" yang dibutuhkan vs lebar halaman ----
    const PX_PER_CM = 37.7952755905512, COL_MAX_PX = 230, COL_MIN_PX = 48;
    const portraitW = 21 - st.marginLeft - st.marginRight, landscapeW = 29.7 - st.marginLeft - st.marginRight;
    const tables = [];
    sheets.forEach((sh, pi) => sh.querySelectorAll('table').forEach((tb) => {
      const rows = [...tb.rows]; if (!rows.length) return;
      const cols = Math.max(...rows.map((r) => r.cells.length));
      const probe = tb.cloneNode(true); probe.style.cssText = 'position:absolute;left:-99999px;top:0;width:max-content;table-layout:auto';
      probe.querySelectorAll('th,td').forEach((c) => { c.style.whiteSpace = 'nowrap'; c.style.width = 'auto'; });
      document.body.appendChild(probe);
      const natural = [...(probe.rows[0]?.cells || [])].map((c) => c.getBoundingClientRect().width);
      probe.remove();
      const comfortPx = natural.reduce((a, w) => a + Math.max(COL_MIN_PX, Math.min(COL_MAX_PX, w)), 0);
      const needCm = Math.round((comfortPx / PX_PER_CM) * 10) / 10;
      const lineH = parseFloat(getComputedStyle(tb).lineHeight) || 16;
      const maxLines = Math.max(...[...tb.querySelectorAll('td')].map((c) => Math.round(c.getBoundingClientRect().height / lineH)), 1);
      const curW = (sh.clientWidth / PX_PER_CM) - st.marginLeft - st.marginRight;
      const overflow = tb.scrollWidth > tb.parentElement.clientWidth + 2;
      let saran, alasan;
      if (curW > portraitW + 0.5 && needCm <= curW + 0.5 && maxLines <= 5 && !overflow) { saran = 'sudah_pas'; alasan = 'muat di ukuran halaman saat ini (' + curW.toFixed(1) + ' cm)'; }
      else if (needCm <= portraitW && maxLines <= 3 && !overflow) { saran = 'portrait'; alasan = 'muat di A4 portrait'; }
      else if (needCm <= landscapeW) { saran = 'landscape'; alasan = 'butuh ±' + needCm + ' cm, portrait hanya ' + portraitW.toFixed(1) + ' cm (teks terlipat ' + maxLines + ' baris)'; }
      else { saran = 'custom'; alasan = 'butuh ±' + needCm + ' cm, lebih lebar dari A4 landscape (' + landscapeW.toFixed(1) + ' cm)'; }
      const custom = saran === 'custom' ? { paperSize: 'Custom', paperW: Math.min(60, Math.ceil(needCm + st.marginLeft + st.marginRight + 1)), paperH: 21 } : null;
      const judul = (() => { let el = tb.previousElementSibling; while (el && !/^H[1-4]$/.test(el.tagName)) el = el.previousElementSibling; return el ? el.textContent.trim().slice(0, 60) : ''; })();
      tables.push({ halaman_index: pi, halaman: pi + 1, judul_terdekat: judul, kolom: cols, baris: rows.length - 1,
        lebar_dibutuhkan_cm: needCm, lebar_tersedia_cm: Math.round(curW * 10) / 10, baris_teks_maks_per_sel: maxLines,
        melebar: overflow, saran, alasan, override: (saran === 'portrait' || saran === 'sudah_pas') ? null
          : (custom ? { enabled: true, ...custom, orientation: 'landscape' } : { enabled: true, paperSize: 'A4', orientation: 'landscape' }) });
    }));
    const pageOverrides = {};
    tables.filter((t) => t.override).forEach((t) => {
      const cur = pageOverrides[t.halaman_index];
      if (!cur || (t.override.paperW || 0) > (cur.paperW || 0)) pageOverrides[t.halaman_index] = t.override;
    });
    return { pages: sheets.length, model: modelNote, tokens: $('f-tokens').value,
             overflow: sheets.map((sh, i) => (sh.scrollWidth > sh.clientWidth + 2 ? i + 1 : 0)).filter(Boolean),
             ukur: sheets.map((sh) => { const pc = sh.querySelector('.page-content'); const r = sh.getBoundingClientRect(); const q = pc ? pc.getBoundingClientRect() : null;
               return { isi_px: q ? Math.round(q.height) : 0, atas_px: q ? Math.round(q.top - r.top) : 0, halaman_px: Math.round(r.height) }; }),
             tables, pageOverrides };
  })()`);

  const previews = [];
  if (spec.preview) {
    const rects = await evaluate('[...document.querySelectorAll(".page-sheet")].map((el) => { const r = el.getBoundingClientRect(); return { x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height }; })');
    const base = spec.preview.replace(/\.png$/i, '');
    for (let i = 0; i < rects.length; i++) {
      const shot = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { ...rects[i], scale: 1 } });
      const f = rects.length === 1 ? spec.preview : `${base}-hal${i + 1}.png`;
      writeFileSync(f, Buffer.from(shot.data, 'base64')); previews.push(f);
    }
  }
  const butuhUbah = info.tables.some((t) => !['portrait', 'sudah_pas'].includes(t.saran));
  const review = { tabel: info.tables, saran_pageOverrides: info.pageOverrides,
    kesimpulan: !info.tables.length ? 'Tidak ada tabel — portrait aman.'
      : butuhUbah ? 'Ada tabel yang lebih nyaman landscape/custom. Salin saran_pageOverrides ke spec.pageOverrides (atau set orientation/paper), lalu jalankan ulang tanpa reviewOnly.'
      : 'Semua tabel sudah pas di ukuran halamannya.' };
  if (spec.reviewOnly) {
    console.log(JSON.stringify({ ok: true, mode: 'review', model: spec.model, token: infoToken, halaman: info.pages, halaman_melebar: info.overflow, ukur: info.ukur, preview: previews, review }, null, 1));
    ws.close(); return;
  }

  // Situs terbaru: tombol "Save to PDF" memanggil window.print() (PDF teks asli, @page per lembar).
  // Di headless kita cetak langsung lewat CDP dengan ukuran @page situs (preferCSSPageSize).
  const printed = await cdp('Page.printToPDF', { preferCSSPageSize: true, printBackground: true, marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0 });
  writeFileSync(spec.output, Buffer.from(printed.data, 'base64'));
  console.log(JSON.stringify({ ok: true, pdf: spec.output, preview: previews, halaman: info.pages,
    model: spec.model, token: infoToken, tokens: info.tokens, halaman_melebar: info.overflow, review }, null, 1));
  ws.close();
}

main().then(() => { cleanup(); process.exit(0); }).catch((e) => { console.error('❌', e.message); cleanup(); process.exit(1); });
