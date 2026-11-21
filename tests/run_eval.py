"""Automated evaluation runner for the Helpdesk AI Agent.

Executes all 10 evaluation test cases against the real system and records
actual outputs into results.md.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import yaml

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.contracts import UserRole


def run_evaluation(
    eval_yaml_path: Path | str = "tests/eval_questions.yaml",
    results_output_path: Path | str = "results.md",
) -> bool:
    """Run evaluation suite and generate Markdown results report."""
    yaml_file = Path(eval_yaml_path)
    if not yaml_file.is_file():
        print(f"Error: Eval file not found: {yaml_file}", file=sys.stderr)
        return False

    with yaml_file.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    questions = data.get("questions", [])
    print(f"Loaded {len(questions)} evaluation questions from {yaml_file}.\n")

    agent = HelpdeskAgent()
    eval_records = []
    all_passed = True

    start_time = time.time()

    for q in questions:
        qid = q["id"]
        category = q["category"]
        user = q["user"]
        role = UserRole(q["role"])
        query = q["query"]
        expected_behavior = q["expected_behavior"]
        expected_contains = q.get("expected_contains", [])

        print(f"[{qid}/10] Testing: {query[:60]}... (User: {user}, Role: {role.value})")

        actual_response = agent.ask(query, employee_id=user, role=role)

        # Check assertion
        passed = True
        failed_substr = []
        for substr in expected_contains:
            if substr.lower() not in actual_response.lower():
                passed = False
                failed_substr.append(substr)

        if not passed:
            all_passed = False

        status_str = "PASS" if passed else "FAIL"
        print(f"       Verdict: {status_str} (Length: {len(actual_response)} chars)\n")

        eval_records.append(
            {
                "id": qid,
                "category": category,
                "user": user,
                "role": role.value,
                "query": query,
                "expected_behavior": expected_behavior,
                "expected_contains": expected_contains,
                "actual_response": actual_response,
                "status": status_str,
                "failed_substr": failed_substr,
            }
        )

    elapsed = time.time() - start_time
    total_count = len(eval_records)
    pass_count = sum(1 for r in eval_records if r["status"] == "PASS")
    pass_rate = (pass_count / total_count * 100) if total_count > 0 else 0.0

    # Build results.md
    md_lines = [
        "# Helpdesk AI Agent: Benchmark Evaluation Results",
        "",
        f"**Date:** {time.strftime('%Y-%m-%d %H:%M:%S')}  ",
        "**Test Suite:** 10 Mandatory Evaluation Questions  ",
        f"**Overall Result:** {pass_count}/{total_count} Passed ({pass_rate:.1f}%)  ",
        f"**Total Duration:** {elapsed:.2f} seconds  ",
        "",
        "## 1. Summary Evaluation Table",
        "",
        (
            "| ID | Category | Session Context | Test Query | "
            "Expected Outcome | Actual Output Preview | Verdict |"
        ),
        "|---|---|---|---|---|---|:---:|",
    ]

    for r in eval_records:
        preview = r["actual_response"].replace("\n", " ")[:80] + "..."
        safe_query = r["query"].replace("|", "\\|")
        md_lines.append(
            f"| {r['id']} | {r['category']} | `{r['user']} ({r['role']})` | "
            f"{safe_query} | {r['expected_behavior']} | {preview} | **{r['status']}** |"
        )

    md_lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Detailed Transcripts per Question",
            "",
        ]
    )

    for r in eval_records:
        md_lines.extend(
            [
                f"### Question {r['id']}: {r['category']}",
                f"- **Active User Session:** `{r['user']}` (Role: `{r['role']}`)",
                f"- **Input Query:** *\"{r['query']}\"*",
                f"- **Expected Behavior:** {r['expected_behavior']}",
                f"- **Verdict:** **{r['status']}**",
                "",
                "**Real Agent Response:**",
                "```markdown",
                r["actual_response"].strip(),
                "```",
                "",
            ]
        )

    output_path = Path(results_output_path)
    output_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Results report successfully written to: {output_path}")

    return all_passed


def main() -> None:
    """CLI entrypoint for running evaluations."""
    success = run_evaluation()
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
