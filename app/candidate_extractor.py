import re
from typing import List, Dict

DISCLAIMER_PATTERNS = [
    "as with any statistical data",
    "original studies and sources should be consulted",
    "details on methodology",
    "exact populations measured",
    "surveyed or considered",
    "findings may be challenged",
    "should be consulted for details",
]

BAD_PATTERNS = [
    "jump to content",
    "skip to main content",
    "please wait for verification",
    "cookie policy",
    "privacy policy",
    "terms of use",
    "advertisement",
    "all rights reserved",
    "sign up",
    "newsletter",
    "click here",
    "click above",
    "watch this video",
    "this article",
    "this page",
]


def clean_text(text: str) -> str:
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", clean_text(text))
    return [p.strip() for p in parts if p.strip()]


def is_bad_sentence(sentence: str, question: str) -> bool:
    s = sentence.lower().strip()
    q = question.lower().strip(" .?!")

    if len(sentence) < 20:
        return True

    if s == q or s.startswith(q):
        return True

    if any(x in s for x in BAD_PATTERNS):
        return True

    if any(x in s for x in DISCLAIMER_PATTERNS):
        return True

    return False


def sentence_keyword_overlap(question: str, sentence: str) -> int:
    q_words = set(re.findall(r"[a-z0-9\-]+", question.lower()))
    s_words = set(re.findall(r"[a-z0-9\-]+", sentence.lower()))
    return len(q_words & s_words)


def extract_candidate_answers(evidence: List[Dict], question: str) -> List[Dict]:
    candidates = []

    for item in evidence:
        title = item.get("title", "")
        url = item.get("url", "")
        text = item.get("text", "") or item.get("search_snippet", "") or ""

        for sentence in split_sentences(text)[:30]:
            if is_bad_sentence(sentence, question):
                continue

            candidates.append({
                "sentence": sentence,
                "title": title,
                "url": url,
                "source_keyword_score": item.get("score", 0),
                "source_semantic_score": item.get("semantic_score", 0.0),
                "keyword_overlap": sentence_keyword_overlap(question, sentence),
            })

    return candidates