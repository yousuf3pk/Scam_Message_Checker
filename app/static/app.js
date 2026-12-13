// Scam Checker dashboard: Checker, Live feed, History, How it works, Extension.
const $ = (s) => document.querySelector(s);
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const EXAMPLES = {
  "English scam": "URGENT: Your Easypaisa account has been blocked. Verify now at http://bit.ly/ep-verify or lose your funds. Send your OTP to confirm.",
  "Safe message": "Hi, I'll be 10 minutes late for the meeting. Can you start without me?",
  "Roman Urdu scam": "Assalam o alaikum, aap ka BISP ka 25000 rupay approve ho gaya hai. Apna CNIC aur PIN is link par bhejein: http://bisp-claim.xyz"
};
const SRC = { whatsapp: "WA", gmail: "GM", demo: "DEMO", selection: "SEL", popup: "POP", web: "WEB" };

function toast(msg) { const t = el("div", "toast", msg); $("#toasts").append(t); setTimeout(() => t.remove(), 5000); }
async function api(path, body) {
  try {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Request failed (" + r.status + ")");
    return j;
  } catch (e) { toast(e.message === "Failed to fetch" ? "Cannot reach the server. Is it running?" : e.message); throw e; }
}
const utc = (s) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z");
function ago(s) { const d = (Date.now() - utc(s)) / 1000; return d < 60 ? "just now" : d < 3600 ? Math.floor(d / 60) + " min ago" : d < 86400 ? Math.floor(d / 3600) + " h ago" : Math.floor(d / 86400) + " d ago"; }

// ---------- theme + routing ----------
const root = document.documentElement;
function setTheme(t) { root.dataset.t = t; localStorage.setItem("theme", t); $("#theme").textContent = t === "dark" ? "Light mode" : "Dark mode"; }
setTheme(localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light"));
$("#theme").onclick = () => setTheme(root.dataset.t === "dark" ? "light" : "dark");

let timer = null;
function route() {
  const v = (location.hash || "#checker").slice(1);
  const name = ["checker", "feed", "history", "how", "ext"].includes(v) ? v : "checker";
  document.querySelectorAll(".view").forEach((s) => (s.hidden = s.id !== "v-" + name));
  document.querySelectorAll(".side a").forEach((a) => a.classList.toggle("on", a.dataset.v === name));
  clearInterval(timer);
  if (name === "feed") { loadFeed(); timer = setInterval(loadFeed, 3000); }
  if (name === "history") loadHistory();
  if (name === "how") loadHow();
  if (name === "checker") loadStats();
}
addEventListener("hashchange", route);

// ---------- stats + sparkline ----------
async function loadStats() {
  try {
    const [s, f] = await Promise.all([api("/api/stats"), api("/api/feed?limit=100")]);
    const buckets = Array(24).fill(0), now = Date.now();
    f.forEach((x) => { const h = Math.floor((now - utc(x.created_at)) / 3600000); if (h >= 0 && h < 24) buckets[23 - h]++; });
    const mx = Math.max(1, ...buckets), pts = buckets.map((v, i) => `${(i / 23) * 100},${28 - (v / mx) * 26}`).join(" ");
    const cells = [
      [s.total_checks, "Messages checked"], [s.suspicious_count, "Flagged suspicious"],
      [s.suspicious_pct + "%", "Share suspicious"], [s.feedback_accuracy == null ? "n/a" : s.feedback_accuracy + "%", "Rated correct by users"]
    ];
    const box = $("#stats"); box.replaceChildren();
    cells.forEach(([n, l], i) => {
      const c = el("div", "stat"); c.append(el("b", "", n), el("span", "", l));
      if (i === 0) c.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-label="Checks in the last 24 hours"><polyline points="${pts}" fill="none" stroke="var(--acc)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`);
      box.append(c);
    });
  } catch { }
}

// ---------- checker ----------
const msg = $("#msg");
Object.entries(EXAMPLES).forEach(([k, v]) => { const b = el("button", "chip", k); b.type = "button"; b.onclick = () => { msg.value = v; msg.dispatchEvent(new Event("input")); msg.focus(); }; $("#examples").append(b); });
msg.oninput = () => ($("#count").textContent = msg.value.length + " / 2000");
msg.onkeydown = (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("#go").click(); };

$("#go").onclick = async () => {
  const text = msg.value.trim(); if (!text) return toast("Paste a message first.");
  const out = $("#result"), btn = $("#go"), steps = ["Extracting features…", "Running the classifier…", "Asking the analyst…", "Writing the verdict…"];
  btn.disabled = true; out.replaceChildren();
  const sk = el("div", "card"); const st = el("div", "sub", steps[0]); sk.append(st, el("div", "sk"), el("div", "sk")); out.append(sk);
  let i = 0; const iv = setInterval(() => (st.textContent = steps[++i % steps.length]), 900);
  try { const d = await api("/api/check?source=web", { message: text }); render(d); loadStats(); }
  catch { out.replaceChildren(); } finally { clearInterval(iv); btn.disabled = false; }
};

const KW = /(https?:\/\/\S+|\b(?:urgent|otp|pin|cnic|password|verify|blocked|prize|winner|claim|lottery|fee|immediately|act now)\b)/gi;
function highlight(text) {
  const box = el("div", "echo");
  text.split(KW).forEach((p, i) => { if (!p) return; if (i % 2) box.append(el("mark", "", p)); else box.append(document.createTextNode(p)); });
  return box;
}
function gauge(pct, bad) {
  const C = 2 * Math.PI * 46, g = el("div", "gauge");
  g.innerHTML = `<svg width="110" height="110" viewBox="0 0 110 110"><circle class="bg" cx="55" cy="55" r="46"/><circle class="fg" cx="55" cy="55" r="46" stroke="${bad ? "var(--bad)" : "var(--ok)"}" stroke-dasharray="${C}" stroke-dashoffset="${C}"/></svg>`;
  const n = el("b", "", "0%"); g.append(n);
  requestAnimationFrame(() => { g.querySelector(".fg").style.strokeDashoffset = C * (1 - pct / 100); });
  const t0 = performance.now(); (function tick(t) { const p = Math.min(1, (t - t0) / 1000); n.textContent = Math.round(pct * p) + "%"; if (p < 1) requestAnimationFrame(tick); })(t0);
  return g;
}
function pipeline(d) {
  const tr = d.trace || [], find = (re) => tr.find((x) => re.test(x.agent || ""));
  const defs = [
    ["Extractor", find(/extract/i)], ["ML classifier", find(/\bml|classif/i)], ["Router", { ms: null, output: { path: d.path } }],
    ["LLM analyst", find(/analy|llm/i)], ["Verdict", find(/verdict/i)]
  ];
  const wrap = el("div", "pipe"), detail = el("pre"); detail.hidden = true;
  const node = (name, e, delay) => {
    const b = el("button", "node" + (e ? "" : " skip")); b.type = "button"; b.style.animationDelay = delay + "ms";
    b.append(document.createTextNode(name), el("small", "", e ? (e.ms != null ? Math.round(e.ms) + " ms" : d.path + " path") : "skipped"));
    if (e) b.onclick = () => { document.querySelectorAll(".node").forEach((n) => n.classList.remove("act")); b.classList.add("act"); detail.hidden = false; detail.textContent = JSON.stringify(e.output ?? e, null, 2); };
    return b;
  };
  const par = el("div", "par"); par.append(node(...defs[0].slice(0, 2), 0), node(defs[1][0], defs[1][1], 150));
  wrap.append(par, el("span", "arrow", "→"), node(defs[2][0], defs[2][1], 400), el("span", "arrow", "→"), node(defs[3][0], defs[3][1], 650), el("span", "arrow", "→"), node(defs[4][0], defs[4][1], 900));
  const all = el("div"); all.append(wrap, detail); return all;
}
function render(d) {
  const bad = d.label === "SUSPICIOUS", out = $("#result"), c = el("div", "card res " + (bad ? "bad" : ""));
  out.replaceChildren(c);
  const top = el("div", "top"), info = el("div");
  info.append(el("span", "verdict " + (bad ? "bad" : "ok"), bad ? "SUSPICIOUS" : "SAFE"), el("p", "", d.summary));
  top.append(gauge(d.confidence, bad), info); c.append(top);
  if (d.red_flags?.length) { const f = el("div", "chips"); d.red_flags.forEach((x) => f.append(el("span", "flag", x))); c.append(f); }
  c.append(el("div", "advice", d.advice));
  const pills = el("div", "pills");
  [Math.round(d.latency_ms) + " ms", (d.path === "fast" ? "Fast" : "Deep") + " path", d.scam_type && d.scam_type !== "none" ? d.scam_type : null].filter(Boolean).forEach((p) => pills.append(el("span", "pill", p)));
  if (d.mode === "degraded") pills.append(el("span", "pill warn", "Degraded mode: AI unavailable, using rules and classifier only"));
  c.append(pills, highlight(d.message), el("h2", "", "Agent pipeline"), pipeline(d));
  const fb = el("div", "fb", "Was this correct?");
  [["Yes", true], ["No", false]].forEach(([l, v]) => { const b = el("button", "chip", l); b.type = "button"; b.onclick = async () => { await api("/api/feedback", { check_id: d.check_id, is_correct: v }); fb.textContent = "Thanks for the feedback."; loadStats(); }; fb.append(b); });
  c.append(fb); c.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
async function openCheck(id) {
  try { const d = await api("/api/check/" + id); location.hash = "#checker"; msg.value = d.message; render(d); }
  catch { }
}

// ---------- feed + history ----------
const known = new Set(); let firstFeed = true;
function item(x, isNew) {
  const b = el("button", "item" + (x.label === "SUSPICIOUS" ? " bad" : "") + (isNew ? " new" : "")); b.type = "button";
  b.append(el("span", "src", SRC[x.source] || "WEB"), el("span", "m", x.message), el("span", "sub", x.confidence + "%"), el("span", "sub", ago(x.created_at)));
  b.onclick = () => openCheck(x.id); return b;
}
async function loadFeed() {
  try {
    const rows = await api("/api/feed?limit=30"), box = $("#feed"); box.replaceChildren();
    if (!rows.length) box.append(el("div", "sub", "Nothing yet. Turn on the extension and open the demo chat."));
    rows.forEach((x) => { box.append(item(x, !firstFeed && !known.has(x.id))); known.add(x.id); });
    firstFeed = false;
  } catch { clearInterval(timer); }
}
async function loadHistory() {
  const rows = await api("/api/history?limit=50"), box = $("#hist"); box.replaceChildren();
  if (!rows.length) box.append(el("div", "sub", "No checks yet."));
  rows.forEach((x) => box.append(item({ ...x, source: "web" }, false)));
}

// ---------- how it works ----------
let mermaidDone = false;
async function loadHow() {
  try {
    if (!mermaidDone && window.mermaid) {
      const txt = await (await fetch("/api/graph")).text();
      mermaid.initialize({ startOnLoad: false, theme: root.dataset.t === "dark" ? "dark" : "default" });
      const { svg } = await mermaid.render("g1", txt); $("#diagram").innerHTML = svg; mermaidDone = true;
    }
  } catch { $("#diagram").textContent = "Diagram unavailable."; }
  try {
    const m = await api("/api/metrics"), acc = $("#acc");
    const rows = [];
    if (m.eval && typeof m.eval === "object") Object.entries(m.eval).forEach(([k, v]) => { if (v && typeof v === "object" && typeof v.accuracy === "number") rows.push([k.replace(/_/g, " "), v.accuracy]); });
    if (rows.length) { acc.replaceChildren(); const bars = el("div", "bars"); rows.forEach(([k, v]) => { const p = v <= 1 ? v * 100 : v, r = el("div", "bar"), t = el("div"), i = el("i"); i.style.width = p + "%"; t.append(i); r.append(el("span", "", k), t, el("b", "", Math.round(p) + "%")); bars.append(r); }); acc.append(bars); }
    if (m.ml) $("#mlm").textContent = Object.entries(m.ml).filter(([, v]) => typeof v === "number").map(([k, v]) => k.replace(/_/g, " ") + ": " + (v < 1.5 ? (v * 100).toFixed(1) + "%" : v)).join("  ·  ");
  } catch { }
}

route();
