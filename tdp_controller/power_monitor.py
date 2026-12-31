"""Real UPower / sysfs AC & UPS battery state monitor."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional


@dataclass
class PowerSupplyStatus:
    has_battery_or_ups: bool = False
    ac_online: bool = True
    device_name: str = "No USB UPS detected"
    percentage: Optional[float] = None
    state: str = "online"  # "online", "discharging", "charging", "unknown"


def probe_power_supply() -> PowerSupplyStatus:
    """Inspect /sys/class/power_supply and upower for real UPS/battery devices."""
    # 1. Check /sys/class/power_supply first (fast, no subprocess)
    ps_dir = Path("/sys/class/power_supply")
    if ps_dir.is_dir():
        bats: list[Path] = []
        acs: list[Path] = []
        for entry in sorted(ps_dir.iterdir()):
            try:
                ptype = (entry / "type").read_text(encoding="utf-8").strip().lower()
            except OSError:
                continue
            if ptype in ("battery", "ups"):
                bats.append(entry)
            elif ptype == "mains":
                acs.append(entry)

        if bats:
            bat = bats[0]
            try:
                status = (bat / "status").read_text(encoding="utf-8").strip().lower()
            except OSError:
                status = "unknown"
            pct: Optional[float] = None
            cap_file = bat / "capacity"
            if cap_file.is_file():
                try:
                    pct = float(cap_file.read_text(encoding="utf-8").strip())
                except (OSError, ValueError):
                    pct = None
            ac_online = status != "discharging"
            if acs:
                try:
                    ac_val = (acs[0] / "online").read_text(encoding="utf-8").strip()
                    ac_online = ac_val == "1"
                except OSError:
                    pass
            return PowerSupplyStatus(
                has_battery_or_ups=True,
                ac_online=ac_online,
                device_name=bat.name,
                percentage=pct,
                state="discharging" if not ac_online else status,
            )

    # 2. Fallback: query upower for USB HID UPS devices
    try:
        res = subprocess.run(
            ["upower", "-e"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if res.returncode == 0:
            devs = [
                line.strip()
                for line in res.stdout.splitlines()
                if ("/ups_" in line or "/battery_" in line)
            ]
            if devs:
                dev = devs[0]
                info = subprocess.run(
                    ["upower", "-i", dev],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    check=False,
                )
                state = "unknown"
                pct = None
                model = dev.rsplit("/", 1)[-1]
                for line in info.stdout.splitlines():
                    s = line.strip()
                    if s.startswith("state:"):
                        state = s.split(":", 1)[1].strip().lower()
                    elif s.startswith("percentage:"):
                        raw = s.split(":", 1)[1].strip().rstrip("%")
                        try:
                            pct = float(raw)
                        except ValueError:
                            pass
                    elif s.startswith("model:"):
                        m = s.split(":", 1)[1].strip()
                        if m:
                            model = m
                ac_online = state != "discharging"
                return PowerSupplyStatus(
                    has_battery_or_ups=True,
                    ac_online=ac_online,
                    device_name=model,
                    percentage=pct,
                    state=state,
                )
    except (OSError, subprocess.SubprocessError):
        pass

    return PowerSupplyStatus(
        has_battery_or_ups=False,
        ac_online=True,
        device_name="No USB UPS detected",
        percentage=None,
        state="online",
    )


class PowerMonitor:
    """Tracks AC transitions cleanly with optional stabilize delay on AC return."""

    def __init__(
        self,
        on_transition: Callable[[bool, PowerSupplyStatus], None] | None = None,
    ) -> None:
        self.on_transition = on_transition
        self.last_status = probe_power_supply()
        self.manual_override: Optional[bool] = None

    def poll(self) -> PowerSupplyStatus:
        st = probe_power_supply()
        if st.has_battery_or_ups and self.manual_override is None:
            if st.ac_online != self.last_status.ac_online and self.on_transition:
                self.on_transition(st.ac_online, st)
        self.last_status = st
        return st
