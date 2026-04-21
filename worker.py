from __future__ import annotations

import os

from vastai import BenchmarkConfig, HandlerConfig, LogActionConfig, Worker, WorkerConfig


MODEL_SERVER_URL = os.environ.get("DVP_MODEL_SERVER_URL", "http://127.0.0.1")
MODEL_SERVER_PORT = int(os.environ.get("DVP_MODEL_PORT", "18080"))
MODEL_LOG_FILE = os.environ.get("DVP_MODEL_LOG_FILE", "/var/log/dvp/server.log")
MODEL_HEALTHCHECK_ENDPOINT = "/health"

MODEL_LOAD_LOG_MSG = [
    "Application startup complete.",
]

MODEL_ERROR_LOG_MSGS = [
    "Traceback (most recent call last):",
    "RuntimeError:",
    "ERROR",
    "[ERROR]",
]


def request_parser(request: dict) -> dict:
    data = request.get("input")
    if isinstance(data, dict):
        return data
    return request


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
    model_log_file=MODEL_LOG_FILE,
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

Worker(worker_config).run()