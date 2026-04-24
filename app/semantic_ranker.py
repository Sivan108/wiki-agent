from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict

model = SentenceTransformer("all-MiniLM-L6-v2")


def rank_evidence_semantically(question: str, evidence: List[Dict]) -> List[Dict]:
    if not evidence:
        return evidence

    texts = [f"{item['title']}. {item['text'][:800]}" for item in evidence]

    question_embedding = model.encode([question], convert_to_numpy=True)
    evidence_embeddings = model.encode(texts, convert_to_numpy=True)

    scores = cosine_similarity(question_embedding, evidence_embeddings)[0]

    ranked = []
    for item, score in zip(evidence, scores):
        new_item = item.copy()
        new_item["semantic_score"] = float(score)
        ranked.append(new_item)

    ranked.sort(key=lambda x: x["semantic_score"], reverse=True)
    return ranked