# DVP Vast PyWorker

Minimal Vast.ai PyWorker repository for the DVP-MVS APD serverless backend.

This repo is meant to be used as the value for `PYWORKER_REPO` in a Vast.ai
serverless template. The worker exposes a single route:

- `/dvp/run`

The worker expects the container image to run the backend service separately at:

- `http://127.0.0.1:${DVP_MODEL_PORT:-18080}`

That backend is provided by `vast_backend.py` in the main `colmap_cli` repo's
`third_party/DVP-MVS` image build.

## Required Template Settings

Environment variables:

```text
PYWORKER_REPO=<this repo URL>
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1
DVP_MODEL_PORT=18080
DVP_MODEL_LOG_FILE=/var/log/dvp/server.log
DVP_MODEL_SERVER_URL=http://127.0.0.1
```

Recommended optional variables:

```text
DVP_CACHE_ROOT=/workspace/dvp-cache
DVP_VAST_BENCHMARK_COST=1
DVP_VAST_REQUEST_COST=1
DVP_MAX_QUEUE_TIME=7200
```

Backend startup command inside the container image:

```bash
python3 /app/vast_backend.py
```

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