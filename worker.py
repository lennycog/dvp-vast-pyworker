from __future__ import annotations

import json
import logging
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
from urllib.parse import urlparse

from vastai import BenchmarkConfig, HandlerConfig, LogActionConfig, Worker, WorkerConfig


MODEL_SERVER_URL = os.environ.get("DVP_MODEL_SERVER_URL", "http://127.0.0.1")
MODEL_SERVER_PORT = int(os.environ.get("DVP_MODEL_PORT", "18080"))
MODEL_BIND_HOST = os.environ.get("DVP_MODEL_BIND_HOST")
if not MODEL_BIND_HOST:
    _parsed_model_url = urlparse(MODEL_SERVER_URL)
    MODEL_BIND_HOST = _parsed_model_url.hostname or "127.0.0.1"
MODEL_LOG_FILE = Path(os.environ.get("DVP_MODEL_LOG_FILE", "/var/log/dvp/server.log"))
MODEL_HEALTHCHECK_ENDPOINT = "/health"


def _extend_import_path() -> None:
    candidates = [
        Path("/app"),
        Path(__file__).resolve().parents[1],
        Path(__file__).resolve().parents[2] / "third_party" / "DVP-MVS",
    ]
    for candidate in candidates:
        if candidate.exists():
            text = str(candidate)
            if text not in sys.path:
                sys.path.insert(0, text)


_extend_import_path()

from serverless_job import APD_BINARY, CACHE_ROOT, run_apd_job

MODEL_LOAD_LOG_MSG = [
    "Application startup complete.",
]

MODEL_ERROR_LOG_MSGS = [
    "Traceback (most recent call last):",
    "RuntimeError:",
    "ERROR",
    "[ERROR]",
]


def _configure_logging() -> logging.Logger:
    MODEL_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("dvp_vast_worker")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    file_handler = logging.FileHandler(MODEL_LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    return logger


log = _configure_logging()


def request_parser(request: dict) -> dict:
    data = request.get("input")
    if isinstance(data, dict):
        return data
    return request


def _health_payload() -> dict[str, str]:
    return {
        "status": "ok",
        "apd_binary": str(APD_BINARY),
        "cache_root": str(CACHE_ROOT),
    }


class _AdapterServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _AdapterHandler(BaseHTTPRequestHandler):
    server_version = "DVPAPDWorker/1.0"

    def log_message(self, fmt: str, *args) -> None:
        log.info("%s - %s", self.address_string(), fmt % args)

    def _write_json(self, payload: dict, status: HTTPStatus) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length)
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        if self.path == MODEL_HEALTHCHECK_ENDPOINT:
            self._write_json(_health_payload(), HTTPStatus.OK)
            return
        self._write_json({"error": f"Unknown route: {self.path}"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path != "/dvp/run":
            self._write_json({"error": f"Unknown route: {self.path}"}, HTTPStatus.NOT_FOUND)
            return

        try:
            payload = request_parser(self._read_json_body())
        except json.JSONDecodeError as exc:
            self._write_json({"status": "error", "error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST)
            return

        try:
            result = run_apd_job(payload)
        except Exception as exc:
            log.exception("Direct APD adapter failed")
            self._write_json({"status": "error", "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        status = HTTPStatus.OK if result.get("status") == "ok" else HTTPStatus.INTERNAL_SERVER_ERROR
        self._write_json(result, status)


def _start_local_adapter() -> _AdapterServer:
    server = _AdapterServer((MODEL_BIND_HOST, MODEL_SERVER_PORT), _AdapterHandler)
    thread = threading.Thread(target=server.serve_forever, name="dvp-vast-adapter", daemon=True)
    thread.start()
    log.info("Application startup complete.")
    log.info("Direct APD adapter listening on %s:%s", MODEL_BIND_HOST, MODEL_SERVER_PORT)
    return server


def benchmark_generator() -> dict:
    cost = float(os.environ.get("DVP_VAST_BENCHMARK_COST", "1"))
    return {"input": {"benchmark": True, "cost": cost}}


def workload_calculator(data: dict) -> float:
    try:
        return float(data.get("cost", os.environ.get("DVP_VAST_REQUEST_COST", "1")))
    except (TypeError, ValueError):
        return 1.0


worker_config = WorkerConfig(
    model_server_url=MODEL_SERVER_URL,
    model_server_port=MODEL_SERVER_PORT,
    model_log_file=str(MODEL_LOG_FILE),
    model_healthcheck_url=MODEL_HEALTHCHECK_ENDPOINT,
    handlers=[
        HandlerConfig(
            route="/dvp/run",
            allow_parallel_requests=False,
            request_parser=request_parser,
            max_queue_time=float(os.environ.get("DVP_MAX_QUEUE_TIME", "7200")),
            benchmark_config=BenchmarkConfig(
                generator=benchmark_generator,
                runs=1,
            ),
            workload_calculator=workload_calculator,
        )
    ],
    log_action_config=LogActionConfig(
        on_load=MODEL_LOAD_LOG_MSG,
        on_error=MODEL_ERROR_LOG_MSGS,
        on_info=[],
    ),
)


def main() -> None:
    adapter = _start_local_adapter()
    try:
        Worker(worker_config).run()
    finally:
        adapter.shutdown()
        adapter.server_close()


if __name__ == "__main__":
    main()