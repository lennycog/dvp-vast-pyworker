# DVP Vast PyWorker

Minimal Vast.ai PyWorker repository for the DVP-MVS APD remote-function wrapper.

This repo is meant to be used as the value for `PYWORKER_REPO` in a Vast.ai
serverless template. The worker exposes a single route:

- `/dvp/run`

The worker starts a lightweight in-process HTTP adapter that forwards `/dvp/run`
directly into the APD job core shipped in the main container image at `/app`.
The image must therefore include:

- `/app/serverless_job.py`
- `/usr/local/bin/APD`

## Required Template Settings

Environment variables:

```text
PYWORKER_REPO=<this repo URL>
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1
DVP_MODEL_PORT=18080
DVP_MODEL_LOG_FILE=/var/log/dvp/server.log
```

Recommended optional variables:

```text
DVP_CACHE_ROOT=/workspace/dvp-cache
DVP_MODEL_SERVER_URL=http://127.0.0.1
DVP_MODEL_BIND_HOST=127.0.0.1
DVP_VAST_BENCHMARK_COST=1
DVP_VAST_REQUEST_COST=1
DVP_MAX_QUEUE_TIME=7200
```

Container image note:

```bash
docker build --build-arg DVP_CUDA_ARCHITECTURES=100 -t youruser/dvp-apd-worker:latest third_party/DVP-MVS
```

No separate `on-start` command is required for the normal path.

## Request Shape

The route expects JSON like:

```json
{
  "input": {
    "scene_id": "qhouse",
    "scene_archive_url": "https://...",
    "output_s3_bucket": "my-bucket",
    "output_s3_key": "dvp_mvs/qhouse/APD.ply",
    "gpu_index": 0,
    "batch_size": 16,
    "cost": 1
  }
}
```

## Local Testing

```bash
pip install -r requirements.txt
python worker.py
```

For local testing, `serverless_job.py` must be importable from either `/app` or a
neighboring repo checkout that contains the APD image sources.