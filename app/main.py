from pathlib import Path
import os
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from huggingface_hub import login

from .schemas import AskRequest, AskResponse, Source
from .planner import plan_question
from .retriever import retrieve_evidence
from .reviewer import review_evidence
from .synthesizer import synthesize_answer
from .answer_composer import compose_answer
from .answer_ranker import matches_required_entities
from .conversation_memory import resolve_followup, add_turn


app = FastAPI(title="General Web Agentic AI Demo")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

print("MAIN.PY LOADED")


hf_token = os.getenv("HF_TOKEN")
if hf_token:
    try:
        login(token=hf_token)
    except Exception as e:
        print("HF token login failed; continuing without HF login:", repr(e))


ANSWER_CACHE = {}

KNOWN_ENTITIES = {
    "ai catalyst studio": {
        "type": "AI solutions and consulting company",
        "description": "Builds AI systems for multiple industries including finance, logistics, and insurance.",
    }
}


@app.get("/")
def home():
    return RedirectResponse(url="/ui")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    icon_path = Path("app/static/favicon.ico")
    if icon_path.exists():
        return FileResponse(icon_path)
    return {"status": "no favicon"}


@app.get("/ui", response_class=HTMLResponse)
def ui():
    ui_path = Path(__file__).resolve().parent / "ui.html"
    return ui_path.read_text(encoding="utf-8")


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    try:
        raw_question = req.question.strip()
        print("USER:", raw_question)

        session_id = "default"

        resolved_question = resolve_followup(raw_question, session_id)

        # Cache against resolved question, not only raw question.
        # This prevents follow-up questions like "what about this?"
        # from returning stale answers.
        normalized_question = resolved_question.lower()

        if normalized_question in ANSWER_CACHE:
            return ANSWER_CACHE[normalized_question]

        # Trusted local knowledge shortcut
        for name, data in KNOWN_ENTITIES.items():
            if name in resolved_question.lower():
                plan = {"mode": "trusted_lookup", "response_style": "concise", "analysis": {}}

                answer = f"{name.title()} is an {data['type']}. {data['description']}"

                response = AskResponse(
                    question=req.question,
                    plan=plan,
                    review={
                        "sufficient": True,
                        "reason": "Matched trusted local entity knowledge.",
                        "confidence": "high",
                    },
                    retrieved_titles=[],
                    answer=answer,
                    sources=[],
                )

                add_turn(
                    session_id=session_id,
                    user_question=raw_question,
                    resolved_question=resolved_question,
                    answer=answer,
                    plan=plan,
                )

                ANSWER_CACHE[normalized_question] = response
                return response

        plan = plan_question(resolved_question)
        analysis = plan.get("analysis", {})
        qtype = analysis.get("question_type")

        # Guidance / personal opinion without retrieval
        if qtype in {"personal_guidance", "personal_opinion"}:
            answer = synthesize_answer(resolved_question, [], plan)

            response = AskResponse(
                question=req.question,
                plan=plan,
                review={
                    "sufficient": True,
                    "reason": f"{qtype} handled without retrieval.",
                    "confidence": "high",
                },
                retrieved_titles=[],
                answer=answer,
                sources=[],
            )

            add_turn(
                session_id=session_id,
                user_question=raw_question,
                resolved_question=resolved_question,
                answer=answer,
                plan=plan,
            )

            ANSWER_CACHE[normalized_question] = response
            return response

        evidence = retrieve_evidence(plan, resolved_question)

        filtered = [
            e
            for e in evidence
            if matches_required_entities(
                (e.get("snippet", "") or "") + " " + (e.get("title", "") or ""),
                analysis.get("entities", []),
            )
        ]

        # Keep exact matches if present; otherwise keep broader evidence.
        if filtered:
            evidence = filtered

        review = review_evidence(resolved_question, evidence)

        if not review["sufficient"] and not evidence:
            refined_plan = plan.copy()
            refined_plan["search_queries"] = plan.get("search_queries", [])[:1] + [
                f"{resolved_question} answer"
            ]

            evidence = retrieve_evidence(refined_plan, resolved_question)

            refined_analysis = refined_plan.get("analysis", analysis)
            filtered = [
                e
                for e in evidence
                if matches_required_entities(
                    (e.get("snippet", "") or "") + " " + (e.get("title", "") or ""),
                    refined_analysis.get("entities", []),
                )
            ]

            if filtered:
                evidence = filtered

            review = review_evidence(resolved_question, evidence)
            final_plan = refined_plan
        else:
            final_plan = plan

        answer = compose_answer(resolved_question, final_plan, evidence)

        sources = [
            Source(
                title=item.get("title", ""),
                snippet=(item.get("text", "") or "")[:300],
                url=item.get("url", ""),
                keyword_score=item.get("score"),
                semantic_score=item.get("semantic_score"),
            )
            for item in evidence
        ]

        response = AskResponse(
            question=req.question,
            plan=final_plan,
            review=review,
            retrieved_titles=[item.get("title", "") for item in evidence],
            answer=answer,
            sources=sources,
        )

        add_turn(
            session_id=session_id,
            user_question=raw_question,
            resolved_question=resolved_question,
            answer=answer,
            plan=final_plan,
        )

        ANSWER_CACHE[normalized_question] = response
        return response

        
    except Exception as e:
        print("ERROR IN /ask:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))