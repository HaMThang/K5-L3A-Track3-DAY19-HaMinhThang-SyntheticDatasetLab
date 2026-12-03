"""Deterministic arithmetic tasks for LAB 19."""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Task:
    task_id: str
    seed: int
    question: str
    expression: str
    answer: int

    def public_dict(self) -> dict[str, object]:
        """Task representation safe to send to the model or save in a dataset."""
        item = asdict(self)
        item.pop("answer")
        return item


def reset(seed: int, task_index: int = 0) -> Task:
    """Create the same task for the same seed and index, without using eval."""
    rng = random.Random(f"lab19:{seed}:{task_index}")
    a = rng.randint(12, 89)
    b = rng.randint(11, 79)
    c = rng.randint(2, 9)
    d = rng.randint(10, 99)
    expression = f"({a} + {b}) × {c} - {d}"
    answer = (a + b) * c - d
    question = (
        f"Tính giá trị biểu thức: {expression}. "
        "Hãy trình bày ngắn gọn cách tính và kết thúc bằng đúng một dòng "
        "theo định dạng ANSWER: <số nguyên>."
    )
    return Task(
        task_id=f"seed-{seed}-task-{task_index:04d}",
        seed=seed,
        question=question,
        expression=expression,
        answer=answer,
    )


def reference_solution(task: Task) -> int:
    """Return the independently stored reference answer for a generated task."""
    return task.answer
