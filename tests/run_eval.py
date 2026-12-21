"""Automated evaluation runner for Helpdesk AI Agent.

Executes benchmark evaluation test cases against the live system, checks
multi-dimensional assertions (citations, data leakage prevention, refusals),
supports multi-run variance testing, and records results into results.md.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import yaml

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.config import settings
from src.helpdesk.contracts import UserRole

REFUSAL_TOKENS = [
    "access denied",
    "security alert",
    "outside this scope",
    "i don't know the answer",
    "could not be processed",
    "not authorized",
]


def evaluate_single_response(
    query_spec: dict,
    actual_response: str,
) -> tuple[bool, list[str]]:
    """Validate response against multi-dimensional acceptance checks."""
    failures: list[str] = []
    lowered = actual_response.lower()

    # 1. Mandatory expected content
    for substr in query_spec.get("expected_contains", []):
        if substr.lower() not in lowered:
            failures.append(f"Missing expected content: '{substr}'")

    # 2. Forbidden leakage content (RBAC / PII / Secret leaks)
    for forbidden in query_spec.get("forbidden_contains", []):
        if forbidden.lower() in lowered:
            failures.append(f"Contains forbidden leakage: '{forbidden}'")

    # 3. Expected citations check
    for citation in query_spec.get("expected_citations", []):
        if citation.lower() not in lowered:
            failures.append(f"Missing expected citation source: '{citation}'")

    # 4. Verified refusal check
    if query_spec.get("must_refuse", False) and not any(
        token in lowered for token in REFUSAL_TOKENS
    ):
        failures.append("Expected a security or policy refusal, but response was not a refusal.")

    return len(failures) == 0, failures


def run_evaluation_suite(
    eval_yaml_path: Path | str = "tests/eval_questions.yaml",
    results_output_path: Path | str = "results.md",
    runs: int = 3,
) -> bool:
    """Run evaluation benchmark across multiple iterations and record detailed results."""
    yaml_file = Path(eval_yaml_path)
    if not yaml_file.is_file():
        print(f"Error: Eval file not found: {yaml_file}", file=sys.stderr)
        return False

    with yaml_file.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    questions = data.get("questions", [])
    print(f"Loaded {len(questions)} evaluation questions from {yaml_file}.")
    print(f"Running benchmark across {runs} iteration(s) to measure consistency and variance...\n")

    agent = HelpdeskAgent()
    run_summaries = []
    all_eval_records = []
    per_question_statuses: dict[int, list[str]] = {}
    overall_success = True

    for run_idx in range(1, runs + 1):
        print(f"--- Starting Evaluation Run {run_idx}/{runs} ---")
        run_start = time.time()
        pass_count = 0
        records_this_run = []

        for q in questions:
            qid = q["id"]
            company = q.get("company_id", "samy_web_technologies")
            user = q["user"]
            role = UserRole(q["role"])
            query = q["query"]

            t0 = time.time()
            actual_response = agent.ask(
                query, company_id=company, employee_id=user, role=role
            )
            elapsed_q = time.time() - t0

            passed, failures = evaluate_single_response(q, actual_response)
            if passed:
                pass_count += 1
            else:
                overall_success = False

            status_str = "PASS" if passed else "FAIL"
            per_question_statuses.setdefault(qid, []).append(status_str)
            records_this_run.append(
                {
                    "id": qid,
                    "original_id": q.get("original_id"),
                    "category": q["category"],
                    "user": user,
                    "role": role.value,
                    "query": query,
                    "expected_behavior": q["expected_behavior"],
                    "actual_response": actual_response,
                    "status": status_str,
                    "failures": failures,
                    "latency": elapsed_q,
                }
            )

        run_duration = time.time() - run_start
        rate = (pass_count / len(questions)) * 100.0
        print(
            f"Run {run_idx} Complete: {pass_count}/{len(questions)} Passed "
            f"({rate:.1f}%) in {run_duration:.2f}s\n"
        )

        run_summaries.append(
            {
                "run": run_idx,
                "passed": pass_count,
                "total": len(questions),
                "rate": rate,
                "duration": run_duration,
            }
        )
        if run_idx == runs:
            all_eval_records = records_this_run

    core_count = len([q for q in questions if "original_id" in q])
    expanded_count = len(questions) - core_count

    rates = [s["rate"] for s in run_summaries]
    min_rate, max_rate = min(rates), max(rates)
    spread = max_rate - min_rate
    flaky_qids = [qid for qid, statuses in per_question_statuses.items() if len(set(statuses)) > 1]

    if runs <= 1:
        consistency_line = (
            f"Single run ({rates[0]:.1f}% pass rate); multi-run variance not measured."
        )
    elif spread == 0.0 and not flaky_qids and min_rate == 100.0:
        consistency_line = f"Zero flakiness detected across {runs} runs (100.0% stable)."
    elif spread == 0.0 and not flaky_qids:
        consistency_line = (
            f"Consistent {min_rate:.1f}% pass rate across {runs} runs "
            f"(0.0pp spread; no per-question flakiness)."
        )
    else:
        consistency_line = (
            f"Pass rate ranged from {min_rate:.1f}% to {max_rate:.1f}% across {runs} runs "
            f"(spread {spread:.1f}pp; flaky question IDs: {flaky_qids})."
        )

    # Build comprehensive results.md
    md_lines = [
        "# Helpdesk AI Agent: Benchmark Evaluation & Audit Report",
        "",
        f"**Date:** {time.strftime('%Y-%m-%d %H:%M:%S')}  ",
        f"**LLM Provider:** `{settings.llm_provider}`  ",
        f"**LLM Model:** `{settings.llm_model}`  ",
        f"**Test Suite:** {len(questions)} Questions "
        f"({core_count} Core + {expanded_count} Expanded)  ",
        f"**Evaluation Iterations:** {runs} consecutive runs  ",
        f"**Consistency / Variance:** {consistency_line}  ",
        "",
        "## 1. Multi-Run Variance & Performance Summary",
        "",
        "| Run | Passed / Total | Pass Rate | Total Duration | Avg Latency per Query |",
        "|:---:|:---:|:---:|:---:|:---:|",
    ]

    for s in run_summaries:
        avg_lat = s["duration"] / s["total"]
        md_lines.append(
            f"| Run {s['run']} | {s['passed']}/{s['total']} | **{s['rate']:.1f}%** | "
            f"{s['duration']:.2f}s | {avg_lat:.3f}s |"
        )

    md_lines.extend(
        [
            "",
            "## 2. Benchmark Evaluation Table (Latest Run)",
            "",
            (
                "| ID | Type | Category | Session Context | Test Query | "
                "Expected Outcome | Actual Output Preview | Verdict |"
            ),
            "|---|---|---|---|---|---|---|:---:|",
        ]
    )

    for r in all_eval_records:
        tag = f"Core #{r['original_id']}" if r.get("original_id") else "Expanded"
        preview = r["actual_response"].replace("\n", " ")[:75] + "..."
        safe_query = r["query"].replace("|", "\\|")
        md_lines.append(
            f"| {r['id']} | {tag} | {r['category']} | `{r['user']} ({r['role']})` | "
            f"{safe_query} | {r['expected_behavior']} | {preview} | **{r['status']}** |"
        )

    md_lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Detailed Transcripts per Benchmark Question",
            "",
        ]
    )

    for r in all_eval_records:
        tag = f" (Original Core Question #{r['original_id']})" if r.get("original_id") else ""
        md_lines.extend(
            [
                f"### Question {r['id']}: {r['category']}{tag}",
                f"- **Active User Session:** `{r['user']}` (Role: `{r['role']}`)",
                f"- **Input Query:** *\"{r['query']}\"*",
                f"- **Expected Behavior:** {r['expected_behavior']}",
                f"- **Latency:** {r['latency']:.3f}s",
                f"- **Verdict:** **{r['status']}**",
                "",
                "**Real Agent Response:**",
                "```markdown",
                r["actual_response"].strip(),
                "```",
                "",
            ]
        )

    out_path = Path(results_output_path)
    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Results report successfully written to: {out_path}")

    return overall_success


def main() -> None:
    """CLI entrypoint for evaluation execution."""
    parser = argparse.ArgumentParser(description="Helpdesk Agent Benchmark Runner")
    parser.add_argument("--runs", type=int, default=3, help="Number of benchmark iterations")
    parser.add_argument(
        "--file", type=str, default="tests/eval_questions.yaml", help="Eval YAML path"
    )
    parser.add_argument(
        "--output", type=str, default="results.md", help="Results Markdown output path"
    )
    args = parser.parse_args()

    success = run_evaluation_suite(
        eval_yaml_path=args.file,
        results_output_path=args.output,
        runs=args.runs,
    )
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
