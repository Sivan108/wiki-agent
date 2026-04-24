from typing import Dict, List
import re
print("ANSWER_RANKER.PY LOADED")

def keyword_overlap_score(keywords: List[str], sentence: str) -> int:
    s = sentence.lower()
    return sum(1 for k in keywords if k.lower() in s)


def answer_type_score(answer_type: str, sentence: str, analysis: Dict) -> int:
    s = sentence.lower()
    score = 0

    if answer_type == "person":
        if re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", sentence):
            score += 6

    elif answer_type == "date":
        if re.search(r"\b(1[5-9]\d{2}|20\d{2}|21\d{2})\b", sentence):
            score += 6

    elif answer_type == "measurement":
        subtype = analysis.get("measurement_subtype")
        required_units = analysis.get("required_units", [])
        forbidden_units = analysis.get("forbidden_units", [])

        if required_units and any(u in s for u in required_units):
            score += 10

        if forbidden_units and any(u in s for u in forbidden_units):
            score -= 10

        if subtype == "height":
            if any(w in s for w in ["height", "tall", "stature"]):
                score += 5

        elif subtype == "weight":
            if any(w in s for w in ["weight", "mass"]):
                score += 5

        if re.search(r"\d+(?:\.\d+)?\s?(cm|m|kg|%)\b", s):
            score += 3

    elif answer_type == "numeric":
        if re.search(r"\d[\d,\.]*", sentence):
            score += 6

        if re.search(r"(R\s?\d[\d,\.]*|\$\s?\d[\d,\.]*)", sentence):
            score += 7

        if re.search(r"\d+(?:\.\d+)?\s?(cm|m|kg|%)\b", s):
            score += 3

    elif answer_type == "composition":
        patterns = [
            "made of",
            "composed of",
            "consists of",
            "constructed from",
            "ceramic",
            "silica",
            "steel",
            "carbon",
            "alloy",
            "aluminum",
            "aluminium",
        ]
        score += sum(3 for p in patterns if p in s)

    elif answer_type == "definition":
        if " is " in s:
            score += 5
        if " refers to " in s or " means " in s:
            score += 4

    elif answer_type == "organization":
        if any(w in s for w in ["company", "organization", "organisation"]):
            score += 5

    elif answer_type == "location":
        if "located" in s or " in " in s:
            score += 3

    elif answer_type == "procedure":
        procedure_markers = [
            "prepare",
            "combine",
            "mix",
            "add",
            "place",
            "put",
            "heat",
            "cook",
            "bake",
            "stir",
            "cover",
            "remove",
            "serve",
            "preheat",
        ]
        if any(marker in s for marker in procedure_markers):
            score += 6

    else:
        if " is " in s:
            score += 2

    return score


def constraint_alignment_score(sentence: str, analysis: Dict) -> int:
    s = sentence.lower()
    constraints = analysis.get("constraints", {})

    population = constraints.get("population")
    geography = constraints.get("geography")
    subgroups = constraints.get("requested_subgroups", [])
    broad_scope = constraints.get("broad_scope", True)

    score = 0

    if population:
        score += 4 if population in s else -3

    if geography:
        score += 4 if geography in s else -3

    for subgroup in subgroups:
        score += 6 if subgroup in s else -6

    subgroup_markers = [
        "black",
        "white",
        "asian",
        "coloured",
        "cape peninsula",
        "adolescents",
        "patients",
        "students",
        "workers",
        "athletes",
        "pregnant",
        "elderly",
    ]

    if broad_scope:
        for marker in subgroup_markers:
            if marker in s and marker not in subgroups:
                score -= 5

    return score


def statistic_type_score(sentence: str, analysis: Dict) -> int:
    s = sentence.lower()
    statistic_type = analysis.get("statistic_type")

    if not statistic_type:
        return 0

    if statistic_type == "average":
        if any(w in s for w in ["average", "mean"]):
            return 5

    if statistic_type == "median":
        if "median" in s:
            return 5

    if statistic_type == "maximum":
        if any(w in s for w in ["maximum", "highest"]):
            return 5

    if statistic_type == "minimum":
        if any(w in s for w in ["minimum", "lowest"]):
            return 5

    return -2


def quality_penalty(sentence: str) -> int:
    s = sentence.lower()
    penalty = 0

    generic = [
        "sign up",
        "newsletter",
        "click here",
        "learn more",
        "below is",
        "this article",
        "this table",
        "here is",
        "with regard to the table",
        "original studies and sources should be consulted",
    ]

    penalty += sum(4 for g in generic if g in s)
    return penalty


def matches_required_entities(text: str, entities: List[str]) -> bool:
    text_lower = (text or "").lower()
    return all(e.lower() in text_lower for e in entities)


def rank_candidates(candidates: List[Dict], analysis: Dict) -> List[Dict]:
    ranked = []

    for c in candidates:
        sentence = c.get("sentence", "")

        score = 0
        score += keyword_overlap_score(analysis.get("keywords", []), sentence)
        score += answer_type_score(analysis.get("answer_type"), sentence, analysis)
        score += constraint_alignment_score(sentence, analysis)
        score += statistic_type_score(sentence, analysis)
        score += int(c.get("source_keyword_score", 0))
        score += int(float(c.get("source_semantic_score", 0.0)) * 10)
        score += int(c.get("keyword_overlap", 0))
        score -= quality_penalty(sentence)

        ranked.append(
            {
                **c,
                "rank_score": score,
            }
        )

    ranked.sort(key=lambda x: x["rank_score"], reverse=True)
    return ranked