"""Generate and evaluate appointment-slot decisions with Anthropic Claude."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .anthropic_client import DEFAULT_MODEL, create_message, get_model_id
    from .appointment_environment import reset
    from .appointment_verifier import red_team_cases, verify
except ImportError:  # Support: python src/appointment_generate.py
    from anthropic_client import DEFAULT_MODEL, create_message, get_model_id
    from appointment_environment import reset
    from appointment_verifier import red_team_cases, verify


ROOT = Path(__file__).resolve().parents[1]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(args: argparse.Namespace, progress_callback=None) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    attempts: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    task_passes: Counter[str] = Counter()
    attempted_tasks: set[str] = set()
    token_totals = Counter()
    started = time.monotonic()
    total = args.tasks * args.samples_per_task

    def report(state: str, attempt_id: str = "", result: str = "") -> None:
        if progress_callback:
            try:
                progress_callback({
                    "state": state, "completed": len(attempts) + len(errors),
                    "total": total, "attempt_id": attempt_id, "result": result,
                })
            except Exception:
                pass

    report("running")
    for task_index in range(args.tasks):
        task = reset(args.seed, task_index)
        for sample_index in range(args.samples_per_task):
            attempt_id = f"{task.task_id}-sample-{sample_index:02d}"
            attempted_tasks.add(task.task_id)
            try:
                text, usage, request_id = create_message(
                    model=args.model,
                    system=("Bạn là bộ chọn lịch. Chỉ chọn slot thỏa điều kiện sớm nhất; "
                            "nếu không có lựa chọn phù hợp, chọn NO_SLOT. Tuân thủ đúng định dạng JSON được yêu cầu."),
                    prompt=task.question,
                    max_tokens=args.max_tokens,
                    timeout=args.timeout,
                    retries=args.retries,
                )
                verdict = verify(text, task.slots, task.constraints, task.gold_slot_id)
                row = {
                    "attempt_id": attempt_id,
                    "task": task.public_dict(),
                    "gold_slot_id": task.gold_slot_id,
                    "sample_index": sample_index,
                    "provider": "anthropic",
                    "model": args.model,
                    "request_id": request_id,
                    "usage": usage,
                    "output": text,
                    "verification": verdict.as_dict(),
                }
                attempts.append(row)
                token_totals.update(usage)
                if verdict.passed:
                    accepted.append(row)
                    task_passes[task.task_id] += 1
                elif len(rejected) < args.max_rejected_samples:
                    rejected.append(row)
                result = "PASS" if verdict.passed else f"FAIL · {verdict.reason}"
                print(f"[{len(attempts)}/{total}] {attempt_id}: {result}", flush=True)
                report("running", attempt_id, result)
            except Exception as exc:
                error = {
                    "attempt_id": attempt_id,
                    "task": task.public_dict(),
                    "provider": "anthropic",
                    "model": args.model,
                    "error": f"{type(exc).__name__}: {exc}",
                }
                errors.append(error)
                print(f"[{len(attempts) + len(errors)}/{total}] {attempt_id}: ERROR {error['error']}", file=sys.stderr, flush=True)
                report("running", attempt_id, "ERROR · xem errors.jsonl")
                # Authentication/configuration errors will not improve with more requests.
                if "HTTP 401" in error["error"] or "Thiếu ANTHROPIC_API_KEY" in error["error"] or "chưa có giá trị ANTHROPIC_API_KEY" in error["error"]:
                    break

    _write_jsonl(output_dir / "attempts.jsonl", attempts)
    _write_jsonl(output_dir / "accepted.jsonl", accepted)
    seen_accepted_pairs: set[tuple[str, str]] = set()
    accepted_deduplicated: list[dict[str, Any]] = []
    for row in accepted:
        pair = (str(row["task"]["task_id"]), str(row["output"]))
        if pair not in seen_accepted_pairs:
            seen_accepted_pairs.add(pair)
            accepted_deduplicated.append(row)
    _write_jsonl(output_dir / "accepted_deduplicated.jsonl", accepted_deduplicated)
    _write_jsonl(output_dir / "rejected_samples.jsonl", rejected)
    _write_jsonl(output_dir / "errors.jsonl", errors)
    fixtures = red_team_cases()
    _write_jsonl(output_dir / "red_team_cases.jsonl", [{"record_type": "synthetic_red_team_fixture", **case} for case in fixtures])
    pass_rate = len(accepted) / len(attempts) if attempts else 0.0
    summary = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "anthropic",
        "model": args.model,
        "seed": args.seed,
        "task_count_requested": args.tasks,
        "samples_per_task_requested": args.samples_per_task,
        "attempts_completed": len(attempts),
        "attempts_errored": len(errors),
        "batch_status": "complete" if len(attempts) + len(errors) == total else "partial",
        "pass_count": len(accepted),
        "fail_count": len(attempts) - len(accepted),
        "pass_rate_among_completed": round(pass_rate, 6),
        "tasks_attempted": len(attempted_tasks),
        "unique_tasks_with_at_least_one_pass": len(task_passes),
        "tasks_with_no_pass": len(attempted_tasks - set(task_passes)),
        "tasks_not_attempted": args.tasks - len(attempted_tasks),
        "accepted_count_before_deduplication": len(accepted),
        "accepted_count_after_task_output_deduplication": len(accepted_deduplicated),
        "rejected_samples_saved": len(rejected),
        "input_tokens_total": token_totals["input_tokens"],
        "output_tokens_total": token_totals["output_tokens"],
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "red_team_expectations_met": all(case["expectation_met"] for case in fixtures),
        "files": ["attempts.jsonl", "accepted.jsonl", "accepted_deduplicated.jsonl", "rejected_samples.jsonl", "errors.jsonl", "red_team_cases.jsonl", "summary.json"],
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report(summary["batch_status"], result="Batch completed" if summary["batch_status"] == "complete" else "Batch stopped early; partial results saved")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=get_model_id())
    parser.add_argument("--tasks", type=int, default=10)
    parser.add_argument("--samples-per-task", type=int, default=2)
    parser.add_argument("--seed", type=int, default=29)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--max-rejected-samples", type=int, default=20)
    parser.add_argument("--output-dir", default="data/appointments/run")
    args = parser.parse_args()
    if args.tasks < 1 or args.samples_per_task < 1 or args.tasks * args.samples_per_task > 25:
        parser.error("tasks/samples must be positive and total samples cannot exceed 25 (up to 100 HTTP requests including retries)")
    return args


if __name__ == "__main__":
    result = run(parse_args())
    print(json.dumps(result, ensure_ascii=False, indent=2))
