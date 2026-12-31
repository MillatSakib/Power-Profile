# TDP Controller

A native **Python (GTK 4 + Libadwaita + Cairo)** desktop utility for Ubuntu Linux to monitor real-time CPU wattage (TDP), frequencies, temperature, and PL1/PL2 ceilings—and switch between power profiles instantaneously (ideal for emergency UPS battery backup when AC power goes out).

## Features

- **Real-time Hardware Telemetry (No Root Needed)**
  - Live package TDP (`W`) from `/sys/class/powercap/intel-rapl:0/energy_uj`
  - Package temperature (`°C`) from `coretemp`
  - Per-core P-Core / E-Core effective clocks (`GHz`) and CPU load (`%`)
  - 60-second smooth dual-axis live chart with dashed `PL1` / `PL2` ceilings
  - Active `PL1`, `PL2`, `τ` (tau), Turbo, and `MSR 0x610` register peek
- **Custom Multi-Profile Manager**
  - Create, edit, duplicate, and delete unlimited profiles
  - Synced sliders + numeric inputs for `PL1`, `PL2` (auto ≥ PL1), `Tau (τ)`
  - Optional `intel_pstate` controls: `max_perf_pct`, `EPP`, and `no_turbo`
  - Estimated impact preview (Max Draw vs Stock, Temp Delta, UPS Backup Gain)
  - Export / Import profiles as JSON
- **Instant UPS / Blackout Controls**
  - One-click **Eco Cut** button (`Ctrl+Alt+E` global GNOME shortcut option)
  - In-app hotkeys: `Ctrl+1` through `Ctrl+4` switch your first four profiles
  - Real `UPower` / battery detection for laptops and USB HID UPS units
  - `tdpctl` CLI for scripts, `apcupsd`, or `NUT` power-loss hooks
- **Safe Kernel Bridge + Boot Restore**
  - Writes through Linux kernel `intel-rapl:0` powercap sysfs (never unsafe `wrmsr` writes that could risk setting MSR `0x610` bit 63 Lock)
  - Reads MSR `0x610` strictly read-only to report exact register hex and lock status
  - Works out of the box via `pkexec` prompt, OR install `tdp-controllerd` once for **~3 ms passwordless switching** and **automatic restore on every reboot and suspend/resume**!

## Usage

Launch the app:
```bash
./run.sh
# or directly:
/usr/bin/python3 main.py
```

CLI:
```bash
tdpctl status
tdpctl list
tdpctl apply outage
tdpctl eco
tdpctl restore
```

## Enable Passwordless Switching & Boot Restore (Recommended)

Click **Install Daemon** inside **Outage Rules** or **BIOS & Log**, or run once in a terminal:
```bash
sudo ./scripts/install_system.sh "$(id -gn)"
```

This installs:
- `/opt/tdp-controller/` runtime
- `/usr/local/bin/tdp-controllerd` & `/usr/local/bin/tdpctl`
- `/etc/systemd/system/tdp-controllerd.service` (auto-restores saved profile on boot)
- `/lib/systemd/system-sleep/tdp-controller` (auto-restores saved profile after suspend/resume)
- Polkit action `/usr/share/polkit-1/actions/io.github.sakib.tdpcontroller.apply.policy`

> **Note about "BIOS updates":** Modifying UEFI/BIOS NVRAM directly requires rebooting. Updating `intel-rapl:0` / MSR `0x610` at OS level applies the exact same CPU hardware power limits immediately without rebooting, and `tdp-controllerd` automatically re-applies your active profile after every boot and wake from sleep.

## Build & Install `.deb` Package

```bash
./scripts/build_deb.sh
sudo apt install ./dist/tdp-controller_1.0.0_all.deb
```

## Tests

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```
