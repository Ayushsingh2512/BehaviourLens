"""Run inside the API image. Creates an isolated simulator project."""

import json
import os
import secrets
import time

from fastapi.testclient import TestClient

from api import app
from db import Record, Session
from jobs import tick
from workflow import investigate


def main():
    token = secrets.token_hex(32)
    project = "smoke-" + secrets.token_hex(5)
    os.environ["BL_ACCESS"] = json.dumps({token: [project, "admin"]})
    client = TestClient(app, headers={"Authorization": "Bearer " + token})

    def post(op, **args):
        response = client.post("/actions/" + op, json=args)
        response.raise_for_status()
        return response.json().get("id")

    def state():
        return client.get("/state").json()

    suite = state()["suite"][0]["id"]
    endpoint = post("register")
    baseline = post("baseline", endpoint=endpoint, suite=suite)
    investigate(baseline)
    assert state()["run"][0]["status"] == "HEALTHY"
    post("schedule", endpoint=endpoint, suite=suite, base=baseline, interval=30)
    post("simulate", endpoint=endpoint, mode="json")
    with Session.begin() as s:
        model = s.get(Record, endpoint)
        assert model is not None
        model.due = time.time() - 1
    tick.run()
    for _ in range(90):
        latest = state()["run"][0]
        if latest["base"] and latest["done"]:
            break
        time.sleep(2)
    post("schedule", endpoint=endpoint, interval=0)
    print(latest["status"], latest["trace"], latest.get("error"))
    assert latest["status"] == "CONFIRMED"
    assert len(state()["incident"]) == 1
    print("Scheduled investigation passed")


if __name__ == "__main__":
    main()
