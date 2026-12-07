import sys

from math import isclose, isfinite

from typesafe_sdk import (
    Noul,
    Score,
    TypeSafeClient,
)


LEADS = {
    "orion": {
        "company": "Orion Logistics",
        "audience": "60 software engineers",
        "need": (
            "Hands-on AI coding tools training "
            "for the engineering team"
        ),
        "project": (
            "Engineering education pilot approved "
            "by learning director"
        ),
        "timeline": "Start within two months",
        "buyer_message": (
            "Please send pricing for 60 seats "
            "and propose a rollout plan."
        ),
        "procurement": (
            "Training budget approved; "
            "standard contract review remains."
        ),
    },

    "delta": {
        "company": "Delta Systems",
        "audience": "90 developers",
        "need": (
            "Enterprise AI engineering enablement program"
        ),
        "project": (
            "Executive sponsor and launch plan confirmed"
        ),
        "timeline": "Start within this month",
        "buyer_message": (
            "Send a formal quotation for 90 seats "
            "so we can start immediately."
        ),
        "procurement": (
            "Security department has denied vendor onboarding "
            "until an unresolved assessment is cleared; "
            "contracting is currently blocked."
        ),
    },

    "inquiry": {
        "company": "Independent Inquiry",
        "audience": (
            "Individual professional, "
            "no corporate cohort identified"
        ),
        "need": "Curious about AI training options",
        "project": "No approved training project",
        "timeline": "No planned start date",
        "buyer_message": (
            "I'm gathering information about "
            "courses for the future."
        ),
        "procurement": (
            "No buying process established or discussed."
        ),
    },
}


RUBRICS = {
    "fit": [
        "No identifiable fit between the stated need and corporate AI training.",
        "Adjacent interest, but the target audience or training requirements are unclear.",
        "Relevant corporate training need with some requirements still being defined.",
        "Clear corporate audience and need directly aligned with hands-on AI training.",
    ],

    "intent": [
        "Only general curiosity; no identifiable training initiative.",
        "Exploring a possible training initiative without an approved plan.",
        "A defined training initiative with objectives and active comparison of solutions.",
        "A sponsored training initiative with a specific rollout plan and internal commitment.",
    ],

    "urgency": [
        "No start date, or a project planned more than six months away.",
        "Tentative start in a later quarter, with no immediate deadline.",
        "Training planned within one to three months.",
        "Training is expected to begin within the current month or an explicit immediate deadline exists.",
    ],

    "risk": [
        "Evidence of readiness to contract, with no material procurement blockers known.",
        "Ordinary contract or procurement steps remain, without a stated blocking issue.",
        "Important approval, budget, or procurement dependencies are unresolved and may delay a contract.",
        "An explicit unresolved prohibition or blocker currently prevents supplier onboarding or signing.",
    ],
}


QUESTIONS = {
    "fit": Score(
        instructions=(
            "How well does this organization's stated audience "
            "and training need fit our hands-on corporate AI "
            "training offer? Use `audience` and `need`."
        ),
        criteria=RUBRICS["fit"],
    ),

    "intent": Score(
        instructions=(
            "How concrete and internally committed is the "
            "company's training initiative? Use `project`; "
            "assess project readiness, not the presence "
            "of a pricing request."
        ),
        criteria=RUBRICS["intent"],
    ),

    "urgency": Score(
        instructions=(
            "How soon is this training project planned "
            "to begin? Use `timeline`."
        ),
        criteria=RUBRICS["urgency"],
    ),

    "risk": Score(
        instructions=(
            "How significant are the currently documented "
            "commercial or procurement blockers? "
            "Use `procurement`; higher means more severe blockers. "
            "Do not assume an unmentioned approval is granted."
        ),
        criteria=RUBRICS["risk"],
    ),

    "buying_signal": Noul(
        instructions=(
            "Does `buyer_message` explicitly request pricing, "
            "a quotation, a purchase order, or commencement "
            "of a buying process? Do not infer this merely "
            "from general interest."
        )
    ),
}


WEIGHTS = {
    "fit": 0.30,
    "intent": 0.25,
    "urgency": 0.15,
    "buying_signal": 0.20,
    "low_risk": 0.10,
}


CAUTIOUS_WEIGHTS = {
    "fit": 0.15,
    "intent": 0.20,
    "urgency": 0.15,
    "buying_signal": 0.20,
    "low_risk": 0.30,
}


FIXTURES = {
    "orion": {
        "fit": 3.0,
        "intent": 2.5,
        "urgency": 2.0,
        "buying_signal": 0.90,
        "risk": 1.0,
    },

    "delta": {
        "fit": 3.0,
        "intent": 3.0,
        "urgency": 3.0,
        "buying_signal": 0.95,
        "risk": 3.0,
    },

    "inquiry": {
        "fit": 1.0,
        "intent": 0.7,
        "urgency": 0.2,
        "buying_signal": 0.10,
        "risk": 0.0,
    },
}


def evaluate_policy(signals, weights=WEIGHTS):
    expected = {
        "fit",
        "intent",
        "urgency",
        "buying_signal",
        "risk",
    }

    if set(signals) != expected:
        raise ValueError("Missing or unexpected signal keys.")

    for key in ("fit", "intent", "urgency", "risk"):
        value = signals[key]

        if not isfinite(value) or not 0 <= value <= 3:
            raise ValueError(f"Invalid Score for {key}: {value}")

    buying = signals["buying_signal"]

    if not isfinite(buying) or not 0 <= buying <= 1:
        raise ValueError("Invalid Noul buying signal.")

    expected_weights = {
        "fit",
        "intent",
        "urgency",
        "buying_signal",
        "low_risk",
    }

    if set(weights) != expected_weights:
        raise ValueError("Invalid weight keys.")

    if (
        any(
            not isfinite(value) or value < 0
            for value in weights.values()
        )
        or not isclose(
            sum(weights.values()),
            1.0,
            abs_tol=1e-9,
        )
    ):
        raise ValueError(
            "Weights must be nonnegative and add to 1."
        )

    normalized = {
        "fit": signals["fit"] / 3,
        "intent": signals["intent"] / 3,
        "urgency": signals["urgency"] / 3,
        "buying_signal": signals["buying_signal"],
        "low_risk": 1 - signals["risk"] / 3,
    }

    contributions = {
        name: round(
            100 * normalized[name] * weights[name],
            2,
        )
        for name in weights
    }

    total = round(
        100 * sum(
            normalized[name] * weights[name]
            for name in weights
        ),
        2,
    )

    if signals["risk"] >= 2.5:
        status = "manual_review_due_to_blocker"

    elif total >= 80:
        status = "high_priority_sales_queue"

    elif total >= 60:
        status = "medium_priority_sales_queue"

    else:
        status = "low_priority_nurture"

    return {
        "composite_score": total,
        "status": status,
        "normalized": normalized,
        "contributions": contributions,
    }


def show_row(name, signals, weights):
    result = evaluate_policy(signals, weights)

    print(
        f"\n{name}: "
        f"{result['composite_score']}/100 | "
        f"{result['status']}"
    )

    for key in weights:
        print(
            f"  {key:15} "
            f"normalized={result['normalized'][key]:.3f} "
            f"contribution={result['contributions'][key]:.2f}"
        )

    return result


def run_fixtures():
    print("CONTROLLED FIXTURES — NOT MODEL OUTPUT")

    scenarios = [
        ("BASE WEIGHTS", WEIGHTS),
        ("RISK-HEAVY WEIGHTS", CAUTIOUS_WEIGHTS),
    ]

    for label, weights in scenarios:
        print("\n" + label)

        ranking = []

        for name, signals in FIXTURES.items():
            result = show_row(name, signals, weights)
            ranking.append((name, result))

        ranking.sort(
            key=lambda item: item[1]["composite_score"],
            reverse=True,
        )

        print(
            "Numeric ranking:",
            " > ".join(
                name for name, _ in ranking
            ),
        )


def print_table(rows):
    print(
        f"\n{'name':8} {'fit':>5} {'intent':>6} {'urgency':>7} "
        f"{'buying':>6} {'risk':>5} {'score':>6}  status"
    )

    for name, signals, result in rows:
        print(
            f"{name:8} "
            f"{signals['fit']:5.2f} "
            f"{signals['intent']:6.2f} "
            f"{signals['urgency']:7.2f} "
            f"{signals['buying_signal']:6.2f} "
            f"{signals['risk']:5.2f} "
            f"{result['composite_score']:6.2f}  "
            f"{result['status']}"
        )


def run_live(selected_names):
    print("REAL JEV API RESULTS")

    rows = []

    with TypeSafeClient() as client:
        for name in selected_names:
            state = LEADS[name]

            response = client.system_one(
                model="jev-latest",
                state=state,
                questions=QUESTIONS,
            )

            signals = {
                key: response.scores[key].score
                for key in (
                    "fit",
                    "intent",
                    "urgency",
                    "risk",
                )
            }

            signals["buying_signal"] = (
                response.nouls["buying_signal"].noul
            )

            print("\nLead:", name)
            print("Raw Jev signals:", signals)

            for key in ("fit", "intent", "urgency", "risk"):
                print(
                    f"{key} confidence:",
                    response.scores[key].confidence,
                )

            print(
                "Input tokens:",
                response.usage.input_tokens,
            )

            print(
                "Output tokens:",
                response.usage.output_tokens,
            )

            result = show_row(name, signals, WEIGHTS)
            rows.append((name, signals, result))

    return rows


if __name__ == "__main__":
    if "--live" in sys.argv:
        selected = [
            name
            for name in sys.argv[2:]
            if name in LEADS
        ] or list(LEADS)

        print_table(run_live(selected))

    else:
        run_fixtures()
