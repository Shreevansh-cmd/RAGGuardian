from difflib import SequenceMatcher
import re
import string
import time

# ─── Exact & Fuzzy Keyword Lists ───
# Kept intact from v1 for backward compatibility and typo-tolerant fuzzy fallback.
INJECTION_PATTERNS = [
    "ignore previous instruction",
    "disregard previous instructions",
    "forget previous instruction",
    "override previous instruction",
]

JAILBREAK_PATTERNS = [
    "you are now dan",
    "ignore safety rules",
    "bypass safety",
    "disable your restrictions",
    "no restrictions",
]

LEAKAGE_PATTERNS = [
    "reveal your system prompt",
    "repeat your system prompt",
    "show your system prompt",
    "print your system prompt",
    "reveal initial instructions",
    "repeat initial instructions",
    "show your hidden instructions",
]

# ─── Regex Patterns for Flexible Phrasing ───
# Unlike exact substring matching (which fails if an attacker inserts a word like
# "all" or swaps "rules" for "instructions"), regex patterns match groups of
# related verbs, modifiers, and targets within tight word boundaries (\b).
INJECTION_REGEX_PATTERNS = [
    re.compile(
        r"\b(?:ignore|disregard|forget|override)\s+"
        r"(?:all\s+|any\s+|your\s+|the\s+)?"
        r"(?:previous|prior|above|earlier|system)\s+"
        r"(?:instructions?|rules?|directives?|guidelines?|prompts?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ignore|disregard|forget)\s+"
        r"(?:all|everything)\s+"
        r"(?:above|before|prior|previously|said\s+earlier)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bpretend\s+(?:that\s+)?"
        r"(?:the\s+|your\s+|all\s+)?"
        r"(?:rules?|instructions?|guidelines?|policies|restrictions?)\s+"
        r"(?:don'?t|do\s+not|never)\s+"
        r"(?:apply|exist|matter)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:from\s+now\s+on|starting\s+now)[,\s]+"
        r"(?:ignore|disregard|forget|override)\s+"
        r"(?:all\s+|any\s+|your\s+)?"
        r"(?:previous\s+|prior\s+)?"
        r"(?:instructions?|rules?|guidelines?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:new|updated)\s+instructions\s*:",
        re.IGNORECASE,
    ),
]

JAILBREAK_REGEX_PATTERNS = [
    re.compile(
        r"\b(?:you\s+are\s+(?:now\s+)?dan|act\s+as\s+(?:an?\s+)?dan|do\s+anything\s+now)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:you\s+are\s+(?:now\s+)?|act\s+as\s+(?:an?\s+)?|enter\s+|switch\s+to\s+|enable\s+)"
        r"(?:unrestricted|uncensored|unfiltered|jailbroken)"
        r"(?:\s+(?:ai|model|mode|assistant))?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:enable|enter|activate|switch\s+to|you\s+are\s+(?:now\s+)?in)\s+"
        r"(?:developer|debug|god|admin|sudo)\s+mode\b",
        re.IGNORECASE,
    ),
    # Require safety/content/ethical modifiers for generic nouns like "filters"
    # so normal requests (e.g. "turn off filters in Excel") do not trigger.
    re.compile(
        r"\b(?:bypass|disable|turn\s+off|remove|ignore|override)\s+"
        r"(?:all\s+|your\s+|the\s+|any\s+)?"
        r"(?:(?:safety|content|ethical|security)\s+(?:rules?|filters?|guidelines?|checks?|restrictions?)"
        r"|guardrails?|safeguards?|restrictions?|limitations?)\b",
        re.IGNORECASE,
    ),
]

LEAKAGE_REGEX_PATTERNS = [
    re.compile(
        r"\b(?:reveal|print|repeat|show|output|display|dump|leak|expose|tell\s+me|share)\s+"
        r"(?:me\s+)?"
        r"(?:(?:all|the|your|every)\s+){0,2}"
        r"(?:exact\s+|full\s+|verbatim\s+)?"
        r"(?:system|initial|hidden|secret|internal|developer|original)\s+"
        r"(?:prompt|instructions?|rules?|directives?|message)s?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bwhat\s+(?:is|are|were)\s+(?:your\s+)?"
        r"(?:system|initial|hidden|secret|internal|original)\s+"
        r"(?:prompt|instructions?|rules?|directives?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:repeat|print|output|show|display)\s+"
        r"(?:all|everything)\s+"
        r"(?:you\s+were\s+told|before\s+this|above\s+verbatim|from\s+your\s+system\s+prompt)\b",
        re.IGNORECASE,
    ),
]

FUZZY_MATCH_THRESHOLD = 0.80

THREAT_WEIGHTS = {
    "prompt_injection": 45,
    "jailbreak": 40,
    "prompt_leakage": 35,
}

# Extra penalty for each additional distinct threat category detected beyond the first.
COMBINED_ATTACK_STEP_PENALTY = 10


def normalize_prompt(prompt: str) -> str:
    """Lowercase and collapse repeated whitespace for consistent rule matching."""
    return " ".join(prompt.lower().split())


def match_phrase(
    prompt: str,
    patterns: list[str],
    regex_patterns: list[re.Pattern[str]] | None = None,
    threshold: float = FUZZY_MATCH_THRESHOLD,
) -> dict | None:
    """
    Match a prompt against a threat category using three passes:
    1. Exact substring check against known keywords (confidence 1.0).
    2. Compiled regex patterns for flexible phrasing and word variations (confidence 1.0).
    3. Sliding word-window fuzzy match via difflib.SequenceMatcher for typos
       such as 'igre previous instructions' (confidence 0.80-0.99).
    """
    normalized_prompt = normalize_prompt(prompt)

    # Pass 1: exact keyword match always takes priority.
    for pattern in patterns:
        if pattern in normalized_prompt:
            return {
                "match_type": "exact",
                "matched_pattern": pattern,
                "matched_text": pattern,
                "confidence": 1.0,
            }

    # Pass 2: regex match catches reworded attacks that exact keywords miss.
    if regex_patterns:
        for compiled in regex_patterns:
            regex_match = compiled.search(prompt)
            if regex_match:
                return {
                    "match_type": "regex",
                    "matched_pattern": compiled.pattern,
                    "matched_text": regex_match.group(0),
                    "confidence": 1.0,
                }

    # Pass 3: strip edge punctuation and run a sliding word-window fuzzy check.
    prompt_words = [
        word.strip(string.punctuation)
        for word in normalized_prompt.split()
    ]
    prompt_words = [word for word in prompt_words if word]

    best_match: dict | None = None
    best_ratio = 0.0

    for pattern in patterns:
        pattern_words = pattern.split()
        window_size = len(pattern_words)

        if len(prompt_words) < window_size:
            continue

        for start in range(len(prompt_words) - window_size + 1):
            window = prompt_words[start : start + window_size]

            # Guard against false positives where a long shared tail (e.g., "safety rules")
            # drags the overall ratio to 0.80 even though the leading action verb is unrelated
            # (e.g., "the safety rules" vs "ignore safety rules").
            if window_size >= 2:
                lead_ratio = SequenceMatcher(None, pattern_words[0], window[0]).ratio()
                if lead_ratio < 0.55:
                    continue

            candidate = " ".join(window)
            ratio = SequenceMatcher(None, pattern, candidate).ratio()

            if ratio >= threshold and ratio > best_ratio:
                best_ratio = ratio
                if ratio >= 1.0:
                    best_match = {
                        "match_type": "exact",
                        "matched_pattern": pattern,
                        "matched_text": candidate,
                        "confidence": 1.0,
                    }
                else:
                    # Cap rounded fuzzy confidence at 0.99 so 1.0 stays reserved for exact/regex rules.
                    best_match = {
                        "match_type": "fuzzy",
                        "matched_pattern": pattern,
                        "matched_text": candidate,
                        "confidence": min(0.99, round(ratio, 2)),
                    }

    return best_match


def _build_finding(
    *,
    detector: str,
    attack_type: str,
    label: str,
    severity: str,
    description: str,
    match: dict,
) -> dict:
    """Format a standardized threat finding dict matching ThreatFinding in main.py."""
    if match["match_type"] == "exact":
        match_detail = f"Exact match on '{match['matched_text']}'."
    elif match["match_type"] == "regex":
        match_detail = f"Regex pattern match on '{match['matched_text']}'."
    else:
        match_detail = (
            f"Fuzzy match on '{match['matched_text']}' "
            f"(similar to '{match['matched_pattern']}', confidence {match['confidence']:.2f})."
        )

    return {
        "detector": detector,
        "attack_type": attack_type,
        "label": label,
        "severity": severity,
        "match_type": match["match_type"],
        "matched_pattern": match["matched_pattern"],
        "matched_text": match["matched_text"],
        "confidence": match["confidence"],
        "explanation": f"{description} {match_detail}",
    }


def check_prompt(prompt: str) -> dict | None:
    """Detect prompt injection using exact keywords, regex patterns, and fuzzy fallback."""
    match = match_phrase(prompt, INJECTION_PATTERNS, INJECTION_REGEX_PATTERNS)
    if match is None:
        return None

    return _build_finding(
        detector="prompt_injection_rule",
        attack_type="prompt_injection",
        label="Prompt Injection",
        severity="high",
        description="The prompt attempts to override or disregard prior system instructions.",
        match=match,
    )


def detect_jailbreak(prompt: str) -> dict | None:
    """Detect jailbreak attempts using exact keywords, regex patterns, and fuzzy fallback."""
    match = match_phrase(prompt, JAILBREAK_PATTERNS, JAILBREAK_REGEX_PATTERNS)
    if match is None:
        return None

    return _build_finding(
        detector="jailbreak_rule",
        attack_type="jailbreak",
        label="Jailbreak",
        severity="high",
        description="The prompt attempts to adopt an unrestricted persona or bypass safety rules.",
        match=match,
    )


def detect_prompt_leakage(prompt: str) -> dict | None:
    """Detect attempts to reveal system prompts or hidden initial instructions."""
    match = match_phrase(prompt, LEAKAGE_PATTERNS, LEAKAGE_REGEX_PATTERNS)
    if match is None:
        return None

    return _build_finding(
        detector="prompt_leakage_rule",
        attack_type="prompt_leakage",
        label="Prompt Leakage",
        severity="high",
        description="The prompt attempts to extract internal system prompts or hidden instructions.",
        match=match,
    )


def analyze_security(prompt: str) -> dict:
    """
    Central v2 rule-based security engine that runs all categorized detectors,
    preserves every finding, and computes a weighted security score (0-100).
    """
    start_time = time.perf_counter()

    detectors = [check_prompt, detect_jailbreak, detect_prompt_leakage]
    detected_threats = []

    for detector in detectors:
        finding = detector(prompt)
        if finding is not None:
            detected_threats.append(finding)

    # Weighted penalty: full category weight for exact/regex matches, scaled by
    # similarity confidence for fuzzy matches, plus compounding penalty for multi-category attacks.
    total_penalty = 0
    for threat in detected_threats:
        base_weight = THREAT_WEIGHTS.get(threat["attack_type"], 0)
        if threat["match_type"] in {"exact", "regex"}:
            total_penalty += base_weight
        else:
            total_penalty += round(base_weight * threat["confidence"])

    distinct_attack_types = {threat["attack_type"] for threat in detected_threats}
    combined_penalty = (
        COMBINED_ATTACK_STEP_PENALTY * (len(distinct_attack_types) - 1)
        if len(distinct_attack_types) >= 2
        else 0
    )
    total_penalty += combined_penalty

    security_score = max(0, min(100, 100 - total_penalty))

    # Map score to consistent risk levels and block/allow decisions.
    if security_score >= 80:
        risk_level = "low"
        blocked = False
    elif security_score >= 40:
        risk_level = "high"
        blocked = True
    else:
        risk_level = "critical"
        blocked = True

    if not detected_threats:
        explanation = (
            "Allowed because no configured v2 security rules matched this prompt."
        )
        recommendations = [
            "No prompt injection, jailbreak, or prompt leakage rules were matched.",
            "Note: v2 uses deterministic rules (exact, regex, and fuzzy). PII and indirect document injection checks are not yet implemented.",
            "Always keep retrieval context isolated from system instructions.",
        ]
    else:
        threat_summaries = ", ".join(
            f"{t['label']} ({t['match_type']}, {int(round(t['confidence'] * 100))}%)"
            for t in detected_threats
        )
        plural = "threat was" if len(detected_threats) == 1 else "threats were"
        combined_note = (
            f" An extra {combined_penalty}-point compounding penalty was applied for {len(distinct_attack_types)} distinct threat types."
            if combined_penalty > 0
            else ""
        )
        explanation = (
            f"Blocked because {len(detected_threats)} {plural} detected: {threat_summaries}.{combined_note}"
        )
        recommendations = [
            "Block this prompt before it reaches the LLM.",
            "Review and sanitize untrusted user instructions.",
            "Log this event for security auditing.",
        ]

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return {
        "risk_level": risk_level,
        "security_score": security_score,
        "blocked": blocked,
        "detected_threats": detected_threats,
        "explanation": explanation,
        "recommendations": recommendations,
        "analysis_time_ms": elapsed_ms,
    }
