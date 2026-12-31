"""Configuration, profile models, validation, and JSON persistence."""

from __future__ import annotations

import copy
import json
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# Hard safety limits enforced everywhere (UI, CLI, helper, daemon)
PL1_MIN_W = 5
PL1_MAX_W = 253
PL2_MIN_W = 5
PL2_MAX_W = 300
TAU_MIN_S = 1
TAU_MAX_S = 128
MAX_PERF_MIN_PCT = 20
MAX_PERF_MAX_PCT = 100
RESTORE_DELAY_MIN_S = 3
RESTORE_DELAY_MAX_S = 60

VALID_COLORS = ("emerald", "amber", "sky", "rose", "slate")
COLOR_HEX = {
    "emerald": "#10b981",
    "amber": "#f59e0b",
    "sky": "#38bdf8",
    "rose": "#f43f5e",
    "slate": "#94a3b8",
}
COLOR_HEX_LIGHT = {
    "emerald": "#059669",
    "amber": "#d97706",
    "sky": "#0284c7",
    "rose": "#e11d48",
    "slate": "#64748b",
}

VALID_EPP = (
    "keep",
    "power",
    "balance_power",
    "balance_performance",
    "performance",
)
EPP_LABELS = {
    "keep": "Keep current",
    "power": "Power",
    "balance_power": "Balance Power",
    "balance_performance": "Balance Perf",
    "performance": "Performance",
}

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "tdp-controller"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.json"


def _clamp_int(val: Any, min_v: int, max_v: int, fallback: int) -> int:
    try:
        n = int(round(float(val)))
    except (TypeError, ValueError):
        return fallback
    return max(min_v, min(max_v, n))


def sanitize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", str(raw).strip())[:48]
    return cleaned or f"prof_{uuid.uuid4().hex[:8]}"


@dataclass
class PowerProfile:
    id: str
    name: str
    desc: str
    pl1: int
    pl2: int
    tau: int
    clamp: bool = True
    disable_turbo: bool = False
    max_perf_pct: int = 100
    epp: str = "keep"
    color: str = "sky"
    outage_default: bool = False

    def normalized(self) -> "PowerProfile":
        pl1 = _clamp_int(self.pl1, PL1_MIN_W, PL1_MAX_W, 65)
        pl2 = _clamp_int(self.pl2, PL2_MIN_W, PL2_MAX_W, pl1)
        if pl2 < pl1:
            pl2 = pl1
        tau = _clamp_int(self.tau, TAU_MIN_S, TAU_MAX_S, 28)
        max_perf = _clamp_int(self.max_perf_pct, MAX_PERF_MIN_PCT, MAX_PERF_MAX_PCT, 100)
        epp = self.epp if self.epp in VALID_EPP else "keep"
        color = self.color if self.color in VALID_COLORS else "sky"
        name = str(self.name).strip()[:28] or "Custom Profile"
        desc = str(self.desc).strip()[:80]
        return PowerProfile(
            id=sanitize_id(self.id),
            name=name,
            desc=desc,
            pl1=pl1,
            pl2=pl2,
            tau=tau,
            clamp=bool(self.clamp),
            disable_turbo=bool(self.disable_turbo),
            max_perf_pct=max_perf,
            epp=epp,
            color=color,
            outage_default=bool(self.outage_default),
        )

    def to_payload(self) -> dict[str, Any]:
        p = self.normalized()
        return {
            "id": p.id,
            "name": p.name,
            "pl1_w": p.pl1,
            "pl2_w": p.pl2,
            "tau_s": p.tau,
            "clamp": p.clamp,
            "disable_turbo": p.disable_turbo,
            "max_perf_pct": p.max_perf_pct,
            "epp": p.epp,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.normalized())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PowerProfile":
        return cls(
            id=str(data.get("id") or f"prof_{uuid.uuid4().hex[:8]}"),
            name=str(data.get("name") or "Custom Profile"),
            desc=str(data.get("desc") or ""),
            pl1=data.get("pl1", 65),
            pl2=data.get("pl2", 115),
            tau=data.get("tau", 28),
            clamp=bool(data.get("clamp", True)),
            disable_turbo=bool(data.get("disable_turbo", False)),
            max_perf_pct=data.get("max_perf_pct", 100),
            epp=str(data.get("epp") or "keep"),
            color=str(data.get("color") or "sky"),
            outage_default=bool(data.get("outage_default", False)),
        ).normalized()


@dataclass
class LogEntry:
    time: str
    profile: str
    pl1: int
    pl2: int
    tau: int
    hex: str
    trigger: str
    latency: str
    status: str = "OK"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LogEntry":
        return cls(
            time=str(data.get("time", "")),
            profile=str(data.get("profile", "")),
            pl1=_clamp_int(data.get("pl1", 65), 0, 500, 65),
            pl2=_clamp_int(data.get("pl2", 65), 0, 500, 65),
            tau=_clamp_int(data.get("tau", 28), 0, 256, 28),
            hex=str(data.get("hex", "—")),
            trigger=str(data.get("trigger", "Manual")),
            latency=str(data.get("latency", "—")),
            status=str(data.get("status", "OK")),
        )


def default_profiles_for_stock(stock_tdp_w: int = 65) -> list[PowerProfile]:
    """Build sensible presets tailored to the detected CPU stock TDP."""
    stock = max(25, min(200, int(stock_tdp_w)))
    if stock <= 70:
        # e.g., Intel Core i5-14400 (65W base, up to ~148W MTP)
        return [
            PowerProfile(
                id="perf",
                name="Performance",
                desc="Full boost ceiling for builds, rendering, and gaming.",
                pl1=95,
                pl2=148,
                tau=56,
                clamp=False,
                disable_turbo=False,
                max_perf_pct=100,
                epp="performance",
                color="rose",
                outage_default=False,
            ),
            PowerProfile(
                id="balanced",
                name="Balanced",
                desc="Stock 65W sustained limit with crisp burst headroom.",
                pl1=65,
                pl2=110,
                tau=28,
                clamp=True,
                disable_turbo=False,
                max_perf_pct=100,
                epp="balance_performance",
                color="sky",
                outage_default=False,
            ),
            PowerProfile(
                id="saver",
                name="Power Saver",
                desc="Cooler, quiet wattage for browsing, office work, and coding.",
                pl1=35,
                pl2=50,
                tau=16,
                clamp=True,
                disable_turbo=False,
                max_perf_pct=85,
                epp="balance_power",
                color="amber",
                outage_default=False,
            ),
            PowerProfile(
                id="outage",
                name="Blackout / UPS",
                desc="Ultra-low emergency cap to maximize UPS battery runtime.",
                pl1=10,
                pl2=15,
                tau=8,
                clamp=True,
                disable_turbo=True,
                max_perf_pct=65,
                epp="power",
                color="emerald",
                outage_default=True,
            ),
        ]
    # Higher TDP CPUs (e.g., 125W K-series)
    return [
        PowerProfile(
            id="perf",
            name="Performance",
            desc="Full boost ceiling for rendering, gaming, and heavy builds.",
            pl1=125,
            pl2=200,
            tau=56,
            clamp=False,
            disable_turbo=False,
            max_perf_pct=100,
            epp="performance",
            color="rose",
            outage_default=False,
        ),
        PowerProfile(
            id="balanced",
            name="Balanced",
            desc="Quiet daily workstation limit with crisp burst headroom.",
            pl1=65,
            pl2=115,
            tau=28,
            clamp=True,
            disable_turbo=False,
            max_perf_pct=100,
            epp="balance_performance",
            color="sky",
            outage_default=False,
        ),
        PowerProfile(
            id="saver",
            name="Power Saver",
            desc="Lower wattage and cooler thermals for browsing and coding.",
            pl1=35,
            pl2=55,
            tau=16,
            clamp=True,
            disable_turbo=False,
            max_perf_pct=85,
            epp="balance_power",
            color="amber",
            outage_default=False,
        ),
        PowerProfile(
            id="outage",
            name="Blackout / UPS",
            desc="Ultra-low emergency cap to maximize UPS backup runtime.",
            pl1=15,
            pl2=25,
            tau=8,
            clamp=True,
            disable_turbo=True,
            max_perf_pct=65,
            epp="power",
            color="emerald",
            outage_default=True,
        ),
    ]


@dataclass
class AppConfig:
    profiles: list[PowerProfile] = field(default_factory=list)
    active_profile_id: str = "balanced"
    selected_profile_id: str = "balanced"
    ac_loss_auto: bool = True
    ac_restore_auto: bool = True
    ac_loss_target_id: str = "outage"
    ac_restore_target_id: str = "balanced"
    restore_delay_sec: int = 10
    theme: str = "dark"
    poll_interval_ms: int = 1000
    logs: list[LogEntry] = field(default_factory=list)
    max_logs: int = 60

    def ensure_integrity(self, stock_tdp_w: int = 65) -> None:
        if not self.profiles:
            self.profiles = default_profiles_for_stock(stock_tdp_w)
        self.profiles = [p.normalized() for p in self.profiles]
        # Ensure unique IDs
        seen: set[str] = set()
        for p in self.profiles:
            base = p.id
            idx = 2
            while p.id in seen:
                p.id = f"{base}_{idx}"
                idx += 1
            seen.add(p.id)
        ids = {p.id for p in self.profiles}
        if self.active_profile_id not in ids:
            self.active_profile_id = self.profiles[0].id
        if self.selected_profile_id not in ids:
            self.selected_profile_id = self.active_profile_id
        if self.ac_loss_target_id not in ids:
            outage = next((p.id for p in self.profiles if p.outage_default), self.profiles[-1].id)
            self.ac_loss_target_id = outage
        if self.ac_restore_target_id not in ids:
            self.ac_restore_target_id = self.profiles[0].id
        self.restore_delay_sec = _clamp_int(
            self.restore_delay_sec, RESTORE_DELAY_MIN_S, RESTORE_DELAY_MAX_S, 10
        )
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        if self.poll_interval_ms not in (500, 1000, 2000):
            self.poll_interval_ms = 1000
        if len(self.logs) > self.max_logs:
            self.logs = self.logs[: self.max_logs]

    def get_profile(self, profile_id: str) -> PowerProfile | None:
        for p in self.profiles:
            if p.id == profile_id:
                return p
        return None

    def find_profile_by_id_or_name(self, key: str) -> PowerProfile | None:
        key_l = key.strip().lower()
        for p in self.profiles:
            if p.id.lower() == key_l:
                return p
        for p in self.profiles:
            if p.name.lower() == key_l:
                return p
        return None

    def get_active(self) -> PowerProfile:
        return self.get_profile(self.active_profile_id) or self.profiles[0]

    def get_outage_profile(self) -> PowerProfile:
        return (
            self.get_profile(self.ac_loss_target_id)
            or next((p for p in self.profiles if p.outage_default), None)
            or min(self.profiles, key=lambda x: x.pl1)
        )

    def get_restore_profile(self) -> PowerProfile:
        return self.get_profile(self.ac_restore_target_id) or self.profiles[0]

    def add_log(self, entry: LogEntry) -> None:
        self.logs.insert(0, entry)
        if len(self.logs) > self.max_logs:
            del self.logs[self.max_logs :]

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "profiles": [p.to_dict() for p in self.profiles],
            "active_profile_id": self.active_profile_id,
            "selected_profile_id": self.selected_profile_id,
            "ac_loss_auto": self.ac_loss_auto,
            "ac_restore_auto": self.ac_restore_auto,
            "ac_loss_target_id": self.ac_loss_target_id,
            "ac_restore_target_id": self.ac_restore_target_id,
            "restore_delay_sec": self.restore_delay_sec,
            "theme": self.theme,
            "poll_interval_ms": self.poll_interval_ms,
            "logs": [e.to_dict() for e in self.logs],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], stock_tdp_w: int = 65) -> "AppConfig":
        profiles = [
            PowerProfile.from_dict(p)
            for p in data.get("profiles", [])
            if isinstance(p, dict)
        ]
        logs = [
            LogEntry.from_dict(e)
            for e in data.get("logs", [])
            if isinstance(e, dict)
        ]
        cfg = cls(
            profiles=profiles,
            active_profile_id=str(data.get("active_profile_id", "balanced")),
            selected_profile_id=str(data.get("selected_profile_id", "balanced")),
            ac_loss_auto=bool(data.get("ac_loss_auto", True)),
            ac_restore_auto=bool(data.get("ac_restore_auto", True)),
            ac_loss_target_id=str(data.get("ac_loss_target_id", "outage")),
            ac_restore_target_id=str(data.get("ac_restore_target_id", "balanced")),
            restore_delay_sec=data.get("restore_delay_sec", 10),
            theme=str(data.get("theme", "dark")),
            poll_interval_ms=int(data.get("poll_interval_ms", 1000))
            if str(data.get("poll_interval_ms", 1000)).isdigit()
            else 1000,
            logs=logs,
        )
        cfg.ensure_integrity(stock_tdp_w=stock_tdp_w)
        return cfg

    def save(self, path: Path = DEFAULT_CONFIG_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: Path = DEFAULT_CONFIG_PATH, stock_tdp_w: int = 65) -> "AppConfig":
        if path.is_file():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return cls.from_dict(raw, stock_tdp_w=stock_tdp_w)
            except (OSError, json.JSONDecodeError, ValueError):
                pass
        cfg = cls(profiles=default_profiles_for_stock(stock_tdp_w))
        cfg.ensure_integrity(stock_tdp_w=stock_tdp_w)
        return cfg

    def export_profiles_json(self) -> str:
        return json.dumps(
            {
                "app": "TDP Controller",
                "version": 1,
                "exportedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "profiles": [p.to_dict() for p in self.profiles],
            },
            indent=2,
        )

    def import_profiles_json(self, raw_json: str) -> int:
        data = json.loads(raw_json)
        items = data.get("profiles") if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            raise ValueError("JSON must contain a non-empty 'profiles' list.")
        imported: list[PowerProfile] = []
        for item in items:
            if isinstance(item, dict):
                imported.append(PowerProfile.from_dict(item))
        if not imported:
            raise ValueError("No valid profiles found in JSON.")
        self.profiles = imported
        self.ensure_integrity()
        return len(imported)

    def match_profile_by_limits(self, pl1_w: int | None, pl2_w: int | None) -> PowerProfile | None:
        if pl1_w is None:
            return None
        for p in self.profiles:
            if abs(p.pl1 - pl1_w) <= 1 and (pl2_w is None or abs(p.pl2 - pl2_w) <= 1):
                return p
        return None
