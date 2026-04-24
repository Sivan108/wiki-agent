from typing import Dict, List


def generate_search_queries(analysis: Dict) -> List[str]:
    question = analysis.get("question", "")
    keywords = analysis.get("keywords", [])
    answer_type = analysis.get("answer_type")
    measurement_subtype = analysis.get("measurement_subtype")
    statistic_type = analysis.get("statistic_type")
    constraints = analysis.get("constraints", {})

    population = constraints.get("population")
    geography = constraints.get("geography")
    subgroups = constraints.get("requested_subgroups", [])

    queries = [question]

    if answer_type == "measurement":
        parts = []

        if statistic_type:
            parts.append(statistic_type)

        if measurement_subtype:
            parts.append(measurement_subtype)

        parts.extend(subgroups)

        if geography:
            parts.append(geography)

        if population:
            parts.append(population)

        exact_base = " ".join(parts).strip()

        if exact_base:
            queries.append(exact_base)

        if measurement_subtype == "height":
            if exact_base:
                queries.append(f"{exact_base} cm")
                queries.append(f"{exact_base} anthropometric")
                queries.append(f"{exact_base} stature")

            if geography and population:
                queries.append(f"average height {population} {geography} cm")
                queries.append(f"mean height {population} {geography} cm")
                queries.append(f"average male height {geography} cm")

            if geography:
                queries.append(f"anthropometric study {geography} men height")
                queries.append(f"population height study {geography}")
                queries.append(f"adult male stature {geography}")

        elif measurement_subtype == "weight":
            if exact_base:
                queries.append(f"{exact_base} kg")
                queries.append(f"{exact_base} anthropometric")

            if geography and population:
                queries.append(f"average weight {population} {geography} kg")
                queries.append(f"mean weight {population} {geography} kg")

        elif measurement_subtype == "distance":
            if exact_base:
                queries.append(f"{exact_base} distance")
                queries.append(f"{exact_base} measurement")

        elif measurement_subtype == "temperature":
            if exact_base:
                queries.append(f"{exact_base} temperature")
                queries.append(f"{exact_base} degrees")

    elif answer_type == "procedure":
        base = " ".join(keywords[:8])
        queries.append(f"how to {base}")
        queries.append(f"steps to {base}")
        queries.append(f"procedure to {base}")

    elif answer_type == "composition":
        base = " ".join(keywords[:8])
        queries.append(f"{base} made of")
        queries.append(f"{base} material")
        queries.append(f"{base} composition")

    elif answer_type == "person":
        queries.append(f"{question} answer")

    elif answer_type == "date":
        queries.append(f"{question} year")
        queries.append(f"{question} date")

    elif answer_type == "definition":
        base = " ".join(keywords[:8])
        queries.append(f"{base} definition")
        queries.append(f"what is {base}")

    else:
        if keywords:
            queries.append(" ".join(keywords[:8]))
            queries.append(f"{' '.join(keywords[:8])} answer")

    deduped = []
    seen = set()

    for q in queries:
        q = q.strip()
        if q and q.lower() not in seen:
            deduped.append(q)
            seen.add(q.lower())

    return deduped[:8]