const $ = (id) => document.getElementById(id);
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };

async function load() {
  const { enabled, stats, flagged = [], backend } = await chrome.storage.local.get(["enabled", "stats", "flagged", "backend"]);
  const be = backend || "http://localhost:8000";
  $("be").value = be; $("dash").href = be; $("on").checked = !!enabled;
  $("mon").textContent = enabled ? "Monitoring is on: scanning incoming messages on WhatsApp Web, Gmail and the demo chat." : "Monitoring is off. Turn it on to scan incoming messages on chat pages.";
  const today = stats && stats.day === new Date().toDateString() ? stats : { scanned: 0, medium: 0, high: 0 };
  $("s0").textContent = today.scanned; $("s1").textContent = today.medium; $("s2").textContent = today.high;
  const ul = $("list"); ul.replaceChildren();
  if (!flagged.length) ul.append(el("li", "sub", "Nothing flagged yet."));
  flagged.forEach((f) => ul.append(el("li", f.level, f.text)));
  try { const r = await fetch(be + "/health"); $("status").textContent = r.ok ? "Backend online" : "Backend error"; }
  catch { $("status").textContent = "Backend offline. Start the server."; }
}
$("on").onchange = (e) => chrome.storage.local.set({ enabled: e.target.checked }).then(load);
$("be").onchange = (e) => chrome.storage.local.set({ backend: e.target.value.trim() }).then(load);
$("go").onclick = async () => {
  const text = $("t").value.trim(); if (!text) return;
  $("go").disabled = true; $("out").textContent = "Analysing…";
  const r = await chrome.runtime.sendMessage({ type: "check", text, source: "popup" });
  $("go").disabled = false; $("out").replaceChildren();
  if (!r.ok) { $("out").textContent = r.error; return; }
  const d = r.data, bad = d.label === "SUSPICIOUS", box = el("div", "res");
  box.append(el("span", "tag " + (bad ? "bad" : "ok"), bad ? "SUSPICIOUS" : "SAFE"), el("span", "sub", "  " + d.confidence + "% confident"), el("p", "", d.summary), el("p", "sub", d.advice));
  $("out").append(box);
};
chrome.storage.onChanged.addListener(load);
load();
