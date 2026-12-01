"""Start and supervise the local MovieKG API and web page."""

import argparse
import importlib.util
import json
import socket
import subprocess
import sys
import time
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
API = f"http://{HOST}:8000"
WEB = f"http://{HOST}:8080/"
HTTP = build_opener(ProxyHandler({}))


def require_free_port(port):
    with socket.socket() as probe:
        try:
            probe.bind((HOST, port))
        except OSError as exc:
            raise RuntimeError(f"Port {port} is already in use or unavailable. "
                               "Stop the previous service and try again.") from exc


def wait_for_http(process, name, url, timeout=1):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{name} stopped during startup (exit code {process.returncode}).")
        try:
            with HTTP.open(url, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise RuntimeError(f"{name} returned HTTP {exc.code} at {url}.") from exc
        except (URLError, TimeoutError):
            time.sleep(0.25)
    raise RuntimeError(f"{name} did not respond at {url}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Verify both services and Neo4j, then stop without opening a browser.")
    parser.add_argument("--no-browser", action="store_true", help="Keep serving without opening a browser.")
    args = parser.parse_args()
    processes = {}
    run_dir = ROOT / "outputs" / "web_startup" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")

    def record(message):
        print(message, flush=True)
        with (run_dir / "launcher.log").open("a", encoding="utf-8") as log:
            log.write(message + "\n")

    def start(name, *command):
        with (run_dir / f"{name.lower()}.log").open("wb") as log:
            processes[name] = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-u", *command],
                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)

    try:
        run_dir.mkdir(parents=True)
        record(f"Startup logs: {run_dir}")
        if any(importlib.util.find_spec(name) is None for name in ("fastapi", "uvicorn", "neo4j")):
            raise RuntimeError("Install dependencies: python -m pip install -r requirements-coursework.txt fastapi uvicorn")
        for port in (8000, 8080):
            require_free_port(port)
        start("Backend", "-m", "uvicorn", "main:app",
              "--app-dir", "backend", "--host", HOST, "--port", "8000")
        wait_for_http(processes["Backend"], "Backend", f"{API}/")
        # The root endpoint alone does not test the Neo4j credentials or database.
        try:
            with HTTP.open(f"{API}/api/questions/q1", timeout=20) as response:
                result = json.load(response)
            if result.get("status") != "success":
                raise ValueError("Unexpected query response")
        except (OSError, ValueError) as exc:
            raise RuntimeError("Neo4j query failed. Start the correct Neo4j instance and "
                               "check its database name and password in the local .env settings. "
                               "See backend.log in the startup logs.") from exc
        record("Backend and Neo4j: ready (Q1 succeeded).")

        start("Frontend", "-m", "http.server", "8080", "--bind", HOST, "--directory", "frontend")
        page = wait_for_http(processes["Frontend"], "Frontend", WEB)
        if page != (ROOT / "frontend" / "index.html").read_bytes():
            raise RuntimeError("The frontend URL did not return the project's index.html.")
        asset = wait_for_http(processes["Frontend"], "Frontend", f"{WEB}echarts.min.js")
        if asset != (ROOT / "frontend" / "echarts.min.js").read_bytes():
            raise RuntimeError("The frontend did not return the bundled ECharts script.")
        record(f"Frontend: {WEB}\nAPI docs: {API}/docs")
        if args.check:
            dynamic = wait_for_http(processes["Backend"], "Backend", f"{API}/api/solve/movie/tt1160419", timeout=8)
            if json.loads(dynamic).get("status") != "success":
                raise RuntimeError("The dynamic movie solver check failed.")
            record("Startup and dynamic solver checks passed; stopping both services.")
            return 0
        if not args.no_browser:
            try:
                if not webbrowser.open(WEB):
                    record(f"Open {WEB} in your browser.")
            except (OSError, webbrowser.Error):
                record(f"Open {WEB} in your browser.")
        record("Keep this window open while using MovieKG. Press Ctrl+C to stop both services.")
        while True:
            for name, process in processes.items():
                if process.poll() is not None:
                    raise RuntimeError(f"{name} exited (code {process.returncode}).")
            time.sleep(0.5)
    except KeyboardInterrupt:
        record("Stopping MovieKG.")
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        message = f"MovieKG: {exc}"
        try:
            record(message)
        except OSError:
            print(message, file=sys.stderr, flush=True)
        return 1
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
