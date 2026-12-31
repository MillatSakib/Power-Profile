"""Hardware discovery, live RAPL/MSR telemetry, and core topology."""

from __future__ import annotations

import math
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

RAPL_ROOT = Path("/sys/class/powercap/intel-rapl:0")
INTEL_PSTATE_DIR = Path("/sys/devices/system/cpu/intel_pstate")
CPU_BASE_DIR = Path("/sys/devices/system/cpu")
DMI_DIR = Path("/sys/class/dmi/id")
HWMON_DIR = Path("/sys/class/hwmon")


def _read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _read_int(path: Path) -> Optional[int]:
    txt = _read_text(path)
    if txt is None or txt == "":
        return None
    try:
        return int(txt)
    except ValueError:
        return None


def short_cpu_name(full_name: str) -> str:
    s = re.sub(r"\(R\)|\(TM\)|CPU|@.*$", "", full_name).strip()
    s = re.sub(r"^\d+(?:th|st|nd|rd)\s+Gen\s+", "", s).strip()
    s = re.sub(r"^Intel\s+", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s or full_name


def encode_msr_0x610(
    pl1_w: float,
    pl2_w: float,
    tau_s: float = 28.0,
    clamp: bool = True,
    power_unit_w: float = 0.125,
    time_unit_s: float = 1.0 / 1024.0,
) -> str:
    """Estimate Intel MSR 0x610 (MSR_PKG_POWER_LIMIT) 64-bit register hex.

    Follows Intel SDM encoding:
      - Bits 14:0  = PL1 in power units (default 1/8 W)
      - Bit  15    = PL1 Enable
      - Bit  16    = PL1 Clamping
      - Bits 23:17 = PL1 Time Window (Y = bits 21:17, Z = bits 23:22)
      - Bits 46:32 = PL2 in power units
      - Bit  47    = PL2 Enable
      - Bit  48    = PL2 Clamping
      - Bit  63    = Lock (ALWAYS 0 in our encoding)
    """
    p1_raw = max(0, min(0x7FFF, int(round(pl1_w / power_unit_w))))
    p2_raw = max(0, min(0x7FFF, int(round(pl2_w / power_unit_w))))

    # Solve best (Y, Z) so (1 + Z/4) * 2^Y * time_unit_s ≈ tau_s
    target = max(time_unit_s, tau_s / time_unit_s)
    best_yz = 0x5A  # ~28s fallback
    best_err = float("inf")
    for y in range(0, 32):
        pow_y = float(1 << y)
        for z in range(0, 4):
            val = (1.0 + z * 0.25) * pow_y
            err = abs(val - target)
            if err < best_err:
                best_err = err
                best_yz = (z << 5) | y

    low = (p1_raw & 0x7FFF) | (1 << 15) | ((1 << 16) if clamp else 0) | ((best_yz & 0x7F) << 17)
    high = (p2_raw & 0x7FFF) | (1 << 15) | ((1 << 16) if clamp else 0)
    full = ((high & 0x7FFFFFFF) << 32) | (low & 0xFFFFFFFF)
    return f"0x{full:016X}"


def decode_msr_0x610(
    raw_u64: int,
    power_unit_w: float = 0.125,
    time_unit_s: float = 1.0 / 1024.0,
) -> dict[str, object]:
    """Decode a real 64-bit Intel MSR 0x610 value."""
    pl1_raw = raw_u64 & 0x7FFF
    pl1_en = bool((raw_u64 >> 15) & 1)
    pl1_clamp = bool((raw_u64 >> 16) & 1)
    tw_field = (raw_u64 >> 17) & 0x7F
    y = tw_field & 0x1F
    z = (tw_field >> 5) & 0x03
    tau_s = (1.0 + z * 0.25) * (2**y) * time_unit_s
    pl2_raw = (raw_u64 >> 32) & 0x7FFF
    pl2_en = bool((raw_u64 >> 47) & 1)
    pl2_clamp = bool((raw_u64 >> 48) & 1)
    locked = bool((raw_u64 >> 63) & 1)
    return {
        "hex": f"0x{raw_u64:016X}",
        "pl1_w": round(pl1_raw * power_unit_w, 2),
        "pl1_enabled": pl1_en,
        "pl1_clamp": pl1_clamp,
        "tau_s": round(tau_s, 2),
        "pl2_w": round(pl2_raw * power_unit_w, 2),
        "pl2_enabled": pl2_en,
        "pl2_clamp": pl2_clamp,
        "locked": locked,
    }


def read_msr_0x610_raw() -> Optional[int]:
    """Read MSR 0x610 safely (read-only). Works only when running as root."""
    msr_dev = Path("/dev/cpu/0/msr")
    if not msr_dev.exists():
        return None
    try:
        with open(msr_dev, "rb", buffering=0) as f:
            f.seek(0x610)
            data = f.read(8)
            if len(data) == 8:
                return int.from_bytes(data, byteorder="little", signed=False)
    except OSError:
        return None
    return None


@dataclass
class CoreGroup:
    label: str
    kind: str  # "P" or "E"
    core_id: int
    cpus: list[int]
    max_ghz: float
    base_ghz: float


@dataclass
class HardwareInfo:
    cpu_full_name: str = "Intel Processor"
    cpu_short_name: str = "Intel CPU"
    vendor: str = "GenuineIntel"
    physical_cores: int = 0
    logical_cpus: int = 0
    p_core_count: int = 0
    e_core_count: int = 0
    base_ghz: float = 2.5
    boost_ghz: float = 4.7
    min_ghz: float = 0.8
    stock_tdp_w: int = 65
    board_vendor: str = "Unknown"
    board_name: str = "Unknown"
    bios_version: str = "Unknown"
    kernel: str = "Linux"
    rapl_available: bool = False
    rapl_energy_readable: bool = False
    rapl_writable: bool = False
    pstate_available: bool = False
    epp_available: list[str] = field(default_factory=list)
    msr_dev_exists: bool = False
    msr_locked: Optional[bool] = None
    msr_hex: Optional[str] = None
    thermald_active: bool = False
    ppd_active: bool = False
    core_groups: list[CoreGroup] = field(default_factory=list)
    pkg_temp_path: Optional[Path] = None


@dataclass
class TelemetrySample:
    timestamp: float
    tdp_w: Optional[float]
    avg_freq_ghz: float
    peak_freq_ghz: float
    load_pct: float
    temp_c: Optional[float]
    pl1_w: Optional[float]
    pl2_w: Optional[float]
    tau_s: Optional[float]
    no_turbo: Optional[bool]
    max_perf_pct: Optional[int]
    epp: Optional[str]
    core_freqs: list[tuple[str, str, float, float]]  # (label, kind, cur_ghz, max_ghz)
    msr_hex: str


def _discover_pkg_temp_path() -> Optional[Path]:
    if not HWMON_DIR.is_dir():
        return None
    fallback: Optional[Path] = None
    for hw in sorted(HWMON_DIR.iterdir()):
        name = _read_text(hw / "name")
        if name == "coretemp":
            for lbl in sorted(hw.glob("temp*_label")):
                if (_read_text(lbl) or "").lower().startswith("package"):
                    inp = hw / lbl.name.replace("_label", "_input")
                    if inp.is_file():
                        return inp
            t1 = hw / "temp1_input"
            if t1.is_file():
                return t1
        elif name in ("k10temp", "zenpower", "acpitz") and fallback is None:
            t1 = hw / "temp1_input"
            if t1.is_file():
                fallback = t1
    return fallback


def _discover_core_groups() -> list[CoreGroup]:
    entries: dict[int, dict[str, object]] = {}
    for p in CPU_BASE_DIR.iterdir():
        m = re.fullmatch(r"cpu(\d+)", p.name)
        if not m:
            continue
        cpu_idx = int(m.group(1))
        cid = _read_int(p / "topology" / "core_id")
        max_khz = _read_int(p / "cpufreq" / "cpuinfo_max_freq") or 0
        base_khz = _read_int(p / "cpufreq" / "base_frequency") or 0
        if cid is None:
            cid = cpu_idx
        if cid not in entries:
            entries[cid] = {
                "cpus": [cpu_idx],
                "max_khz": max_khz,
                "base_khz": base_khz,
            }
        else:
            entries[cid]["cpus"].append(cpu_idx)  # type: ignore[union-attr]
            entries[cid]["max_khz"] = max(entries[cid]["max_khz"], max_khz)  # type: ignore[type-var]
            entries[cid]["base_khz"] = max(entries[cid]["base_khz"], base_khz)  # type: ignore[type-var]

    if not entries:
        return []

    max_all = max(int(v["max_khz"]) for v in entries.values())
    has_hybrid = any(int(v["max_khz"]) < max_all * 0.9 for v in entries.values())

    p_cores: list[CoreGroup] = []
    e_cores: list[CoreGroup] = []
    for cid in sorted(entries.keys()):
        info = entries[cid]
        cpus = sorted(info["cpus"])  # type: ignore[arg-type]
        max_ghz = int(info["max_khz"]) / 1_000_000.0
        base_ghz = int(info["base_khz"]) / 1_000_000.0 or max_ghz * 0.55
        is_p = (not has_hybrid) or (int(info["max_khz"]) >= max_all * 0.9)
        if is_p:
            p_cores.append(CoreGroup(f"P{len(p_cores)}", "P", cid, cpus, max_ghz, base_ghz))
        else:
            e_cores.append(CoreGroup(f"E{len(e_cores)}", "E", cid, cpus, max_ghz, base_ghz))
    return p_cores + e_cores


def _service_active(unit: str) -> bool:
    try:
        res = subprocess.run(
            ["systemctl", "is-active", "--quiet", unit],
            timeout=1.5,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def discover_hardware() -> HardwareInfo:
    info = HardwareInfo()
    # CPU model & vendor from /proc/cpuinfo
    cpuinfo = _read_text(Path("/proc/cpuinfo")) or ""
    for line in cpuinfo.splitlines():
        if line.startswith("model name") and ":" in line:
            info.cpu_full_name = line.split(":", 1)[1].strip()
            info.cpu_short_name = short_cpu_name(info.cpu_full_name)
        elif line.startswith("vendor_id") and ":" in line:
            info.vendor = line.split(":", 1)[1].strip()
        if info.cpu_full_name != "Intel Processor" and info.vendor:
            break

    info.logical_cpus = os.cpu_count() or 1
    info.core_groups = _discover_core_groups()
    info.physical_cores = len(info.core_groups) or info.logical_cpus
    info.p_core_count = sum(1 for c in info.core_groups if c.kind == "P")
    info.e_core_count = sum(1 for c in info.core_groups if c.kind == "E")

    p_groups = [c for c in info.core_groups if c.kind == "P"] or info.core_groups
    if p_groups:
        info.boost_ghz = round(max(c.max_ghz for c in p_groups), 2)
        info.base_ghz = round(max(c.base_ghz for c in p_groups), 2)
    min_khz = _read_int(CPU_BASE_DIR / "cpu0/cpufreq/cpuinfo_min_freq")
    if min_khz:
        info.min_ghz = round(min_khz / 1_000_000.0, 2)

    # DMI / Motherboard / BIOS
    info.board_vendor = _read_text(DMI_DIR / "board_vendor") or "Unknown"
    info.board_name = _read_text(DMI_DIR / "board_name") or "Unknown"
    info.bios_version = _read_text(DMI_DIR / "bios_version") or "Unknown"
    info.kernel = os.uname().release

    # RAPL
    info.rapl_available = (RAPL_ROOT / "constraint_0_power_limit_uw").is_file()
    info.rapl_energy_readable = (
        (RAPL_ROOT / "energy_uj").is_file()
        and _read_int(RAPL_ROOT / "energy_uj") is not None
    )
    info.rapl_writable = os.access(RAPL_ROOT / "constraint_0_power_limit_uw", os.W_OK)

    max_uw = _read_int(RAPL_ROOT / "constraint_0_max_power_uw")
    if max_uw and max_uw >= 15_000_000:
        info.stock_tdp_w = int(round(max_uw / 1_000_000.0))

    # intel_pstate
    info.pstate_available = INTEL_PSTATE_DIR.is_dir()
    epp_avail = _read_text(CPU_BASE_DIR / "cpu0/cpufreq/energy_performance_available_preferences")
    if epp_avail:
        info.epp_available = epp_avail.split()

    # MSR
    info.msr_dev_exists = Path("/dev/cpu/0/msr").exists()
    raw_msr = read_msr_0x610_raw()
    if raw_msr is not None:
        decoded = decode_msr_0x610(raw_msr)
        info.msr_locked = bool(decoded["locked"])
        info.msr_hex = str(decoded["hex"])

    # Services
    info.thermald_active = _service_active("thermald")
    info.ppd_active = _service_active("power-profiles-daemon")

    # Temp sensor
    info.pkg_temp_path = _discover_pkg_temp_path()
    return info


class TelemetryReader:
    """Reads real-time CPU wattage, frequencies, temp, load, and RAPL limits."""

    def __init__(self, hw: HardwareInfo) -> None:
        self.hw = hw
        self._last_energy_uj: Optional[int] = _read_int(RAPL_ROOT / "energy_uj")
        self._last_energy_ts: float = time.monotonic()
        self._max_energy_range_uj: int = _read_int(RAPL_ROOT / "max_energy_range_uj") or (1 << 32)
        self._last_cpu_total: Optional[int] = None
        self._last_cpu_idle: Optional[int] = None
        self._read_cpu_times()
        self._last_tdp_w: Optional[float] = None

    def _read_cpu_times(self) -> Optional[float]:
        txt = _read_text(Path("/proc/stat"))
        if not txt:
            return None
        first = txt.splitlines()[0]
        parts = first.split()
        if len(parts) < 5 or parts[0] != "cpu":
            return None
        vals = [int(x) for x in parts[1:9]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        total = sum(vals)
        load_pct: Optional[float] = None
        if self._last_cpu_total is not None and self._last_cpu_idle is not None:
            dt = total - self._last_cpu_total
            di = idle - self._last_cpu_idle
            if dt > 0:
                load_pct = max(0.0, min(100.0, (dt - di) * 100.0 / dt))
        self._last_cpu_total = total
        self._last_cpu_idle = idle
        return load_pct

    def _read_tdp_w(self) -> Optional[float]:
        now_uj = _read_int(RAPL_ROOT / "energy_uj")
        now_ts = time.monotonic()
        if now_uj is None:
            return self._last_tdp_w
        if self._last_energy_uj is not None:
            dt = now_ts - self._last_energy_ts
            if dt >= 0.08:
                delta_uj = now_uj - self._last_energy_uj
                if delta_uj < 0:
                    delta_uj += self._max_energy_range_uj
                watts = (delta_uj / 1_000_000.0) / dt
                if 0.0 <= watts <= 500.0:
                    self._last_tdp_w = round(watts, 1)
                self._last_energy_uj = now_uj
                self._last_energy_ts = now_ts
        else:
            self._last_energy_uj = now_uj
            self._last_energy_ts = now_ts
        return self._last_tdp_w

    def read_rapl_limits(self) -> tuple[Optional[float], Optional[float], Optional[float]]:
        pl1_uw = _read_int(RAPL_ROOT / "constraint_0_power_limit_uw")
        pl2_uw = _read_int(RAPL_ROOT / "constraint_1_power_limit_uw")
        tau_us = _read_int(RAPL_ROOT / "constraint_0_time_window_us")
        pl1_w = round(pl1_uw / 1_000_000.0, 1) if pl1_uw is not None else None
        pl2_w = round(pl2_uw / 1_000_000.0, 1) if pl2_uw is not None else None
        tau_s = round(tau_us / 1_000_000.0, 1) if tau_us is not None else None
        return pl1_w, pl2_w, tau_s

    def read_pstate(self) -> tuple[Optional[bool], Optional[int], Optional[str]]:
        nt = _read_int(INTEL_PSTATE_DIR / "no_turbo")
        mp = _read_int(INTEL_PSTATE_DIR / "max_perf_pct")
        epp = _read_text(CPU_BASE_DIR / "cpu0/cpufreq/energy_performance_preference")
        return (bool(nt) if nt is not None else None), mp, epp

    def sample(self) -> TelemetrySample:
        tdp_w = self._read_tdp_w()
        load_pct = self._read_cpu_times()
        if load_pct is None:
            load_pct = 0.0

        pl1_w, pl2_w, tau_s = self.read_rapl_limits()
        no_turbo, max_perf_pct, epp = self.read_pstate()

        temp_c: Optional[float] = None
        if self.hw.pkg_temp_path is not None:
            raw_t = _read_int(self.hw.pkg_temp_path)
            if raw_t is not None:
                temp_c = round(raw_t / 1000.0, 1)

        core_freqs: list[tuple[str, str, float, float]] = []
        p_freqs: list[float] = []
        peak = 0.0
        for g in self.hw.core_groups:
            cur_khz = 0
            for c_idx in g.cpus:
                v = _read_int(CPU_BASE_DIR / f"cpu{c_idx}/cpufreq/scaling_cur_freq") or 0
                if v > cur_khz:
                    cur_khz = v
            ghz = round(cur_khz / 1_000_000.0, 2)
            core_freqs.append((g.label, g.kind, ghz, g.max_ghz))
            if g.kind == "P":
                p_freqs.append(ghz)
            if ghz > peak:
                peak = ghz

        avg_list = p_freqs if p_freqs else [c[2] for c in core_freqs]
        avg_freq = round(sum(avg_list) / len(avg_list), 2) if avg_list else 0.0

        # Use real MSR if cached & readable as root, else encode from live RAPL values
        raw_msr = read_msr_0x610_raw()
        if raw_msr is not None:
            msr_hex = f"0x{raw_msr:016X}"
            self.hw.msr_hex = msr_hex
            self.hw.msr_locked = bool((raw_msr >> 63) & 1)
        elif pl1_w is not None and pl2_w is not None:
            msr_hex = encode_msr_0x610(pl1_w, pl2_w, tau_s or 28.0, clamp=True)
        else:
            msr_hex = "Unavailable"

        return TelemetrySample(
            timestamp=time.time(),
            tdp_w=tdp_w,
            avg_freq_ghz=avg_freq,
            peak_freq_ghz=round(peak, 2),
            load_pct=round(load_pct, 1),
            temp_c=temp_c,
            pl1_w=pl1_w,
            pl2_w=pl2_w,
            tau_s=tau_s,
            no_turbo=no_turbo,
            max_perf_pct=max_perf_pct,
            epp=epp,
            core_freqs=core_freqs,
            msr_hex=msr_hex,
        )
