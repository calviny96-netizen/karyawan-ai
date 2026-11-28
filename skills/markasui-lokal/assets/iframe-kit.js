const IFRAME = (() => {
  let lifted = null;
  const frameEl = () => { try { return window.frameElement; } catch { return null; } };
  function lift() {
    const frame = frameEl();
    if (!frame || lifted) return;
    const app = document.getElementById("root");
    const scrolls = [];
    for (let el = frame.parentElement; el; el = el.parentElement) if (el.scrollTop) scrolls.push([el, el.scrollTop]);
    const pdoc = frame.ownerDocument, win = pdoc.defaultView, r = frame.getBoundingClientRect();
    const html = document.documentElement, body = document.body;
    const view = { top: Math.max(0, r.top), bottom: Math.min(win.innerHeight, r.bottom), left: Math.max(0, r.left), right: Math.min(win.innerWidth, r.right) };
    for (let el = frame.parentElement; el && el !== pdoc.documentElement; el = el.parentElement) {
      const cs = win.getComputedStyle(el);
      if (!/auto|scroll|hidden|clip/.test(cs.overflowX + cs.overflowY)) continue;
      const b = el.getBoundingClientRect();
      view.top = Math.max(view.top, b.top); view.bottom = Math.min(view.bottom, b.bottom);
      view.left = Math.max(view.left, b.left); view.right = Math.min(view.right, b.right);
    }
    const midX = (view.left + view.right) / 2;   // buang bagian yang tertutup navbar induk
    while (view.top < view.bottom && pdoc.elementFromPoint(midX, view.top + 0.5) !== frame) view.top += 1;
    while (view.bottom > view.top && pdoc.elementFromPoint(midX, view.bottom - 0.5) !== frame) view.bottom -= 1;
    const holder = pdoc.createElement("div");      // pengganti agar tata letak induk tidak kempis
    holder.setAttribute("aria-hidden", "true");
    holder.style.cssText = `display:block;width:${r.width}px;height:${frame.offsetHeight}px;background:${getComputedStyle(body).backgroundColor}`;
    frame.before(holder);
    lifted = { frame, holder, css: frame.style.cssText, htmlCss: html.style.cssText, bodyCss: body.style.cssText,
               scrolls, winY: win.scrollY, innerY: window.scrollY, app, appClip: app?.style.clipPath };
    [["position", "fixed"], ["top", "0"], ["left", "0"], ["margin", "0"], ["width", "100vw"], ["height", "100vh"],
     ["min-height", "100vh"], ["max-height", "100vh"], ["z-index", "2147483000"], ["background", "transparent"]]
      .forEach(([k, v]) => frame.style.setProperty(k, v, "important"));
    html.style.background = "transparent";
    Object.assign(body.style, { background: "transparent", left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px` });
    window.scrollTo(0, 0);
    if (app) {  // hanya #root yang dipotong; portal (dialog, toast, popover) tidak
      const b = app.getBoundingClientRect();
      app.style.clipPath = `inset(${Math.max(0, view.top - b.top)}px ${Math.max(0, b.right - view.right)}px ${Math.max(0, b.bottom - view.bottom)}px ${Math.max(0, view.left - b.left)}px)`;
    }
    document.documentElement.style.setProperty("--vb-top", "0px");
  }
  function drop() {
    if (!lifted) return;
    const { frame, holder, css, htmlCss, bodyCss, scrolls, winY, innerY, app, appClip } = lifted;
    lifted = null;
    if (app) app.style.clipPath = appClip || "";
    document.documentElement.style.cssText = htmlCss;
    document.body.style.cssText = bodyCss;
    // Ukur ulang tinggi konten SETELAH body kembali normal. Jangan pakai tinggi yang dicatat induk selama lift
    // (body sedang digeser left/top → tinggi melar, dan auto-resize induk tidak bisa mengecil lagi).
    const tinggi = document.documentElement.offsetHeight;
    frame.style.cssText = css;
    if (frame.style.height) frame.style.height = tinggi + "px";
    holder.remove();
    window.scrollTo(0, innerY);
    scrolls.forEach(([el, y]) => { el.scrollTop = y; });
    frame.ownerDocument.defaultView.scrollTo(0, winY);
    syncTop();
  }
  /* Bagian atas iframe yang sedang terlihat (koordinat dokumen iframe). */
  function visibleTop() {
    const frame = frameEl();
    if (!frame) return window.scrollY || 0;
    if (lifted) return 0;
    try {
      const win = frame.ownerDocument.defaultView, r = frame.getBoundingClientRect();
      let top = 0;
      for (let el = frame.parentElement; el; el = el.parentElement) {
        const cs = win.getComputedStyle(el);
        if (/(auto|scroll|overlay)/.test(cs.overflowY)) { top = Math.max(top, el.getBoundingClientRect().top); break; }
      }
      return Math.max(0, top - r.top);
    } catch { return 0; }
  }
  function syncTop() { document.documentElement.style.setProperty("--vb-top", Math.round(visibleTop()) + "px"); }
  function watch() {
    syncTop();
    window.addEventListener("resize", syncTop);
    try { frameEl()?.ownerDocument.addEventListener("scroll", syncTop, true); } catch {}
  }
  return { lift, drop, watch, visibleTop, get lifted() { return !!lifted; } };
})();
IFRAME.watch();
