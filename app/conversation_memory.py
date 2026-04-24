from typing import Dict, List
import re
from datetime import datetime

MAX_TURNS = 10


SESSION_MEMORY: Dict[str, Dict] = {}


def get_session(session_id: str = "default") -> Dict:
    if session_id not in SESSION_MEMORY:
        SESSION_MEMORY[session_id] = {
            "turns": [],
            "summary": "",
            "last_topic": "",
        }
    return SESSION_MEMORY[session_id]


def add_turn(session_id: str, user_question: str, resolved_question: str, answer: str, plan: Dict):
    session = get_session(session_id)

    analysis = plan.get("analysis", {})

    session["turns"].append({
        "time": datetime.utcnow().isoformat(),
        "user_question": user_question,
        "resolved_question": resolved_question,
        "answer": answer,
        "question_type": analysis.get("question_type"),
        "answer_type": analysis.get("answer_type"),
        "topic": derive_topic(resolved_question, analysis),
    })

    session["turns"] = session["turns"][-MAX_TURNS:]
    session["last_topic"] = session["turns"][-1]["topic"]
    session["summary"] = build_light_summary(session["turns"])


def derive_topic(question: str, analysis: Dict) -> str:
    entities = analysis.get("entities", [])
    if entities:
        return entities[0]

    q = question.strip().rstrip("?.!")
    q = re.sub(r"(?i)^what is your opinion of\s+", "", q)
    q = re.sub(r"(?i)^summari[sz]e public views on\s+", "", q)
    return q[:180]


def build_light_summary(turns: List[Dict]) -> str:
    if not turns:
        return ""

    recent = turns[-5:]
    parts = []

    for t in recent:
        parts.append(
            f"User asked about {t.get('topic')}. "
            f"Question type: {t.get('question_type')}."
        )

    return " ".join(parts)


def looks_like_followup(question: str) -> bool:
    q = question.lower().strip()

    markers = [
        "this", "that", "it", "they", "them", "those", "these",
        "the above", "the issue", "the topic", "the previous answer",
        "explain more", "continue", "go deeper", "summarise this",
        "summarize this", "what about", "why is that"
    ]

    return any(m in q for m in markers) or len(q.split()) <= 6


def resolve_followup(question: str, session_id: str = "default") -> str:
    session = get_session(session_id)

    if not looks_like_followup(question):
        return question

    topic = session.get("last_topic") or ""
    summary = session.get("summary") or ""

    if not topic:
        return question

    q = question.strip()

    if re.search(r"(?i)summari[sz]e public views", q):
        return f"Summarize public views on {topic}"

    if re.search(r"(?i)explain more|go deeper|continue", q):
        return f"Explain more about {topic}. Conversation context: {summary}"

    if re.search(r"(?i)why is that|why", q):
        return f"Explain why this is the case regarding {topic}. Conversation context: {summary}"

    resolved = q
    resolved = re.sub(r"\bthis\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bthat\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bit\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bthey\b", topic, resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\bthem\b", topic, resolved, flags=re.IGNORECASE)

    return resolved