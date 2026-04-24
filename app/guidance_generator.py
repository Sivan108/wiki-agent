from typing import Dict


def detect_guidance_theme(question: str) -> str:
    q = question.lower()

    if any(x in q for x in ["stress", "overwhelmed", "anxious", "worried", "pressure", "burned out", "burnt out"]):
        return "stress"

    if any(x in q for x in ["relationship", "marriage", "partner", "wife", "husband", "girlfriend", "boyfriend", "divorce"]):
        return "relationship"

    if any(x in q for x in ["career", "job", "interview", "work", "boss", "business", "client"]):
        return "career"

    if any(x in q for x in ["decision", "choose", "choice", "should i", "which path"]):
        return "decision"

    if any(x in q for x in ["sad", "depressed", "lonely", "hopeless", "empty"]):
        return "low_mood"

    return "general"


def generate_guidance_response(question: str, analysis: Dict) -> str:
    theme = detect_guidance_theme(question)

    opening = "That sounds like something worth slowing down and thinking through carefully."
    framing = "From what you’ve asked, the real issue seems to be how to respond in a way that is both practical and sustainable."

    if theme == "stress":
        advice = (
            "A good first step is to reduce the problem into the next one or two actions only, "
            "instead of trying to solve everything at once. It may also help to identify what is urgent, "
            "what can wait, and what support you can realistically ask for."
        )
        next_step = "A useful next move would be to write down the top three pressures you’re carrying and decide which one truly needs attention today."

    elif theme == "relationship":
        advice = (
            "It usually helps to separate what you feel, what actually happened, and what outcome you want. "
            "That makes it easier to communicate clearly instead of reacting only from emotion."
        )
        next_step = "A useful next move would be to define the one conversation or boundary that would improve the situation most."

    elif theme == "career":
        advice = (
            "The strongest approach is usually to balance short-term stability with long-term direction. "
            "That means asking what move helps you now, while still building toward the kind of future you want."
        )
        next_step = "A useful next move would be to list one immediate action for stability and one action for long-term progress."

    elif theme == "decision":
        advice = (
            "When a decision feels heavy, it often helps to compare options against a few clear criteria: "
            "risk, upside, reversibility, timing, and how aligned each choice is with your priorities."
        )
        next_step = "A useful next move would be to compare your top two options side by side and ask which one you would regret not trying."

    elif theme == "low_mood":
        advice = (
            "When things feel heavy, it can help to focus first on steadiness rather than solving your whole life at once. "
            "Small structure, rest, and human support often matter more than trying to think your way out of everything in one go."
        )
        next_step = "A useful next move would be to choose one grounding action for today: reach out to someone, get outside, rest, or reduce one pressure."

    else:
        advice = (
            "A balanced way to approach this is to separate the problem into three parts: what is happening, "
            "what matters most to you in this situation, and what realistic next step would improve things."
        )
        next_step = "A useful next move would be to name the exact outcome you want, then choose the smallest action that moves you toward it."

    closing = "If you want, you can also turn the question into something more specific, and the advice can become much more practical."

    return f"{opening} {framing} {advice} {next_step} {closing}"