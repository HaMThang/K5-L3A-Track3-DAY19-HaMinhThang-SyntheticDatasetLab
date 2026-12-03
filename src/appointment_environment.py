"""Deterministic synthetic appointment-scheduling tasks."""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class AppointmentTask:
    task_id: str
    seed: int
    question: str
    constraints: dict[str, object]
    slots: list[dict[str, object]]
    gold_slot_id: str

    def public_dict(self) -> dict[str, object]:
        """Return the complete task prompt data without its hidden answer."""
        item = asdict(self)
        item.pop("gold_slot_id")
        return item


def _slot_is_eligible(slot: dict[str, object], constraints: dict[str, object]) -> bool:
    if slot["status"] != "available":
        return False
    if not constraints["earliest_date"] <= slot["date"] <= constraints["latest_date"]:
        return False
    if int(slot["duration_minutes"]) < int(constraints["duration_minutes"]):
        return False
    period = constraints["preferred_period"]
    hour = int(str(slot["start_time"]).split(":")[0])
    if period == "morning" and hour >= 12:
        return False
    if period == "afternoon" and hour < 12:
        return False
    return True


def _chronological(slots: list[dict[str, object]]) -> list[dict[str, object]]:
    return sorted(slots, key=lambda slot: (str(slot["date"]), str(slot["start_time"]), str(slot["slot_id"])))


def reset(seed: int, task_index: int = 0) -> AppointmentTask:
    """Generate the same fictional appointment request for the same seed/index."""
    rng = random.Random(f"lab19-appointments:{seed}:{task_index}")
    dates = ["2027-01-12", "2027-01-13", "2027-01-14", "2027-01-15"]
    first_day = rng.randrange(0, 3)
    last_day = min(3, first_day + rng.randint(0, 2))
    constraints: dict[str, object] = {
        "earliest_date": dates[first_day],
        "latest_date": dates[last_day],
        "duration_minutes": rng.choice([30, 60, 90]),
        "preferred_period": rng.choice(["any", "morning", "afternoon"]),
    }

    slots: list[dict[str, object]] = []
    slot_number = 1
    for date in dates:
        for start_time, duration in [("09:00", 60), ("10:30", 90), ("13:00", 60), ("15:00", 90)]:
            slots.append({
                "slot_id": f"S{slot_number:02d}",
                "date": date,
                "start_time": start_time,
                "duration_minutes": duration,
                "status": "available" if rng.random() < 0.66 else "busy",
            })
            slot_number += 1

    # Keep a small but useful share of tasks with no valid answer.
    force_no_slot = rng.random() < 0.2
    if force_no_slot:
        slots = [{**slot, "status": "busy"} for slot in slots]
    eligible = [slot for slot in _chronological(slots) if _slot_is_eligible(slot, constraints)]
    if not force_no_slot and not eligible:
        # Make at least one feasible answer while preserving deterministic task generation.
        candidate = next(
            slot for slot in _chronological(slots)
            if constraints["earliest_date"] <= slot["date"] <= constraints["latest_date"]
            and int(slot["duration_minutes"]) >= int(constraints["duration_minutes"])
            and (constraints["preferred_period"] == "any"
                 or (constraints["preferred_period"] == "morning" and str(slot["start_time"]) < "12:00")
                 or (constraints["preferred_period"] == "afternoon" and str(slot["start_time"]) >= "12:00"))
        )
        slots[slots.index(candidate)] = {**candidate, "status": "available"}
        eligible = [candidate]

    gold_slot_id = str(eligible[0]["slot_id"]) if eligible else "NO_SLOT"
    question = (
        "Bạn là bộ xếp lịch cho một dịch vụ hư cấu. Hãy chọn slot khả dụng sớm nhất "
        "thỏa tất cả ràng buộc; nếu không có slot nào phù hợp, chọn NO_SLOT. "
        "Chỉ trả về một JSON object đúng định dạng {\"slot_id\": \"S01\"} "
        "hoặc {\"slot_id\": \"NO_SLOT\"}, không thêm markdown hay văn bản khác.\n"
        f"Yêu cầu: {constraints['duration_minutes']} phút, từ {constraints['earliest_date']} "
        f"đến {constraints['latest_date']}, buổi {constraints['preferred_period']}.\n"
        "Các slot (ngày, giờ bắt đầu, thời lượng, trạng thái):\n"
        + "\n".join(
            f"{slot['slot_id']}: {slot['date']} {slot['start_time']}, "
            f"{slot['duration_minutes']} phút, {slot['status']}"
            for slot in _chronological(slots)
        )
    )
    return AppointmentTask(
        task_id=f"appointment-seed-{seed}-task-{task_index:04d}",
        seed=seed,
        question=question,
        constraints=constraints,
        slots=_chronological(slots),
        gold_slot_id=gold_slot_id,
    )


def reference_solution(task: AppointmentTask) -> str:
    """Compute the oracle choice from the public schedule constraints."""
    eligible = [slot for slot in _chronological(task.slots) if _slot_is_eligible(slot, task.constraints)]
    return str(eligible[0]["slot_id"]) if eligible else "NO_SLOT"
