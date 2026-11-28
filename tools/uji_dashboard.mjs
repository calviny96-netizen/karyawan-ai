#!/usr/bin/env node
// Uji render dashboard HTML satu file di browser headless (BrowserOS neo), waktu nyata.
//
//   node tools/uji_dashboard.mjs <file.html> [--payload data.json] [--demo] [--lebar 1360] [--tunggu 5000]
//                                [--screenshot out.png] [--mobile]
//
// --payload  : suntik window.__CRM_PAGE_DATA__ (seperti CRM Page AutoAudit) sebelum skrip halaman jalan,
//              lalu kirim event "crm-page-data".
// --demo     : buka dengan #demo (data contoh starter).
// --mobile   : lebar 390px (cek tampilan HP).
// Keluaran JSON: ok, error_console[], request_gagal[], panggilan_api_terlarang[], teks_awal, elemen{...}, screenshot.
// ok=false bila ada error console/JS, request gagal, atau fetch/XHR ke luar (selain CDN aset).
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const BIN = process.env.FLEXPDF_BROWSER || ['/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo',
  '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find((p) => existsSync(p))
  || '/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo';
const args = process.argv.slice(2);
if (!args[0] || args[0].startsWith('--')) { console.error('pakai: node tools/uji_dashboard.mjs file.html [opsi]'); process.exit(1); }
const opt = (k, d) => { const i = args.indexOf(k); return i > -1 ? args[i + 1] : d; };
const file = resolve(args[0]);
const mobile = args.includes('--mobile');
const lebar = Number(opt('--lebar', mobile ? 390 : 1360));
const tunggu = Number(opt('--tunggu', 5000));
const shot = resolve(opt('--screenshot', file.replace(/\.html?$/i, '') + (mobile ? '-mobile' : '') + '.png'));
const payloadFile = opt('--payload');
const payload = payloadFile ? readFileSync(resolve(payloadFile), 'utf8') : null;
const url = 'file://' + file + (args.includes('--demo') ? '#demo' : '');
const ASET = /^(https:\/\/(esm\.sh|cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|fonts\.(googleapis|gstatic)\.com|cdn\.tailwindcss\.com)\/|data:|file:|blob:)/;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const prof = mkdtempSync(join(tmpdir(), 'ujidash-'));
const chrome = spawn(BIN, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--remote-debugging-port=0', `--user-data-dir=${prof}`, `--window-size=${lebar},1000`, 'about:blank'], { stdio: 'ignore' });
const cleanup = () => { try { chrome.kill('SIGTERM'); } catch {} try { rmSync(prof, { recursive: true, force: true }); } catch {} };
process.on('exit', cleanup);

let port;
for (let i = 0; i < 100 && !port; i++) {
  const f = join(prof, 'DevToolsActivePort');
  if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim(); else await sleep(150);
}
if (!port) throw new Error('Browser headless tidak bisa dijalankan');
const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let seq = 0; const pend = new Map(); const errors = []; const gagal = []; const terlarang = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); return; }
  if (m.method === 'Runtime.exceptionThrown') errors.push((m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text).slice(0, 400));
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value ?? a.description).join(' ').slice(0, 400));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errors.push(m.params.entry.text.slice(0, 400));
  if (m.method === 'Network.loadingFailed' && !m.params.canceled) gagal.push(m.params.errorText + ' ' + (m.params.requestId || ''));
  if (m.method === 'Network.requestWillBeSent') {
    const { url: u } = m.params.request; const t = m.params.type;
    if ((t === 'Fetch' || t === 'XHR' || t === 'WebSocket') && !ASET.test(u)) terlarang.push(u);
  }
});
const cdp = (method, params = {}) => new Promise((r) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
await cdp('Runtime.enable'); await cdp('Log.enable'); await cdp('Network.enable'); await cdp('Page.enable');
await cdp('Emulation.setDeviceMetricsOverride', { width: lebar, height: 1000, deviceScaleFactor: 1, mobile });
if (payload) await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `window.__CRM_PAGE_DATA__ = ${payload};` });
await cdp('Page.navigate', { url });
await sleep(tunggu);
if (payload) await cdp('Runtime.evaluate', { expression: `window.dispatchEvent(new CustomEvent("crm-page-data", { detail: window.__CRM_PAGE_DATA__ }))` });
await sleep(800);
const ev = await cdp('Runtime.evaluate', { returnByValue: true, expression: `(() => {
  const q = (s) => document.querySelectorAll(s).length;
  return { teks_awal: document.body.innerText.slice(0, 400),
    lebar_konten: document.documentElement.scrollWidth, lebar_layar: innerWidth,
    font: getComputedStyle(document.body).fontFamily.split(',')[0],
    tailwind: !document.querySelector('style[type="text/tailwindcss"]') ? 'tidak dipakai'
      : ([...document.querySelectorAll('style:not([type])')].some((s) => /tailwindcss v4/.test(s.textContent)) ? 'aktif' : 'GAGAL kompilasi'),
    elemen: { svg_chart: q('svg.recharts-surface'), garis: [...document.querySelectorAll('.recharts-line-curve')].filter(p => (p.getAttribute('d')||'').length > 20).length,
      batang: q('.recharts-bar-rectangle path, .recharts-rectangle'), baris_tabel: q('tbody tr'), ikon_svg: q('svg.lucide'), tombol: q('button') } };
})()` });
const r = ev.result.result.value;
// DOM hasil render (teks yang benar-benar tampil) → untuk cek bahasa: python3 tools/cek_bahasa.py <file>.dom.html
const dom = await cdp('Runtime.evaluate', { returnByValue: true, expression: 'document.body.outerHTML' });
const domFile = shot.replace(/\.png$/i, '') + '.dom.html';
writeFileSync(domFile, '<!doctype html><html><body>' + (dom.result.result.value || '').replace(/^<body[^>]*>|<\/body>$/g, '') + '</body></html>');
const tinggi = await cdp('Runtime.evaluate', { returnByValue: true, expression: 'document.documentElement.scrollHeight' });
await cdp('Emulation.setDeviceMetricsOverride', { width: lebar, height: Math.min(6000, tinggi.result.result.value), deviceScaleFactor: 1, mobile });
await sleep(300);
const png = await cdp('Page.captureScreenshot', { format: 'png' });
writeFileSync(shot, Buffer.from(png.result.data, 'base64'));
const out = { ok: !errors.length && !gagal.length && !terlarang.length && r.lebar_konten <= r.lebar_layar + 1 && r.tailwind !== 'GAGAL kompilasi',
  error_console: errors, request_gagal: gagal, panggilan_api_terlarang: [...new Set(terlarang)],
  scroll_horizontal: r.lebar_konten > r.lebar_layar + 1, font: r.font, tailwind: r.tailwind, elemen: r.elemen, teks_awal: r.teks_awal, screenshot: shot, dom_untuk_cek_bahasa: domFile };
console.log(JSON.stringify(out, null, 1));
ws.close(); cleanup(); process.exit(0);
