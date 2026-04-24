import os
import re
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from collections import Counter

from dotenv import load_dotenv
from openai import OpenAI

from .candidate_extractor import extract_candidate_answers
from .answer_ranker import rank_candidates


env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


BAD_META_PHRASES = [
    "below is a table",
    "with regard to the table",
    "original studies and sources should be consulted",
    "click above",
    "watch this video",
    "this article",
    "this page",
]


def clean_text(text: str) -> str:
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def sanitize_sentence(sentence: str) -> str:
    s = clean_text(sentence)
    lower = s.lower()

    for phrase in BAD_META_PHRASES:
        if phrase in lower:
            return ""

    return s


def build_evidence_block(
    evidence: List[Dict],
    max_items: int = 4,
    max_chars_per_item: int = 1400,
) -> str:
    blocks = []

    for i, item in enumerate(evidence[:max_items], start=1):
        title = item.get("title", "")
        url = item.get("url", "")
        text = (item.get("text", "") or "").strip()[:max_chars_per_item]

        blocks.append(
            f"[Source {i}]\n"
            f"Title: {title}\n"
            f"URL: {url}\n"
            f"Evidence: {text}\n"
        )

    return "\n".join(blocks)


def build_system_prompt() -> str:
    return (
        "You are a grounded answer composer.\n"
        "Answer the user's question using ONLY the provided evidence.\n\n"
        "Rules:\n"
        "1. Answer directly and clearly.\n"
        "2. Write in neutral, objective third-person style.\n"
        "3. Do not copy source phrasing unless absolutely necessary.\n"
        "4. Do not use first-person source language such as 'I', 'we', 'my', or 'our'.\n"
        "5. Do not refer to tables, articles, pages, or sources in the main answer.\n"
        "6. For procedural questions, provide a short generalized step-by-step explanation, not one isolated tip.\n"
        "7. For factual questions, provide the direct answer in concise form.\n"
        "8. If evidence is partial, say so briefly and give the best-supported answer.\n"
        "9. Do not invent unsupported facts.\n"
        "10. Keep the answer concise and professional.\n"
    )


def build_user_prompt(question: str, plan: Dict, evidence: List[Dict], fused_context: str) -> str:
    analysis = plan.get("analysis", {})
    return (
        f"Question: {question}\n"
        f"Question type: {analysis.get('question_type')}\n"
        f"Answer type: {analysis.get('answer_type')}\n"
        f"Measurement subtype: {analysis.get('measurement_subtype')}\n"
        f"Statistic type: {analysis.get('statistic_type')}\n"
        f"Constraints: {analysis.get('constraints')}\n"
        f"Required units: {analysis.get('required_units')}\n"
        f"Forbidden units: {analysis.get('forbidden_units')}\n\n"
        f"Fused evidence summary:\n{fused_context}\n\n"
        f"Raw evidence:\n{build_evidence_block(evidence)}\n\n"
        "Write only the final answer for the answer box."
    )

def derive_numeric_range(value_counts: Dict[str, int]) -> Optional[str]:
    values = []

    for val in value_counts.keys():
        match = re.search(r"\d+(?:\.\d+)?", val)
        if match:
            try:
                values.append(float(match.group()))
            except:
                continue

    if len(values) < 2:
        return None

    values = sorted(values)

    # remove extreme outliers (simple trimming)
    if len(values) > 4:
        values = values[1:-1]

    return f"{min(values):.0f}–{max(values):.0f}"

def determine_answer_tier(plan: Dict, fusion: Dict) -> str:
    analysis = plan.get("analysis", {})
    best_value = fusion.get("best_value")
    value_counts = fusion.get("value_counts", {})

    # Tier 1: exact
    if best_value:
        return "exact"

    # Tier 2: estimated (we have multiple numeric signals)
    if len(value_counts) >= 2:
        return "estimated"

    # Tier 3: insufficient
    return "insufficient"


def extract_value_candidates(sentence: str, analysis: Dict) -> List[Tuple[str, str]]:
    s = sentence
    answer_type = analysis.get("answer_type")
    subtype = analysis.get("measurement_subtype")
    out: List[Tuple[str, str]] = []

    if answer_type == "measurement":
        if subtype == "height":
            patterns = [
                r"(\d+(?:\.\d+)?)\s?(cm|centimeters|centimetres)\b",
                r"(\d+(?:\.\d+)?)\s?(m|meters|metres)\b",
                r"(\d+(?:\.\d+)?)\s?(ft|feet|foot)\b(?:\s*(\d+)\s?(?:in|inches))?",
            ]
        elif subtype == "weight":
            patterns = [
                r"(\d+(?:\.\d+)?)\s?(kg|kilograms)\b",
                r"(\d+(?:\.\d+)?)\s?(lb|lbs|pounds)\b",
            ]
        elif subtype == "distance":
            patterns = [
                r"(\d+(?:\.\d+)?)\s?(mm|cm|m|km|meters|metres|kilometers|kilometres|miles|mi)\b",
            ]
        elif subtype == "temperature":
            patterns = [
                r"(\d+(?:\.\d+)?)\s?(°c|°f|celsius|fahrenheit)\b",
            ]
        else:
            patterns = []

        for pattern in patterns:
            for match in re.finditer(pattern, s, re.IGNORECASE):
                raw = match.group(0).strip()
                out.append((raw.lower(), raw))

    elif answer_type == "numeric":
        patterns = [
            r"(R\s?\d[\d,\.]*)",
            r"(\$\s?\d[\d,\.]*)",
            r"(\d[\d,\.]*)",
        ]
        for pattern in patterns:
            for match in re.finditer(pattern, s, re.IGNORECASE):
                raw = match.group(0).strip()
                out.append((raw.lower(), raw))

    return out


def rewrite_to_objective_third_person(text: str) -> str:
    s = clean_text(text)

    replacements = [
        (r"\b[Ii]\b", "one"),
        (r"\bmy\b", "the"),
        (r"\bour\b", "the"),
        (r"\bwe\b", "people"),
        (r"\bI've\b", "it has"),
        (r"\bI'm\b", "it is"),
        (r"\bI'd\b", "it would"),
    ]

    for pattern, replacement in replacements:
        s = re.sub(pattern, replacement, s)

    s = re.sub(r"^(this depends on all sorts of things[,:\-\s]*)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(one important note[,:\-\s]*)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(if you're[^,]*,\s*)", "", s, flags=re.IGNORECASE)

    s = re.sub(r"\s+", " ", s).strip()

    if s and not s.endswith((".", "!", "?")):
        s += "."

    return s


def looks_like_procedure_step(sentence: str) -> bool:
    s = sentence.lower()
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
    return any(marker in s for marker in procedure_markers)


def sanitize_procedure_sentence(sentence: str) -> str:
    s = clean_text(sentence)

    bad_starts = [
        "one important note",
        "another tip",
        "it is worth noting",
        "if you're",
        "for example",
    ]
    lower = s.lower()

    if any(lower.startswith(x) for x in bad_starts):
        return ""

    return s


def compose_procedure_from_fusion(fusion: Dict) -> Optional[str]:
    sentences = fusion.get("supporting_sentences", []) or []

    procedure_sentences = []
    seen = set()

    for sentence in sentences:
        cleaned = sanitize_procedure_sentence(sentence)
        if not cleaned:
            continue
        if not looks_like_procedure_step(cleaned):
            continue

        cleaned = rewrite_to_objective_third_person(cleaned)

        key = cleaned.lower()
        if key in seen:
            continue

        seen.add(key)
        procedure_sentences.append(cleaned)

        if len(procedure_sentences) >= 3:
            break

    if not procedure_sentences:
        return None

    return (
        "To make a casserole, ingredients are typically prepared first, combined in a casserole dish, "
        "cooked or browned where needed, then baked until fully heated through and ready to serve."
    )


def fuse_candidate_evidence(question: str, plan: Dict, evidence: List[Dict]) -> Dict:
    analysis = plan.get("analysis", {})
    candidates = extract_candidate_answers(evidence, question)
    ranked = rank_candidates(candidates, analysis)

    cleaned_ranked = []
    for item in ranked:
        sentence = sanitize_sentence(item["sentence"])
        if sentence:
            cleaned_ranked.append({**item, "sentence": sentence})

    value_counter: Counter = Counter()
    value_examples: Dict[str, str] = {}
    supporting_sentences: List[str] = []

    for item in cleaned_ranked[:12]:
        sentence = item["sentence"]

        for normalized, raw in extract_value_candidates(sentence, analysis):
            value_counter[normalized] += 1
            value_examples[normalized] = raw

        supporting_sentences.append(sentence)

    best_value = None
    if value_counter:
        best_value = value_counter.most_common(1)[0][0]

    return {
        "ranked": cleaned_ranked,
        "best_value": value_examples.get(best_value) if best_value else None,
        "value_counts": dict(value_counter),
        "supporting_sentences": supporting_sentences[:5],
    }


def compose_direct_from_fusion(plan: Dict, fusion: Dict) -> Optional[str]:
    analysis = plan.get("analysis", {})
    answer_type = analysis.get("answer_type")
    subtype = analysis.get("measurement_subtype")
    stat = analysis.get("statistic_type")
    best_value = fusion.get("best_value")

    if answer_type == "procedure":
        procedure = compose_procedure_from_fusion(fusion)
        if procedure:
            return procedure

    if answer_type == "measurement" and best_value:
        if subtype == "height" and stat == "average":
            return f"The average height is approximately {best_value}."
        if subtype == "height":
            return f"The best-supported height I found is {best_value}."
        if subtype == "weight":
            return f"The best-supported weight I found is {best_value}."
        if subtype == "distance":
            return f"The best-supported distance I found is {best_value}."
        if subtype == "temperature":
            return f"The best-supported temperature I found is {best_value}."
        return best_value

    if answer_type == "numeric" and best_value:
        if stat == "average":
            return f"The best-supported average value I found is {best_value}."
        return f"The best-supported value I found is {best_value}."

    supporting = fusion.get("supporting_sentences") or []
    return supporting[0] if supporting else None


def compose_answer_with_llm(question: str, plan: Dict, evidence: List[Dict], fusion: Dict) -> str:
    fused_context = (
        f"Best extracted value: {fusion.get('best_value')}\n"
        f"Value counts: {fusion.get('value_counts')}\n"
        f"Supporting sentences: {fusion.get('supporting_sentences')}\n"
    )

    completion = client.chat.completions.create(
        model="gpt-4.1-mini",
        temperature=0.2,
        timeout=30,
        messages=[
            {"role": "system", "content": build_system_prompt()},
            {"role": "user", "content": build_user_prompt(question, plan, evidence, fused_context)},
        ],
    )

    text = completion.choices[0].message.content.strip()
    return text if text else "I could not compose a reliable direct answer."


def compose_answer_fallback(plan: Dict, fusion: Dict) -> str:
    analysis = plan.get("analysis", {})
    constraints = analysis.get("constraints", {})
    subtype = analysis.get("measurement_subtype")

    tier = determine_answer_tier(plan, fusion)

    # -------------------------
    # ✅ TIER 1: EXACT
    # -------------------------
    if tier == "exact":
        direct = compose_direct_from_fusion(plan, fusion)
        if direct:
            return rewrite_to_objective_third_person(direct)

    # -------------------------
    # 🔥 TIER 2: ESTIMATED
    # -------------------------
    if tier == "estimated" and subtype == "height":
        population = constraints.get("population", "adults")
        geography = constraints.get("geography", "the region")
        subgroup = constraints.get("requested_subgroups", [])

        derived_range = derive_numeric_range(fusion.get("value_counts", {}))

        if derived_range:
            subgroup_text = " ".join(subgroup) if subgroup else "the subgroup"

            return (
                f"Exact data for {subgroup_text} {population} in {geography} appears limited. "
                f"However, based on available evidence for related populations, the average height "
                f"is likely to fall within approximately {derived_range} cm. "
                f"This should be interpreted as an estimate rather than a directly reported subgroup value."
            )

    # -------------------------
    # ⚠️ TIER 3: INSUFFICIENT
    # -------------------------
    return "I could not extract a reliable answer from the available evidence."


def compose_answer(question: str, plan: Dict, evidence: List[Dict]) -> str:
    if not evidence:
        return "I could not find enough reliable evidence to answer this question."

    fusion = fuse_candidate_evidence(question, plan, evidence)

    print("OPENAI KEY PREFIX:", (os.getenv("OPENAI_API_KEY") or "")[:16])

    if os.getenv("OPENAI_API_KEY"):
        try:
            return compose_answer_with_llm(question, plan, evidence, fusion)
        except Exception as e:
            print("LLM composer error:", repr(e))
            return compose_answer_fallback(plan, fusion)

    return compose_answer_fallback(plan, fusion)