"""Unit tests for TDP Controller core logic (config, MSR encoding, validation, telemetry)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tdp_controller.config import (
    AppConfig,
    LogEntry,
    PL1_MAX_W,
    PL1_MIN_W,
    PowerProfile,
    default_profiles_for_stock,
)
from tdp_controller.daemon import validate_apply_payload
from tdp_controller.hardware import (
    TelemetryReader,
    decode_msr_0x610,
    discover_hardware,
    encode_msr_0x610,
    short_cpu_name,
)


class TestConfigAndProfiles(unittest.TestCase):
    def test_profile_normalization_clamps_bounds(self) -> None:
        p = PowerProfile(
            id="bad id!",
            name="Test",
            desc="desc",
            pl1=1,
            pl2=500,
            tau=999,
            max_perf_pct=5,
            epp="invalid_epp",
            color="purple",
        ).normalized()
        self.assertEqual(p.pl1, PL1_MIN_W)
        self.assertEqual(p.pl2, 300)
        self.assertEqual(p.tau, 128)
        self.assertEqual(p.max_perf_pct, 20)
        self.assertEqual(p.epp, "keep")
        self.assertEqual(p.color, "sky")
        self.assertNotIn(" ", p.id)

    def test_pl2_raised_to_pl1(self) -> None:
        p = PowerProfile(id="t", name="T", desc="", pl1=95, pl2=40, tau=28).normalized()
        self.assertEqual(p.pl1, 95)
        self.assertEqual(p.pl2, 95)

    def test_save_load_export_import_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            cfg = AppConfig(profiles=default_profiles_for_stock(65))
            cfg.ensure_integrity(65)
            cfg.add_log(
                LogEntry(
                    time="20:00:00",
                    profile="Balanced",
                    pl1=65,
                    pl2=110,
                    tau=28,
                    hex=encode_msr_0x610(65, 110, 28),
                    trigger="Test",
                    latency="2.4 ms",
                )
            )
            cfg.save(path)

            loaded = AppConfig.load(path, stock_tdp_w=65)
            self.assertEqual(len(loaded.profiles), 4)
            self.assertEqual(len(loaded.logs), 1)
            self.assertEqual(loaded.get_outage_profile().id, "outage")

            exported = loaded.export_profiles_json()
            other = AppConfig()
            count = other.import_profiles_json(exported)
            self.assertEqual(count, 4)
            self.assertEqual(other.find_profile_by_id_or_name("Blackout / UPS").pl1, 10)

    def test_match_profile_by_limits(self) -> None:
        cfg = AppConfig(profiles=default_profiles_for_stock(65))
        cfg.ensure_integrity(65)
        m = cfg.match_profile_by_limits(10, 15)
        self.assertIsNotNone(m)
        self.assertEqual(m.id, "outage")


class TestMsrAndValidation(unittest.TestCase):
    def test_msr_encode_decode_roundtrip_unlocked(self) -> None:
        hex_str = encode_msr_0x610(pl1_w=65, pl2_w=110, tau_s=28, clamp=True)
        raw = int(hex_str, 16)
        dec = decode_msr_0x610(raw)
        self.assertFalse(dec["locked"])
        self.assertTrue(dec["pl1_enabled"])
        self.assertTrue(dec["pl2_enabled"])
        self.assertTrue(dec["pl1_clamp"])
        self.assertAlmostEqual(dec["pl1_w"], 65.0, delta=0.25)
        self.assertAlmostEqual(dec["pl2_w"], 110.0, delta=0.25)
        self.assertAlmostEqual(dec["tau_s"], 28.0, delta=0.5)

    def test_validate_apply_payload_rejects_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            validate_apply_payload({"pl1_w": 1, "pl2_w": 50, "tau_s": 28})
        with self.assertRaises(ValueError):
            validate_apply_payload({"pl1_w": PL1_MAX_W + 10, "pl2_w": 300, "tau_s": 28})
        with self.assertRaises(ValueError):
            validate_apply_payload({"pl1_w": 65, "pl2_w": 100, "tau_s": 28, "epp": "rm -rf /"})

    def test_validate_apply_payload_valid(self) -> None:
        out = validate_apply_payload(
            {
                "id": "outage",
                "name": "Blackout / UPS",
                "pl1_w": 10,
                "pl2_w": 15,
                "tau_s": 8,
                "disable_turbo": True,
                "max_perf_pct": 65,
                "epp": "power",
            }
        )
        self.assertEqual(out["pl1_w"], 10)
        self.assertEqual(out["pl2_w"], 15)
        self.assertEqual(out["epp"], "power")
        self.assertTrue(out["disable_turbo"])

    def test_short_cpu_name(self) -> None:
        self.assertEqual(short_cpu_name("Intel(R) Core(TM) i5-14400"), "Core i5-14400")
        self.assertEqual(short_cpu_name("13th Gen Intel(R) Core(TM) i7-13700K"), "Core i7-13700K")


class TestLiveHardwareRead(unittest.TestCase):
    def test_discover_and_sample_read_only(self) -> None:
        hw = discover_hardware()
        self.assertGreater(hw.physical_cores, 0)
        self.assertGreater(len(hw.core_groups), 0)
        reader = TelemetryReader(hw)
        s = reader.sample()
        self.assertEqual(len(s.core_freqs), len(hw.core_groups))
        self.assertTrue(s.msr_hex.startswith("0x") or s.msr_hex == "Unavailable")


if __name__ == "__main__":
    unittest.main()
