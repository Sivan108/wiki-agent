from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class AskRequest(BaseModel):
    question: str


class Source(BaseModel):
    title: str
    snippet: str
    url: str
    keyword_score: Optional[int] = None
    semantic_score: Optional[float] = None


class AskResponse(BaseModel):
    question: str
    plan: Dict[str, Any]
    review: Dict[str, Any]
    retrieved_titles: List[str]
    answer: str
    sources: List[Source]