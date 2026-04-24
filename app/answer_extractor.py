from typing import List, Dict
import re


def extract_candidate_answers(question: str, evidence: List[Dict]) -> List[Dict]:
    q_terms = [t.lower().strip("?,.!") for t in question.split() if len(t) > 3]

    candidates = []

    for item in evidence:
        sentences = re.split(r'(?<=[.!?])\s+', item["text"])

        for sentence in sentences[:30]:
            lower_sentence = sentence.lower()

            score = sum(1 for term in q_terms if term in lower_sentence)

            # Boost sentences that contain strong signals
            if "is" in lower_sentence or "are" in lower_sentence:
                score += 1

            if "produced" in lower_sentence or "formed" in lower_sentence:
                score += 2

            if score > 2:
                candidates.append({
                    "sentence": sentence.strip(),
                    "score": score,
                    "title": item["title"],
                    "url": item["url"]
                })

    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[:5]