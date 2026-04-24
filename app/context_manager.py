import re
from typing import Dict, Optional


FOLLOWUP_MARKERS = [
    "this", "that", "it", "these", "those",
    "the issue", "the problem", "the above",
    "that situation", "that topic"
]


def looks_like_followup(question: str) -> bool:
    q = question.lower().strip()

    if len(q.split()) <= 8 and any(marker in q for marker in FOLLOWUP_MARKERS):
        return True

    patterns = [
        r"\bof this\b",
        r"\bof that\b",
        r"\babout this\b",
        r"\babout that\b",
        r"\bsummarise .* this\b",
        r"\bsummarize .* this\b",
        r"\bwhat about this\b",
        r"\bwhat about that\b",
    ]

    return any(re.search(p, q) for p in patterns)


def rewrite_followup(question: str, session: Dict) -> str:
    last_resolved = session.get("last_resolved_question")
    last_topic = session.get("last_topic")
    last_question_type = session.get("last_question_type")

    if not last_resolved:
        return question

    q = question.strip()

    topic = last_topic or last_resolved

    # public views follow-up
    if re.search(r"(?i)summarise public views of this|summarize public views of this|summarise public views of that|summarize public views of that", q):
        return f"Summarize public views on {topic}"

    if re.search(r"(?i)what is your opinion of this|what do you think of this", q):
        return f"What is your opinion of {topic}?"

    if re.search(r"(?i)please summarise this|please summarize this", q):
        return f"Summarize {topic}"

    if re.search(r"(?i)what about this|what about that", q):
        return f"What about {topic}?"

    # generic pronoun replacement fallback
    resolved = q
    resolved = re.sub(r"\bthis\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bthat\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bit\b", topic, resolved, flags=re.IGNORECASE)

    return resolved


def derive_topic_from_question(question: str, analysis: Optional[Dict] = None) -> str:
    q = question.strip()

    # If it's a personal reflection/guidance question, preserve the human issue
    if analysis and analysis.get("question_type") in {"personal_guidance", "personal_opinion"}:
        return q.rstrip(" ?.")

    # Prefer entity if present
    if analysis:
        entities = analysis.get("entities", [])
        if entities:
            return entities[0]

    return q.rstrip(" ?.")