#!/usr/bin/env python3
"""Start llama.cpp, wait for Sakura health, then launch LunaTranslator."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


REQUIRED = {
    "llama_server", "sakura_model", "luna_exe", "host", "port",
    "context_size", "gpu_layers", "log_directory",
}


def load_config(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(
            f"Configuration not found: {path}. Copy config.example.json to config.json and edit it."
        )
    config = json.loads(path.read_text(encoding="utf-8"))
    missing = sorted(REQUIRED - config.keys())
    if missing:
        raise ValueError(f"Missing configuration keys: {', '.join(missing)}")
    for key in ("llama_server", "sakura_model", "luna_exe"):
        if not Path(config[key]).is_file():
            raise FileNotFoundError(f"Required file not found: {config[key]}")
    return config


def is_listening(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def is_healthy(host: str, port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=2) as response:
            return json.load(response).get("status") == "ok"
    except (OSError, urllib.error.URLError, json.JSONDecodeError):
        return False


def start_server(config: dict) -> None:
    log_directory = Path(config["log_directory"])
    log_directory.mkdir(parents=True, exist_ok=True)
    command = [
        config["llama_server"], "-m", config["sakura_model"],
        "--host", config["host"], "--port", str(config["port"]),
        "--ctx-size", str(config["context_size"]), "--parallel", "1",
        "--gpu-layers", str(config["gpu_layers"]), "--flash-attn", "on",
        "--metrics",
    ]
    creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    subprocess.Popen(
        command,
        cwd=str(Path(config["llama_server"]).parent),
        stdout=(log_directory / "llama-server.log").open("a", encoding="utf-8"),
        stderr=(log_directory / "llama-server.err.log").open("a", encoding="utf-8"),
        creationflags=creation_flags,
        close_fds=True,
    )


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=root / "config.json")
    args = parser.parse_args()
    config = load_config(args.config)
    host, port = str(config["host"]), int(config["port"])
    if not is_listening(host, port):
        start_server(config)
    for _ in range(90):
        if is_healthy(host, port):
            break
        time.sleep(1)
    else:
        raise RuntimeError(f"SakuraLLM did not become healthy at http://{host}:{port}/health")
    if sys.platform == "win32":
        os.startfile(config["luna_exe"])  # type: ignore[attr-defined]
    else:
        subprocess.Popen([config["luna_exe"]])
    print(f"SakuraLLM is healthy at http://{host}:{port}/health; LunaTranslator started.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
