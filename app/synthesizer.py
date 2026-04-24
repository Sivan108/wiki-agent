import re
from typing import List, Dict

from .candidate_extractor import extract_candidate_answers
from .answer_ranker import rank_candidates
from .guidance_generator import generate_guidance_response


BOILERPLATE_PREFIXES = [
    "below is",
    "this article",
    "this page",
    "this table",
    "the table",
    "according to the table",
    "according to this table",
    "the following table",
    "in the table",
    "here is",
    "click above",
    "click here",
]


def clean_sentence(text: str) -> str:
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def strip_boilerplate(sentence: str) -> str:
    s = clean_sentence(sentence)
    lower = s.lower()

    for prefix in BOILERPLATE_PREFIXES:
        if lower.startswith(prefix):
            parts = re.split(r"[:\-–]\s+|,\s+", s, maxsplit=1)
            if len(parts) > 1:
                s = parts[1].strip()
            else:
                return ""

    return s


def make_direct_answer(sentence: str) -> str:
    s = strip_boilerplate(sentence)
    if not s:
        return ""

    replacements = [
        (r"(?i)\bthis article (is|describes|explains)\b", ""),
        (r"(?i)\bthis page (is|describes|explains)\b", ""),
        (r"(?i)\bthe table (shows|reports|lists)\b", ""),
        (r"(?i)\bbelow is a table which (shows|reports|lists)\b", ""),
        (r"(?i)\bhere is a table which (shows|reports|lists)\b", ""),
        (r"(?i)\baccording to (the|this) table\b", ""),
    ]

    for pattern, repl in replacements:
        s = re.sub(pattern, repl, s).strip(" ,.-")

    s = re.sub(r"\s+", " ", s).strip()

    if s and not s.endswith((".", "!", "?")):
        s += "."

    return s


def extract_short_value(answer_type: str, sentence: str, analysis: Dict | None = None) -> str:
    s = clean_sentence(sentence)
    measurement_subtype = (analysis or {}).get("measurement_subtype")

    if answer_type == "person":
        m = re.search(r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', s)
        if m:
            return m.group(1)

    if answer_type == "date":
        m = re.search(r'\b(1[5-9]\d{2}|20\d{2}|21\d{2})\b', s)
        if m:
            return m.group(1)

    if answer_type == "measurement":
        if measurement_subtype == "height":
            patterns = [
                r'(\d[\d,\.]*\s?(?:cm|centimeters|centimetres))',
                r'(\d[\d,\.]*\s?(?:m|meters|metres))',
                r'(\d[\d,\.]*\s?(?:ft|feet|foot)(?:\s*\d+\s?(?:in|inches))?)',
            ]
            for p in patterns:
                m = re.search(p, s, re.IGNORECASE)
                if m:
                    return m.group(1)
            return ""

        elif measurement_subtype == "weight":
            patterns = [
                r'(\d[\d,\.]*\s?(?:kg|kilograms))',
                r'(\d[\d,\.]*\s?(?:lb|lbs|pounds))',
                r'(\d[\d,\.]*\s?(?:tons|tonnes))',
            ]
            for p in patterns:
                m = re.search(p, s, re.IGNORECASE)
                if m:
                    return m.group(1)
            return ""

        elif measurement_subtype == "distance":
            patterns = [
                r'(\d[\d,\.]*\s?(?:mm|cm|m|km|meters|metres|kilometers|kilometres|miles|mi))',
            ]
            for p in patterns:
                m = re.search(p, s, re.IGNORECASE)
                if m:
                    return m.group(1)
            return ""

        elif measurement_subtype == "temperature":
            patterns = [
                r'(\d[\d,\.]*\s?(?:°c|°f|celsius|fahrenheit))',
            ]
            for p in patterns:
                m = re.search(p, s, re.IGNORECASE)
                if m:
                    return m.group(1)
            return ""

        else:
            m = re.search(
                r'(\d[\d,\.]*\s?(?:cm|m|meters|metres|ft|feet|kg|kilograms|km|miles|°c|°f))',
                s,
                re.IGNORECASE,
            )
            if m:
                return m.group(1)
            return ""

    if answer_type == "numeric":
        money = re.search(r'(R\s?\d[\d,\.]*|\$\s?\d[\d,\.]*)', s)
        if money:
            return money.group(1)

        range_match = re.search(r'(\d[\d,\.]*\s?(?:to|-)\s?\d[\d,\.]*\s?(?:cm|m|years|%|percent)?)', s, re.IGNORECASE)
        if range_match:
            return range_match.group(1)

        num = re.search(r'(\d[\d,\.]*)', s)
        if num:
            return num.group(1)

    if answer_type == "composition":
        patterns = [
            r'made of\s+([A-Za-z0-9\-\s]+)',
            r'composed of\s+([A-Za-z0-9\-\s]+)',
            r'consists of\s+([A-Za-z0-9\-\s]+)',
            r'constructed from\s+([A-Za-z0-9\-\s]+)',
        ]
        for p in patterns:
            m = re.search(p, s, re.IGNORECASE)
            if m:
                return m.group(1).strip(" .,")

    if answer_type == "definition":
        m = re.search(r'\bis\s+(.+?)(?:\.|,|;|$)', s, re.IGNORECASE)
        if m:
            return m.group(1).strip()

    return ""


def evidence_scope_is_too_narrow(ranked: List[Dict], analysis: Dict) -> bool:
    constraints = analysis.get("constraints", {})
    broad_scope = constraints.get("broad_scope", True)

    if not broad_scope:
        return False

    if not ranked:
        return False

    top_sentences = [r["sentence"].lower() for r in ranked[:2]]

    narrow_markers = [
        "black", "white", "asian", "coloured", "cape peninsula",
        "sample", "cohort", "patients", "participants", "study population"
    ]

    # If all top results look subgroup-specific, treat as too narrow
    for sentence in top_sentences:
        if not any(marker in sentence for marker in narrow_markers):
            return False

    return True


def synthesize_public_opinion_summary(ranked: List[Dict]) -> str:
    if not ranked:
        return "I could not extract a reliable public-opinion summary from the retrieved sources."

    chosen = []
    seen = set()

    for item in ranked:
        s = make_direct_answer(item["sentence"])
        key = s.lower()
        if s and key not in seen:
            chosen.append(s)
            seen.add(key)
        if len(chosen) == 2:
            break

    if not chosen:
        return "I could not extract a reliable public-opinion summary from the retrieved sources."

    return "Public sources suggest the following: " + " ".join(chosen)

import re

def extract_best_numeric_answer(evidence):
    for e in evidence:
        text = e.get("snippet", "")
        match = re.search(r"\b(\d{3})\s?(cm|centimeters)\b", text.lower())
        if match:
            return f"{match.group(1)} cm"
    return "No clear numeric answer found."

def synthesize_answer(question: str, evidence: List[Dict], plan: Dict = None) -> str:
    analysis = (plan or {}).get("analysis", {})
    question_type = analysis.get("question_type", "fact")
    answer_type = analysis.get("answer_type", "fact")
    response_style = (plan or {}).get("response_style", "concise")

    if question_type == "personal_guidance" or response_style == "guidance":
        return generate_guidance_response(question, analysis)

    if question_type == "personal_opinion":
        return (
            "I do not have personal opinions. "
            "I can help you think through the issue in a balanced way, or summarize public views if you want."
        )

    if not evidence:
        return "I could not find enough relevant evidence to answer this question."

    candidates = extract_candidate_answers(evidence, question)
    ranked = rank_candidates(candidates, analysis)

    if not ranked:
        return "I could not extract a reliable answer from the retrieved sources."

    if question_type == "public_opinion_summary":
        return synthesize_public_opinion_summary(ranked)

    if evidence_scope_is_too_narrow(ranked, analysis):
        return (
            "I found subgroup-specific or study-specific evidence, but not enough reliable evidence "
            "for the broader population exactly as asked."
        )

    if question_type == "summary":
        top = [make_direct_answer(r["sentence"]) for r in ranked[:2]]
        top = [t for t in top if t]
        return " ".join(top) if top else "I could not summarize the retrieved sources clearly."

    if question_type == "comparison":
        top = [make_direct_answer(r["sentence"]) for r in ranked[:2]]
        top = [t for t in top if t]
        return " ".join(top) if top else "I could not extract a reliable comparison from the retrieved sources."

    best_sentence = ranked[0]["sentence"]

    if response_style == "short_fact":
        short = extract_short_value(answer_type, best_sentence, analysis)
        if short:
            return short

        # try a few top-ranked sentences before giving up
        for item in ranked[1:4]:
            short = extract_short_value(answer_type, item["sentence"], analysis)
            if short:
                return short

        return "I could not extract a reliable short answer from the retrieved evidence."

    if response_style in {"definition", "concise"}:
        direct = make_direct_answer(best_sentence)
        return direct if direct else "I could not phrase a direct answer clearly."

    top = [make_direct_answer(r["sentence"]) for r in ranked[:2]]
    top = [t for t in top if t]
    return " ".join(top) if top else "I could not phrase a direct answer clearly."