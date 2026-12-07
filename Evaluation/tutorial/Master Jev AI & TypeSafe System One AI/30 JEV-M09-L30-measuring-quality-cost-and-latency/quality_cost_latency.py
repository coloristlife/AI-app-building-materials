import argparse
import csv
import json
import random
import shutil
import subprocess
import sys

from pathlib import Path
from statistics import mean, median
from time import perf_counter

from typesafe_sdk import TypeSafeClient

from model_router import (
    MODEL_BY_PROFILE,
    TASKS,
    choose_profile,
    evaluate_requirements,
    generate_with_claude_code,
)

from llm_cascade import (
    assess_verification,
    generate_attempt,
    verify_with_jev,
)

from model_router import RoutingSignals


# generate_with_claude_code is imported because this benchmark
# measures that same Claude Code path. It returns only text, so
# run_claude below issues the same command and also keeps metadata.

BASELINE_MODEL = "opus"
JEV_PRICE_USD_PER_M_INPUT = 0.042


def elapsed_ms(started):
    return int(round((perf_counter() - started) * 1000))


def jev_estimate_usd(input_tokens):
    if input_tokens is None:
        return None
    return (
        input_tokens
        / 1_000_000
        * JEV_PRICE_USD_PER_M_INPUT
    )


BENCHMARK_ROOT = Path(__file__).parent / "benchmark"
BLIND_SEED = 30
CLAUDE_TIMEOUT_S = 240

CLAUDE_INSTRUCTION = (
    "Respond to the following educational "
    "demonstration task directly. "
    "Do not use external tools, read files, "
    "edit files, or execute commands. "
    "Provide only the requested final content."
    "\n\nTASK:\n"
)

CSV_FIELDS = [
    "repeat",
    "task",
    "strategy",
    "models_requested",
    "generation_calls",
    "production_jev_calls",
    "logical_production_calls",
    "production_latency_ms",
    "audit_latency_ms",
    "quality_gate",
    "quality_pass",
    "final_status",
    "delivered",
    "generation_cli_cost_usd_estimated",
    "production_jev_cost_usd_estimated",
    "production_total_usd_estimated",
    "audit_jev_cost_usd_estimated",
    "regenerations",
    "escalations",
    "human_review",
    "audit_jev_calls",
    "production_jev_input_tokens",
    "audit_jev_input_tokens",
]


def add_costs(*values):
    if any(value is None for value in values):
        return None
    return sum(values)


def sum_reported_tokens(calls, field):
    if not calls:
        return 0
    values = [call[field] for call in calls]
    if any(value is None for value in values):
        return None
    return sum(values)


def format_cost(value):
    if value is None:
        return "N/A"
    return f"{value:.8f}"


def format_optional(value):
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def models_as_text(models):
    return " > ".join(models) if models else ""


class UsageTracker:
    def __init__(self, client):
        self._client = client
        self.calls = []

    def system_one(self, **kwargs):
        response = self._client.system_one(**kwargs)
        usage = getattr(response, "usage", None)
        self.calls.append(
            {
                "input_tokens": (
                    getattr(usage, "input_tokens", None)
                    if usage is not None
                    else None
                ),
                "output_tokens": (
                    getattr(usage, "output_tokens", None)
                    if usage is not None
                    else None
                ),
            }
        )
        return response

    def __getattr__(self, name):
        return getattr(self._client, name)

    def consume(self):
        taken = self.calls
        self.calls = []
        return taken


def run_claude(prompt, model_alias):
    claude = shutil.which("claude")
    if claude is None:
        raise RuntimeError("Claude Code CLI not found.")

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

    result = subprocess.run(
        command,
        input=CLAUDE_INSTRUCTION + prompt,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=CLAUDE_TIMEOUT_S,
        check=False,
    )

    if result.returncode != 0:
        detail = (result.stderr.strip() or result.stdout.strip())[:500]
        raise RuntimeError(
            "Claude Code execution failed: " + detail
        )

    payload = json.loads(result.stdout)
    if payload.get("is_error"):
        raise RuntimeError("Claude Code reported an error.")

    generated_text = payload.get("result")
    if not isinstance(generated_text, str) or not generated_text.strip():
        raise RuntimeError("Claude Code returned no final text.")

    cost = payload.get("total_cost_usd")
    if not isinstance(cost, (int, float)):
        cost = None

    metadata = {
        "total_cost_usd": cost,
        "duration_ms": payload.get("duration_ms"),
        "num_turns": payload.get("num_turns"),
    }
    return generated_text, metadata


def empty_production():
    return {
        "generation_calls": 0,
        "models_requested": [],
        "generation_costs": [],
        "production_jev_calls": 0,
        "production_jev_input_tokens": 0,
        "production_jev_output_tokens": 0,
        "jev_tokens_complete": True,
    }


def record_generation(production, alias, metadata):
    production["generation_calls"] += 1
    production["models_requested"].append(alias)
    cost = None
    if metadata:
        cost = metadata.get("total_cost_usd")
        if not isinstance(cost, (int, float)):
            cost = None
    production["generation_costs"].append(cost)


def generation_cost_of(production):
    costs = production["generation_costs"]
    if any(cost is None for cost in costs):
        return None
    return sum(costs)


def apply_jev_calls(production, calls):
    production["production_jev_calls"] += len(calls)
    if not production["jev_tokens_complete"]:
        return
    added_in = sum_reported_tokens(calls, "input_tokens")
    added_out = sum_reported_tokens(calls, "output_tokens")
    if added_in is None or added_out is None:
        production["jev_tokens_complete"] = False
        production["production_jev_input_tokens"] = None
        production["production_jev_output_tokens"] = None
        return
    production["production_jev_input_tokens"] += added_in
    production["production_jev_output_tokens"] += added_out


def production_jev_cost(production):
    if production["production_jev_calls"] == 0:
        return 0.0
    return jev_estimate_usd(production["production_jev_input_tokens"])


def run_baseline(task, generator, verifier):
    started = perf_counter()
    production = empty_production()
    error = None
    candidate = None

    try:
        text, metadata = generator(task["text"], BASELINE_MODEL)
        record_generation(production, BASELINE_MODEL, metadata)
        candidate = text
        status = "accepted"
    except Exception as exc:
        error = str(exc)[:300]
        status = "generation_unavailable"

    latency = elapsed_ms(started)
    cli_cost = generation_cost_of(production)
    jev_cost = 0.0

    return {
        "strategy": "baseline",
        "task": task["name"],
        "final_status": status,
        "candidate": candidate,
        "models_requested": list(production["models_requested"]),
        "generation_calls": production["generation_calls"],
        "production_jev_calls": 0,
        "production_jev_input_tokens": 0,
        "production_jev_output_tokens": 0,
        "generation_cli_cost_usd_estimated": cli_cost,
        "production_jev_cost_usd_estimated": jev_cost,
        "production_total_usd_estimated": add_costs(cli_cost, jev_cost),
        "production_latency_ms": latency,
        "logical_production_calls": production["generation_calls"],
        "regenerations": 0,
        "escalations": 0,
        "human_review": 0,
        "cascade_log": None,
        "error": error,
    }


def run_cascade(task, generator, verifier, route, tracker):
    started = perf_counter()
    production = empty_production()
    error = None
    candidate = None
    log = None

    try:
        profile, reason, signals = route(task["text"])
        apply_jev_calls(production, tracker.consume())

        def tracked_generate(prompt, alias):
            text, metadata = generator(prompt, alias)
            record_generation(production, alias, metadata)
            return text

        def tracked_verify(request, candidate_text):
            risks = verifier(request, candidate_text)
            apply_jev_calls(production, tracker.consume())
            return risks

        routing = {
            "jev_signals": {
                "task_kind": signals.task_kind,
                "reasoning_load": signals.reasoning_load,
                "tradeoffs_required": signals.tradeoffs_required,
            },
            "policy_reason": reason,
        }

        log = generate_attempt(
            task["text"],
            profile,
            routing,
            generate=tracked_generate,
            verify=tracked_verify,
        )
        status = log["final_status"]
        drafts = log.get("drafts") or []
        if status == "accepted":
            candidate = drafts[log["accepted_generation"] - 1]
        elif drafts:
            candidate = drafts[-1]
        if log.get("error"):
            error = log["error"]
    except Exception as exc:
        error = str(exc)[:300]
        status = "routing_unavailable"
        tracker.consume()

    latency = elapsed_ms(started)
    attempts = (log or {}).get("attempts") or []
    regenerations = sum(
        1 for attempt in attempts if attempt.get("phase") == "repair"
    )
    escalations = sum(
        1 for attempt in attempts if attempt.get("phase") == "escalation"
    )
    human_review = 1 if status == "human_review" else 0
    cli_cost = generation_cost_of(production)
    jev_cost = production_jev_cost(production)

    saved_log = None
    if log is not None:
        saved_log = {
            key: value
            for key, value in log.items()
            if key != "drafts"
        }

    return {
        "strategy": "cascade",
        "task": task["name"],
        "final_status": status,
        "candidate": candidate,
        "models_requested": list(production["models_requested"]),
        "generation_calls": production["generation_calls"],
        "production_jev_calls": production["production_jev_calls"],
        "production_jev_input_tokens": production["production_jev_input_tokens"],
        "production_jev_output_tokens": production["production_jev_output_tokens"],
        "generation_cli_cost_usd_estimated": cli_cost,
        "production_jev_cost_usd_estimated": jev_cost,
        "production_total_usd_estimated": add_costs(cli_cost, jev_cost),
        "production_latency_ms": latency,
        "logical_production_calls": (
            production["generation_calls"]
            + production["production_jev_calls"]
        ),
        "regenerations": regenerations,
        "escalations": escalations,
        "human_review": human_review,
        "cascade_log": saved_log,
        "error": error,
    }


def audit(task, candidate, verifier, tracker):
    started = perf_counter()
    result = {
        "quality_gate": "unavailable",
        "quality_pass": None,
        "audit_jev_calls": 0,
        "audit_jev_input_tokens": None,
        "audit_jev_output_tokens": None,
        "audit_jev_cost_usd_estimated": None,
        "audit_ms": 0,
        "risk_probabilities": None,
        "audit_findings": None,
        "audit_error": None,
    }

    if not candidate:
        result["audit_error"] = "no candidate to audit"
        result["audit_ms"] = elapsed_ms(started)
        return result

    tracker.consume()
    try:
        risks = verifier(task["text"], candidate)
        gate, findings = assess_verification(risks)
        result["risk_probabilities"] = risks
        result["audit_findings"] = findings
        if gate == "invalid":
            result["quality_gate"] = "unavailable"
            result["audit_error"] = "invalid verification result"
        else:
            result["quality_gate"] = gate
            result["quality_pass"] = gate == "pass"
    except Exception as exc:
        result["audit_error"] = str(exc)[:300]

    calls = tracker.consume()
    result["audit_jev_calls"] = len(calls)
    result["audit_jev_input_tokens"] = sum_reported_tokens(
        calls, "input_tokens"
    )
    result["audit_jev_output_tokens"] = sum_reported_tokens(
        calls, "output_tokens"
    )
    result["audit_jev_cost_usd_estimated"] = jev_estimate_usd(
        result["audit_jev_input_tokens"]
    )
    result["audit_ms"] = elapsed_ms(started)
    return result


CANONICAL_TASKS = ("quick", "balanced", "deep")


def strategy_order(task_name, repeat_index):
    # Order follows the task's place in the full set, not the
    # position in this invocation's --tasks list, so incremental
    # live runs keep the same alternation as a single combined run.
    try:
        task_index = CANONICAL_TASKS.index(task_name)
    except ValueError:
        task_index = 0
    if (task_index + repeat_index) % 2 == 0:
        return ("baseline", "cascade")
    return ("cascade", "baseline")


def live_route(tracker):
    def route(task_text):
        signals, _response = evaluate_requirements(tracker, task_text)
        profile, reason = choose_profile(signals)
        return profile, reason, signals

    return route


def live_verifier(tracker):
    def verifier(request, candidate):
        return verify_with_jev(tracker, request, candidate)

    return verifier


def print_observed(row):
    print("[TASK]", row["task"])
    print("[STRATEGY]", row["strategy"])
    print(
        "[GENERATION]",
        models_as_text(row["models_requested"]) or "(none)",
        "calls=" + str(row["generation_calls"]),
    )
    print(
        "[VERIFY]",
        "gate=" + format_optional(row["quality_gate"]),
        "pass=" + format_optional(row["quality_pass"]),
    )
    print(
        "[OBSERVED]",
        "status=" + row["final_status"],
        "latency_ms=" + str(row["production_latency_ms"]),
        "production_cost=" + format_cost(row["production_total_usd_estimated"]),
        "regenerations=" + str(row["regenerations"]),
        "escalations=" + str(row["escalations"]),
        "human_review=" + str(row["human_review"]),
    )
    print()


def execute_strategy(strategy, task, ctx):
    if strategy == "baseline":
        row = run_baseline(task, ctx["generator"], ctx["verifier"])
    else:
        row = run_cascade(
            task,
            ctx["generator"],
            ctx["verifier"],
            ctx["route"],
            ctx["tracker"],
        )
    before_audit = ctx.get("before_audit")
    if before_audit:
        before_audit(strategy)
    audit_result = audit(
        task,
        row["candidate"],
        ctx["verifier"],
        ctx["tracker"],
    )
    row.update(audit_result)
    row["delivered"] = row["final_status"] == "accepted"
    return row


def make_csv_row(row):
    out = {}
    for field in CSV_FIELDS:
        value = row.get(field)
        if field == "models_requested":
            out[field] = models_as_text(value or [])
        elif field in {
            "generation_cli_cost_usd_estimated",
            "production_jev_cost_usd_estimated",
            "production_total_usd_estimated",
            "audit_jev_cost_usd_estimated",
        }:
            out[field] = format_cost(value)
        elif field in {"quality_pass", "delivered"}:
            out[field] = format_optional(value)
        elif field == "audit_latency_ms":
            out[field] = row.get("audit_ms")
        else:
            out[field] = format_optional(value) if value is None else value
    return out


def cost_change_percent(rows):
    totals = []
    for strategy in ("cascade", "baseline"):
        values = [
            row["production_total_usd_estimated"]
            for row in rows
            if row["strategy"] == strategy
        ]
        if not values or any(value is None for value in values):
            return None
        totals.append(sum(values))
    routed, baseline = totals
    if baseline == 0:
        return None
    return (routed / baseline - 1) * 100


def rate(rows, field):
    cascade_rows = [row for row in rows if row["strategy"] == "cascade"]
    if not cascade_rows:
        return None
    flagged = sum(1 for row in cascade_rows if row[field] >= 1)
    return flagged / len(cascade_rows)


def summarize(rows):
    summary = {
        "n_rows": len(rows),
        "cost_change_percent": cost_change_percent(rows),
        "regeneration_rate": rate(rows, "regenerations"),
        "escalation_rate": rate(rows, "escalations"),
        "human_review_rate": rate(rows, "human_review"),
        "strategies": {},
    }
    for strategy in ("baseline", "cascade"):
        group = [row for row in rows if row["strategy"] == strategy]
        latencies = [row["production_latency_ms"] for row in group]
        costs = [
            row["production_total_usd_estimated"]
            for row in group
            if row["production_total_usd_estimated"] is not None
        ]
        quality_known = [
            row for row in group if row["quality_pass"] is not None
        ]
        passed = sum(1 for row in quality_known if row["quality_pass"])
        summary["strategies"][strategy] = {
            "runs": len(group),
            "quality_pass_count": passed,
            "quality_audited": len(quality_known),
            "mean_production_latency_ms": (
                mean(latencies) if latencies else None
            ),
            "median_production_latency_ms": (
                median(latencies) if latencies else None
            ),
            "production_cost_complete": len(costs) == len(group),
            "sum_production_total_usd_estimated": (
                sum(costs) if len(costs) == len(group) else None
            ),
            "generation_calls": sum(row["generation_calls"] for row in group),
            "production_jev_calls": sum(
                row["production_jev_calls"] for row in group
            ),
            "regenerations": sum(row["regenerations"] for row in group),
            "escalations": sum(row["escalations"] for row in group),
            "human_review": sum(row["human_review"] for row in group),
        }
    return summary


def write_report(path, mode, rows, summary):
    synthetic = mode == "fixtures"
    lines = []
    lines.append("# Quality, Cost and Latency - Benchmark Report")
    lines.append("")
    if synthetic:
        lines.append(
            "**SYNTHETIC FIXTURE DATA. NOT A REAL MEASUREMENT "
            "OF JEV, CLAUDE CODE, OR ANY MODEL.**"
        )
        lines.append("")
    lines.append(f"Mode: {mode}")
    lines.append(f"Rows: {len(rows)}")
    lines.append("")
    lines.append("## Strategy summary")
    lines.append("")
    lines.append(
        "| Strategy | Runs | Quality pass | "
        "Mean latency (ms) | Median latency (ms) | "
        "Estimated production cost | Generations | "
        "Jev production calls | Regenerations | "
        "Escalations | Human review |"
    )
    lines.append("|" + "---|" * 11)
    for strategy in ("baseline", "cascade"):
        item = summary["strategies"][strategy]
        cost = format_cost(item["sum_production_total_usd_estimated"])
        quality = (
            f"{item['quality_pass_count']}/{item['quality_audited']}"
        )
        mean_ms = format_optional(
            None
            if item["mean_production_latency_ms"] is None
            else round(item["mean_production_latency_ms"], 1)
        )
        median_ms = format_optional(
            None
            if item["median_production_latency_ms"] is None
            else round(item["median_production_latency_ms"], 1)
        )
        lines.append(
            f"| {strategy} | {item['runs']} | {quality} | "
            f"{mean_ms} | {median_ms} | {cost} | "
            f"{item['generation_calls']} | "
            f"{item['production_jev_calls']} | "
            f"{item['regenerations']} | {item['escalations']} | "
            f"{item['human_review']} |"
        )
    lines.append("")
    lines.append("## Estimated cost change")
    lines.append("")
    change = summary["cost_change_percent"]
    if change is None:
        lines.append(
            "N/A. A percentage is only calculated when every "
            "compared run has a complete estimated production cost."
        )
    else:
        lines.append(
            f"Routed vs baseline: {change:.2f}% "
            "(negative means the routed strategy had a lower "
            "estimated cost in this experiment)."
        )
    lines.append("")
    lines.append("## Fallback rates (cascade only)")
    lines.append("")
    for key in (
        "regeneration_rate",
        "escalation_rate",
        "human_review_rate",
    ):
        value = summary[key]
        shown = "N/A" if value is None else f"{value:.4f}"
        lines.append(f"- {key}: {shown}")
    lines.append("")
    lines.append("## By task and repetition")
    lines.append("")
    lines.append(
        "| Repeat | Task | Strategy | Models | "
        "Generations | Jev prod. calls | Latency ms | "
        "Quality gate | Quality pass | Delivered | "
        "Production cost | Regenerations | Escalations | "
        "Human review |"
    )
    lines.append("|" + "---|" * 14)
    for row in rows:
        lines.append(
            "| {repeat} | {task} | {strategy} | {models} | "
            "{gens} | {jev} | {lat} | {gate} | {passed} | "
            "{delivered} | {cost} | {regen} | {esc} | {human} |".format(
                repeat=row["repeat"],
                task=row["task"],
                strategy=row["strategy"],
                models=models_as_text(row["models_requested"]) or "-",
                gens=row["generation_calls"],
                jev=row["production_jev_calls"],
                lat=row["production_latency_ms"],
                gate=format_optional(row["quality_gate"]),
                passed=format_optional(row["quality_pass"]),
                delivered=format_optional(row["delivered"]),
                cost=format_cost(row["production_total_usd_estimated"]),
                regen=row["regenerations"],
                esc=row["escalations"],
                human=row["human_review"],
            )
        )
    lines.append("")
    lines.append("## Reading these columns")
    lines.append("")
    lines.append(
        "- Estimated cost is not an actual billed charge."
    )
    lines.append(
        "- Production cost excludes the extra audit used only "
        "to compare quality."
    )
    lines.append(
        "- A cascade result sent to human review is a draft, "
        "not automatically delivered content."
    )
    lines.append(
        "- Quality pass is an automated Jev metric on explicit "
        "requirements. It is not proof of factual truth."
    )
    if synthetic:
        lines.append(
            "- These rows are simulated. Do not treat the "
            "percentages as savings or as a model comparison."
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def row_key(row):
    return (row["repeat"], row["task"], row["strategy"])


def load_existing_rows(out_dir):
    path = out_dir / "runs.jsonl"
    if not path.exists():
        return []
    loaded = []
    candidates_dir = out_dir / "candidates"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        candidate_file = item.get("candidate_file")
        if candidate_file:
            disk = out_dir / candidate_file
            if disk.exists():
                item["candidate"] = disk.read_text(encoding="utf-8")
            else:
                item["candidate"] = None
        else:
            item["candidate"] = None
        loaded.append(item)
    return loaded


def merge_rows(existing, incoming):
    combined = {row_key(row): row for row in existing}
    for row in incoming:
        combined[row_key(row)] = row
    order = ["quick", "balanced", "deep"]
    rows = list(combined.values())
    rows.sort(
        key=lambda row: (
            row["repeat"],
            order.index(row["task"]) if row["task"] in order else 99,
            0 if row["strategy"] == "baseline" else 1,
        )
    )
    return rows


def write_outputs(out_dir, mode, rows, summary, merge=False):
    if out_dir.exists() and merge:
        rows = merge_rows(load_existing_rows(out_dir), rows)
        summary = summarize(rows)
        shutil.rmtree(out_dir)
    elif out_dir.exists():
        shutil.rmtree(out_dir)
    candidates_dir = out_dir / "candidates"
    blind_dir = out_dir / "blind_candidates"
    candidates_dir.mkdir(parents=True)
    blind_dir.mkdir()

    csv_path = out_dir / "metrics.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(make_csv_row(row))

    jsonl_path = out_dir / "runs.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            payload = {
                key: value
                for key, value in row.items()
                if key != "candidate"
            }
            payload["candidate_file"] = (
                f"candidates/{row['task']}_r{row['repeat']}_"
                f"{row['strategy']}.md"
                if row.get("candidate")
                else None
            )
            handle.write(json.dumps(payload) + "\n")

    for row in rows:
        if not row.get("candidate"):
            continue
        name = f"{row['task']}_r{row['repeat']}_{row['strategy']}.md"
        (candidates_dir / name).write_text(
            row["candidate"].rstrip() + "\n",
            encoding="utf-8",
        )

    ordered = list(rows)
    rng = random.Random(BLIND_SEED)
    rng.shuffle(ordered)
    mapping = {}
    review_rows = []
    for index, row in enumerate(ordered, start=1):
        code = f"C{index:02d}"
        if row.get("candidate"):
            (blind_dir / f"{code}.md").write_text(
                row["candidate"].rstrip() + "\n",
                encoding="utf-8",
            )
        mapping[code] = {
            "task": row["task"],
            "repeat": row["repeat"],
            "strategy": row["strategy"],
            "final_status": row["final_status"],
            "models_requested": row["models_requested"],
            "has_candidate": bool(row.get("candidate")),
        }
        review_rows.append(
            {
                "candidate_id": code,
                "accuracy_1_to_5": "",
                "completeness_1_to_5": "",
                "clarity_1_to_5": "",
                "notes": "",
            }
        )

    review_path = out_dir / "blind_review.csv"
    with review_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "candidate_id",
                "accuracy_1_to_5",
                "completeness_1_to_5",
                "clarity_1_to_5",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerows(review_rows)

    key_path = out_dir / "blind_key_INSTRUCTOR_ONLY.json"
    key_path.write_text(
        json.dumps(
            {"seed": BLIND_SEED, "mapping": mapping},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    summary_path = out_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )

    write_report(out_dir / "report.md", mode, rows, summary)

    if mode == "fixtures":
        (out_dir / "SYNTHETIC_DATA_NOT_REAL.txt").write_text(
            "SYNTHETIC FIXTURE DATA\n"
            "These files were produced with simulated responses "
            "and simulated costs.\n"
            "They are not measurements of Jev, Claude Code, "
            "or any model.\n"
            "Do not report the percentages as savings or as "
            "evidence about quality, latency, or cost.\n",
            encoding="utf-8",
        )


SYNTHETIC_MARK = "SYNTHETIC FIXTURE - NOT A MODEL RESPONSE.\n\n"

FIXTURE_SCRIPTS = {
    "quick": {
        "route": RoutingSignals("short_copy", 0.40, 0.05),
        "route_reason": "Short, low-complexity output",
        "route_tokens": (700, 8),
        "baseline": {
            "text": (
                SYNTHETIC_MARK
                + "1. Lists Without the Loop\n"
                + "2. A First Look at Comprehensions\n"
                + "3. From For-Loop to One Line\n"
            ),
            "cost": 0.012000,
            "audit_risks": (0.04, 0.03, 0.02),
            "audit_tokens": (900, 10),
        },
        "cascade": {
            "risks": [(0.05, 0.04, 0.02)],
            "costs": [0.001500],
            "verify_tokens": [(650, 9)],
            "audit_risks": (0.06, 0.04, 0.03),
            "audit_tokens": (880, 10),
            "texts": [
                SYNTHETIC_MARK
                + "1. Three Ways to Build a List\n"
                + "2. Python Lists in One Expression\n"
                + "3. Comprehensions for Beginners\n"
            ],
        },
    },
    "balanced": {
        "route": RoutingSignals("educational_content", 1.50, 0.15),
        "route_reason": "Structured task; balanced capacity and cost",
        "route_tokens": (820, 9),
        "baseline": {
            "text": (
                SYNTHETIC_MARK
                + "An introduction to prompt design covering "
                + "instructions and context. This fixture "
                + "intentionally omits a classroom exercise "
                + "and a recap so the audit can fail."
            ),
            "cost": 0.040000,
            "audit_risks": (0.86, 0.41, 0.08),
            "audit_tokens": (1100, 12),
        },
        "cascade": {
            "risks": [
                (0.86, 0.05, 0.03),
                (0.06, 0.04, 0.02),
            ],
            "costs": [0.008000, 0.008500],
            "verify_tokens": [(1000, 11), (1050, 11)],
            "audit_risks": (0.07, 0.05, 0.03),
            "audit_tokens": (1080, 12),
            "texts": [
                SYNTHETIC_MARK
                + "Draft 1 omits the classroom exercise.",
                SYNTHETIC_MARK
                + "Draft 2 includes instructions, context, "
                + "examples, one classroom exercise, and a recap.",
            ],
        },
    },
    "deep": {
        "route": RoutingSignals("technical_analysis", 2.80, 0.95),
        "route_reason": "Technical depth or substantial trade-offs",
        "route_tokens": (980, 10),
        "baseline": {
            "text": (
                SYNTHETIC_MARK
                + "Architecture review covering anonymous upgrade, "
                + "offline sync, session recovery, idempotent XP, "
                + "two conflict-resolution approaches, failure "
                + "modes, and tests."
            ),
            "cost": 0.055000,
            "audit_risks": (0.08, 0.05, 0.03),
            "audit_tokens": (1400, 14),
        },
        "cascade": {
            "risks": [(0.07, 0.05, 0.04)],
            "costs": [0.052000],
            "verify_tokens": [(1300, 13)],
            "audit_risks": (0.09, 0.06, 0.04),
            "audit_tokens": (1420, 14),
            "texts": [
                SYNTHETIC_MARK
                + "Routed architectural analysis of sync, "
                + "idempotency, account upgrade, and tests."
            ],
        },
    },
}


class FixtureTracker:
    def __init__(self):
        self.queue = []
        self.calls = []

    def enqueue(self, input_tokens, output_tokens):
        self.queue.append(
            {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }
        )

    def record_next(self):
        if not self.queue:
            self.calls.append(
                {"input_tokens": None, "output_tokens": None}
            )
            return
        self.calls.append(self.queue.pop(0))

    def consume(self):
        taken = self.calls
        self.calls = []
        return taken


def fixture_context(task_name):
    script = FIXTURE_SCRIPTS[task_name]
    tracker = FixtureTracker()
    cascade_risks = iter(script["cascade"]["risks"])
    cascade_costs = iter(script["cascade"]["costs"])
    cascade_texts = iter(script["cascade"]["texts"])
    cascade_verify_tokens = iter(script["cascade"]["verify_tokens"])
    phase = {"name": None}

    def generator(prompt, alias):
        if phase["name"] == "baseline":
            item = script["baseline"]
            return item["text"], {"total_cost_usd": item["cost"]}
        text = next(cascade_texts)
        cost = next(cascade_costs)
        return text, {"total_cost_usd": cost}

    def verifier(request, candidate):
        if phase["name"] == "audit_baseline":
            risks = script["baseline"]["audit_risks"]
            tracker.enqueue(*script["baseline"]["audit_tokens"])
            tracker.record_next()
            return dict(
                zip(
                    (
                        "missing_requirements",
                        "instruction_violation",
                        "contradicts_input",
                    ),
                    risks,
                )
            )
        if phase["name"] == "audit_cascade":
            risks = script["cascade"]["audit_risks"]
            tracker.enqueue(*script["cascade"]["audit_tokens"])
            tracker.record_next()
            return dict(
                zip(
                    (
                        "missing_requirements",
                        "instruction_violation",
                        "contradicts_input",
                    ),
                    risks,
                )
            )
        risks = next(cascade_risks)
        tracker.enqueue(*next(cascade_verify_tokens))
        tracker.record_next()
        return dict(
            zip(
                (
                    "missing_requirements",
                    "instruction_violation",
                    "contradicts_input",
                ),
                risks,
            )
        )

    def route(task_text):
        profile, reason = choose_profile(script["route"])
        tracker.enqueue(*script["route_tokens"])
        tracker.record_next()
        return profile, script["route_reason"], script["route"]

    def set_phase(name):
        phase["name"] = name

    return {
        "generator": generator,
        "verifier": verifier,
        "route": route,
        "tracker": tracker,
        "set_phase": set_phase,
    }


def run_experiment(mode, task_names, repeats, live_client=None):
    rows = []
    for repeat_index in range(repeats):
        repeat = repeat_index + 1
        for task_index, task_name in enumerate(task_names):
            task = {"name": task_name, "text": TASKS[task_name]}
            if mode == "fixtures":
                ctx = fixture_context(task_name)
            else:
                tracker = UsageTracker(live_client)
                ctx = {
                    "generator": run_claude,
                    "verifier": live_verifier(tracker),
                    "route": live_route(tracker),
                    "tracker": tracker,
                    "set_phase": lambda name: None,
                }
            if mode == "fixtures":
                ctx["before_audit"] = (
                    lambda strategy: ctx["set_phase"]("audit_" + strategy)
                )
            for strategy in strategy_order(task_name, repeat_index):
                if mode == "fixtures":
                    if strategy == "baseline":
                        ctx["set_phase"]("baseline")
                    else:
                        ctx["set_phase"]("cascade")
                row = execute_strategy(strategy, task, ctx)
                row["repeat"] = repeat
                print_observed(row)
                rows.append(row)
    return rows


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description=(
            "Compare a baseline Opus generation with the "
            "routed Jev cascade."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixtures", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument(
        "--tasks",
        nargs="+",
        default=["quick", "balanced", "deep"],
        choices=["quick", "balanced", "deep"],
    )
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Replace the output directory instead of merging rows.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.repeats < 1:
        raise SystemExit("--repeats must be at least 1")

    mode = "fixtures" if args.fixtures else "live"
    out_dir = BENCHMARK_ROOT / mode
    merge = mode == "live" and not args.fresh and out_dir.exists()
    print("Output directory:", out_dir)
    if merge:
        print(
            "Updating this directory. Rows with the same "
            "task, repeat and strategy are replaced."
        )
    elif out_dir.exists():
        print(
            "Existing files in this directory will be replaced."
        )

    if mode == "fixtures":
        print(
            "CONTROLLED BENCHMARK FIXTURES"
        )
        print("SYNTHETIC DATA - NOT REAL RESULTS")
        print("NO JEV OR CLAUDE REQUESTS")
        print()
        rows = run_experiment(mode, args.tasks, args.repeats)
    else:
        print("LIVE BENCHMARK")
        print("Estimated cost is not a billed charge.")
        print()
        with TypeSafeClient() as client:
            rows = run_experiment(
                mode,
                args.tasks,
                args.repeats,
                live_client=client,
            )

    summary = summarize(rows)
    write_outputs(out_dir, mode, rows, summary, merge=merge)
    print("Saved:", out_dir)
    for path in sorted(out_dir.iterdir()):
        print("  ", path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
