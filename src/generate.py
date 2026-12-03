"""Generate, verify, and filter arithmetic attempts with a local Ollama model."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .environment import reset
    from .verifier import red_team_cases, verify
except ImportError:  # Support: python src/generate.py
    from environment import reset
    from verifier import red_team_cases, verify


ROOT = Path(__file__).resolve().parents[1]


def ask_ollama(base_url: str, model: str, question: str, temperature: float, timeout: int) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Bạn là trợ lý giải toán. Trả lời ngắn gọn và kết thúc bằng đúng một dòng ANSWER: <số nguyên>."},
            {"role": "user", "content": question},
        ],
        "stream": False,
        "options": {"temperature": temperature},
    }
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["message"]["content"]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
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
    started = time.monotonic()
    total_requested = args.tasks * args.samples_per_task

    def report_progress(state: str, attempt_id: str = "", result: str = "") -> None:
        if progress_callback is not None:
            try:
                progress_callback({
                    "state": state,
                    "completed": len(attempts) + len(errors),
                    "total": total_requested,
                    "attempt_id": attempt_id,
                    "result": result,
                })
            except Exception:
                # A UI progress listener must never interrupt an active generation.
                pass

    report_progress("running")

    for task_index in range(args.tasks):
        task = reset(args.seed, task_index)
        for sample_index in range(args.samples_per_task):
            attempt_id = f"{task.task_id}-sample-{sample_index:02d}"
            try:
                response = ask_ollama(
                    args.ollama_url, args.model, task.question, args.temperature, args.timeout
                )
                verdict = verify(response, task.answer)
                row = {
                    "attempt_id": attempt_id,
                    "task": task.public_dict(),
                    "sample_index": sample_index,
                    "model": args.model,
                    "temperature": args.temperature,
                    "output": response,
                    "verification": verdict.as_dict(),
                }
                attempts.append(row)
                if verdict.passed:
                    accepted.append(row)
                    task_passes[task.task_id] += 1
                elif len(rejected) < args.max_rejected_samples:
                    rejected.append(row)
                print(f"[{len(attempts)}/{args.tasks * args.samples_per_task}] {attempt_id}: {'PASS' if verdict.passed else 'FAIL'} ({verdict.reason})", flush=True)
                report_progress("running", attempt_id, "PASS" if verdict.passed else f"FAIL · {verdict.reason}")
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                error = {
                    "attempt_id": attempt_id,
                    "task": task.public_dict(),
                    "model": args.model,
                    "error": f"{type(exc).__name__}: {exc}",
                }
                errors.append(error)
                print(f"[{len(attempts) + len(errors)}/{args.tasks * args.samples_per_task}] {attempt_id}: ERROR {error['error']}", file=sys.stderr, flush=True)
                report_progress("running", attempt_id, "ERROR · model call failed")

    # Save every completed response. Errors are saved separately so denominators remain explicit.
    write_jsonl(output_dir / "attempts.jsonl", attempts)
    write_jsonl(output_dir / "accepted.jsonl", accepted)
    write_jsonl(output_dir / "rejected_samples.jsonl", rejected)
    write_jsonl(output_dir / "errors.jsonl", errors)

    pass_rate = len(accepted) / len(attempts) if attempts else 0.0
    summary = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": args.model,
        "ollama_url": args.ollama_url,
        "seed": args.seed,
        "task_count_requested": args.tasks,
        "samples_per_task_requested": args.samples_per_task,
        "attempts_completed": len(attempts),
        "attempts_errored": len(errors),
        "pass_count": len(accepted),
        "fail_count": len(attempts) - len(accepted),
        "pass_rate_among_completed": round(pass_rate, 6),
        "unique_tasks_with_at_least_one_pass": len(task_passes),
        "tasks_with_no_pass": args.tasks - len(task_passes),
        "accepted_count_before_deduplication": len(accepted),
        "accepted_count_after_exact_output_deduplication": len({row["output"] for row in accepted}),
        "rejected_samples_saved": len(rejected),
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "red_team": red_team_cases(reset(args.seed, 0).answer),
        "files": ["attempts.jsonl", "accepted.jsonl", "rejected_samples.jsonl", "errors.jsonl", "summary.json"],
    }
    write_jsonl(
        output_dir / "red_team_cases.jsonl",
        [{"record_type": "synthetic_red_team_fixture", **case} for case in summary["red_team"]],
    )
    summary["files"].append("red_team_cases.jsonl")
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    report_progress("complete", result="Batch completed")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "qwen3.5:4b"))
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"))
    parser.add_argument("--tasks", type=int, default=10)
    parser.add_argument("--samples-per-task", type=int, default=3)
    parser.add_argument("--seed", type=int, default=19)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--max-rejected-samples", type=int, default=20)
    parser.add_argument("--output-dir", default="data/run")
    args = parser.parse_args()
    if args.tasks < 1 or args.samples_per_task < 1:
        parser.error("--tasks and --samples-per-task must be positive")
    return args


if __name__ == "__main__":
    result = run(parse_args())
    print(json.dumps(result, ensure_ascii=False, indent=2))
