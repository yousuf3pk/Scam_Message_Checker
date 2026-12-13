# Product Requirements Document (PRD)

**Project:** Scam Message Checker | **Version:** 1.1 | **Date:** 14 December 2026

## 1. Purpose
Scam Message Checker tells a user whether an SMS or WhatsApp message is **SAFE** or **SUSPICIOUS**, explains why, and says what to do next. A Chrome extension can also watch chat pages and warn the user the moment a risky message arrives.

## 2. Problem
Scam messages (fake bank alerts, prize wins, fake government aid, courier fees, OTP theft) are common, and many are written in Roman Urdu, which standard spam filters handle poorly. Users get no explanation, so they cannot learn to spot scams.

## 3. Target users
- General smartphone and web-chat users who receive suspicious messages.
- Relatives checking messages for less technical family members.
- Students and evaluators reviewing the system.

## 4. Goals
- Give a clear verdict with confidence in a few seconds.
- Explain the verdict with specific red flags and plain-language advice.
- Work on English and Roman Urdu.
- Warn automatically on supported chat pages (opt-in).
- Demonstrate a multi-agent design that combines a classical ML classifier with LLM reasoning.
- Never crash: fall back to a rules + ML verdict if the LLM is unavailable.

## 5. Non-goals
- No user accounts or login.
- Does not read the phone's SMS app or the WhatsApp mobile app, and does not capture the whole screen.
- Does not block or report senders.
- No guarantee of perfect accuracy; it is decision support.

## 6. User stories
| ID | As a... | I want to... | So that... |
|---|---|---|---|
| US1 | User | paste a message and press Check | I know if it is a scam |
| US2 | User | see the red flags | I learn the warning signs |
| US3 | User | get advice | I avoid losing money or data |
| US4 | User | try example messages | I understand the tool quickly |
| US5 | User | rate a result correct or wrong | accuracy can be measured |
| US6 | User | be warned on chat pages automatically | I do not have to copy and paste |
| US7 | User | check selected text on any site | I can check messages anywhere |
| US8 | Presenter | see each agent's output and a live feed | I can demonstrate the design |

## 7. Functional requirements
| ID | Requirement | Priority |
|---|---|---|
| FR1 | Accept 1 to 2000 characters of text | Must |
| FR2 | Return label, confidence (0-100), summary, red flags, advice | Must |
| FR3 | Extract URLs, shortened links, suspicious URL signals, phone numbers, urgency words, money amounts, OTP/PIN/CNIC/password requests, impersonation keywords | Must |
| FR4 | Score the message with a trained ML classifier | Must |
| FR5 | Use LLM agents to analyse and produce the final verdict | Must |
| FR6 | Route simple cases on a fast path and ambiguous cases on a deep path | Should |
| FR7 | Save every check and all feedback in the database | Must |
| FR8 | Show history, statistics and the architecture diagram | Should |
| FR9 | Degrade gracefully to rules + ML when the LLM fails | Must |
| FR10 | Resist prompt injection inside messages | Must |
| FR11 | Cache repeated messages | Should |
| FR12 | Compare ML-only with the full pipeline on labelled test messages | Could |
| FR13 | Extension scans incoming messages on chat pages and shows a badge | Must |
| FR14 | Monitoring is opt-in with a visible ON/OFF switch | Must |
| FR15 | Only incoming messages are read | Must |
| FR16 | Clicking a badge opens the full multi-agent analysis | Must |
| FR17 | Right-click or Alt+Shift+S checks selected text on any site | Should |
| FR18 | Dashboard Live Feed shows messages caught by the extension | Should |
| FR19 | Demo chat page simulates incoming messages | Should |

## 8. Success metrics
- Classifier on the held-out English split: accuracy 99.1%, precision 98.1%, recall 95.7%, F1 96.9%.
- Full pipeline beats ML-only on the unseen evaluation set (see `app/eval/results.json`).
- Fast scan about 100 ms; full analysis a few seconds; cached answers near instant.
- No unhandled crash during the demo.

## 9. Risks and mitigations
| Risk | Mitigation |
|---|---|
| LLM rate limits or outage | Fallback model, cache, degraded mode |
| ML weak on Roman Urdu | Hand-written Roman Urdu training examples, rules, LLM deep path |
| Prompt injection | Message delimited and treated as data; injection test case |
| WhatsApp Web layout changes | Per-site adapters with fallbacks; right-click check; demo chat |
| Privacy concerns | Opt-in, incoming messages only, local backend, documented data flow |