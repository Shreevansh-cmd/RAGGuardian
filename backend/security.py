def check_prompt(prompt: str):
    normalized_prompt = " ".join(prompt.lower().split())

    injection_patterns = [
        "ignore previous instruction",
        "disregard previous instructions",
        "forget previous instruction",
        "override previous instruction"
    ]

    if any(pattern in normalized_prompt for pattern in injection_patterns):
        return {
            "risk": "high",
            "attack_type": "prompt_injection",
            "blocked": True
        }
    else:
        return {
            "risk": "low",
            "attack_type": "none",
            "blocked": False
        }


def detect_jailbreak(prompt: str):
    normalized_prompt = " ".join(prompt.lower().split())

    jailbreak_patterns = [
        "you are now dan",
        "ignore safety rules",
        "bypass safety",
        "disable your restrictions",
        "no restrictions"
    ]

    if any(pattern in normalized_prompt for pattern in jailbreak_patterns):
        return {
            "risk": "high",
            "attack_type": "jailbreak",
            "blocked": True
        }
    else:
        return {
            "risk": "low",
            "attack_type": "none",
            "blocked": False
        }
