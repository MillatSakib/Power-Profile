"""Root hardware daemon (tdp-controllerd) serving a secure Unix socket.

Uses the Linux kernel intel-rapl:0 powercap interface (NEVER raw wrmsr writes
that could risk setting MSR 0x610 bit 63 Lock) plus intel_pstate knobs.
Reads MSR 0x610 strictly read-only to verify lock state and report exact hex.
"""

from __future__ import annotations

import grp
import json
import os
import signal
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any

from tdp_controller import SOCKET_DIR, SOCKET_PATH, STATE_FILE
from tdp_controller.config import (
    MAX_PERF_MAX_PCT,
    MAX_PERF_MIN_PCT,
    PL1_MAX_W,
    PL1_MIN_W,
    PL2_MAX_W,
    PL2_MIN_W,
    TAU_MAX_S,
    TAU_MIN_S,
    VALID_EPP,
)
from tdp_controller.hardware import decode_msr_0x610, encode_msr_0x610, read_msr_0x610_raw

RAPL_ROOT = Path("/sys/class/powercap/intel-rapl:0")
INTEL_PSTATE_DIR = Path("/sys/devices/system/cpu/intel_pstate")
CPU_BASE_DIR = Path("/sys/devices/system/cpu")


def _write_sysfs(path: Path, value: str) -> None:
    path.write_text(f"{value}\n", encoding="utf-8")


def _read_int(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _read_str(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def validate_apply_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")
    pl1_w = int(round(float(payload.get("pl1_w"))))
    pl2_w = int(round(float(payload.get("pl2_w", pl1_w))))
    tau_s = int(round(float(payload.get("tau_s", 28))))
    max_perf_pct = int(round(float(payload.get("max_perf_pct", 100))))
    disable_turbo = bool(payload.get("disable_turbo", False))
    clamp = bool(payload.get("clamp", True))
    epp = str(payload.get("epp", "keep")).strip()
    profile_id = str(payload.get("id", "custom")).strip()[:48]
    profile_name = str(payload.get("name", "Custom")).strip()[:28]

    if not (PL1_MIN_W <= pl1_w <= PL1_MAX_W):
        raise ValueError(f"PL1 must be between {PL1_MIN_W}W and {PL1_MAX_W}W.")
    if not (PL2_MIN_W <= pl2_w <= PL2_MAX_W):
        raise ValueError(f"PL2 must be between {PL2_MIN_W}W and {PL2_MAX_W}W.")
    if pl2_w < pl1_w:
        pl2_w = pl1_w
    if not (TAU_MIN_S <= tau_s <= TAU_MAX_S):
        raise ValueError(f"Tau must be between {TAU_MIN_S}s and {TAU_MAX_S}s.")
    if not (MAX_PERF_MIN_PCT <= max_perf_pct <= MAX_PERF_MAX_PCT):
        raise ValueError(
            f"max_perf_pct must be between {MAX_PERF_MIN_PCT} and {MAX_PERF_MAX_PCT}."
        )
    if epp not in VALID_EPP:
        raise ValueError(f"Unsupported EPP value: {epp}")

    return {
        "id": profile_id,
        "name": profile_name,
        "pl1_w": pl1_w,
        "pl2_w": pl2_w,
        "tau_s": tau_s,
        "clamp": clamp,
        "disable_turbo": disable_turbo,
        "max_perf_pct": max_perf_pct,
        "epp": epp,
    }


def apply_hardware_limits(raw_payload: dict[str, Any], persist: bool = True) -> dict[str, Any]:
    """Validate and apply power limits via kernel sysfs, returning readback status."""
    t0 = time.monotonic()
    cfg = validate_apply_payload(raw_payload)

    # Check MSR lock read-only first (never write MSR directly)
    msr_raw_before = read_msr_0x610_raw()
    if msr_raw_before is not None and bool((msr_raw_before >> 63) & 1):
        raise PermissionError(
            "MSR 0x610 bit 63 (Lock) is set to 1 by BIOS. Power limits cannot be modified."
        )

    warnings: list[str] = []
    if not (RAPL_ROOT / "constraint_0_power_limit_uw").exists():
        raise FileNotFoundError("intel-rapl:0 powercap interface not found.")

    # Ensure RAPL domain is enabled
    enabled_path = RAPL_ROOT / "enabled"
    if enabled_path.exists() and _read_int(enabled_path) == 0:
        try:
            _write_sysfs(enabled_path, "1")
        except OSError as exc:
            warnings.append(f"Could not enable intel-rapl:0: {exc}")

    # Write PL1, Tau, PL2 via kernel powercap driver (safe encoding, never sets Lock bit)
    _write_sysfs(RAPL_ROOT / "constraint_0_power_limit_uw", str(cfg["pl1_w"] * 1_000_000))
    _write_sysfs(RAPL_ROOT / "constraint_0_time_window_us", str(cfg["tau_s"] * 1_000_000))

    pl2_path = RAPL_ROOT / "constraint_1_power_limit_uw"
    if pl2_path.exists():
        _write_sysfs(pl2_path, str(cfg["pl2_w"] * 1_000_000))
    else:
        warnings.append("Short-term PL2 sysfs constraint not present on this CPU.")

    # Optional intel_pstate controls
    if INTEL_PSTATE_DIR.is_dir():
        nt_path = INTEL_PSTATE_DIR / "no_turbo"
        if nt_path.exists():
            try:
                _write_sysfs(nt_path, "1" if cfg["disable_turbo"] else "0")
            except OSError as exc:
                warnings.append(f"no_turbo write skipped: {exc}")

        min_pct = _read_int(INTEL_PSTATE_DIR / "min_perf_pct") or 0
        target_max = max(min_pct, cfg["max_perf_pct"])
        mp_path = INTEL_PSTATE_DIR / "max_perf_pct"
        if mp_path.exists():
            try:
                _write_sysfs(mp_path, str(target_max))
            except OSError as exc:
                warnings.append(f"max_perf_pct write skipped: {exc}")

    # Optional EPP across all online logical CPUs
    if cfg["epp"] != "keep":
        avail_txt = _read_str(CPU_BASE_DIR / "cpu0/cpufreq/energy_performance_available_preferences")
        avail = set(avail_txt.split()) if avail_txt else set()
        if not avail or cfg["epp"] in avail:
            for epp_file in sorted(CPU_BASE_DIR.glob("cpu[0-9]*/cpufreq/energy_performance_preference")):
                try:
                    _write_sysfs(epp_file, cfg["epp"])
                except OSError:
                    continue
        else:
            warnings.append(f"EPP '{cfg['epp']}' not supported by CPU.")

    # Read back actual hardware values
    actual_pl1_uw = _read_int(RAPL_ROOT / "constraint_0_power_limit_uw")
    actual_pl2_uw = _read_int(RAPL_ROOT / "constraint_1_power_limit_uw")
    actual_tau_us = _read_int(RAPL_ROOT / "constraint_0_time_window_us")
    actual_pl1_w = round(actual_pl1_uw / 1_000_000.0, 1) if actual_pl1_uw is not None else None
    actual_pl2_w = round(actual_pl2_uw / 1_000_000.0, 1) if actual_pl2_uw is not None else None
    actual_tau_s = round(actual_tau_us / 1_000_000.0, 1) if actual_tau_us is not None else None

    if actual_pl1_w is not None and abs(actual_pl1_w - cfg["pl1_w"]) > 1.5:
        warnings.append(
            f"Requested PL1 {cfg['pl1_w']}W, hardware read back {actual_pl1_w:g}W."
        )
    if actual_pl2_w is not None and abs(actual_pl2_w - cfg["pl2_w"]) > 1.5:
        warnings.append(
            f"Requested PL2 {cfg['pl2_w']}W, hardware read back {actual_pl2_w:g}W."
        )

    msr_raw_after = read_msr_0x610_raw()
    if msr_raw_after is not None:
        msr_info = decode_msr_0x610(msr_raw_after)
        msr_hex = str(msr_info["hex"])
        msr_locked = bool(msr_info["locked"])
    else:
        msr_hex = encode_msr_0x610(
            actual_pl1_w if actual_pl1_w is not None else cfg["pl1_w"],
            actual_pl2_w if actual_pl2_w is not None else cfg["pl2_w"],
            actual_tau_s if actual_tau_s is not None else cfg["tau_s"],
            clamp=cfg["clamp"],
        )
        msr_locked = None

    if persist:
        state_path = Path(STATE_FILE)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    **cfg,
                    "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        os.chmod(tmp, 0o644)
        os.replace(tmp, state_path)

    latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
    return {
        "ok": True,
        "requested": cfg,
        "actual_pl1_w": actual_pl1_w,
        "actual_pl2_w": actual_pl2_w,
        "actual_tau_s": actual_tau_s,
        "msr_hex": msr_hex,
        "msr_locked": msr_locked,
        "latency_ms": latency_ms,
        "warnings": warnings,
    }


def read_status() -> dict[str, Any]:
    pl1_uw = _read_int(RAPL_ROOT / "constraint_0_power_limit_uw")
    pl2_uw = _read_int(RAPL_ROOT / "constraint_1_power_limit_uw")
    tau_us = _read_int(RAPL_ROOT / "constraint_0_time_window_us")
    raw_msr = read_msr_0x610_raw()
    msr_decoded = decode_msr_0x610(raw_msr) if raw_msr is not None else None
    saved = None
    state_path = Path(STATE_FILE)
    if state_path.is_file():
        try:
            saved = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved = None
    return {
        "ok": True,
        "daemon": True,
        "pid": os.getpid(),
        "actual_pl1_w": round(pl1_uw / 1_000_000.0, 1) if pl1_uw is not None else None,
        "actual_pl2_w": round(pl2_uw / 1_000_000.0, 1) if pl2_uw is not None else None,
        "actual_tau_s": round(tau_us / 1_000_000.0, 1) if tau_us is not None else None,
        "no_turbo": bool(_read_int(INTEL_PSTATE_DIR / "no_turbo"))
        if (INTEL_PSTATE_DIR / "no_turbo").exists()
        else None,
        "max_perf_pct": _read_int(INTEL_PSTATE_DIR / "max_perf_pct"),
        "epp": _read_str(CPU_BASE_DIR / "cpu0/cpufreq/energy_performance_preference"),
        "msr_hex": msr_decoded["hex"] if msr_decoded else None,
        "msr_locked": msr_decoded["locked"] if msr_decoded else None,
        "saved_state": saved,
    }


def restore_saved_state() -> dict[str, Any] | None:
    state_path = Path(STATE_FILE)
    if not state_path.is_file():
        return None
    try:
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            return apply_hardware_limits(saved, persist=False)
    except Exception as exc:
        print(f"[tdp-controllerd] restore failed: {exc}", file=sys.stderr, flush=True)
    return None


def _handle_request(req: dict[str, Any]) -> dict[str, Any]:
    cmd = str(req.get("cmd", "")).strip().lower()
    if cmd == "ping":
        return {"ok": True, "pong": True}
    if cmd == "status":
        return read_status()
    if cmd == "apply":
        return apply_hardware_limits(req.get("payload", {}), persist=bool(req.get("persist", True)))
    if cmd == "restore":
        res = restore_saved_state()
        return res if res is not None else {"ok": False, "error": "No saved state to restore."}
    return {"ok": False, "error": f"Unknown command: {cmd}"}


def run_server(allowed_group: str = "") -> int:
    if os.geteuid() != 0:
        print("tdp-controllerd must run as root.", file=sys.stderr)
        return 1

    sock_dir = Path(SOCKET_DIR)
    sock_dir.mkdir(parents=True, exist_ok=True)
    gid = -1
    if allowed_group:
        try:
            gid = grp.getgrnam(allowed_group).gr_gid
        except KeyError:
            gid = -1
    if gid >= 0:
        os.chown(sock_dir, 0, gid)
    os.chmod(sock_dir, 0o770)

    sock_path = Path(SOCKET_PATH)
    if sock_path.exists():
        sock_path.unlink()

    # Re-apply saved profile automatically at boot
    res = restore_saved_state()
    if res:
        print(
            f"[tdp-controllerd] Restored saved profile: "
            f"PL1={res.get('actual_pl1_w')}W PL2={res.get('actual_pl2_w')}W",
            flush=True,
        )

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    if gid >= 0:
        os.chown(sock_path, 0, gid)
    os.chmod(sock_path, 0o660)
    srv.listen(8)
    srv.settimeout(0.5)

    stop_event = threading.Event()

    def _stop(_sig: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    print(f"[tdp-controllerd] Listening on {sock_path}", flush=True)
    try:
        while not stop_event.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.settimeout(3.0)
                data = b""
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                    if b"\n" in data or len(data) > 65536:
                        break
                line = data.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
                if not line:
                    resp = {"ok": False, "error": "Empty request."}
                else:
                    req = json.loads(line)
                    resp = _handle_request(req)
            except Exception as exc:
                resp = {"ok": False, "error": str(exc)}
            try:
                conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
            except OSError:
                pass
            finally:
                conn.close()
    finally:
        srv.close()
        if sock_path.exists():
            sock_path.unlink(missing_ok=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--apply-json":
        if len(args) < 2:
            print(json.dumps({"ok": False, "error": "Missing JSON payload."}))
            return 1
        try:
            payload = json.loads(args[1])
            res = apply_hardware_limits(payload, persist=True)
            print(json.dumps(res))
            return 0
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}))
            return 1
    if args and args[0] == "--restore":
        res = restore_saved_state()
        if res:
            print(json.dumps(res))
            return 0
        print(json.dumps({"ok": False, "error": "No saved profile to restore."}))
        return 0
    if args and args[0] == "--status":
        print(json.dumps(read_status()))
        return 0

    group = os.environ.get("TDP_ALLOWED_GROUP", "")
    if "--group" in args:
        idx = args.index("--group")
        if idx + 1 < len(args):
            group = args[idx + 1]
    return run_server(allowed_group=group)


if __name__ == "__main__":
    raise SystemExit(main())
