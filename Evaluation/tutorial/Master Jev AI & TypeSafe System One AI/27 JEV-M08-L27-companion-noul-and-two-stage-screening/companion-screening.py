import json
import sys

from pathlib import Path

from typesafe_sdk import (
    Choice,
    Noul,
    NoulCriteria,
    TypeSafeClient,
)


NO_BELOW = 0.30
YES_ABOVE = 0.70
PRODUCT_SURE = 0.70


PRODUCTS = {
    "desk_pro": "Electrically adjustable standing desks.",
    "chair_lite": "Ergonomic office chairs.",
    "monitor_arm": "Adjustable arms and mounts for monitors.",
}


CATALOG_MESSAGES = {
    "standing_desk": (
        "The motor on my adjustable standing desk "
        "makes a grinding noise when it moves upward."
    ),
    "office_chair": (
        "The backrest on my ergonomic office chair "
        "will no longer stay in position."
    ),
    "desk_lamp": (
        "My desk lamp stopped working after two weeks. "
        "Can you help me replace it?"
    ),
    "recruiter": (
        "I work in recruiting and would like to speak "
        "to your operations director about hiring."
    ),
}


PRODUCT_CHOICE = Choice(
    instructions=(
        "Which product in `products` is "
        "the main subject of `message`?"
    ),
    criteria=PRODUCTS,
)


CHOICE_WITH_OTHER = Choice(
    instructions=(
        "Which catalog product is `message` about, "
        "or is it outside our catalog?"
    ),
    criteria={
        **PRODUCTS,
        "other": (
            "The message is about a product not sold "
            "by our store, or an unrelated subject."
        ),
    },
)


COMPANION = Noul(
    instructions=(
        "Is `message` genuinely about at least one "
        "product sold in `products`?"
    ),
    criteria=NoulCriteria(
        true=(
            "The message concerns a listed product, "
            "including support requests, defects, "
            "orders, or questions about that product."
        ),
        false=(
            "The message concerns another product "
            "not in our catalog, an external service, "
            "recruiting, or an unrelated subject."
        ),
    ),
)


COMPANION_QUESTIONS = {
    "product": PRODUCT_CHOICE,
    "about_our_product": COMPANION,
}


def decide_catalog(
    applicability,
    selected_product,
    selected_probability,
):
    if applicability < NO_BELOW:
        return "general_inbox"

    if (
        applicability > YES_ABOVE
        and selected_probability > PRODUCT_SURE
    ):
        return f"product_team:{selected_product}"

    return "human_review"


def route_catalog_response(response):
    applicability = (
        response.nouls["about_our_product"].noul
    )

    if applicability < NO_BELOW:
        return {
            "action": "general_inbox",
            "applicability": applicability,
            "suggested_product": None,
        }

    product_answer = response.choices["product"]

    selected = product_answer.choice
    selected_probability = (
        product_answer.probabilities[selected]
    )

    return {
        "action": decide_catalog(
            applicability,
            selected,
            selected_probability,
        ),
        "applicability": applicability,
        "suggested_product": selected,
    }


SCREEN_QUESTION = Noul(
    instructions=(
        "Does the sender of `message` expect "
        "a reply or follow-up action from our support team?"
    ),
    criteria=NoulCriteria(
        true=(
            "The message explicitly asks for help, "
            "an answer, order follow-up, a resolution, "
            "or another action from support."
        ),
        false=(
            "The message is a thank-you, a completed "
            "notification, an automated receipt, "
            "a newsletter, or an informational note "
            "that does not request follow-up."
        ),
    ),
)


INBOX_MESSAGES = {
    "needs_help": {
        "customer_id": "C101",
        "text": (
            "I ordered a standing desk two weeks ago. "
            "Tracking has not updated, and I need it "
            "before I move next Thursday. "
            "Can someone help me?"
        ),
    },

    "thank_you": {
        "customer_id": "C102",
        "text": (
            "Thanks! The chair arrived yesterday "
            "and everything is working great."
        ),
    },

    "automatic_receipt": {
        "customer_id": "C103",
        "text": (
            "Your payment was processed successfully. "
            "This is an automatic notification. "
            "Replies to this address are not monitored."
        ),
    },

    "uncertain_note": {
        "customer_id": "C104",
        "text": (
            "The desk arrived with one screw missing. "
            "I had a spare and managed to assemble it. "
            "Just wanted to let you know."
        ),
    },
}


TRIAGE_QUESTIONS = {
    "request_kind": Choice(
        instructions=(
            "What is the customer's main support request "
            "in `message`, considering the customer record?"
        ),
        criteria={
            "order_status": (
                "The customer needs tracking, delivery, "
                "or order status information."
            ),
            "return_or_refund": (
                "The customer requests a return, "
                "cancellation, or refund."
            ),
            "parts_or_damage": (
                "The customer needs help with "
                "a missing part, defect, or damaged product."
            ),
            "other": (
                "The support request does not fit "
                "the listed categories."
            ),
        },
    ),

    "repeat_contact": Noul(
        instructions=(
            "Does `customer.previous_contacts` show "
            "an earlier contact about the same unresolved "
            "issue described in `message`?"
        ),
        criteria=NoulCriteria(
            true=(
                "A prior contact refers to the same issue "
                "and remains unresolved."
            ),
            false=(
                "No previous contact about the same issue "
                "is documented, or earlier issues "
                "are unrelated or resolved."
            ),
        ),
    ),
}


def screen_policy(probability):
    if probability < NO_BELOW:
        return "archive"

    if probability > YES_ABOVE:
        return "full_triage"

    return "quick_review"


def load_customer_record(customer_id):
    print(
        "[CONTEXT LOAD] Fetching full customer record:",
        customer_id,
    )

    path = Path(__file__).with_name(
        "customer-records.json"
    )

    records = json.loads(
        path.read_text(encoding="utf-8")
    )

    return records[customer_id]


def run_two_stage(client, item):
    requests = 0

    screen_response = client.system_one(
        model="jev-latest",
        state={
            "message": item["text"],
        },
        questions={
            "expects_reply": SCREEN_QUESTION,
        },
    )

    requests += 1

    probability = (
        screen_response.nouls["expects_reply"].noul
    )

    route = screen_policy(probability)

    print("Screen Noul:", probability)
    print("Screen route:", route)

    if route != "full_triage":
        print(
            "No customer history loaded. "
            "No full triage request sent."
        )

        return {
            "route": route,
            "requests": requests,
            "screen_probability": probability,
            "customer_record_loaded": False,
        }

    customer_record = load_customer_record(
        item["customer_id"]
    )

    full_state = {
        "message": item["text"],
        "customer": customer_record,
    }

    triage_response = client.system_one(
        model="jev-latest",
        state=full_state,
        questions=TRIAGE_QUESTIONS,
    )

    requests += 1

    request_answer = (
        triage_response.choices["request_kind"]
    )

    repeat_probability = (
        triage_response.nouls["repeat_contact"].noul
    )

    print("Request kind:", request_answer.choice)
    print("Repeat contact:", repeat_probability)

    return {
        "route": "full_triage",
        "requests": requests,
        "screen_probability": probability,
        "customer_record_loaded": True,
        "request_kind": request_answer.choice,
        "repeat_contact": repeat_probability,
    }


def run_fixtures():
    print("CONTROLLED FIXTURES — NOT API RESULTS")

    catalog_fixtures = [
        ("Outside catalog", 0.02, "desk_pro", 0.96),
        ("Product confirmed", 0.98, "desk_pro", 0.94),
        ("Uncertain", 0.52, "chair_lite", 0.81),
        ("Unclear product", 0.95, "desk_pro", 0.54),
    ]

    print("\nCompanion Noul policy:")

    for name, applicability, product, probability in catalog_fixtures:
        print(
            name,
            "->",
            decide_catalog(
                applicability,
                product,
                probability,
            ),
        )

    print("\nTwo-Stage Screening policy:")

    for name, value in [
        ("Positive", 0.97),
        ("Negative", 0.08),
        ("Uncertain", 0.48),
    ]:
        print(name, "->", screen_policy(value))


def run_catalog(client):
    for name, message in CATALOG_MESSAGES.items():
        state = {
            "message": message,
            "products": PRODUCTS,
        }

        print("\n" + "=" * 50)
        print("CATALOG CASE:", name)

        other_response = client.system_one(
            model="jev-latest",
            state=state,
            questions={
                "product": CHOICE_WITH_OTHER,
            },
        )

        other_answer = (
            other_response.choices["product"]
        )

        print(
            "Choice + other:",
            other_answer.choice,
        )

        print(
            "Other probabilities:",
            other_answer.probabilities,
        )

        companion_response = client.system_one(
            model="jev-latest",
            state=state,
            questions=COMPANION_QUESTIONS,
        )

        print(
            "Companion route:",
            route_catalog_response(companion_response),
        )


def run_inbox(client):
    for name, item in INBOX_MESSAGES.items():
        print("\n" + "=" * 50)
        print("INBOX CASE:", name)

        result = run_two_stage(
            client,
            item,
        )

        print("Result:", result)


def main():
    mode = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "--fixtures"
    )

    if mode == "--fixtures":
        run_fixtures()
        return

    if mode not in {
        "--catalog",
        "--inbox",
        "--all",
    }:
        raise SystemExit(
            "Use --fixtures, --catalog, --inbox or --all"
        )

    with TypeSafeClient() as client:
        if mode in {"--catalog", "--all"}:
            run_catalog(client)

        if mode in {"--inbox", "--all"}:
            run_inbox(client)


if __name__ == "__main__":
    main()
