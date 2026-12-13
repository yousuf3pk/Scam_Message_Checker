# UI/UX Brief

**Project:** Scam Message Checker | **Version:** 1.1 | **Date:** 14 December 2026

## 1. Principles
Simple, trustworthy, fast to understand. A first-time user reaches a verdict in two actions: paste, then click.

## 2. Visual style
- "Security command center": clean off-white canvas by default with a dark mode toggle (choice remembered).
- One accent (teal) with red for threats and amber for caution.
- Rounded cards, thin borders, soft shadows. Font: Plus Jakarta Sans with system fallbacks.
- Motion is short and meaningful (gauge count-up, slide-in feed items, pipeline lighting up); disabled under reduced-motion settings.

## 3. Navigation
Left sidebar on desktop, bottom tab bar on mobile. Views: **Checker**, **Live feed**, **History**, **How it works**, **Extension**. Hash routing (`#checker`, `#feed`, ...).

## 4. Views
**Checker**
- Stats row: messages checked (with a 24-hour sparkline), flagged suspicious, share suspicious, feedback accuracy.
- Input card: large textarea, character counter, three example chips (English scam, safe, Roman Urdu scam), Check button, Ctrl+Enter shortcut.
- Result card: verdict badge (pulsing red for SUSPICIOUS), animated confidence gauge, summary, red-flag chips, advice callout, meta pills (latency, Fast/Deep path, scam type, degraded-mode warning), the original message with URLs and keywords highlighted, an agent pipeline timeline, and a "Was this correct?" control.
- Pipeline timeline: Extractor and ML classifier in parallel, then Router, LLM analyst, Verdict. Nodes light up in sequence, show timing, expand on click to show their output; skipped nodes are dashed and greyed.

**Live feed:** list refreshed every 3 seconds; each row has a source tag (WA, GM, DEMO, SEL, POP, WEB), risk colour, truncated message, confidence and time ago. New rows slide in. Clicking opens the full analysis.

**History:** last 50 checks in the same row style.

**How it works:** architecture diagram, accuracy bars for ML-only versus full pipeline (hidden if no evaluation exists), classifier metrics.

**Extension:** four install steps and a link to the demo chat.

## 5. Extension UI
- **Popup (340 px):** ON/OFF switch, backend status, today's counters (scanned, careful, scam), last 5 flagged messages, a manual check box, backend URL field, dashboard link.
- **On pages:** amber "Be careful" and red "Possible scam" badges with outlines on risky incoming messages; a toast for high risk; a floating result card (Shadow DOM, so site styles cannot affect it) with verdict, confidence, flags, advice, path and feedback buttons.
- Toolbar icon shows "ON" while monitoring.

## 6. States
| State | Behaviour |
|---|---|
| Empty input | Friendly toast asking for a message |
| Loading | Skeleton shimmer and rotating status text |
| Success | Card animates in; gauge counts up |
| Error | Toast with a readable message, never a raw stack trace |
| Backend offline | Popup shows "Backend offline"; page shows a warning toast |
| Degraded | Pill explaining AI was unavailable and rules + classifier were used |

## 7. Accessibility and responsiveness
Labelled controls, visible focus rings, adequate contrast in both themes, keyboard navigation, live regions for results, usable down to 360 px.

## 8. Copy tone
Plain and calm. Advice is direct: do not click the link, do not share your OTP, contact the bank using the number on your card.