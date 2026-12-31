"""Command-line interface (tdpctl) for hotkeys, scripts, and UPS hooks."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from tdp_controller.backend import PowerBackend
from tdp_controller.config import AppConfig, LogEntry
from tdp_controller.hardware import TelemetryReader, discover_hardware, encode_msr_0x610


def _print_usage() -> None:
    print(
        "Usage: tdpctl <command>\n"
        "\n"
        "Commands:\n"
        "  status              Show live CPU TDP, PL1/PL2/Tau, temp, and daemon state\n"
        "  list                List saved profiles\n"
        "  apply <id|name>     Apply a saved profile immediately\n"
        "  eco                 Apply the outage/UPS eco profile immediately\n"
        "  restore             Restore the configured AC-return profile\n"
        "  daemon-status       Query tdp-controllerd socket status (JSON)\n"
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        _print_usage()
        return 0

    cmd = args[0].lower()
    hw = discover_hardware()
    cfg = AppConfig.load(stock_tdp_w=hw.stock_tdp_w)
    backend = PowerBackend()

    if cmd == "list":
        for i, p in enumerate(cfg.profiles, 1):
            active = "*" if p.id == cfg.active_profile_id else " "
            ups = " [UPS]" if p.outage_default else ""
            print(
                f"{active} {i}. {p.id:<12}  {p.name:<18}  "
                f"PL1 {p.pl1:>3}W  PL2 {p.pl2:>3}W  tau {p.tau:>3}s{ups}"
            )
        return 0

    if cmd == "status":
        reader = TelemetryReader(hw)
        time.sleep(0.15)
        s = reader.sample()
        d_online = backend.is_daemon_online()
        print(f"CPU:        {hw.cpu_full_name}")
        print(f"Board:      {hw.board_vendor} {hw.board_name} (BIOS {hw.bios_version})")
        print(f"Daemon:     {'running' if d_online else 'offline (pkexec fallback)'}")
        print(f"Live TDP:   {s.tdp_w if s.tdp_w is not None else '—'} W")
        print(f"Temp / Freq:{f' {s.temp_c}°C' if s.temp_c is not None else ' —'} / {s.avg_freq_ghz:.2f} GHz (peak {s.peak_freq_ghz:.2f} GHz)")
        print(f"PL1 / PL2:  {s.pl1_w} W / {s.pl2_w} W  (tau {s.tau_s} s)")
        print(f"Turbo/EPP:  {'OFF' if s.no_turbo else 'ON'} / max {s.max_perf_pct}% / {s.epp}")
        print(f"Active:     {cfg.get_active().name} ({cfg.active_profile_id})")
        print(f"MSR 0x610:  {s.msr_hex}")
        return 0

    if cmd == "daemon-status":
        st = backend.daemon_status()
        if st:
            print(json.dumps(st, indent=2))
            return 0
        print(json.dumps({"ok": False, "daemon": False, "error": "Daemon not reachable."}))
        return 1

    if cmd in ("apply", "eco", "restore"):
        if cmd == "apply":
            if len(args) < 2:
                print("Error: specify profile id or name.", file=sys.stderr)
                return 2
            prof = cfg.find_profile_by_id_or_name(" ".join(args[1:]))
            trigger = "CLI"
        elif cmd == "eco":
            prof = cfg.get_outage_profile()
            trigger = "CLI Eco"
        else:
            prof = cfg.get_restore_profile()
            trigger = "CLI Restore"

        if prof is None:
            print("Error: profile not found.", file=sys.stderr)
            return 2

        res = backend.apply_profile(prof, allow_pkexec=True)
        if not res.ok:
            print(f"Error: {res.error}", file=sys.stderr)
            return 1

        cfg.active_profile_id = prof.id
        cfg.add_log(
            LogEntry(
                time=time.strftime("%H:%M:%S"),
                profile=prof.name,
                pl1=int(round(res.actual_pl1_w if res.actual_pl1_w is not None else prof.pl1)),
                pl2=int(round(res.actual_pl2_w if res.actual_pl2_w is not None else prof.pl2)),
                tau=int(round(res.actual_tau_s if res.actual_tau_s is not None else prof.tau)),
                hex=res.msr_hex or encode_msr_0x610(prof.pl1, prof.pl2, prof.tau, clamp=prof.clamp),
                trigger=trigger,
                latency=f"{res.latency_ms:.0f} ms" if res.latency_ms >= 10 else f"{res.latency_ms:.1f} ms",
                status="WARN" if res.warnings else "OK",
            )
        )
        cfg.save()
        print(
            f"Applied '{prof.name}' via {res.mode}: "
            f"PL1={res.actual_pl1_w}W PL2={res.actual_pl2_w}W "
            f"tau={res.actual_tau_s}s ({res.latency_ms:.1f} ms)"
        )
        for w in res.warnings or []:
            print(f"Warning: {w}", file=sys.stderr)
        return 0

    print(f"Unknown command: {cmd}", file=sys.stderr)
    _print_usage()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
