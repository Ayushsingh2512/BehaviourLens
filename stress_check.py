"""Run a sustained native SQLite/API and simulator queue experiment."""

import argparse
import asyncio
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from cryptography.fernet import Fernet


def resource_sample(pid):
    if os.name == "nt":
        shell = [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            f"$p=Get-Process -Id {pid}; "
            "($p | Measure-Object WorkingSet64 -Sum).Sum; ($p | Measure-Object CPU -Sum).Sum",
        ]
        rss, cpu = subprocess.check_output(shell, text=True).splitlines()
        return {"rss_bytes": int(rss), "cpu_seconds": float(cpu.replace(",", "."))}
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    sysconf = getattr(os, "sysconf")
    return {
        "rss_bytes": int(fields[21]) * sysconf("SC_PAGE_SIZE"),
        "cpu_seconds": (int(fields[11]) + int(fields[12])) / sysconf("SC_CLK_TCK"),
    }


def stats(values):
    if not values:
        return None
    return {str(p): float(np.percentile(values, p)) for p in (50, 95, 99)}


async def experiment(address, token, seconds, pid, readers=1, interval=0.53):
    outcomes: Counter[str] = Counter()
    latencies: list[float] = []
    accepted: list[float] = []
    monitors: list[str] = []
    recording: dict[str, Any] = {}
    async with httpx.AsyncClient(
        base_url=address, timeout=12, headers={"Authorization": "Bearer " + token}
    ) as client:

        async def action(action_name, **values):
            reply = await client.post("/actions/" + action_name, json=values)
            reply.raise_for_status()
            return reply.json().get("id")

        async def observe(route):
            started = time.perf_counter()
            try:
                response = await client.get(route)
                key = str(response.status_code)
            except httpx.RequestError:
                key = "transport_error"
            duration = 1000 * (time.perf_counter() - started)
            outcomes[key] += 1
            latencies.append(duration)
            if key == "200":
                accepted.append(duration)

        state = (await client.get("/state")).json()
        suite = state["suite"][0]["id"]
        endpoint = await action("register")
        baseline = await action("baseline", endpoint=endpoint, suite=suite)
        for _ in range(60):
            run = (await client.get(f"/runs/{baseline}")).json()
            if run["done"]:
                assert run["status"] == "HEALTHY", run["status"]
                break
            await asyncio.sleep(2)
        else:
            raise TimeoutError("Baseline did not finish")
        await action("simulate", endpoint=endpoint, mode="json")
        recording["resources_before"] = await asyncio.to_thread(resource_sample, pid)
        started = time.monotonic()

        async def submit():
            monitors.extend(
                await asyncio.gather(
                    *(
                        action("monitor", endpoint=endpoint, suite=suite, base=baseline)
                        for _ in range(6)
                    )
                )
            )

        async def read_loop():
            index = 0
            while time.monotonic() - started < seconds:
                await observe("/history/run?limit=10" if index % 4 else "/diagnostics")
                index += 1
                await asyncio.sleep(interval)

        await asyncio.gather(submit(), *(read_loop() for _ in range(readers)))
        elapsed = time.monotonic() - started
        recording["resources_after"] = await asyncio.to_thread(resource_sample, pid)
        observed = []
        for identifier in monitors:
            reply = await client.get(f"/runs/{identifier}")
            reply.raise_for_status()
            observed.append(reply.json())
    waits = [
        value["started_at"] - value["created"]
        for value in observed
        if value.get("started_at")
    ]
    processing = [
        value["finished"] - value["started_at"]
        for value in observed
        if value.get("finished") and value.get("started_at")
    ]
    return {
        **recording,
        "seconds": elapsed,
        "readers": readers,
        "reader_interval_seconds": interval,
        "responses": dict(outcomes),
        "offered_per_second": len(latencies) / elapsed,
        "accepted_per_second": len(accepted) / elapsed,
        "latency_ms": stats(latencies),
        "accepted_latency_ms": stats(accepted),
        "queue_wait_seconds": stats(waits),
        "process_seconds": stats(processing),
        "runs": dict(Counter(value["status"] for value in observed)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--port", type=int, default=18201)
    parser.add_argument("--readers", type=int, default=1)
    parser.add_argument("--interval", type=float, default=0.53)
    args = parser.parse_args()
    if args.seconds <= 0 or args.readers <= 0 or args.interval <= 0:
        parser.error("seconds, readers, and interval must be positive")
    with tempfile.TemporaryDirectory(
        prefix="lens-stress-", ignore_cleanup_errors=True
    ) as directory:
        location = Path(directory).as_posix()
        token = secrets.token_hex(24)
        environment = dict(
            os.environ,
            DATABASE_URL="sqlite:///" + location + "/service.db",
            BL_CHECKPOINT=location + "/graph.db",
            REDIS_URL="",
            BL_TOKEN=token,
            BL_KEY=Fernet.generate_key().decode(),
            BL_SENSITIVE_PROFILE="0",
        )
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=environment,
            check=True,
        )
        address = f"http://127.0.0.1:{args.port}"
        with open(Path(directory) / "uvicorn.log", "w", encoding="utf-8") as stream:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "api:app",
                    "--no-access-log",
                    "--port",
                    str(args.port),
                ],
                env=environment,
                stdout=stream,
                stderr=stream,
            )
            server_pid = process.pid
            try:
                for _ in range(360):
                    try:
                        if httpx.get(address + "/ready", timeout=1).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None:
                        raise RuntimeError("Local API exited before readiness")
                    time.sleep(1)
                else:
                    raise TimeoutError(
                        "Local API did not become ready within the startup allowance"
                    )
                startup_log = (Path(directory) / "uvicorn.log").read_text(
                    encoding="utf-8"
                )
                match = re.search(r"Started server process \[(\d+)\]", startup_log)
                if match is None:
                    raise RuntimeError("Could not identify the Uvicorn server process")
                server_pid = int(match.group(1))
                print(
                    json.dumps(
                        asyncio.run(
                            experiment(
                                address,
                                token,
                                args.seconds,
                                server_pid,
                                args.readers,
                                args.interval,
                            )
                        ),
                        indent=2,
                    )
                )
            finally:
                if os.name == "nt" and process.poll() is None:
                    subprocess.run(
                        ["taskkill", "/PID", str(server_pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                elif process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=15)


if __name__ == "__main__":
    main()
