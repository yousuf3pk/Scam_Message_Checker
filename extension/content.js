// Watches incoming chat bubbles (only when monitoring is ON) and flags risky ones.
(() => {
  if (window.__scLoaded) return;
  window.__scLoaded = true;
  const HOST = location.hostname, PATH = location.pathname;
  const LOCAL = HOST === "localhost" || HOST === "127.0.0.1";

  // One small adapter per site. Each is wrapped in try/catch so a changed DOM never breaks the page.
  const ADAPTERS = [
    {
      name: "whatsapp", match: () => HOST === "web.whatsapp.com",
      bubbles: () => {
        // WhatsApp no longer marks incoming messages in a stable way, so we find message
        // bodies and treat the ones sitting nearer the left edge of the chat as incoming.
        const out = new Set();
        const main = document.querySelector("#main") || document.body;
        const m = main.getBoundingClientRect();
        main.querySelectorAll("[data-pre-plain-text]").forEach((box) => {
          const r = box.getBoundingClientRect();
          if (r.width && r.left - m.left < m.right - r.right) out.add(box);
        });
        return out;
      },
      text: (el) => {
        const s = el.querySelectorAll("span.selectable-text");
        return s.length ? [...s].map((x) => x.innerText).join(" ") : el.innerText;
      }
    },
    {
      name: "demo", match: () => LOCAL && PATH.startsWith("/demo-chat"),
      bubbles: () => document.querySelectorAll('[data-incoming="true"]'),
      text: (el) => (el.querySelector(".txt") || el).innerText
    },
    {
      name: "gmail", match: () => HOST === "mail.google.com",
      bubbles: () => document.querySelectorAll(".a3s"), text: (el) => el.innerText
    },
  ];
  const adapter = ADAPTERS.find((a) => a.match());

  const seen = new Map(); // hash -> {text, data, els[]}
  const queue = [];
  let active = 0, backoff = 0, enabled = false, observer = null, timer = null;

  const hash = (s) => { let h = 5381; for (const c of s) h = ((h << 5) + h + c.charCodeAt(0)) | 0; return String(h); };
  const send = (msg) => new Promise((res) => {
    try { chrome.runtime.sendMessage(msg, (r) => res(r || { ok: false, error: "Extension reloaded. Refresh the page." })); }
    catch { res({ ok: false, error: "Extension reloaded. Refresh the page." }); }
  });
  const h = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };

  // ---------- Shadow DOM UI (site CSS cannot touch it) ----------
  const CSS = `
  *{box-sizing:border-box;font-family:system-ui,sans-serif}
  .card{position:fixed;top:16px;right:16px;width:340px;max-height:90vh;overflow:auto;background:#fff;color:#10231f;border:1px solid #d6dedb;border-radius:14px;padding:16px;box-shadow:0 12px 40px rgba(0,0,0,.2)}
  .x{position:absolute;top:8px;right:10px;border:0;background:none;font-size:20px;cursor:pointer;color:#5b6b66}
  .badge{display:inline-block;padding:4px 12px;border-radius:999px;color:#fff;font-weight:700;font-size:13px}
  .badge.bad{background:#c62828}.badge.ok{background:#0f766e}
  .conf{margin:10px 0 4px;font-size:12px;color:#5b6b66}
  .bar{height:6px;background:#e5ebe9;border-radius:99px;overflow:hidden}.bar i{display:block;height:100%}
  p{font-size:13px;line-height:1.5;margin:10px 0}
  .chips{display:flex;flex-wrap:wrap;gap:6px}.chip{font-size:11px;padding:3px 9px;border-radius:99px;background:#fdecea;color:#8e1b1b}
  .adv{background:#eef6f4;border-left:3px solid #0f766e;padding:8px 10px;border-radius:6px;font-size:13px}
  .meta{font-size:11px;color:#5b6b66;margin-top:10px}.fb{display:flex;gap:8px;align-items:center;margin-top:10px;font-size:12px}
  .fb button{border:1px solid #d6dedb;background:#fff;border-radius:8px;padding:3px 10px;cursor:pointer}
  .sk{height:14px;border-radius:6px;margin:12px 0;background:linear-gradient(90deg,#e5ebe9,#f3f6f5,#e5ebe9);background-size:200% 100%;animation:s 1.2s infinite}.sk.s2{width:60%}
  @keyframes s{to{background-position:-200% 0}} @media(prefers-reduced-motion:reduce){.sk{animation:none}}
  .err{color:#8e1b1b;font-size:13px}
  .toast{position:fixed;bottom:18px;right:18px;max-width:320px;padding:10px 14px;border-radius:10px;color:#fff;font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,.25)}
  .toast.high{background:#c62828}.toast.warn{background:#5b6b66}`;
  let root;
  function ui() {
    if (root) return root;
    const host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;z-index:2147483647;top:0;right:0";
    root = host.attachShadow({ mode: "open" });
    const st = document.createElement("style"); st.textContent = CSS; root.appendChild(st);
    document.documentElement.appendChild(host);
    return root;
  }
  function toast(msg, kind) {
    const t = h("div", "toast " + kind, msg); ui().appendChild(t); setTimeout(() => t.remove(), 6000);
  }
  async function openCard(text, source) {
    const r = ui(); r.querySelector(".card")?.remove();
    const card = h("div", "card"); const x = h("button", "x", "×"); x.setAttribute("aria-label", "Close"); x.onclick = () => card.remove();
    card.append(x, h("div", "sk"), h("div", "sk s2"), h("div", "sk")); r.appendChild(card);
    const res = await send({ type: "check", text, source });
    card.querySelectorAll(".sk").forEach((n) => n.remove());
    if (!res.ok) { card.append(h("p", "err", res.error)); return; }
    const d = res.data, bad = d.label === "SUSPICIOUS";
    const bar = h("div", "bar"), fill = h("i"); fill.style.cssText = `width:${d.confidence}%;background:${bad ? "#c62828" : "#0f766e"}`; bar.append(fill);
    card.append(h("span", "badge " + (bad ? "bad" : "ok"), bad ? "SUSPICIOUS" : "SAFE"), h("div", "conf", "Confidence " + d.confidence + "%"), bar, h("p", "", d.summary));
    if (d.red_flags?.length) { const c = h("div", "chips"); d.red_flags.slice(0, 6).forEach((f) => c.append(h("span", "chip", f))); card.append(c); }
    card.append(h("p", "adv", d.advice), h("div", "meta", `${d.path === "fast" ? "Fast" : "Deep"} path · ${Math.round(d.latency_ms)} ms${d.mode === "degraded" ? " · degraded mode (no LLM)" : ""}`));
    const fb = h("div", "fb", "Was this correct?");
    [["Yes", true], ["No", false]].forEach(([l, v]) => {
      const b = h("button", "", l);
      b.onclick = async () => { await send({ type: "feedback", check_id: d.check_id, is_correct: v }); fb.textContent = "Thanks for the feedback."; };
      fb.append(b);
    });
    card.append(fb);
  }

  // ---------- Monitoring ----------
  function mark(el, data, text) {
    el.dataset.sc = data.level;
    if (data.level === "low" || el.querySelector(".sc-badge")) return;
    const b = h("button", "sc-badge " + data.level, data.level === "high" ? "Possible scam · click to check" : "Be careful · click to check");
    b.onclick = (ev) => { ev.stopPropagation(); openCard(text, adapter.name); };
    el.appendChild(b);
    if (data.level === "high") toast("Scam warning: " + text.slice(0, 60) + "…", "high");
  }
  function pump() {
    while (active < 3 && queue.length && Date.now() > backoff) {
      const k = queue.shift(), e = seen.get(k); active++;
      send({ type: "scan", text: e.text, source: adapter.name }).then((r) => {
        active--;
        if (!r.ok) { backoff = Date.now() + 10000; e.els.forEach((x) => delete x.dataset.sc); seen.delete(k); toast(r.error, "warn"); }
        else { e.data = r.data; e.els.forEach((x) => mark(x, r.data, e.text)); }
        pump();
      });
    }
  }
  function sweep() {
    if (!enabled || !adapter) return;
    let list = []; try { list = [...adapter.bubbles()]; } catch { }
    for (const el of list) {
      if (el.dataset.sc) continue;
      let t = ""; try { t = adapter.text(el).trim(); } catch { continue; }
      if (t.length < 15) continue;
      el.dataset.sc = "pending";
      const k = hash(t), e = seen.get(k);
      if (e) { e.els.push(el); if (e.data) mark(el, e.data, t); continue; }
      seen.set(k, { text: t, data: null, els: [el] }); queue.push(k);
    }
    pump();
  }
  function start() {
    if (!adapter || observer) return;
    observer = new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(sweep, 300); });
    observer.observe(document.body, { childList: true, subtree: true });
    setInterval(sweep, 4000); sweep();
  }
  function apply(on) { enabled = !!on; if (enabled) start(); }

  chrome.storage.local.get("enabled", (v) => apply(v.enabled));
  chrome.storage.onChanged.addListener((c) => { if (c.enabled) apply(c.enabled.newValue); });

  // Manual checks always work (right-click or Alt+Shift+S), even with monitoring OFF.
  chrome.runtime.onMessage.addListener((m) => {
    if (m.type === "show-check" && m.text) openCard(m.text, "selection");
    if (m.type === "check-selection") { const s = String(getSelection()).trim(); if (s) openCard(s, "selection"); }
  });
})();
