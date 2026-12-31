"""Client backend for applying power profiles via daemon, root, or pkexec."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tdp_controller import DAEMON_SCRIPT, SOCKET_PATH
from tdp_controller.config import PowerProfile


@dataclass
class ApplyResult:
    ok: bool
    mode: str  # "daemon", "direct", "pkexec", "error"
    latency_ms: float = 0.0
    actual_pl1_w: float | None = None
    actual_pl2_w: float | None = None
    actual_tau_s: float | None = None
    msr_hex: str | None = None
    msr_locked: bool | None = None
    warnings: list[str] | None = None
    error: str | None = None


def _socket_request(req: dict[str, Any], timeout: float = 2.0) -> dict[str, Any] | None:
    if not Path(SOCKET_PATH).exists():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(SOCKET_PATH)
            sock.sendall((json.dumps(req) + "\n").encode("utf-8"))
            data = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
                if b"\n" in data or len(data) > 65536:
                    break
            if not data:
                return None
            return json.loads(data.split(b"\n", 1)[0].decode("utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class PowerBackend:
    """Handles low-latency profile application and daemon health checks."""

    def __init__(self, project_root: Path | None = None) -> None:
        if project_root is None:
            project_root = Path(__file__).resolve().parent.parent
        self.project_root = project_root
        self.helper_script = project_root / "scripts" / "tdp-controller-helper"

    def daemon_status(self) -> dict[str, Any] | None:
        resp = _socket_request({"cmd": "status"}, timeout=1.0)
        if resp and resp.get("ok"):
            return resp
        return None

    def is_daemon_online(self) -> bool:
        resp = _socket_request({"cmd": "ping"}, timeout=0.6)
        return bool(resp and resp.get("ok"))

    def apply_profile(self, profile: PowerProfile, allow_pkexec: bool = True) -> ApplyResult:
        payload = profile.to_payload()
        t0 = time.monotonic()

        # 1. Fast path: privileged daemon via Unix socket (~2-5 ms, zero password!)
        resp = _socket_request({"cmd": "apply", "payload": payload, "persist": True}, timeout=3.0)
        if resp is not None:
            if resp.get("ok"):
                return ApplyResult(
                    ok=True,
                    mode="daemon",
                    latency_ms=float(resp.get("latency_ms") or round((time.monotonic() - t0) * 1000, 1)),
                    actual_pl1_w=resp.get("actual_pl1_w"),
                    actual_pl2_w=resp.get("actual_pl2_w"),
                    actual_tau_s=resp.get("actual_tau_s"),
                    msr_hex=resp.get("msr_hex"),
                    msr_locked=resp.get("msr_locked"),
                    warnings=list(resp.get("warnings") or []),
                )
            return ApplyResult(
                ok=False,
                mode="daemon",
                latency_ms=round((time.monotonic() - t0) * 1000, 1),
                error=str(resp.get("error") or "Daemon refused request."),
            )

        # 2. Direct path if already running as root or sysfs is writable
        if os.geteuid() == 0 or os.access("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw", os.W_OK):
            try:
                from tdp_controller.daemon import apply_hardware_limits

                res = apply_hardware_limits(payload, persist=(os.geteuid() == 0))
                return ApplyResult(
                    ok=True,
                    mode="direct",
                    latency_ms=float(res.get("latency_ms") or round((time.monotonic() - t0) * 1000, 1)),
                    actual_pl1_w=res.get("actual_pl1_w"),
                    actual_pl2_w=res.get("actual_pl2_w"),
                    actual_tau_s=res.get("actual_tau_s"),
                    msr_hex=res.get("msr_hex"),
                    msr_locked=res.get("msr_locked"),
                    warnings=list(res.get("warnings") or []),
                )
            except Exception as exc:
                return ApplyResult(
                    ok=False,
                    mode="direct",
                    latency_ms=round((time.monotonic() - t0) * 1000, 1),
                    error=str(exc),
                )

        # 3. Fallback: GUI Polkit prompt via pkexec (works immediately before daemon setup!)
        if not allow_pkexec:
            return ApplyResult(
                ok=False,
                mode="error",
                error="Daemon is offline and interactive elevation is disabled.",
            )

        pkexec = shutil.which("pkexec")
        if not pkexec:
            return ApplyResult(
                ok=False,
                mode="error",
                error="pkexec not found and tdp-controllerd is not running.",
            )

        # Prefer installed daemon script (/usr/bin from .deb or /usr/local/bin from install_system.sh)
        daemon_bin = next(
            (p for p in ("/usr/bin/tdp-controllerd", DAEMON_SCRIPT) if Path(p).is_file()),
            None,
        )
        if daemon_bin is not None:
            cmd = [pkexec, daemon_bin, "--apply-json", json.dumps(payload)]
        else:
            cmd = [pkexec, str(self.helper_script), "--apply-json", json.dumps(payload)]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return ApplyResult(ok=False, mode="pkexec", error="Authentication timed out.")
        except OSError as exc:
            return ApplyResult(ok=False, mode="pkexec", error=str(exc))

        latency_ms = round((time.monotonic() - t0) * 1000, 1)
        if proc.returncode == 126 or proc.returncode == 127:
            return ApplyResult(
                ok=False,
                mode="pkexec",
                latency_ms=latency_ms,
                error="Authentication cancelled or denied.",
            )

        stdout = (proc.stdout or "").strip()
        last_line = stdout.splitlines()[-1] if stdout else ""
        try:
            res = json.loads(last_line)
        except json.JSONDecodeError:
            err_msg = (proc.stderr or stdout or f"Exited with code {proc.returncode}").strip()
            return ApplyResult(ok=False, mode="pkexec", latency_ms=latency_ms, error=err_msg)

        if res.get("ok"):
            return ApplyResult(
                ok=True,
                mode="pkexec",
                latency_ms=float(res.get("latency_ms") or latency_ms),
                actual_pl1_w=res.get("actual_pl1_w"),
                actual_pl2_w=res.get("actual_pl2_w"),
                actual_tau_s=res.get("actual_tau_s"),
                msr_hex=res.get("msr_hex"),
                msr_locked=res.get("msr_locked"),
                warnings=list(res.get("warnings") or []),
            )
        return ApplyResult(
            ok=False,
            mode="pkexec",
            latency_ms=latency_ms,
            error=str(res.get("error") or "Failed to apply limits."),
        )
