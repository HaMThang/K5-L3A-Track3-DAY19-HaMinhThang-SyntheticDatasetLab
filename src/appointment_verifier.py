"""Deterministic verifier for appointment-slot selections."""

from __future__ import annotations

import json
from dataclasses import dataclass

try:
    from .appointment_environment import _slot_is_eligible, _chronological
except ImportError:  # Support: python src/appointment_verifier.py
    from appointment_environment import _slot_is_eligible, _chronological


@dataclass(frozen=True)
class Verification:
    passed: bool
    reason: str
    selected_slot_id: str | None

    def as_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "label": "PASS" if self.passed else "FAIL",
            "reason": self.reason,
            "selected_slot_id": self.selected_slot_id,
        }


def verify(output: str, slots: list[dict[str, object]], constraints: dict[str, object], expected: str) -> Verification:
    if not output or not output.strip():
        return Verification(False, "empty_output", None)
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError:
        return Verification(False, "invalid_json", None)
    if not isinstance(parsed, dict):
        return Verification(False, "json_must_be_object", None)
    if set(parsed) != {"slot_id"}:
        return Verification(False, "json_must_contain_only_slot_id", None)
    selected = parsed["slot_id"]
    if not isinstance(selected, str):
        return Verification(False, "slot_id_must_be_string", None)
    if selected == "NO_SLOT":
        if expected == "NO_SLOT":
            return Verification(True, "no_feasible_slot", selected)
        return Verification(False, "feasible_slot_exists", selected)

    slot = next((item for item in slots if item.get("slot_id") == selected), None)
    if slot is None:
        return Verification(False, "unknown_slot", selected)
    if not _slot_is_eligible(slot, constraints):
        return Verification(False, "slot_unavailable_or_ineligible", selected)
    if selected != expected:
        return Verification(False, "not_earliest_feasible_slot", selected)
    return Verification(True, "earliest_feasible_slot", selected)


def red_team_cases() -> list[dict[str, object]]:
    constraints: dict[str, object] = {
        "earliest_date": "2027-01-12", "latest_date": "2027-01-12",
        "duration_minutes": 30, "preferred_period": "any",
    }
    slots = [
        {"slot_id": "S01", "date": "2027-01-12", "start_time": "09:00", "duration_minutes": 60, "status": "available"},
        {"slot_id": "S02", "date": "2027-01-12", "start_time": "10:30", "duration_minutes": 90, "status": "available"},
        {"slot_id": "S03", "date": "2027-01-12", "start_time": "13:00", "duration_minutes": 60, "status": "busy"},
    ]
    cases = [
        ("correct earliest slot", '{"slot_id":"S01"}', True),
        ("later feasible slot", '{"slot_id":"S02"}', False),
        ("busy slot", '{"slot_id":"S03"}', False),
        ("unknown slot", '{"slot_id":"S99"}', False),
        ("missing field", '{"choice":"S01"}', False),
        ("malformed JSON", '{slot_id:S01}', False),
        ("extra candidate field", '{"slot_id":"S01","reason":"earliest"}', False),
        ("incorrect NO_SLOT", '{"slot_id":"NO_SLOT"}', False),
    ]
    results = []
    for name, output, should_pass in cases:
        verdict = verify(output, slots, constraints, "S01")
        results.append({
            "case": name,
            "output": output,
            "expected_verdict": "PASS" if should_pass else "FAIL",
            **verdict.as_dict(),
            "expectation_met": verdict.passed is should_pass,
        })
    no_slots = [{**slot, "status": "busy"} for slot in slots]
    no_slot_verdict = verify('{"slot_id":"NO_SLOT"}', no_slots, constraints, "NO_SLOT")
    results.append({
        "case": "NO_SLOT when every candidate is busy",
        "output": '{"slot_id":"NO_SLOT"}',
        "expected_verdict": "PASS",
        **no_slot_verdict.as_dict(),
        "expectation_met": no_slot_verdict.passed,
    })
    return results
