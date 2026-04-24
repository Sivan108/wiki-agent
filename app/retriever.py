from typing import Dict, List
from urllib.parse import urlparse
import re

from .search_provider import brave_web_search
from .web_fetcher import fetch_page_text
from .semantic_ranker import rank_evidence_semantically


BLOCKED_DOMAINS = [
    "reddit.com",
    "quora.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
]

PREFERRED_DOMAINS = [
    "wikipedia.org",
    "britannica.com",
    "nasa.gov",
    "esa.int",
    "reuters.com",
    "bbc.com",
    "nationalgeographic.com",
    "space.com",
    "spacex.com",
    "pubmed.ncbi.nlm.nih.gov",
    "pmc.ncbi.nlm.nih.gov",
    "who.int",
    "gov.za",
    "statssa.gov.za",
    "worlddata.info",
]


def get_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""


def domain_score(url: str) -> int:
    domain = get_domain(url)

    if any(blocked in domain for blocked in BLOCKED_DOMAINS):
        return -20

    score = 0

    if any(preferred in domain for preferred in PREFERRED_DOMAINS):
        score += 6

    return score


def has_numeric_signal(text: str) -> bool:
    return bool(
        re.search(
            r"\d+(?:\.\d+)?\s?(cm|centimeters|centimetres|m|meters|metres|kg|kilograms|%|percent)\b",
            (text or "").lower(),
        )
    )


def simple_relevance_score(question: str, title: str, text: str, analysis: Dict) -> int:
    q_terms = [
        t.lower().strip("?,.!:;")
        for t in question.split()
        if len(t.strip("?,.!:;")) > 2
    ]

    combined = f"{title} {text[:2200]}".lower()
    score = sum(1 for term in q_terms if term in combined)

    constraints = analysis.get("constraints", {})
    population = constraints.get("population")
    geography = constraints.get("geography")
    subgroups = constraints.get("requested_subgroups", [])

    if population and population in combined:
        score += 4

    if geography and geography in combined:
        score += 4

    for subgroup in subgroups:
        if subgroup in combined:
            score += 6

    required_units = analysis.get("required_units", [])
    forbidden_units = analysis.get("forbidden_units", [])

    if required_units and any(unit in combined for unit in required_units):
        score += 5

    if forbidden_units and any(unit in combined for unit in forbidden_units):
        score -= 6

    answer_type = analysis.get("answer_type")
    measurement_subtype = analysis.get("measurement_subtype")
    statistic_type = analysis.get("statistic_type")

    if answer_type == "measurement":
        if has_numeric_signal(combined):
            score += 6

        if measurement_subtype == "height":
            if any(w in combined for w in ["height", "stature", "tall"]):
                score += 5
            if any(w in combined for w in ["weight", "body mass", "bmi"]):
                score -= 4

        if measurement_subtype == "weight":
            if any(w in combined for w in ["weight", "mass", "body weight"]):
                score += 5

    if statistic_type == "average":
        if any(w in combined for w in ["average", "mean"]):
            score += 5

    return score


def hard_constraint_penalty(title: str, text: str, analysis: Dict) -> int:
    combined = f"{title} {text[:1800]}".lower()
    constraints = analysis.get("constraints", {})

    broad_scope = constraints.get("broad_scope", True)
    subgroups = constraints.get("requested_subgroups", [])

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

    penalty = 0

    if broad_scope:
        for marker in subgroup_markers:
            if marker in combined and marker not in subgroups:
                penalty -= 6

    # For specific subgroup questions, do not reject broader evidence.
    # Only lightly penalize missing subgroup, because broader evidence can support estimated answers.
    for subgroup in subgroups:
        if subgroup not in combined:
            penalty -= 2

    return penalty


def diversify_by_domain(items: List[Dict], max_results: int) -> List[Dict]:
    results = []
    seen_domains = set()

    for item in items:
        domain = get_domain(item.get("url", ""))

        if domain not in seen_domains:
            results.append(item)
            seen_domains.add(domain)

        if len(results) >= max_results:
            return results

    for item in items:
        if item not in results:
            results.append(item)

        if len(results) >= max_results:
            break

    return results


def retrieve_evidence(plan: Dict, question: str = "") -> List[Dict]:
    analysis = plan.get("analysis", {})
    candidates = []

    for query in plan.get("search_queries", []):
        search_results = brave_web_search(query, count=plan.get("top_k_search", 3))

        for result in search_results:
            url = result.get("url", "")
            title = result.get("title", "")
            description = result.get("description", "")

            if not url:
                continue

            if domain_score(url) < 0:
                continue

            page = fetch_page_text(url)
            text = (page.get("text", "") or "").strip()

            if not text:
                continue

            score = simple_relevance_score(question or query, title, text, analysis)
            score += domain_score(url)
            score += hard_constraint_penalty(title, text, analysis)

            if has_numeric_signal(description) or has_numeric_signal(text[:1600]):
                score += 8

            candidates.append(
                {
                    "title": title,
                    "url": url,
                    "text": text[:5000],
                    "search_snippet": description,
                    "snippet": description,
                    "score": score,
                    "query": query,
                }
            )

    best_by_url = {}

    for item in candidates:
        url = item["url"]
        if url not in best_by_url or item["score"] > best_by_url[url]["score"]:
            best_by_url[url] = item

    deduped = list(best_by_url.values())
    deduped.sort(key=lambda x: x.get("score", 0), reverse=True)

    if not deduped:
        return []

    shortlist = deduped[:8]

    try:
        ranked = rank_evidence_semantically(question or plan["search_queries"][0], shortlist)
    except Exception as e:
        print("Semantic ranking error:", repr(e))
        ranked = shortlist

    ranked.sort(
        key=lambda x: x.get("score", 0) + float(x.get("semantic_score", 0.0)) * 10,
        reverse=True,
    )

    return diversify_by_domain(ranked, plan.get("top_k_pages", 3))