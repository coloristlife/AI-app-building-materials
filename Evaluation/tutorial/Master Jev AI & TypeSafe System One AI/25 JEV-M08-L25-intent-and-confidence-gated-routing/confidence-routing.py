from dataclasses import dataclass
from math import isfinite

from typesafe_sdk import (
    Choice,
    TypeSafeClient,
    TypeSafeError,
)


INTENT_QUESTION = Choice(
    instructions=(
        "What is the main operational request "
        "expressed in `request.text`?"
    ),
    criteria={
        "subtitle_fix": (
            "The requester wants to correct subtitle "
            "or caption timing, synchronization, "
            "or subtitle quality."
        ),
        "translation": (
            "The requester wants existing course "
            "material translated into another language."
        ),
        "publication": (
            "The requester wants to publish, schedule, "
            "or approve a course content update."
        ),
        "other": (
            "The request does not primarily belong "
            "to subtitle correction, translation, "
            "or publication."
        ),
    },
)


# Three paths: automatic route | clarification | human review

LOW_CONFIDENCE = 0.40

HIGH_CONFIDENCE = 0.72


AUTO_PROBABILITY_BY_INTENT = {
    "subtitle_fix": 0.80,
    "translation": 0.85,
    "publication": 0.95,
}


LABELS = {
    "subtitle_fix": "correct subtitles",
    "translation": "translate a lesson",
    "publication": "publish or schedule content",
}


WORKFLOWS = {
    "subtitle_fix": "subtitle_workflow",
    "translation": "translation_workflow",
}


@dataclass(frozen=True)
class RoutingDecision:
    intent: str
    confidence: float
    selected_probability: float
    band: str
    action: str
    destination: str
    message: str


def clarification_for(
    probabilities: dict[str, float]
) -> str:
    options = sorted(
        LABELS,
        key=lambda key: probabilities.get(key, 0.0),
        reverse=True,
    )[:2]

    return (
        f"Do you want to {LABELS[options[0]]} "
        f"or {LABELS[options[1]]}?"
    )


def policy_route(
    intent: str,
    confidence: float,
    probabilities: dict[str, float],
) -> RoutingDecision:
    p = probabilities.get(intent, 0.0)

    def result(
        band: str,
        action: str,
        destination: str,
        message: str,
    ):
        return RoutingDecision(
            intent,
            confidence,
            p,
            band,
            action,
            destination,
            message,
        )

    if (
        intent not in (*AUTO_PROBABILITY_BY_INTENT, "other")
        or not isfinite(confidence)
        or not 0.0 <= confidence <= 1.0
        or not probabilities
        or any(
            not isfinite(v) or not 0.0 <= v <= 1.0
            for v in probabilities.values()
        )
    ):
        return result(
            "invalid",
            "human_review",
            "general_review",
            "Invalid signal; no automatic action.",
        )

    if intent == "other":
        return result(
            "out_of_scope",
            "human_review",
            "general_review",
            "Request outside the expected routes.",
        )

    if confidence < LOW_CONFIDENCE:
        return result(
            "low",
            "human_review",
            "general_review",
            "Classification too uncertain for routing.",
        )

    if confidence < HIGH_CONFIDENCE:
        return result(
            "medium",
            "clarification",
            "ask_user",
            clarification_for(probabilities),
        )

    if p < AUTO_PROBABILITY_BY_INTENT[intent]:
        if intent == "publication":
            return result(
                "high",
                "verification_required",
                "publication_review",
                (
                    "Confirm the intent, the material, and the "
                    "approval status before proceeding."
                ),
            )

        return result(
            "high",
            "clarification",
            "ask_user",
            clarification_for(probabilities),
        )

    if intent == "publication":
        return result(
            "high",
            "approval_required",
            "publication_review",
            (
                "Clear intent, but publishing requires "
                "explicit human approval."
            ),
        )

    return result(
        "high",
        "automatic_route",
        WORKFLOWS[intent],
        (
            "Routing allowed; no external change "
            "was executed."
        ),
    )


FIXTURES = [
    (
        "Clear subtitles",
        "subtitle_fix",
        0.92,
        {
            "subtitle_fix": 0.94,
            "translation": 0.03,
            "publication": 0.01,
            "other": 0.02,
        },
    ),
    (
        "Ambiguous translation",
        "translation",
        0.56,
        {
            "subtitle_fix": 0.18,
            "translation": 0.67,
            "publication": 0.08,
            "other": 0.07,
        },
    ),
    (
        "Uncertain request",
        "subtitle_fix",
        0.20,
        {
            "subtitle_fix": 0.40,
            "translation": 0.32,
            "publication": 0.18,
            "other": 0.10,
        },
    ),
    (
        "Clear publication",
        "publication",
        0.96,
        {
            "subtitle_fix": 0.01,
            "translation": 0.01,
            "publication": 0.97,
            "other": 0.01,
        },
    ),
    (
        "Publication needs verification",
        "publication",
        0.79,
        {
            "subtitle_fix": 0.05,
            "translation": 0.08,
            "publication": 0.84,
            "other": 0.03,
        },
    ),
    (
        "Outside our scope",
        "other",
        0.92,
        {
            "subtitle_fix": 0.02,
            "translation": 0.02,
            "publication": 0.02,
            "other": 0.94,
        },
    ),
]


def demo_policy():
    print(
        "DETERMINISTIC POLICY DEMO — NOT API OUTPUT"
    )

    for label, intent, confidence, probabilities in FIXTURES:
        decision = policy_route(
            intent,
            confidence,
            probabilities,
        )

        print(f"\n{label}:")
        print(decision)


LIVE_CASES = {
    "subtitles": (
        "The subtitles in lesson 8 are about three "
        "seconds behind the narration. Please fix "
        "the timing before tomorrow morning's "
        "course update."
    ),

    "translation": (
        "Please translate lesson 12 into German. "
        "The original English transcript has already "
        "been reviewed and approved for translation."
    ),

    "publication": (
        "Please schedule the updated course section "
        "for publication tomorrow. The instructor's "
        "approval for the intro lesson is still pending."
    ),

    "mixed": (
        "Please translate lesson 12 and fix its "
        "subtitle timing; also publish the update tomorrow."
    ),
}


def run_live():
    print("\nREAL JEV REQUESTS")

    with TypeSafeClient() as client:
        for label, message in LIVE_CASES.items():
            try:
                response = client.system_one(
                    model="jev-latest",
                    state={
                        "request": {
                            "text": message
                        }
                    },
                    questions={
                        "intent": INTENT_QUESTION
                    },
                )

                answer = response.choices["intent"]

                decision = policy_route(
                    answer.choice,
                    answer.confidence,
                    answer.probabilities,
                )

                print(f"\n{label}:")
                print("Selected:", answer.choice)
                print("Confidence:", answer.confidence)
                print("Probabilities:", answer.probabilities)
                print("Routing decision:", decision)

            except TypeSafeError as exc:
                print(
                    f"\n{label}: API unavailable "
                    f"({type(exc).__name__})."
                )
                print(
                    "Fallback: no automatic action; "
                    "general review required."
                )


if __name__ == "__main__":
    demo_policy()

    run_live()
