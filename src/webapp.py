"""Loopback-only web interface for the LAB 19 dataset generator."""

from __future__ import annotations

import json
import argparse
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

try:
    from .generate import ROOT, run
    from .anthropic_client import DEFAULT_MODEL as APPOINTMENT_DEFAULT_MODEL, get_model_id, load_api_key
    from .appointment_generate import run as run_appointment
except ImportError:  # Support: python src/webapp.py
    from generate import ROOT, run
    from anthropic_client import DEFAULT_MODEL as APPOINTMENT_DEFAULT_MODEL, get_model_id, load_api_key
    from appointment_generate import run as run_appointment


HOST = "127.0.0.1"
PORT = 8878
OLLAMA_URL = "http://127.0.0.1:11434"
PAGE = ROOT / "web" / "index.html"
APPOINTMENT_PAGE = ROOT / "web" / "appointments.html"
STATE_LOCK = threading.Lock()
APPOINTMENT_LOCK = threading.Lock()
STATE: dict[str, object] = {
    "state": "idle",
    "completed": 0,
    "total": 0,
    "attempt_id": "",
    "result": "",
    "error": "",
    "run_id": "",
    "output_dir": "",
    "summary": None,
}
APPOINTMENT_STATE: dict[str, object] = {
    "state": "idle", "completed": 0, "total": 0, "attempt_id": "",
    "result": "", "error": "", "run_id": "", "output_dir": "", "summary": None,
}


def installed_models() -> list[str]:
    request = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read().decode("utf-8"))
    return sorted(model["name"] for model in data.get("models", []))


def update_state(**values: object) -> None:
    with STATE_LOCK:
        STATE.update(values)


def start_run(config: dict[str, object]) -> None:
    run_id = datetime.now().strftime("run-%Y%m%d-%H%M%S")
    output_dir = f"data/runs/{run_id}"
    update_state(
        state="running", completed=0,
        total=int(config["tasks"]) * int(config["samples_per_task"]),
        attempt_id="", result="Starting Ollama…", error="", run_id=run_id,
        output_dir=output_dir, summary=None,
    )

    args = SimpleNamespace(
        model=str(config["model"]), ollama_url=OLLAMA_URL,
        tasks=int(config["tasks"]), samples_per_task=int(config["samples_per_task"]),
        seed=int(config["seed"]), temperature=float(config["temperature"]),
        timeout=300, max_rejected_samples=20, output_dir=output_dir,
    )

    def worker() -> None:
        try:
            def on_progress(progress: dict[str, object]) -> None:
                update_state(**progress)

            summary = run(args, progress_callback=on_progress)
            update_state(state="complete", summary=summary, result="Dataset ready")
        except Exception as exc:  # Surface errors in the UI instead of losing the worker.
            update_state(state="error", error=f"{type(exc).__name__}: {exc}", result="Generation stopped")

    threading.Thread(target=worker, name=f"dataset-{run_id}", daemon=True).start()


def start_appointment_run(config: dict[str, object]) -> None:
    run_id = datetime.now().strftime("run-%Y%m%d-%H%M%S")
    output_dir = f"data/appointments/runs/{run_id}"
    with APPOINTMENT_LOCK:
        APPOINTMENT_STATE.update(
            state="running", completed=0,
            total=int(config["tasks"]) * int(config["samples_per_task"]),
            attempt_id="", result="Starting Anthropic API…", error="", run_id=run_id,
            output_dir=output_dir, summary=None,
        )

    args = SimpleNamespace(
        model=str(config["model"]), tasks=int(config["tasks"]),
        samples_per_task=int(config["samples_per_task"]), seed=int(config["seed"]),
        max_tokens=1024, timeout=60, retries=3, max_rejected_samples=20,
        output_dir=output_dir,
    )

    def worker() -> None:
        try:
            def on_progress(progress: dict[str, object]) -> None:
                with APPOINTMENT_LOCK:
                    APPOINTMENT_STATE.update(progress)

            summary = run_appointment(args, progress_callback=on_progress)
            if summary["attempts_completed"] == 0 and summary["attempts_errored"] > 0:
                final_state = "error"
                final_result = "No model responses received; check API/network errors"
                final_error = f"Cả {summary['attempts_errored']} lượt gọi API đều lỗi; không có mẫu nào được verifier chấm. Xem errors.jsonl."
            elif summary["batch_status"] != "complete" or summary["attempts_errored"] > 0:
                final_state = "partial"
                final_result = "Partial dataset saved; see errors"
                final_error = ""
            else:
                final_state = "complete"
                final_result = "Dataset ready"
                final_error = ""
            with APPOINTMENT_LOCK:
                APPOINTMENT_STATE.update(state=final_state, summary=summary, result=final_result, error=final_error)
        except Exception as exc:
            with APPOINTMENT_LOCK:
                APPOINTMENT_STATE.update(state="error", error=f"{type(exc).__name__}: {exc}", result="Generation stopped")

    threading.Thread(target=worker, name=f"appointment-{run_id}", daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    server_version = "Lab19Local/1.0"

    def _send(self, body: bytes, content_type: str = "application/json; charset=utf-8", status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: object, status: int = 200) -> None:
        self._send(json.dumps(data, ensure_ascii=False).encode("utf-8"), status=status)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler interface
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif parsed.path == "/appointments":
            self._send(APPOINTMENT_PAGE.read_bytes(), "text/html; charset=utf-8")
        elif parsed.path == "/api/models":
            try:
                self._json({"models": installed_models()})
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                self._json({"error": f"Không kết nối được Ollama tại {OLLAMA_URL}: {exc}"}, 503)
        elif parsed.path == "/api/status":
            with STATE_LOCK:
                snapshot = dict(STATE)
            self._json(snapshot)
        elif parsed.path == "/api/appointments/status":
            with APPOINTMENT_LOCK:
                snapshot = dict(APPOINTMENT_STATE)
            try:
                load_api_key()
                snapshot["api_key_configured"] = True
            except RuntimeError:
                snapshot["api_key_configured"] = False
            snapshot["default_model"] = get_model_id() or APPOINTMENT_DEFAULT_MODEL
            self._json(snapshot)
        elif parsed.path == "/api/appointments/download":
            query = parse_qs(parsed.query)
            run_id = query.get("run", [""])[0]
            filename = query.get("file", [""])[0]
            allowed = {"attempts.jsonl", "accepted.jsonl", "accepted_deduplicated.jsonl", "rejected_samples.jsonl", "errors.jsonl", "red_team_cases.jsonl", "summary.json"}
            if not re.fullmatch(r"run-\d{8}-\d{6}", run_id) or filename not in allowed:
                self._json({"error": "Invalid file request"}, 400)
                return
            file_path = ROOT / "data" / "appointments" / "runs" / run_id / filename
            if not file_path.is_file():
                self._json({"error": "File not found"}, 404)
                return
            content_type = "application/json; charset=utf-8" if filename.endswith(".json") else "application/x-ndjson; charset=utf-8"
            self._send(file_path.read_bytes(), content_type)
        elif parsed.path == "/api/download":
            query = parse_qs(parsed.query)
            run_id = query.get("run", [""])[0]
            filename = query.get("file", [""])[0]
            allowed = {"attempts.jsonl", "accepted.jsonl", "rejected_samples.jsonl", "errors.jsonl", "red_team_cases.jsonl", "summary.json"}
            if not re.fullmatch(r"run-\d{8}-\d{6}", run_id) or filename not in allowed:
                self._json({"error": "Invalid file request"}, 400)
                return
            file_path = ROOT / "data" / "runs" / run_id / filename
            if not file_path.is_file():
                self._json({"error": "File not found"}, 404)
                return
            content_type = "application/json; charset=utf-8" if filename.endswith(".json") else "application/x-ndjson; charset=utf-8"
            self._send(file_path.read_bytes(), content_type)
        else:
            self._json({"error": "Not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler interface
        path = urlparse(self.path).path
        if path == "/api/appointments/run":
            self._post_appointment_run()
            return
        if path != "/api/run":
            self._json({"error": "Not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            config = json.loads(self.rfile.read(length).decode("utf-8"))
            models = installed_models()
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._json({"error": f"Invalid request: {exc}"}, 400)
            return
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            self._json({"error": f"Ollama chưa sẵn sàng: {exc}"}, 503)
            return

        model = str(config.get("model", ""))
        try:
            tasks = int(config.get("tasks", 10))
            samples = int(config.get("samples_per_task", 3))
            seed = int(config.get("seed", 19))
            temperature = float(config.get("temperature", 0.7))
        except (ValueError, TypeError):
            self._json({"error": "Các thông số phải là số hợp lệ."}, 400)
            return
        if model not in models:
            self._json({"error": "Model không có trong danh sách Ollama."}, 400)
            return
        if not 1 <= tasks <= 200 or not 1 <= samples <= 10:
            self._json({"error": "Số task phải từ 1–200; số lượt/task phải từ 1–10."}, 400)
            return
        if not 0 <= temperature <= 2:
            self._json({"error": "Temperature phải nằm trong khoảng 0–2."}, 400)
            return
        with STATE_LOCK:
            if STATE["state"] == "running":
                self._json({"error": "Một batch đang chạy. Hãy đợi batch đó hoàn tất."}, 409)
                return
        start_run({"model": model, "tasks": tasks, "samples_per_task": samples, "seed": seed, "temperature": temperature})
        self._json({"started": True}, 202)

    def _post_appointment_run(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            config = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._json({"error": f"Invalid request: {exc}"}, 400)
            return
        try:
            load_api_key()
        except RuntimeError as exc:
            self._json({"error": str(exc)}, 503)
            return
        try:
            tasks = int(config.get("tasks", 10))
            samples = int(config.get("samples_per_task", 2))
            seed = int(config.get("seed", 29))
        except (ValueError, TypeError):
            self._json({"error": "Số task, số lượt và seed phải là số nguyên."}, 400)
            return
        model = str(config.get("model", APPOINTMENT_DEFAULT_MODEL)).strip()
        if not re.fullmatch(r"claude-[A-Za-z0-9.-]{1,80}", model):
            self._json({"error": "Model phải là một model ID Claude hợp lệ."}, 400)
            return
        if not 1 <= tasks <= 25 or not 1 <= samples <= 5 or tasks * samples > 25:
            self._json({"error": "Batch giới hạn tối đa 25 mẫu (tương ứng tối đa 100 HTTP requests nếu phải retry)."}, 400)
            return
        with APPOINTMENT_LOCK:
            if APPOINTMENT_STATE["state"] == "running":
                self._json({"error": "Một batch đặt lịch đang chạy."}, 409)
                return
        start_appointment_run({"model": model, "tasks": tasks, "samples_per_task": samples, "seed": seed})
        self._json({"started": True}, 202)

    def log_message(self, format: str, *args: object) -> None:
        # Keep the terminal quiet; status is visible in the browser UI.
        return


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    port = parser.parse_args().port
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"LAB 19 UI: http://{HOST}:{port}", flush=True)
    print("Bound to loopback only; close this process to stop the web interface.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
