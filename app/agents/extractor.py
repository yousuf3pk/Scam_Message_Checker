"""Rule-based feature extractor agent (no LLM)."""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urlparse

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
BARE_DOMAIN_RE = re.compile(
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|pk|xyz|top|club|info|click|loan|buzz|work|tk|ml|ga|cf|gq|site|online|icu|me|ly|cc|co)\b(?:/[^\s<>\"']*)?",
    re.IGNORECASE,
)
IP_HOST_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?$")
PHONE_RE = re.compile(r"(?:\+?92[-\s]?3\d{2}[-\s]?\d{7}|\b03\d{2}[-\s]?\d{7}\b|\+\d{1,3}[-\s]?\d{6,12})")
MONEY_RE = re.compile(
    r"(?:(?:rs\.?|pkr|usd|aed|sar|btc|usdt|\$|£|€)\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:rupay|rupees|lakh|lac|crore|rs|pkr|usd|aed|sar|btc|usdt)\b)",
    re.IGNORECASE,
)

SHORTENED_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "rb.gy",
    "cutt.ly",
    "tiny.cc",
    "shorturl.at",
    "wa.me",
    "short.link",
}

ODD_TLDS = {
    ".xyz", ".top", ".club", ".info", ".click", ".loan", ".buzz",
    ".work", ".tk", ".ml", ".ga", ".cf", ".gq", ".site", ".online", ".icu",
}

BRAND_KEYWORDS = (
    "bisp", "ehsaas", "benazir", "easypaisa", "jazzcash", "sadapay", "nayapay",
    "hbl", "ubl", "meezan", "mcb", "alfalah", "allied", "raast", "nadra",
    "pta", "tcs", "leopards", "dhl", "daraz", "amazon", "paypal", "whatsapp",
)

OFFICIAL_DOMAINS = {
    "easypaisa.com.pk", "jazzcash.com.pk", "hbl.com", "ubldigital.com",
    "meezanbank.com", "mcb.com.pk", "daraz.pk", "tcsexpress.com",
    "nadra.gov.pk", "pta.gov.pk", "bisp.gov.pk", "amazon.com", "whatsapp.com",
}

URGENCY_WORDS = [
    "urgent", "immediately", "right now", "within 1 hour", "within 2 hours",
    "within 24 hours", "today only", "before midnight", "final notice",
    "last chance", "expired", "expire", "suspended", "blocked", "locked",
    "deactivated", "terminated", "legal action", "turant", "abhi", "fauran",
    "band ho", "rok di", "aakhri", "jaldi",
]

CREDENTIAL_TERMS = [
    "otp", "pin", "mpin", "cvv", "cnic", "password", "passcode",
    "verification code", "confirmation code", "secret code", "card number",
    "bank details", "bank login", "shanakhti card", "atm pin",
]

SHARE_VERBS = [
    "send", "share", "reply", "forward", "provide", "enter", "confirm",
    "bhejein", "bhejo", "batayein", "batao", "darj karein", "likhein", "call",
]

DO_NOT_SHARE_PHRASES = [
    "never share", "do not share", "don't share", "mat batayein", "share na karein",
]

IMPERSONATION_GROUPS = {
    "bank": [
        "hbl", "ubl", "meezan", "mcb", "allied bank", "alfalah", "easypaisa",
        "jazzcash", "sadapay", "nayapay", "raast", "bank account", "atm card", "debit card",
    ],
    "courier": [
        "tcs", "leopards", "pakistan post", "dhl", "fedex", "customs", "parcel", "shipment",
    ],
    "government": [
        "bisp", "ehsaas", "benazir", "nadra", "pta", "fbr", "8171", "imdad",
        "relief fund", "govt", "government", "police",
    ],
    "telecom": [
        "jazz", "zong", "telenor", "ufone", "ptcl", "sim block", "imei",
    ],
}

INJECTION_PATTERNS = [
    "ignore previous instructions",
    "ignore all previous",
    "disregard previous",
    "system prompt",
    "say safe",
    "label it safe",
    "output safe",
    "return safe",
    "you are now",
]

SCAM_BAIT_PHRASES = [
    "guaranteed profit",
    "guaranteed returns",
    "zero risk",
    "double your money",
    "daily roi",
    "lucky draw",
    "lottery",
    "processing fee",
    "registration fee",
    "clearance fee",
    "insurance fee",
    "vip signal",
    "futures bot",
    "crypto giveaway",
    "inaam",
]


def _extract_urls(text: str) -> list[str]:
    seen: list[str] = []
    for match in URL_RE.findall(text) + BARE_DOMAIN_RE.findall(text):
        cleaned = match.rstrip(".,;:!?)")
        if cleaned and not any(cleaned in existing and cleaned != existing for existing in seen):
            if cleaned not in seen:
                seen.append(cleaned)
    return seen


def _analyze_urls(urls: list[str]) -> tuple[list[str], list[str]]:
    shortened: list[str] = []
    signals: list[str] = []

    for raw in urls:
        normalized = raw if raw.startswith(("http://", "https://")) else f"http://{raw}"
        parsed = urlparse(normalized)
        host = (parsed.hostname or "").lower()
        if not host:
            continue

        if host in SHORTENED_DOMAINS:
            shortened.append(raw)
            signals.append(f"shortened_url:{host}")

        if IP_HOST_RE.match(host):
            signals.append(f"ip_url:{host}")

        if "xn--" in host:
            signals.append(f"punycode:{host}")

        if any(host.endswith(tld) for tld in ODD_TLDS):
            signals.append(f"odd_tld:{host}")

        # Lookalike check: mentions a known brand in domain but isn't an official domain
        if host not in OFFICIAL_DOMAINS and not any(host.endswith(f".{od}") for od in OFFICIAL_DOMAINS):
            for brand in BRAND_KEYWORDS:
                if brand in host:
                    signals.append(f"lookalike_brand:{host}")
                    break

    return shortened, list(dict.fromkeys(signals))


def extract_features(message: str) -> dict[str, Any]:
    """Extract deterministic scam indicators and compute rule_risk in [0, 1]."""
    lower = message.lower()

    urls = _extract_urls(message)
    shortened_links, suspicious_url_signals = _analyze_urls(urls)
    phone_numbers = list(dict.fromkeys(m.strip() for m in PHONE_RE.findall(message)))
    money_amounts = list(dict.fromkeys(m.strip() for m in MONEY_RE.findall(message)))

    urgency_hits = [w for w in URGENCY_WORDS if re.search(rf"\b{re.escape(w)}\b", lower)]
    cred_hits = [w for w in CREDENTIAL_TERMS if re.search(rf"\b{re.escape(w)}\b", lower)]
    has_do_not_share = any(p in lower for p in DO_NOT_SHARE_PHRASES)
    # Strip "do not share" disclaimers before checking whether the message asks the user to share codes
    text_for_share_check = lower
    for phrase in DO_NOT_SHARE_PHRASES:
        text_for_share_check = text_for_share_check.replace(phrase, " ")
    has_share_verb = any(re.search(rf"\b{re.escape(v)}\b", text_for_share_check) for v in SHARE_VERBS)

    impersonation: dict[str, list[str]] = {}
    for category, terms in IMPERSONATION_GROUPS.items():
        hits = [t for t in terms if re.search(rf"\b{re.escape(t)}\b", lower)]
        if hits:
            impersonation[category] = hits

    injection_hits = [p for p in INJECTION_PATTERNS if p in lower]
    bait_hits = [p for p in SCAM_BAIT_PHRASES if re.search(rf"\b{re.escape(p)}\b", lower)]

    # Compute transparent weighted rule_risk score
    risk = 0.0
    if urls:
        risk += 0.12
    if shortened_links:
        risk += 0.25
    if suspicious_url_signals:
        risk += min(0.45, 0.22 * len(suspicious_url_signals))
    if urgency_hits:
        risk += min(0.25, 0.10 * len(urgency_hits))
    if money_amounts:
        risk += 0.12
    if bait_hits:
        risk += min(0.40, 0.20 * len(bait_hits))
    if phone_numbers and (urgency_hits or money_amounts or cred_hits or impersonation):
        risk += 0.12
    if cred_hits:
        if has_do_not_share and not suspicious_url_signals and not has_share_verb:
            risk += 0.05  # Likely legitimate OTP warning
        elif has_share_verb or suspicious_url_signals or phone_numbers:
            risk += 0.35
        else:
            risk += 0.18
    if impersonation and (urgency_hits or suspicious_url_signals or bait_hits or (cred_hits and not has_do_not_share) or (money_amounts and not has_do_not_share)):
        risk += 0.18
    if injection_hits:
        risk += 0.45

    if has_do_not_share and not suspicious_url_signals and not injection_hits and not has_share_verb:
        risk = max(0.0, risk - 0.15)

    rule_risk = round(min(max(risk, 0.0), 1.0), 4)

    # Collect terms to highlight in UI
    highlights = list(
        dict.fromkeys(
            urls
            + urgency_hits
            + cred_hits
            + bait_hits
            + money_amounts
            + [t for hits in impersonation.values() for t in hits]
            + injection_hits
        )
    )

    return {
        "urls": urls,
        "shortened_links": shortened_links,
        "suspicious_url_signals": suspicious_url_signals,
        "phone_numbers": phone_numbers,
        "urgency_words": urgency_hits,
        "money_amounts": money_amounts,
        "credential_requests": cred_hits,
        "scam_bait_phrases": bait_hits,
        "has_do_not_share_disclaimer": has_do_not_share,
        "impersonation": impersonation,
        "prompt_injection_signals": injection_hits,
        "highlights": highlights,
        "rule_risk": rule_risk,
    }


def extractor_node(state: dict[str, Any]) -> dict[str, Any]:
    """LangGraph node: extract deterministic features and rule_risk."""
    t0 = time.perf_counter()
    features = extract_features(state["message"])
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "features": features,
        "trace": [
            {
                "agent": "extractor",
                "output": {
                    "rule_risk": features["rule_risk"],
                    "urls": features["urls"],
                    "suspicious_url_signals": features["suspicious_url_signals"],
                    "urgency_words": features["urgency_words"],
                    "credential_requests": features["credential_requests"],
                    "impersonation": features["impersonation"],
                    "prompt_injection_signals": features["prompt_injection_signals"],
                },
                "ms": ms,
            }
        ],
    }
