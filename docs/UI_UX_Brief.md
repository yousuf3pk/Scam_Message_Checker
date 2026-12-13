# UI/UX Brief

**Project:** Scam Message Checker  
**Version:** 1.0  
**Date:** 11 December 2026  

## 1. Design Principles

Simple, trustworthy, fast to understand. A first-time user should reach a verdict in two actions: paste, then click.

## 2. Visual Style

- Modern dark theme by default with a light/dark toggle.
- Soft animated gradient glow (indigo, violet, cyan) behind the hero.
- Glass-style cards: translucent, thin border, blur, rounded corners.
- Font: Inter; gradient hero heading; muted secondary text.
- Colours: green for SAFE, red for SUSPICIOUS, indigo/violet accent for actions.

## 3. Screen Layout

1. **Header:** shield logo and name, theme toggle, "How it works" link.
2. **Hero and input card:** heading, subtitle, large textarea, character counter, three example chips (English scam, safe, Roman Urdu scam), Check message button (`Ctrl+Enter` also submits).
3. **Result card:** verdict badge, animated confidence gauge, summary, red-flag chips, advice callout, meta pills (latency, Fast or Deep path, scam type, degraded-mode warning), echoed message with highlighted URLs and keywords, feedback buttons.
4. **Agent pipeline timeline:** Extractor and ML Classifier in parallel, then Router, LLM Analyst, Verdict. Each node shows time and expands to show output; skipped nodes are greyed.
5. **Stats cards:** total checks, percent suspicious, feedback accuracy.
6. **Recent checks list:** coloured dots, truncated text, confidence and relative time.
7. **How it works:** architecture diagram and ML-only versus full-pipeline accuracy bars.

## 4. Interaction and States

| State | Behaviour |
|---|---|
| Empty | Placeholder text, disabled button until input present |
| Loading | Skeleton shimmer and rotating status text |
| Success | Animated card entrance, gauge counts up |
| Error | Friendly toast, no raw errors |
| Degraded | Visible warning pill explaining reduced analysis |
| No eval data | Comparison chart hidden |

## 5. Accessibility and Responsiveness

Labelled inputs, visible focus rings, sufficient contrast, keyboard navigation, `prefers-reduced-motion` respected, layout works down to 360 px.

## 6. Tone of Copy

Plain and calm. Advice is direct, for example: do not click the link, do not share your OTP, contact your bank using the number on your card.
