#!/usr/bin/env node
// Uji dashboard di dalam IFRAME TIRUAN AutoAudit CRM Page (bukan halaman telanjang).
//
//   node tools/uji_iframe.mjs <file.html> [--payload data.json] [--demo] [--klik "tbody tr"] [--modal "[role=dialog]"]
//                             [--gulung 900] [--screenshot out.png]
//
// Meniru induk asli: <body overflow:hidden> + navbar 64px + <main overflow-y:auto> sebagai penggulung,
// iframe scrolling="no" sandbox allow-same-origin, tinggi iframe disamakan dengan konten (auto-resize).
// Disajikan lewat server http lokal (bukan file://, karena file:// = beda origin → contentDocument null).
// Langkah: gulung induk → klik pemicu modal → modal harus TERLIHAT di layar → wheel di layar tidak boleh
// menggulung induk → Escape → iframe & posisi gulung harus kembali seperti semula.
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';

const BIN = process.env.FLEXPDF_BROWSER || ['/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo',
  '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find((p) => existsSync(p))
  || '/Applications/BrowserOS neo.app/Contents/MacOS/BrowserOS neo';
const args = process.argv.slice(2);
if (!args[0] || args[0].startsWith('--')) { console.error('pakai: node tools/uji_iframe.mjs file.html [opsi]'); process.exit(1); }
const opt = (k, d) => { const i = args.indexOf(k); return i > -1 ? args[i + 1] : d; };
const file = resolve(args[0]);
const klik = opt('--klik', 'tbody tr');
const modalSel = opt('--modal', '[role=dialog]');
const gulung = Number(opt('--gulung', 900));
const shot = resolve(opt('--screenshot', file.replace(/\.html?$/i, '') + '-iframe.png'));
const payload = opt('--payload') ? readFileSync(resolve(opt('--payload')), 'utf8') : null;
const W = 1360, H = 820;

const harness = `<!doctype html><html><head><meta charset="utf-8"><style>
 body{margin:0;height:100vh;overflow:hidden;display:flex;flex-direction:column;font-family:sans-serif;background:#f3f4f6}
 nav{height:64px;flex:none;background:#111827;color:#fff;display:flex;align-items:center;padding:0 20px;position:relative;z-index:5}
 .wrap{flex:1;min-height:0;display:flex} aside{width:220px;flex:none;background:#fff;border-right:1px solid #e5e7eb}
 main{flex:1;min-height:0;overflow-y:auto;padding:16px} iframe{display:block;width:100%;border:0;overflow:hidden}
</style></head><body><nav>Navbar AutoAudit (tiruan)</nav><div class="wrap"><aside></aside><main id="m">
 <div style="height:40px">Judul CRM Page</div>
 <iframe id="f" scrolling="no" sandbox="allow-scripts allow-forms allow-same-origin allow-popups allow-downloads"
   src="/halaman.html${args.includes('--demo') ? '#demo' : ''}"></iframe><div style="height:200px"></div></main></div>
<script>
 const f=document.getElementById('f');
 function samakan(){ try{ const h=f.contentDocument.documentElement.scrollHeight; if(f.style.height!==h+'px') f.style.height=h+'px'; }catch(e){} }
 f.addEventListener('load',()=>{ ${payload ? `f.contentWindow.__CRM_PAGE_DATA__=${payload};f.contentWindow.dispatchEvent(new CustomEvent('crm-page-data',{detail:f.contentWindow.__CRM_PAGE_DATA__}));` : ''} samakan(); });
 setInterval(samakan,250);
</script></body></html>`;

const srv = createServer((req, res) => {
  const p = req.url.split(/[?#]/)[0];
  if (p === '/' || p === '/index.html') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(harness); }
  if (p === '/halaman.html') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(readFileSync(file)); }
  const local = join(dirname(file), decodeURIComponent(p));
  if (existsSync(local)) { res.writeHead(200); return res.end(readFileSync(local)); }
  res.writeHead(404); res.end();
}).listen(0, '127.0.0.1');
await new Promise((r) => srv.on('listening', r));
const base = `http://127.0.0.1:${srv.address().port}/`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const prof = mkdtempSync(join(tmpdir(), 'ujiifr-'));
const chrome = spawn(BIN, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--remote-debugging-port=0', `--user-data-dir=${prof}`, `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' });
const cleanup = () => { try { chrome.kill('SIGTERM'); } catch {} try { rmSync(prof, { recursive: true, force: true }); } catch {} try { srv.close(); } catch {} };
process.on('exit', cleanup);
let port;
for (let i = 0; i < 100 && !port; i++) {
  const f = join(prof, 'DevToolsActivePort');
  if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0].trim(); else await sleep(150);
}
const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let seq = 0; const pend = new Map(); const errors = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); return; }
  if (m.method === 'Runtime.exceptionThrown') errors.push((m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text).slice(0, 300));
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value ?? a.description).join(' ').slice(0, 300));
});
const cdp = (method, params = {}) => new Promise((r) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (fn, arg) => (await cdp('Runtime.evaluate', { returnByValue: true, awaitPromise: true,
  expression: `(${fn})(${JSON.stringify(arg ?? null)})` })).result.result?.value;
await cdp('Runtime.enable');
await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await cdp('Page.enable');
await cdp('Page.navigate', { url: base });
await sleep(5500);

const hasil = { langkah: {} }; const L = hasil.langkah;
const keadaan = () => ev(() => {
  const f = document.getElementById('f'), m = document.getElementById('m');
  return { mainTop: m.scrollTop, frameH: f.offsetHeight, framePos: getComputedStyle(f).position, holder: m.querySelectorAll('div[aria-hidden=true]').length };
});
L.awal = await keadaan();
L.iframe_setinggi_konten = L.awal.frameH > H;
// 1. gulung induk lalu cari pemicu yang terlihat
await ev((y) => { document.getElementById('m').scrollTop = y; }, gulung);
await sleep(300);
const target = await ev((sel) => {
  const f = document.getElementById('f'), d = f.contentDocument, fr = f.getBoundingClientRect();
  const els = [...d.querySelectorAll(sel)];
  for (const el of els) {
    const r = el.getBoundingClientRect(); const y = fr.top + r.top + r.height / 2;
    if (y > 80 && y < innerHeight - 20) return { x: fr.left + r.left + Math.min(r.width / 2, 200), y, n: els.length };
  }
  return { n: els.length };
}, klik);
L.sebelum_buka = await keadaan();
if (!target?.x) { hasil.ok = false; hasil.alasan = `pemicu "${klik}" tidak ditemukan/terlihat (n=${target?.n})`; }
else {
  for (const type of ['mousePressed', 'mouseReleased']) await cdp('Input.dispatchMouseEvent', { type, x: target.x, y: target.y, button: 'left', clickCount: 1 });
  await sleep(900);
  // 2. modal harus terlihat dalam layar (koordinat layar = posisi iframe + posisi di dalam iframe)
  L.modal = await ev((sel) => {
    const f = document.getElementById('f'), fr = f.getBoundingClientRect(), el = f.contentDocument.querySelector(sel);
    if (!el) return { ada: false };
    const r = el.getBoundingClientRect();
    return { ada: true, atas: Math.round(fr.top + r.top), bawah: Math.round(fr.top + r.bottom), tinggi_layar: innerHeight };
  }, modalSel);
  L.modal.terlihat = !!L.modal.ada && L.modal.atas >= 0 && L.modal.atas < H - 40;
  L.saat_terbuka = await keadaan();
  writeFileSync(shot, Buffer.from((await cdp('Page.captureScreenshot', { format: 'png' })).result.data, 'base64'));
  // 3. wheel di pojok (di luar kotak modal) tidak boleh menggulung induk
  const before = (await keadaan()).mainTop;
  await cdp('Input.dispatchMouseEvent', { type: 'mouseWheel', x: W - 30, y: H - 30, deltaX: 0, deltaY: 600 });
  await sleep(500);
  L.latar_terkunci = (await keadaan()).mainTop === before;
  // 4. Escape → semua kembali
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
  await cdp('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
  await sleep(800);
  L.setelah_tutup = await keadaan();
  // tertutup = elemen hilang (Radix) ATAU tidak terlihat lagi (native <dialog> MarkasUI tetap ada di DOM)
  L.modal_tertutup = !(await ev((sel) => { const el = document.getElementById('f').contentDocument.querySelector(sel);
    return !!el && (el.tagName === 'DIALOG' ? el.open : el.checkVisibility()); }, modalSel));
  L.pulih = L.setelah_tutup.framePos !== 'fixed' && L.setelah_tutup.holder === 0
    && Math.abs(L.setelah_tutup.mainTop - L.sebelum_buka.mainTop) <= 2 && Math.abs(L.setelah_tutup.frameH - L.sebelum_buka.frameH) <= 2;
  // 5. toast (jika ada tombol pemicu toast, cek di area terlihat) — opsional: cari [data-sonner-toaster]
  hasil.ok = L.iframe_setinggi_konten && L.modal.terlihat && L.latar_terkunci && L.modal_tertutup && L.pulih && !errors.length;
}
hasil.error_console = errors; hasil.screenshot_modal = shot;
console.log(JSON.stringify(hasil, null, 1));
ws.close(); cleanup(); process.exit(0);
