from typing import Dict
import re


def is_probably_wikipedia_question(question: str) -> Dict:
    q = question.strip().lower()

    # obvious personal/company/local/private queries
    blocked_patterns = [
        r"\bmy company\b",
        r"\bmy business\b",
        r"\bour company\b",
        r"\bai catalyst studio\b",
        r"\bwho am i\b",
        r"\bwhat company is\b",
        r"\bwhere do i work\b",
        r"\bmy father\b",
        r"\bmy mother\b",
        r"\bmy son\b",
        r"\bmy daughter\b",
        r"\bmy wife\b",
        r"\bmy husband\b",
    ]

    for pattern in blocked_patterns:
        if re.search(pattern, q):
            return {
                "allowed": False,
                "reason": "This looks like a private, local, or non-Wikipedia-specific question."
            }

    # very short public knowledge questions are usually okay
    public_signals = [
        "what is",
        "who is",
        "who was",
        "when was",
        "where is",
        "define",
        "history of",
        "compare",
    ]

    if any(q.startswith(signal) for signal in public_signals):
        return {
            "allowed": True,
            "reason": "This looks like a public-knowledge question suitable for Wikipedia."
        }

    return {
        "allowed": True,
        "reason": "No obvious private/local pattern detected."
    }