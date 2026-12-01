"""Launch the MovieKG API and frontend and manage their subprocess lifetimes."""


import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parents[1]


def is_port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    """Check whether a TCP service is listening on the given port."""
    check_host = "127.0.0.1" if host == "0.0.0.0" else host
    try:
        with socket.create_connection((check_host, port), timeout=timeout):
            return True
    except OSError:
        return False


def get_lan_ip() -> str:
    """Find the local IPv4 address to display when LAN access is enabled."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def create_kill_on_close_job():
    """Create a Windows job that closes its children when the launcher exits."""
    if os.name != "nt":
        return None
    kernel32 = ctypes.windll.kernel32

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in ("ReadOp", "WriteOp", "OtherOp", "ReadBytes", "WriteBytes", "OtherBytes")]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    return job


def attach_process_to_job(job, proc: subprocess.Popen):
    """Assign the child process to the Windows job."""
    if job and os.name == "nt":
        ctypes.windll.kernel32.AssignProcessToJobObject(job, int(proc._handle))


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lan", action="store_true", help="Bind to 0.0.0.0 so devices on the same Wi-Fi/LAN can access.")
    cli.add_argument("--backend-port", type=int, default=8000, help="FastAPI backend port (default: 8000).")
    cli.add_argument("--frontend-port", type=int, default=8080, help="Frontend HTTP port (default: 8080).")
    cli.add_argument("--no-browser", action="store_true", help="Do not automatically open the web browser.")
    args = cli.parse_args()

    bind_host = "0.0.0.0" if args.lan else "127.0.0.1"
    print("=" * 68)
    print("  MovieKG — Automated Solver and Visual Verifier")
    print("=" * 68)


    if is_port_open("127.0.0.1", 7687):
        print("  [OK] Neo4j is listening at 127.0.0.1:7687.")
    else:
        print("  [INFO] Neo4j was not detected at 127.0.0.1:7687.")
        print("         Start the instance in Neo4j Desktop. This window can stay open.")

    job = create_kill_on_close_job()
    children: list[tuple[str, subprocess.Popen]] = []

    try:

        if is_port_open(bind_host, args.backend_port):
            print(f"  [OK] Reusing the backend on port {args.backend_port}.")
        else:
            print(f"  [..] Starting the FastAPI backend at {bind_host}:{args.backend_port}...")
            backend_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-m",
                    "uvicorn",
                    "main:app",
                    "--app-dir",
                    str(ROOT / "backend"),
                    "--host",
                    bind_host,
                    "--port",
                    str(args.backend_port),
                ],
                cwd=ROOT,
            )
            attach_process_to_job(job, backend_proc)
            children.append(("backend", backend_proc))


        if is_port_open(bind_host, args.frontend_port):
            print(f"  [OK] Reusing the frontend on port {args.frontend_port}.")
        else:
            print(f"  [..] Starting the frontend at {bind_host}:{args.frontend_port}...")
            frontend_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-m",
                    "http.server",
                    str(args.frontend_port),
                    "--bind",
                    bind_host,
                    "--directory",
                    str(ROOT / "frontend"),
                ],
                cwd=ROOT,
            )
            attach_process_to_job(job, frontend_proc)
            children.append(("frontend", frontend_proc))


        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            if is_port_open(bind_host, args.backend_port) and is_port_open(bind_host, args.frontend_port):
                break
            for name, proc in children:
                if proc.poll() is not None:
                    print(f"\n  [ERROR] {name} exited with code {proc.returncode}.", file=sys.stderr)
                    return 1
            time.sleep(0.25)

        local_ui = f"http://127.0.0.1:{args.frontend_port}/"
        local_docs = f"http://127.0.0.1:{args.backend_port}/docs"
        print("\n" + "-" * 68)
        print(f"  Frontend      {local_ui}")
        print(f"  API docs      {local_docs}")
        if args.lan:
            lan_ip = get_lan_ip()
            print(f"  LAN frontend  http://{lan_ip}:{args.frontend_port}/")
        print("  Press Ctrl+C or close this window to stop the services started here.")
        print("-" * 68 + "\n", flush=True)


        if not args.no_browser:
            webbrowser.open(local_ui)


        if not children:
            return 0


        while True:
            for name, proc in children:
                if proc.poll() is not None:
                    print(f"\n  [INFO] {name} exited with code {proc.returncode}.")
                    return proc.returncode or 0
            time.sleep(0.8)

    except KeyboardInterrupt:
        print("\n  Stopping the frontend and backend...")
        return 0
    finally:
        for _, proc in children:
            if proc.poll() is None:
                proc.terminate()
        for _, proc in children:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
