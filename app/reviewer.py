from typing import List, Dict


def review_evidence(question: str, evidence: List[Dict]) -> Dict:
    if not evidence:
        return {
            "sufficient": False,
            "reason": "No evidence retrieved",
            "confidence": "low",
        }

    top_keyword_score = evidence[0].get("score", 0)
    top_semantic_score = evidence[0].get("semantic_score", 0.0)
    total_length = sum(len(e.get("text", "")) for e in evidence)

    if total_length < 200:
        return {
            "sufficient": False,
            "reason": "Insufficient evidence length",
            "confidence": "low",
        }

    if top_keyword_score < 1 and top_semantic_score < 0.20:
        return {
            "sufficient": False,
            "reason": "Evidence too weakly related",
            "confidence": "low",
        }

    confidence = "high" if top_semantic_score >= 0.50 or top_keyword_score >= 5 else "medium"

    return {
        "sufficient": True,
        "reason": "Evidence appears sufficient",
        "confidence": confidence,
        "top_keyword_score": top_keyword_score,
        "top_semantic_score": round(top_semantic_score, 3),
    }