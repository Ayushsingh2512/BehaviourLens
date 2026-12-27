"""Exercise authenticated history and public readiness on an isolated deployment."""

import argparse
import asyncio
import json
import os
import time
from collections import Counter

import httpx
import numpy as np


async def observe(base_url: str, seconds: int, workers: int, interval: float):
    token = os.environ["BL_TOKEN"]
    outcomes: Counter[str] = Counter()
    timings: list[float] = []
    started = time.monotonic()
    async with httpx.AsyncClient(base_url=base_url, timeout=5) as client:
        response = await client.get(
            "/state", headers={"Authorization": "Bearer " + token}
        )
        response.raise_for_status()

        async def loop(worker: int):
            index = 0
            while time.monotonic() - started < seconds:
                at = time.monotonic()
                route = (
                    "/ready" if (index + worker) % 5 == 0 else "/history/run?limit=20"
                )
                try:
                    response = await client.get(
                        route, headers={"Authorization": "Bearer " + token}
                    )
                    outcomes[str(response.status_code)] += 1
                except httpx.RequestError:
                    outcomes["transport_error"] += 1
                timings.append(1000 * (time.monotonic() - at))
                index += 1
                await asyncio.sleep(interval)

        await asyncio.gather(*(loop(worker) for worker in range(workers)))
    elapsed = time.monotonic() - started
    return {
        "seconds": elapsed,
        "workers": workers,
        "responses": dict(outcomes),
        "request_rate": len(timings) / elapsed,
        "latency_ms": {str(p): float(np.percentile(timings, p)) for p in (50, 95, 99)}
        if timings
        else {},
    }


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--seconds", default=60, type=int)
    parser.add_argument("--workers", default=6, type=int)
    parser.add_argument("--interval", default=0.15, type=float)
    args = parser.parse_args()
    print(
        json.dumps(asyncio.run(observe(args.url, args.seconds, args.workers, args.interval)), indent=2)
    )
