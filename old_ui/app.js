/* Scam Message Checker — Vanilla JS Frontend */

const EXAMPLES = {
  english_scam:
    "URGENT: Your HBL account has been suspended. Verify your CNIC and ATM PIN within 1 hour at http://hbl-verify-login.xyz to avoid permanent closure.",
  safe:
    "Hey! Are we still meeting at 6pm near Liberty Market? Let me know once you leave home.",
  roman_urdu_scam:
    "Mubarak ho! Aapka Ehsaas Program Rs 25,000 manzoor ho gaya hai. Raqam hasil karne ke liye apna CNIC aur OTP abhi 8171 par bhejein.",
};

const LOADING_MESSAGES = [
  "Extracting features...",
  "Running ML classifier...",
  "Asking the analyst...",
  "Preparing final verdict...",
];

const THEME_KEY = "smc_theme";
const CACHE_KEY = "smc_result_cache_v1";
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 42; // r = 42 -> ~263.89

const messageInput = document.getElementById("message-input");
const charCount = document.getElementById("char-count");
const checkBtn = document.getElementById("check-btn");
const checkBtnLabel = checkBtn.querySelector(".btn-label");
const loadingCard = document.getElementById("loading-card");
const loadingStatus = document.getElementById("loading-status");
const resultCard = document.getElementById("result-card");

const verdictBadge = document.getElementById("verdict-badge");
const verdictIcon = document.getElementById("verdict-icon");
const verdictText = document.getElementById("verdict-text");
const latencyPill = document.getElementById("latency-pill");
const pathPill = document.getElementById("path-pill");
const scamTypePill = document.getElementById("scam-type-pill");
const modePill = document.getElementById("mode-pill");
const resultSummary = document.getElementById("result-summary");
const gaugeArc = document.getElementById("gauge-arc");
const confidenceValue = document.getElementById("confidence-value");
const flagsWrap = document.getElementById("flags-wrap");
const resultAdvice = document.getElementById("result-advice");
const highlightedMessage = document.getElementById("highlighted-message");

const pipelineTimeline = document.getElementById("pipeline-timeline");
const pipelineDetail = document.getElementById("pipeline-detail");
const pipelineDetailTitle = document.getElementById("pipeline-detail-title");
const pipelineDetailJson = document.getElementById("pipeline-detail-json");
const pipelineDetailClose = document.getElementById("pipeline-detail-close");

const fbUp = document.getElementById("fb-up");
const fbDown = document.getElementById("fb-down");
const fbStatus = document.getElementById("fb-status");

const statTotal = document.getElementById("stat-total");
const statSuspicious = document.getElementById("stat-suspicious");
const statAccuracy = document.getElementById("stat-accuracy");
const historyList = document.getElementById("history-list");

const themeToggle = document.getElementById("theme-toggle");
const howNavBtn = document.getElementById("how-nav-btn");
const howToggle = document.getElementById("how-toggle");
const howPanel = document.getElementById("how-panel");
const mermaidContainer = document.getElementById("mermaid-container");
const evalCard = document.getElementById("eval-card");
const evalSubtitle = document.getElementById("eval-subtitle");
const evalChart = document.getElementById("eval-chart");

const errorToast = document.getElementById("error-toast");
const toastMessage = document.getElementById("toast-message");
const toastClose = document.getElementById("toast-close");

let currentCheckId = null;
let loadingTimer = null;
let toastTimer = null;
let howLoaded = false;
let cachedMermaidText = null;

const prefersReducedMotion = () =>
  window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ------------------------------------------------------------
   Theme Toggle (Dark default, persisted in localStorage)
   ------------------------------------------------------------ */
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem(THEME_KEY, theme);
  themeToggle.setAttribute("aria-pressed", String(theme === "dark"));
  if (cachedMermaidText && !howPanel.classList.contains("hidden")) {
    renderMermaid(cachedMermaidText);
  }
}

(function initTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  applyTheme(saved === "light" ? "light" : "dark");
})();

themeToggle.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme");
  applyTheme(current === "dark" ? "light" : "dark");
});

/* ------------------------------------------------------------
   Utilities: Escaping, Relative Time, Toast, Local Result Cache
   ------------------------------------------------------------ */
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function formatRelativeTime(isoString) {
  const ts = new Date(isoString).getTime();
  if (Number.isNaN(ts)) return "";
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 10) return "just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

function showToast(msg) {
  toastMessage.textContent = msg;
  errorToast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => errorToast.classList.add("hidden"), 5000);
}

toastClose.addEventListener("click", () => errorToast.classList.add("hidden"));

function saveCachedResult(result) {
  try {
    const store = JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
    store[String(result.check_id)] = result;
    // Keep cache bounded to most recent 25 entries
    const keys = Object.keys(store);
    if (keys.length > 25) {
      keys.slice(0, keys.length - 25).forEach((k) => delete store[k]);
    }
    localStorage.setItem(CACHE_KEY, JSON.stringify(store));
  } catch {
    // Ignore storage quota errors
  }
}

function getCachedResult(checkId) {
  try {
    const store = JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
    return store[String(checkId)] || null;
  } catch {
    return null;
  }
}

/* ------------------------------------------------------------
   Input, Examples & Loading State
   ------------------------------------------------------------ */
function updateCharCount() {
  charCount.textContent = `${messageInput.value.length} / 2000`;
}

messageInput.addEventListener("input", updateCharCount);

messageInput.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    runCheck();
  }
});

document.querySelectorAll(".example-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    const key = btn.getAttribute("data-example");
    if (EXAMPLES[key]) {
      messageInput.value = EXAMPLES[key];
      updateCharCount();
      messageInput.focus();
    }
  });
});

function setLoading(isLoading) {
  checkBtn.disabled = isLoading;
  checkBtn.classList.toggle("loading", isLoading);
  checkBtnLabel.textContent = isLoading ? "Checking..." : "Check message";

  if (isLoading) {
    let idx = 0;
    loadingStatus.textContent = LOADING_MESSAGES[0];
    loadingCard.classList.remove("hidden");
    resultCard.classList.add("hidden");
    clearInterval(loadingTimer);
    loadingTimer = setInterval(() => {
      idx = (idx + 1) % LOADING_MESSAGES.length;
      loadingStatus.textContent = LOADING_MESSAGES[idx];
    }, 900);
  } else {
    clearInterval(loadingTimer);
    loadingCard.classList.add("hidden");
  }
}

async function runCheck(overrideMessage = null) {
  const text = (overrideMessage !== null ? overrideMessage : messageInput.value).trim();
  if (!text) {
    showToast("Please paste a message before running a check.");
    messageInput.focus();
    return;
  }

  setLoading(true);
  try {
    const resp = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || `Request failed (${resp.status})`);
    }
    saveCachedResult(data);
    renderResult(data);
    loadFooterData();
  } catch (err) {
    showToast(err.message || "Could not analyze message. Please try again.");
  } finally {
    setLoading(false);
  }
}

checkBtn.addEventListener("click", () => runCheck());

/* ------------------------------------------------------------
   Result Rendering: Gauge, Highlights & Pipeline Timeline
   ------------------------------------------------------------ */
function renderHighlightedText(message, highlights) {
  if (!highlights || highlights.length === 0) return escapeHtml(message);
  const sorted = [...new Set(highlights.filter(Boolean))].sort((a, b) => b.length - a.length);
  if (sorted.length === 0) return escapeHtml(message);
  const pattern = new RegExp(`(${sorted.map(escapeRegExp).join("|")})`, "gi");
  return message
    .split(pattern)
    .map((part) => {
      const hit = sorted.some((term) => term.toLowerCase() === part.toLowerCase());
      return hit ? `<mark class="hl">${escapeHtml(part)}</mark>` : escapeHtml(part);
    })
    .join("");
}

function animateConfidenceGauge(target, isSuspicious) {
  const clamped = Math.max(0, Math.min(100, Number(target) || 0));
  const targetOffset = GAUGE_CIRCUMFERENCE * (1 - clamped / 100);
  gaugeArc.classList.toggle("suspicious", isSuspicious);

  if (prefersReducedMotion()) {
    gaugeArc.style.strokeDashoffset = String(targetOffset);
    confidenceValue.textContent = `${clamped}%`;
    return;
  }

  // Reset then animate smoothly
  gaugeArc.style.strokeDashoffset = String(GAUGE_CIRCUMFERENCE);
  requestAnimationFrame(() => {
    gaugeArc.style.strokeDashoffset = String(targetOffset);
  });

  const duration = 600;
  const start = performance.now();
  function tick(now) {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    confidenceValue.textContent = `${Math.round(clamped * eased)}%`;
    if (progress < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

function buildNodeElement(step, displayTitle, isSkipped = false) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = `pipeline-node${isSkipped ? " skipped" : ""}`;
  btn.setAttribute("aria-expanded", "false");

  const metaText = isSkipped ? "skipped" : `${Number(step.ms).toFixed(1)} ms`;
  btn.innerHTML = `
    <div class="node-top">
      <span class="node-name">${escapeHtml(displayTitle)}</span>
      <span class="node-dot" aria-hidden="true"></span>
    </div>
    <span class="node-meta">${escapeHtml(metaText)}</span>
  `;

  if (!isSkipped && step) {
    btn.addEventListener("click", () => {
      const wasActive = btn.classList.contains("active");
      pipelineTimeline.querySelectorAll(".pipeline-node").forEach((el) => {
        el.classList.remove("active");
        el.setAttribute("aria-expanded", "false");
      });
      if (wasActive) {
        pipelineDetail.classList.add("hidden");
        return;
      }
      btn.classList.add("active");
      btn.setAttribute("aria-expanded", "true");
      pipelineDetailTitle.textContent = `${displayTitle} (${Number(step.ms).toFixed(1)} ms)`;
      pipelineDetailJson.textContent = JSON.stringify(step.output, null, 2);
      pipelineDetail.classList.remove("hidden");
    });
  } else {
    btn.disabled = true;
  }
  return btn;
}

function makeConnector() {
  const span = document.createElement("span");
  span.className = "pipeline-connector";
  span.setAttribute("aria-hidden", "true");
  span.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>`;
  return span;
}

function renderPipelineTimeline(trace, path) {
  pipelineTimeline.innerHTML = "";
  pipelineDetail.classList.add("hidden");

  const byAgent = {};
  (trace || []).forEach((entry) => {
    byAgent[entry.agent] = entry;
  });

  // Group parallel entry agents (Extractor + ML Classifier)
  const parallelGroup = document.createElement("div");
  parallelGroup.className = "pipeline-parallel";
  const extNode = buildNodeElement(byAgent.extractor, "Extractor", !byAgent.extractor);
  const mlNode = buildNodeElement(byAgent.ml_classifier, "ML Classifier", !byAgent.ml_classifier);
  parallelGroup.appendChild(extNode);
  parallelGroup.appendChild(mlNode);

  const routerNode = buildNodeElement(byAgent.router, "Router", !byAgent.router);
  const analystSkipped = path === "fast" || !byAgent.llm_analyst;
  const analystNode = buildNodeElement(byAgent.llm_analyst, "LLM Analyst", analystSkipped);
  const verdictNode = buildNodeElement(byAgent.verdict, "Verdict", !byAgent.verdict);

  pipelineTimeline.appendChild(parallelGroup);
  pipelineTimeline.appendChild(makeConnector());
  pipelineTimeline.appendChild(routerNode);
  pipelineTimeline.appendChild(makeConnector());
  pipelineTimeline.appendChild(analystNode);
  pipelineTimeline.appendChild(makeConnector());
  pipelineTimeline.appendChild(verdictNode);

  // Sequential light-up animation
  const stages = [
    [extNode, mlNode],
    [routerNode],
    analystSkipped ? [] : [analystNode],
    [verdictNode],
  ];

  if (prefersReducedMotion()) {
    stages.flat().forEach((n) => n.classList.add("lit"));
    return;
  }

  stages.forEach((group, idx) => {
    setTimeout(() => {
      group.forEach((n) => n.classList.add("lit"));
    }, 90 + idx * 140);
  });
}

pipelineDetailClose.addEventListener("click", () => {
  pipelineDetail.classList.add("hidden");
  pipelineTimeline.querySelectorAll(".pipeline-node").forEach((el) => {
    el.classList.remove("active");
    el.setAttribute("aria-expanded", "false");
  });
});

function renderResult(data) {
  currentCheckId = data.check_id;
  const isSuspicious = data.label === "SUSPICIOUS";

  verdictBadge.className = `verdict-badge ${isSuspicious ? "suspicious" : "safe"}`;
  verdictText.textContent = data.label;
  verdictIcon.innerHTML = isSuspicious
    ? `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>`
    : `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>`;

  latencyPill.textContent = `${Math.round(data.latency_ms)} ms`;
  pathPill.textContent = data.path === "fast" ? "Fast path" : "Deep path";

  if (data.scam_type && data.scam_type !== "none") {
    scamTypePill.textContent = data.scam_type.replace(/_/g, " ");
    scamTypePill.classList.remove("hidden");
  } else {
    scamTypePill.classList.add("hidden");
  }

  if (data.mode === "degraded") {
    modePill.textContent = "Degraded mode (ML + rules)";
    modePill.className = "meta-pill warn";
    modePill.classList.remove("hidden");
  } else if (data.mode === "cached") {
    modePill.textContent = "Cached";
    modePill.className = "meta-pill";
    modePill.classList.remove("hidden");
  } else {
    modePill.classList.add("hidden");
  }

  resultSummary.textContent = data.summary;
  animateConfidenceGauge(data.confidence, isSuspicious);

  flagsWrap.innerHTML = "";
  if (Array.isArray(data.red_flags) && data.red_flags.length > 0) {
    data.red_flags.forEach((flag) => {
      const chip = document.createElement("span");
      chip.className = "flag-chip";
      chip.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/></svg><span>${escapeHtml(flag)}</span>`;
      flagsWrap.appendChild(chip);
    });
    flagsWrap.classList.remove("hidden");
  } else {
    flagsWrap.classList.add("hidden");
  }

  resultAdvice.textContent = data.advice;
  highlightedMessage.innerHTML = renderHighlightedText(data.message, data.highlights || []);
  renderPipelineTimeline(data.trace || [], data.path);

  fbUp.disabled = false;
  fbDown.disabled = false;
  fbStatus.textContent = "";

  resultCard.classList.remove("hidden", "animate-in");
  void resultCard.offsetWidth; // Reflow to retrigger fade+slide animation
  resultCard.classList.add("animate-in");
}

/* ------------------------------------------------------------
   Feedback
   ------------------------------------------------------------ */
async function sendFeedback(isCorrect) {
  if (!currentCheckId) return;
  fbUp.disabled = true;
  fbDown.disabled = true;
  try {
    const resp = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ check_id: currentCheckId, is_correct: isCorrect }),
    });
    if (!resp.ok) throw new Error("Failed to save feedback");
    fbStatus.textContent = "Thanks!";
    loadFooterData();
  } catch {
    showToast("Could not save feedback right now.");
    fbUp.disabled = false;
    fbDown.disabled = false;
  }
}

fbUp.addEventListener("click", () => sendFeedback(true));
fbDown.addEventListener("click", () => sendFeedback(false));

/* ------------------------------------------------------------
   Stats & Recent History
   ------------------------------------------------------------ */
async function loadFooterData() {
  try {
    const [statsRes, histRes] = await Promise.all([
      fetch("/api/stats"),
      fetch("/api/history?limit=8"),
    ]);

    if (statsRes.ok) {
      const s = await statsRes.json();
      statTotal.textContent = String(s.total_checks);
      statSuspicious.textContent = `${s.suspicious_pct}%`;
      statAccuracy.textContent = s.feedback_accuracy !== null ? `${s.feedback_accuracy}%` : "—";
    }

    if (histRes.ok) {
      const items = await histRes.json();
      historyList.innerHTML = "";
      if (items.length === 0) {
        historyList.innerHTML = `<li class="history-empty">No checks yet. Try one of the examples above.</li>`;
        return;
      }
      items.forEach((item) => {
        const li = document.createElement("li");
        const isScam = item.label === "SUSPICIOUS";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "history-item-btn";
        btn.innerHTML = `
          <span class="history-left">
            <span class="history-dot ${isScam ? "suspicious" : "safe"}" aria-hidden="true"></span>
            <span class="history-msg">${escapeHtml(item.message)}</span>
          </span>
          <span class="history-meta">
            <span class="history-conf">${item.confidence}%</span>
            <span>${escapeHtml(formatRelativeTime(item.created_at))}</span>
          </span>
        `;
        btn.addEventListener("click", () => {
          messageInput.value = item.message;
          updateCharCount();
          const cached = getCachedResult(item.id);
          if (cached) {
            renderResult(cached);
            resultCard.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
          } else {
            window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
            runCheck(item.message);
          }
        });
        li.appendChild(btn);
        historyList.appendChild(li);
      });
    }
  } catch {
    historyList.innerHTML = `<li class="history-empty">Recent checks unavailable.</li>`;
  }
}

/* ------------------------------------------------------------
   "How It Works" Mermaid Diagram & Pure CSS/SVG Comparison Chart
   ------------------------------------------------------------ */
async function renderMermaid(mermaidText) {
  if (!window.mermaid) {
    mermaidContainer.innerHTML = `<pre class="trace-json">${escapeHtml(mermaidText)}</pre>`;
    return;
  }
  const theme = document.documentElement.getAttribute("data-theme") === "light" ? "default" : "dark";
  mermaid.initialize({ startOnLoad: false, theme });
  const renderId = `arch-diagram-${Date.now()}`;
  const { svg } = await mermaid.render(renderId, mermaidText);
  mermaidContainer.innerHTML = svg;
}

function renderEvalBars(evalData) {
  if (!evalData || !evalData.ml_only || !evalData.full_pipeline) {
    evalCard.classList.add("hidden");
    return;
  }
  const ml = evalData.ml_only;
  const fp = evalData.full_pipeline;
  const mlAcc = (ml.accuracy * 100).toFixed(1);
  const fpAcc = (fp.accuracy * 100).toFixed(1);

  evalSubtitle.textContent = `${evalData.total_messages} held-out messages`;
  evalChart.innerHTML = `
    <div class="bar-group">
      <div class="bar-head">
        <span>ML-only (TF-IDF + LogisticRegression)</span>
        <span>${mlAcc}%</span>
      </div>
      <div class="bar-track" role="progressbar" aria-valuenow="${mlAcc}" aria-valuemin="0" aria-valuemax="100">
        <div class="bar-fill ml" style="width: ${mlAcc}%"></div>
      </div>
      <div class="bar-metrics-sub">Precision ${(ml.precision * 100).toFixed(1)}% &middot; Recall ${(ml.recall * 100).toFixed(1)}% &middot; F1 ${(ml.f1 * 100).toFixed(1)}%</div>
    </div>
    <div class="bar-group">
      <div class="bar-head">
        <span>Full Multi-Agent Pipeline</span>
        <span>${fpAcc}%</span>
      </div>
      <div class="bar-track" role="progressbar" aria-valuenow="${fpAcc}" aria-valuemin="0" aria-valuemax="100">
        <div class="bar-fill pipeline" style="width: ${fpAcc}%"></div>
      </div>
      <div class="bar-metrics-sub">Precision ${(fp.precision * 100).toFixed(1)}% &middot; Recall ${(fp.recall * 100).toFixed(1)}% &middot; F1 ${(fp.f1 * 100).toFixed(1)}%</div>
    </div>
  `;
  evalCard.classList.remove("hidden");
}

async function openHowItWorks(scrollToIt = false) {
  const isNowHidden = howPanel.classList.toggle("hidden");
  howToggle.setAttribute("aria-expanded", String(!isNowHidden));
  if (!isNowHidden && !howLoaded) {
    howLoaded = true;
    try {
      const [graphRes, metricsRes] = await Promise.all([
        fetch("/api/graph"),
        fetch("/api/metrics"),
      ]);
      if (graphRes.ok) {
        cachedMermaidText = await graphRes.text();
        await renderMermaid(cachedMermaidText);
      }
      if (metricsRes.ok) {
        const m = await metricsRes.json();
        renderEvalBars(m.eval);
      }
    } catch {
      mermaidContainer.textContent = "Could not load architecture diagram.";
    }
  }
  if (!isNowHidden && scrollToIt) {
    howPanel.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  }
}

howToggle.addEventListener("click", () => openHowItWorks(false));
howNavBtn.addEventListener("click", () => {
  if (howPanel.classList.contains("hidden")) {
    openHowItWorks(true);
  } else {
    howPanel.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  }
});

updateCharCount();
loadFooterData();
