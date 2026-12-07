import json
import shutil
import subprocess
import sys

from dataclasses import dataclass
from pathlib import Path

from typesafe_sdk import (
    Choice,
    Noul,
    Score,
    TypeSafeClient,
)


MODEL_BY_PROFILE = {
    "fast": "haiku",
    "balanced": "sonnet",
    "deep": "opus",
}


TASKS = {
    "quick": (
        "Give me three short, distinct English titles "
        "for a beginner lesson on Python list "
        "comprehensions. No explanations."
    ),

    "balanced": (
        "Draft a 350-word English introduction to a "
        "beginner course module on prompt design. "
        "Distinguish task instructions, context, "
        "and examples; include one concrete "
        "classroom exercise and a concise recap. "
        "Keep the voice accessible and practical."
    ),

    "deep": (
        "Review this education-platform architecture "
        "proposal: students can begin anonymously, "
        "upgrade to an account, study offline, "
        "and sync progress from multiple devices. "
        "XP is awarded only for completed evaluated "
        "steps, and retries must never double-charge. "
        "Compare at least two approaches to sync "
        "conflict resolution and idempotency; "
        "identify failure modes and recommend an "
        "architecture with explicit trade-offs and tests."
    ),
}


ROUTING_QUESTIONS = {
    "task_kind": Choice(
        instructions=(
            "Which kind of output does `task.request` "
            "principally require? Classify the task, "
            "not its subject matter."
        ),
        criteria={
            "short_copy": (
                "A small, direct piece of text such as "
                "a few titles, labels, or a concise "
                "rewrite, without substantial analysis."
            ),

            "educational_content": (
                "A structured educational explanation, "
                "introduction, lesson segment, or teaching "
                "material that must meet several clear "
                "editorial constraints."
            ),

            "technical_analysis": (
                "A technical design, architecture review, "
                "systems analysis, or comparison of "
                "alternatives and their implications."
            ),

            "other": (
                "A task that does not clearly fit "
                "the categories above."
            ),
        },
    ),

    "reasoning_load": Score(
        instructions=(
            "How much multi-step reasoning and "
            "reconciliation of constraints does "
            "`task.request` require? Judge the work "
            "requested, not the length of the "
            "user's message."
        ),
        criteria=[
            (
                "Direct output with one simple "
                "instruction and little analysis."
            ),
            (
                "Several clearly specified requirements "
                "with simple organization."
            ),
            (
                "Substantial structured reasoning with "
                "interactions among constraints."
            ),
            (
                "System-level reasoning with competing "
                "trade-offs, failure modes, "
                "and design choices."
            ),
        ],
    ),

    "tradeoffs_required": Noul(
        instructions=(
            "Does `task.request` explicitly require "
            "comparing competing technical alternatives "
            "or analyzing trade-offs between constraints?"
        )
    ),
}


@dataclass(frozen=True)
class RoutingSignals:
    task_kind: str
    reasoning_load: float
    tradeoffs_required: float


def choose_profile(signals):
    if (
        signals.task_kind == "technical_analysis"
        or signals.reasoning_load >= 2.35
        or (
            signals.reasoning_load >= 1.65
            and signals.tradeoffs_required >= 0.70
        )
    ):
        return (
            "deep",
            "Technical depth or substantial trade-offs",
        )

    if (
        signals.task_kind == "short_copy"
        and signals.reasoning_load <= 0.80
        and signals.tradeoffs_required < 0.30
    ):
        return (
            "fast",
            "Short, low-complexity output",
        )

    return (
        "balanced",
        "Structured task; balanced capacity and cost",
    )


FIXTURES = {
    "quick": RoutingSignals("short_copy", 0.40, 0.05),
    "balanced": RoutingSignals("educational_content", 1.50, 0.15),
    "deep": RoutingSignals("technical_analysis", 2.80, 0.95),
}


def run_fixtures():
    print("CONTROLLED ROUTING FIXTURES")
    print("NOT JEV API RESULTS")
    print()

    for name, signals in FIXTURES.items():
        profile, reason = choose_profile(signals)
        print(name, "->", profile, "->", MODEL_BY_PROFILE[profile])


def generate_with_claude_code(prompt, model_alias):
    claude = shutil.which("claude")

    if claude is None:
        raise RuntimeError(
            "Claude Code CLI not found."
        )

    command = [
        claude,
        "--print",
        "--model", model_alias,
        "--output-format", "json",
        "--tools", "",
        "--disallowedTools", "mcp__*",
        "--no-session-persistence",
        "--max-turns", "1",
    ]

    instruction = (
        "Respond to the following educational "
        "demonstration task directly. "
        "Do not use external tools, read files, "
        "edit files, or execute commands. "
        "Provide only the requested final content."
        "\n\nTASK:\n"
        + prompt
    )

    result = subprocess.run(
        command,
        input=instruction,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=240,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Claude Code execution failed: "
            + (
                result.stderr.strip()
                or result.stdout.strip()
            )[:500]
        )

    payload = json.loads(result.stdout)

    if payload.get("is_error"):
        raise RuntimeError(
            "Claude Code reported an error."
        )

    generated_text = payload.get("result")

    if not isinstance(generated_text, str) or not generated_text.strip():
        raise RuntimeError(
            "Claude Code returned no final text."
        )

    return generated_text


def evaluate_requirements(client, task_text):
    response = client.system_one(
        model="jev-latest",
        state={
            "task": {
                "request": task_text
            }
        },
        questions=ROUTING_QUESTIONS,
    )

    signals = RoutingSignals(
        task_kind=response.choices["task_kind"].choice,
        reasoning_load=response.scores["reasoning_load"].score,
        tradeoffs_required=response.nouls["tradeoffs_required"].noul,
    )

    return signals, response


OUTPUT_DIR = Path(__file__).parent / "outputs"


def print_route(task_text, signals, reason, profile, model_alias):
    print("[INPUT]")
    print(task_text)

    print("\n[JEV SIGNALS]")
    print("task_kind:", signals.task_kind)
    print("reasoning_load:", signals.reasoning_load)
    print("tradeoffs_required:", signals.tradeoffs_required)

    print("\n[ROUTING POLICY]")
    print(reason)

    print("\n[SELECTED PROFILE]")
    print(profile)

    print("\n[SELECTED CLAUDE MODEL ALIAS]")
    print(model_alias)

    print("\n[EXECUTION]")
    print("claude --print --model", model_alias, "--output-format json")


def save_outputs(task_name, generated, signals, profile, model_alias, reason):
    OUTPUT_DIR.mkdir(exist_ok=True)

    text_path = OUTPUT_DIR / f"{task_name}.md"
    text_path.write_text(generated + "\n", encoding="utf-8")

    route_log = {
        "task": task_name,
        "jev_signals": {
            "task_kind": signals.task_kind,
            "reasoning_load": signals.reasoning_load,
            "tradeoffs_required": signals.tradeoffs_required,
        },
        "route_profile": profile,
        "selected_claude_alias": model_alias,
        "policy_reason": reason,
    }

    route_path = OUTPUT_DIR / f"{task_name}.route.json"
    route_path.write_text(
        json.dumps(route_log, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nSaved:", f"outputs/{text_path.name}")
    print("Saved:", f"outputs/{route_path.name}")


def run_router(client, task_name):
    task_text = TASKS[task_name]

    signals, response = evaluate_requirements(
        client,
        task_text,
    )

    profile, reason = choose_profile(signals)

    model_alias = MODEL_BY_PROFILE[profile]

    print_route(task_text, signals, reason, profile, model_alias)

    generated = generate_with_claude_code(
        task_text,
        model_alias,
    )

    print("\n[GENERATED TEXT]")
    print(generated)

    save_outputs(task_name, generated, signals, profile, model_alias, reason)


if __name__ == "__main__":
    if "--fixtures" in sys.argv:
        run_fixtures()

    elif "--live" in sys.argv:
        task_name = sys.argv[sys.argv.index("--live") + 1]

        with TypeSafeClient() as client:
            run_router(client, task_name)
