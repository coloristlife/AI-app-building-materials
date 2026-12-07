from time import perf_counter

from typesafe_sdk import (
    Choice,
    Noul,
    TypeSafeClient,
)


SUBTITLE_REQUEST = {
    "request": {
        "text": (
            "The subtitles in lesson 8 are about three seconds "
            "behind the narration. Please fix the timing before "
            "tomorrow morning's course update."
        )
    }
}

BASE_QUESTIONS = {
    "intent": Choice(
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
    ),

    "deadline_pressure": Noul(
        instructions=(
            "Does `request.text` explicitly express "
            "a need for fast turnaround or a near-term deadline?"
        )
    ),
}
OPTIONAL_QUESTIONS = {
    "subtitle_sync_issue": Noul(
        instructions=(
            "Does `request.text` specifically report "
            "that subtitle or caption timing is out "
            "of sync with the narration or audio?"
        )
    ),

    "translation_source_ready": Noul(
        instructions=(
            "Does `request.text` explicitly state that "
            "the source transcript or source material "
            "is approved and ready for translation?"
        )
    ),

    "publication_approval_pending": Noul(
        instructions=(
            "Does `request.text` indicate that an "
            "approval required before publication "
            "is still pending?"
        )
    ),
}


FOLLOW_UP_BY_INTENT = {
    "subtitle_fix": "subtitle_sync_issue",
    "translation": "translation_source_ready",
    "publication": "publication_approval_pending",
}

def evaluate_lazy(client, state):
    started = perf_counter()

    first = client.system_one(
        model="jev-latest",
        state=state,
        questions=BASE_QUESTIONS,
    )

    intent = first.choices["intent"].choice
    deadline = first.nouls["deadline_pressure"].noul

    requests = 1

    input_tokens = first.usage.input_tokens
    output_tokens = first.usage.output_tokens

    follow_up_name = FOLLOW_UP_BY_INTENT.get(intent)
    follow_up_value = None

    if follow_up_name is not None:
        second = client.system_one(
            model="jev-latest",
            state=state,
            questions={
                follow_up_name: OPTIONAL_QUESTIONS[follow_up_name]
            },
        )

        requests += 1

        input_tokens += second.usage.input_tokens
        output_tokens += second.usage.output_tokens

        follow_up_value = second.nouls[follow_up_name].noul

    elapsed_ms = (perf_counter() - started) * 1000

    return {
        "strategy": "lazy",
        "intent": intent,
        "deadline_probability": deadline,
        "follow_up_name": follow_up_name,
        "follow_up_value": follow_up_value,
        "requests": requests,
        "elapsed_ms": round(elapsed_ms, 2),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }

SPECULATIVE_QUESTIONS = {
    **BASE_QUESTIONS,
    **OPTIONAL_QUESTIONS,
}


def evaluate_speculative(client, state):
    started = perf_counter()

    response = client.system_one(
        model="jev-latest",
        state=state,
        questions=SPECULATIVE_QUESTIONS,
    )

    intent = response.choices["intent"].choice
    deadline = response.nouls["deadline_pressure"].noul

    follow_up_name = FOLLOW_UP_BY_INTENT.get(intent)
    follow_up_value = None

    if follow_up_name is not None:
        follow_up_value = response.nouls[follow_up_name].noul

    unused_answers = [
        name
        for name in OPTIONAL_QUESTIONS
        if name != follow_up_name
    ]

    elapsed_ms = (perf_counter() - started) * 1000

    return {
        "strategy": "speculative",
        "intent": intent,
        "deadline_probability": deadline,
        "follow_up_name": follow_up_name,
        "follow_up_value": follow_up_value,
        "unused_answers": unused_answers,
        "requests": 1,
        "elapsed_ms": round(elapsed_ms, 2),
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }


TRANSLATION_REQUEST = {
    "request": {
        "text": (
            "Please translate lesson 12 into German. "
            "The original English transcript has already "
            "been reviewed and approved for translation."
        )
    }
}


PUBLICATION_REQUEST = {
    "request": {
        "text": (
            "Please schedule the updated course section "
            "for publication tomorrow. "
            "The instructor's approval for the intro lesson "
            "is still pending."
        )
    }
}


OTHER_REQUEST = {
    "request": {
        "text": (
            "Please export last month's enrollment totals "
            "into a spreadsheet for our monthly report."
        )
    }
}



with TypeSafeClient() as client:
    lazy = evaluate_lazy(client, OTHER_REQUEST)
    speculative = evaluate_speculative(client, OTHER_REQUEST)

print("\nLAZY:")
for key, value in lazy.items():
    print(f"{key}: {value}")

print("\nSPECULATIVE:")
for key, value in speculative.items():
    print(f"{key}: {value}")
