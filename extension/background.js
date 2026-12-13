// All network calls live here so https pages never hit mixed-content/CORS problems.
const DEFAULT_BACKEND = "http://localhost:8000";
let chain = Promise.resolve(); // serialises counter updates

async function base() {
  const { backend } = await chrome.storage.local.get("backend");
  return (backend || DEFAULT_BACKEND).replace(/\/$/, "");
}
async function api(path, body) {
  const r = await fetch((await base()) + path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "HTTP " + r.status);
  return j;
}
async function bump(level, text) {
  const day = new Date().toDateString();
  let { stats, flagged = [] } = await chrome.storage.local.get(["stats", "flagged"]);
  if (!stats || stats.day !== day) stats = { day, scanned: 0, medium: 0, high: 0 };
  stats.scanned++;
  if (level === "medium") stats.medium++;
  if (level === "high") stats.high++;
  if (level !== "low") flagged = [{ text: text.slice(0, 90), level, ts: Date.now() }, ...flagged].slice(0, 5);
  await chrome.storage.local.set({ stats, flagged });
}
async function paintBadge() {
  const { enabled } = await chrome.storage.local.get("enabled");
  chrome.action.setBadgeText({ text: enabled ? "ON" : "" });
  chrome.action.setBadgeBackgroundColor({ color: "#0f766e" });
}

chrome.runtime.onMessage.addListener((m, _sender, reply) => {
  (async () => {
    try {
      if (m.type === "scan") {
        const d = await api("/api/scan", { message: m.text.slice(0, 2000), source: m.source || "web" });
        chain = chain.then(() => bump(d.level, m.text));
        reply({ ok: true, data: d });
      } else if (m.type === "check") {
        const d = await api("/api/check?source=" + encodeURIComponent(m.source || "web"), { message: m.text.slice(0, 2000) });
        reply({ ok: true, data: d });
      } else if (m.type === "feedback") {
        reply({ ok: true, data: await api("/api/feedback", { check_id: m.check_id, is_correct: m.is_correct }) });
      }
    } catch (e) {
      reply({ ok: false, error: e instanceof TypeError ? "Backend offline. Start the server." : e.message });
    }
  })();
  return true; // async reply
});

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: "sc-check", title: "Check with Scam Checker", contexts: ["selection"] });
  paintBadge();
});
chrome.runtime.onStartup.addListener(paintBadge);
chrome.storage.onChanged.addListener((c) => { if (c.enabled) paintBadge(); });

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === "sc-check" && tab?.id)
    chrome.tabs.sendMessage(tab.id, { type: "show-check", text: info.selectionText }).catch(() => { });
});
chrome.commands.onCommand.addListener(async (cmd) => {
  if (cmd !== "check-selection") return;
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id) chrome.tabs.sendMessage(tab.id, { type: "check-selection" }).catch(() => { });
});
