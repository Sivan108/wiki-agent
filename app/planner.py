from typing import Dict
from .question_analyzer import analyze_question
from .query_generator import generate_search_queries


def plan_question(question: str) -> Dict:
    analysis = analyze_question(question)
    question_type = analysis["question_type"]

    if question_type == "personal_guidance":
        search_queries = []
        response_style = "guidance"
    else:
        search_queries = generate_search_queries(analysis)

        if question_type == "personal_opinion":
            response_style = "subjective"
        elif question_type == "public_opinion_summary":
            response_style = "summary"
        elif question_type == "summary":
            response_style = "summary"
        elif question_type == "comparison":
            response_style = "comparison"
        elif question_type == "procedure":
            response_style = "procedure"
        elif analysis["answer_type"] in {"person", "date", "measurement", "numeric"}:
            response_style = "short_fact"
        elif question_type == "definition":
            response_style = "definition"
        else:
            response_style = "concise"

    return {
        "mode": question_type,
        "response_style": response_style,
        "search_queries": search_queries,
        "top_k_search": 3,
        "top_k_pages": 3,
        "entity_hint": analysis["entities"][0] if analysis["entities"] else None,
        "preferred_domains": [],
        "analysis": analysis,
    }