from typing import Dict, List, Optional
import re


STOPWORDS = {
    "what", "which", "who", "when", "where", "why", "how",
    "is", "are", "was", "were", "do", "does", "did",
    "the", "a", "an", "of", "in", "on", "to", "for", "and",
    "type", "kind", "your"
}

COUNTRY_TERMS = [
    "south africa", "united states", "usa", "uk", "united kingdom",
    "india", "china", "japan", "france", "germany", "brazil",
    "canada", "australia", "nigeria"
]

POPULATION_TERMS = [
    "men", "women", "male", "female", "adults", "children", "boys", "girls"
]

SUBGROUP_TERMS = [
    "indian", "black", "white", "asian", "coloured",
    "cape peninsula", "adolescents", "patients", "students",
    "workers", "athletes", "pregnant", "elderly"
]


def extract_keywords(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z0-9\-\']+", question.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def extract_entities(question: str) -> List[str]:
    quoted = re.findall(r'"([^"]+)"', question)
    capitalized = re.findall(r'([A-Z][a-zA-Z0-9]*(?:\s+[A-Z][a-zA-Z0-9]*)+)', question)

    entities = []
    for item in quoted + capitalized:
        item = item.strip()
        if item and item not in entities:
            entities.append(item)

    return entities


def classify_question_type(question: str) -> str:
    q = question.lower().strip()

    procedural_markers = [
        "how to", "how do i", "how do you",
        "what is the procedure to", "what is the process to",
        "what are the steps to", "steps to", "procedure to", "process to"
    ]
    if any(marker in q for marker in procedural_markers):
        return "procedure"

    if q.startswith("compare ") or " difference between " in q:
        return "comparison"

    if q.startswith("summarize ") or q.startswith("summarise "):
        return "summary"

    # measurement/numeric fact questions should not fall into definition
    if any(x in q for x in ["height", "weight", "mass", "distance", "temperature", "average", "mean", "median"]):
        return "fact"

    if any(x in q for x in ["what is", "define", "meaning of", "refers to"]):
        return "definition"

    return "fact"


def infer_answer_type(question: str, question_type: str) -> str:
    q = question.lower().strip()

    if question_type == "personal_guidance":
       return "guidance"
    if question_type == "personal_opinion":
       return "personal_opinion"
    if question_type == "public_opinion_summary":
       return "public_opinion_summary"
    if question_type == "summary":
       return "summary"
    if question_type == "comparison":
       return "comparison"
    if question_type == "procedure":
       return "procedure"

    if q.startswith("who "):
        return "person"
    if q.startswith("when ") or "what year" in q or "what date" in q:
        return "date"
    if any(x in q for x in ["how tall", "how high", "height", "distance", "length", "width", "weight", "mass", "temperature"]):
        return "measurement"
    if any(x in q for x in ["price", "how much", "cost", "value", "population", "age", "lifespan", "life expectancy", "average"]):
        return "numeric"
    if any(x in q for x in ["made of", "material", "composed of", "consists of", "built from"]):
        return "composition"
    if question_type == "definition":
        return "definition"
    if any(x in q for x in ["which company", "what company", "organization", "organisation"]):
        return "organization"
    if q.startswith("where "):
        return "location"
    return "fact"


def infer_measurement_subtype(question: str) -> Optional[str]:
    q = question.lower()

    if "height" in q or "how tall" in q or "how high" in q:
        return "height"
    if "weight" in q or "how heavy" in q or "mass" in q:
        return "weight"
    if "distance" in q or "length" in q or "width" in q:
        return "distance"
    if "temperature" in q or "hot" in q or "cold" in q:
        return "temperature"
    return None


def infer_statistic_type(question: str) -> Optional[str]:
    q = question.lower()
    if "average" in q or "mean" in q:
        return "average"
    if "median" in q:
        return "median"
    if "maximum" in q or "highest" in q:
        return "maximum"
    if "minimum" in q or "lowest" in q:
        return "minimum"
    return None


def extract_constraints(question: str) -> Dict:
    q = question.lower()

    geography = None
    for term in COUNTRY_TERMS:
        if term in q:
            geography = term
            break

    population = None
    for term in POPULATION_TERMS:
        if term in q:
            population = term
            break

    subgroup_terms = [term for term in SUBGROUP_TERMS if term in q]

    # Example: "Indian South African men" should preserve Indian as required subgroup
    broad_scope = len(subgroup_terms) == 0

    return {
        "population": population,
        "geography": geography,
        "requested_subgroups": subgroup_terms,
        "broad_scope": broad_scope,
    }


def infer_required_units(answer_type: str, measurement_subtype: Optional[str]) -> List[str]:
    if answer_type != "measurement":
        return []

    if measurement_subtype == "height":
        return ["cm", "centimeters", "centimetres", "m", "meters", "metres", "ft", "feet", "foot", "in", "inches"]
    if measurement_subtype == "weight":
        return ["kg", "kilograms", "lb", "lbs", "pounds", "tons", "tonnes"]
    if measurement_subtype == "distance":
        return ["mm", "cm", "m", "km", "meters", "metres", "kilometers", "kilometres", "miles", "mi"]
    if measurement_subtype == "temperature":
        return ["°c", "°f", "celsius", "fahrenheit"]

    return []


def infer_forbidden_units(answer_type: str, measurement_subtype: Optional[str]) -> List[str]:
    if answer_type != "measurement":
        return []

    if measurement_subtype == "height":
        return ["kg", "kilograms", "lb", "lbs", "pounds"]
    if measurement_subtype == "weight":
        return ["cm", "m", "meters", "metres", "ft", "feet", "foot"]
    return []


def analyze_question(question: str) -> Dict:
    question_type = classify_question_type(question)
    answer_type = infer_answer_type(question, question_type)
    measurement_subtype = infer_measurement_subtype(question)
    statistic_type = infer_statistic_type(question)
    constraints = extract_constraints(question)

    return {
        "question": question.strip(),
        "question_type": question_type,
        "answer_type": answer_type,
        "measurement_subtype": measurement_subtype,
        "statistic_type": statistic_type,
        "required_units": infer_required_units(answer_type, measurement_subtype),
        "forbidden_units": infer_forbidden_units(answer_type, measurement_subtype),
        "keywords": extract_keywords(question),
        "entities": extract_entities(question),
        "constraints": constraints,
    }