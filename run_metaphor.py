"""
Unified launcher for the Metaphor suite:
  1. Metaphor Portal   -> http://127.0.0.1:8700
  2. ConsumerSim       -> http://127.0.0.1:8502 (Business Perspective)
  3. Reaction Lab      -> http://127.0.0.1:8775 (Investor Perspective)

Usage:
  python3 run_metaphor.py
"""

from __future__ import annotations

from pathlib import Path
import os
import signal
import subprocess
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parent

SERVICES = [
    ("Metaphor Portal", ROOT / "metaphor-portal", [sys.executable, "server.py"], "8700"),
    ("ConsumerSim", ROOT / "consumersim", [sys.executable, "run_web.py"], "8502"),
    ("Reaction Lab", ROOT / "reaction-lab", [sys.executable, "server.py"], "8775"),
]


def main() -> None:
    procs: list[tuple[str, subprocess.Popen]] = []
    base_env = os.environ.copy()
    base_env["RENDER_EXTERNAL_HOSTNAME"] = "127.0.0.1"

    try:
        for name, cwd, cmd, port in SERVICES:
            env = base_env.copy()
            env["PORT"] = port
            p = subprocess.Popen(cmd, cwd=str(cwd), env=env)
            procs.append((name, p))
            print(f"[Metaphor] Started {name} on http://127.0.0.1:{port} (pid={p.pid})", flush=True)

        time.sleep(1.5)
        if os.environ.get("METAPHOR_NO_BROWSER") != "1":
            webbrowser.open("http://127.0.0.1:8700")

        print("\nAll Metaphor services running. Press Ctrl+C to stop.\n", flush=True)
        while True:
            for name, p in procs:
                code = p.poll()
                if code is not None:
                    print(f"[Metaphor] {name} exited with code {code}", flush=True)
                    return
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[Metaphor] Shutting down...", flush=True)
    finally:
        for _, p in procs:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
        for _, p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
