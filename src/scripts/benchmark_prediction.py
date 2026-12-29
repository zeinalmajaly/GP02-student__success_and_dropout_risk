"""Measure warmed NFR-03 latency over loopback HTTP with an isolated SQLite registry."""

from contextlib import closing, contextmanager
import gc
import json
import math
import os
from pathlib import Path
import random
import secrets
import socket
import statistics
import tempfile
import threading
import time

import requests
import uvicorn

from src.api.main import app
from src.auth.security import hash_password
from src.db.database import get_connection
from src.ml.preprocessing import FEATURE_COLUMNS
from src.ml.publish import publish_model
from src.ml.risk import validate_probabilities
from src.ml.train import DEFAULT_DATASET_PATH, DEFAULT_MODEL_VERSION, DEFAULT_OUTPUT_DIR, _sha256_file
from src.scripts.load_dataset import import_dataset, load_csv, validate_dataset


WARMUPS = 3
REQUESTS = 50


@contextmanager
def local_server():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 30
            while not server.started:
                if not worker.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Local benchmark server failed to start.")
                time.sleep(0.05)
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            worker.join()


def prepare():
    metadata = DEFAULT_OUTPUT_DIR / DEFAULT_MODEL_VERSION / "metadata.json"
    if _sha256_file(DEFAULT_DATASET_PATH) != json.loads(metadata.read_text(encoding="utf-8"))["dataset"]["sha256"]:
        raise ValueError("Benchmark CSV differs from the release dataset.")
    imported = import_dataset(*validate_dataset(load_csv(DEFAULT_DATASET_PATH)))
    if imported != 4424:
        raise ValueError(f"Expected a fresh import of 4424 records, got {imported}.")
    credentials = {"email": "benchmark@example.test", "password": secrets.token_urlsafe(24)}
    with closing(get_connection()) as db, db:
        publish_model(metadata, db)
        db.execute("INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
                   (credentials["email"], "Benchmark Advisor", hash_password(credentials["password"]), "Advisor"))
        ids = [row[0] for row in db.execute("SELECT student_id FROM students ORDER BY student_id")]
    return credentials, random.Random(42).sample(ids, WARMUPS + REQUESTS)


def check_response(response, student):
    if response.status_code != 201:
        raise ValueError(f"HTTP {response.status_code}")
    result = response.json()
    validate_probabilities(result["probabilities"])
    factors = result["explanation_factors"]
    if (result["student_id"] != student or result["model_version_id"] != DEFAULT_MODEL_VERSION
            or result["prediction_probability"] != result["probabilities"][result["predicted_outcome"]]
            or len(factors) != len(FEATURE_COLUMNS)
            or {item["feature_name"] for item in factors} != set(FEATURE_COLUMNS)):
        raise ValueError("Incomplete prediction or explanation")
    with closing(get_connection()) as db:
        row = db.execute(
            """SELECT explanation_factors_json FROM predictions WHERE prediction_id = ?
               AND student_id = ? AND model_version_id = ? AND predicted_outcome = ?""",
            (result["prediction_id"], student, DEFAULT_MODEL_VERSION, result["predicted_outcome"]),
        ).fetchone()
    if row is None or json.loads(row[0]) != factors:
        raise ValueError("Committed prediction or factors differ from response")


def benchmark():
    credentials, students = prepare()
    times, failures = [], []
    with local_server() as url, requests.Session() as client:
        client.trust_env = False
        login = client.post(f"{url}/auth/login", json=credentials, timeout=30)
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        for index, student in enumerate(students):
            endpoint = f"{url}/students/{student}/predictions"
            try:
                start = time.perf_counter()
                try:
                    # requests buffers the serialized response body before returning.
                    response = client.post(endpoint, timeout=30, allow_redirects=False)
                finally:
                    elapsed = time.perf_counter() - start
                    if index >= WARMUPS:
                        times.append(elapsed)
                check_response(response, student)
            except (requests.RequestException, ValueError, KeyError, TypeError) as error:
                if index < WARMUPS:
                    raise RuntimeError("Warm-up failed") from error
                failures.append({"request": len(times), "error": str(error)})
    return {
        "warmups": WARMUPS, "requests": len(times), "failed": len(failures), "errors": failures,
        "min_s": min(times), "median_s": statistics.median(times), "max_s": max(times),
        "p95_s": sorted(times)[math.ceil(0.95 * len(times)) - 1],
        "passed": len(times) == REQUESTS and not failures and max(times) <= 5,
        "samples_s": times,
    }


def main():
    previous = os.environ.get("APP_DB_PATH")
    with tempfile.TemporaryDirectory(prefix="se-gp02-nfr03-") as folder:
        os.environ["APP_DB_PATH"] = str(Path(folder) / "benchmark.db")
        try:
            result = benchmark()
        finally:
            if previous is None:
                os.environ.pop("APP_DB_PATH", None)
            else:
                os.environ["APP_DB_PATH"] = previous
            gc.collect()  # Release cyclic SQLite handles before Windows directory cleanup.
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
