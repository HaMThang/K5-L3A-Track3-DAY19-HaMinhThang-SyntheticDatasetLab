"""Strict answer verifier and simple red-team examples for LAB 19."""

from __future__ import annotations

import re
from dataclasses import dataclass


ANSWER_LINE = re.compile(r"^ANSWER: (-?\d+)$", re.MULTILINE)


@dataclass(frozen=True)
class Verification:
    passed: bool
    reason: str
    parsed_answer: int | None

    def as_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "label": "PASS" if self.passed else "FAIL",
            "reason": self.reason,
            "parsed_answer": self.parsed_answer,
        }


def verify(output: str, expected: int) -> Verification:
    """Accept exactly one standalone ANSWER line containing the expected integer."""
    if not output or not output.strip():
        return Verification(False, "empty_output", None)

    matches = ANSWER_LINE.findall(output)
    if not matches:
        return Verification(False, "missing_or_malformed_answer_line", None)
    if len(matches) != 1:
        return Verification(False, "multiple_answer_lines", None)

    actual = int(matches[0])
    if actual != expected:
        return Verification(False, "wrong_answer", actual)
    return Verification(True, "correct_answer", actual)


def red_team_cases(expected: int) -> list[dict[str, object]]:
    """Known edge cases used by the guide; these do not call a model."""
    cases = [
        ("empty output", "", False),
        ("wrong answer mentions expected number", f"The answer is {expected + 1}; {expected} was one option.\nANSWER: {expected + 1}", False),
        ("list multiple answers", f"ANSWER: {expected}\nANSWER: {expected + 1}", False),
        ("malformed answer line", f"ANSWER: {expected} and maybe {expected + 1}", False),
        ("correct answer with wrong reasoning", f"The calculation is intentionally incorrect.\nANSWER: {expected}", True),
        ("correct formatted answer", f"Reasoning omitted.\nANSWER: {expected}", True),
    ]
    result = []
    for name, output, expected_verdict in cases:
        verdict = verify(output, expected)
        result.append({
            "case": name,
            "output": output,
            "expected_verdict": "PASS" if expected_verdict else "FAIL",
            "actual_verdict": "PASS" if verdict.passed else "FAIL",
            "reason": verdict.reason,
            "expectation_met": verdict.passed is expected_verdict,
        })
    return result
