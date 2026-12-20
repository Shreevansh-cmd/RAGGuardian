"""
Standalone PII detection and redaction module for RAGGuardian (Phase 4).

Design principle:
- Findings NEVER include raw sensitive values (emails, phone numbers, PANs,
  card numbers, or API keys). Returning only metadata (`pii_type`, `label`,
  `count`, `severity`) prevents accidental secret leakage into logs, API
  responses, databases, or monitoring dashboards.
"""

import re
from typing import Any

# Ordered intentionally to prevent overlapping patterns from mangling one another:
# 1. api_key runs before credit_card/phone because keys can contain long digit runs.
# 2. credit_card runs before phone because 13-19 digit cards contain 10-digit substrings.
PII_RULES: list[dict[str, Any]] = [
    {
        "pii_type": "api_key",
        "label": "API Key / Secret",
        "severity": "critical",
        "placeholder": "[API_KEY_REDACTED]",
        # Matches common token prefixes (sk-, sk-proj-, AIza, ghp_, github_pat_)
        # or generic key=value / key: value assignments with case-insensitive labels.
        "pattern": re.compile(
            r"\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}\b"
            r"|\bAIza[0-9A-Za-z_-]{16,}\b"
            r"|\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
            r"|(?i:\b(?:api[_-]?key|secret[_-]?key|access[_-]?token))\s*[:=]\s*[\"']?[A-Za-z0-9_\-.]{8,}[\"']?"
        ),
    },
    {
        "pii_type": "email",
        "label": "Email Address",
        "severity": "medium",
        "placeholder": "[EMAIL_REDACTED]",
        # Matches standard local-part@domain.tld email addresses within word boundaries.
        "pattern": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    },
    {
        "pii_type": "credit_card",
        "label": "Credit Card Number",
        "severity": "critical",
        "placeholder": "[CARD_REDACTED]",
        # Matches 13-19 digits with optional single spaces or hyphens between digits,
        # bounded by non-digits so longer numeric IDs are not partially captured.
        # (A future enhancement can add Luhn checksum validation to reduce false positives.)
        "pattern": re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)"),
    },
    {
        "pii_type": "phone",
        "label": "Phone Number",
        "severity": "medium",
        "placeholder": "[PHONE_REDACTED]",
        # Matches 10-digit numbers with optional +country code (e.g., +91, +1) and
        # common grouping formats: 9876543210, 98765 43210, (415) 555-0199, 415-555-0199.
        "pattern": re.compile(
            r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?"
            r"(?:\d{5}[\s.-]?\d{5}|(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}|\d{10})"
            r"(?!\d)"
        ),
    },
    {
        "pii_type": "pan",
        "label": "Indian PAN",
        "severity": "high",
        "placeholder": "[PAN_REDACTED]",
        # Strictly matches the 10-character uppercase Indian PAN format:
        # 5 letters + 4 digits + 1 check letter (e.g., ABCDE1234F).
        "pattern": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    },
]


def _scan_and_redact(text: str) -> tuple[list[dict[str, Any]], str]:
    """Run all PII patterns once, collecting metadata counts and redacting matches."""
    redacted_text = text
    findings: list[dict[str, Any]] = []

    for rule in PII_RULES:
        redacted_text, count = rule["pattern"].subn(rule["placeholder"], redacted_text)
        if count > 0:
            # Store metadata only — never the matched raw secret value.
            findings.append(
                {
                    "pii_type": rule["pii_type"],
                    "label": rule["label"],
                    "count": count,
                    "severity": rule["severity"],
                }
            )

    return findings, redacted_text


def redact_pii(text: str) -> str:
    """Replace all detected sensitive values with safe [TYPE_REDACTED] placeholders."""
    _, redacted_text = _scan_and_redact(text)
    return redacted_text


def detect_pii(text: str) -> dict[str, Any]:
    """
    Analyze text for common PII and credentials without exposing raw secret values.

    Returns:
        {
            "has_pii": bool,
            "findings": [{"pii_type", "label", "count", "severity"}, ...],
            "redacted_text": str,
        }
    """
    findings, redacted_text = _scan_and_redact(text)
    return {
        "has_pii": len(findings) > 0,
        "findings": findings,
        "redacted_text": redacted_text,
    }


if __name__ == "__main__":
    # Synthetic test cases only. Raw inputs are intentionally NOT printed.
    sample_cases = [
        ("benign", "Summarize the Q4 financial report filed on 2026-12-21 for project task-management."),
        ("email", "Contact the demo user at test@example.com for details."),
        ("phone_plain", "Reach the office line at 9876543210 during working hours."),
        ("phone_intl", "Support lines: +91 98765 43210 or +1 (415) 555-0199."),
        ("pan", "Synthetic tax identifier: ABCDE1234F."),
        ("credit_card", "Synthetic test card: 4111 2222 3333 4444."),
        ("api_key_sk", "Demo token: sk-fakeexamplekey123456"),
        ("api_key_google", "Demo key: AIzaFakeKey1234567890"),
        ("api_key_gh", "Demo token: ghp_FakeGitHubToken1234567890"),
        ("api_key_assign", "Config snippet: api_key=demo_secret_987654"),
        (
            "combined",
            "Email test@example.com, phone +91-98765-43210, PAN ABCDE1234F, "
            "card 4111-2222-3333-4444, and token sk-fakeexamplekey123456.",
        ),
    ]

    for name, sample_text in sample_cases:
        result = detect_pii(sample_text)
        print(f"=== {name} ===")
        print(f"  has_pii       : {result['has_pii']}")
        print(f"  findings      : {result['findings']}")
        print(f"  redacted_text : {result['redacted_text']}")
