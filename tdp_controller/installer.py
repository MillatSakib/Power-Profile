"""Desktop launcher, GNOME hotkey, and privileged daemon installer helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from tdp_controller import APP_ID, APP_NAME


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def install_desktop_launcher() -> tuple[bool, str]:
    """Install user .desktop entry and ~/.local/bin/tdpctl symlink."""
    root = get_project_root()
    apps_dir = Path.home() / ".local" / "share" / "applications"
    icons_dir = Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps"
    bin_dir = Path.home() / ".local" / "bin"
    apps_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)

    svg_src = root / "assets" / "tdp-controller.svg"
    icon_dst = icons_dir / f"{APP_ID}.svg"
    if svg_src.is_file():
        shutil.copy2(svg_src, icon_dst)

    desktop_path = apps_dir / f"{APP_ID}.desktop"
    desktop_content = (
        "[Desktop Entry]\n"
        f"Name={APP_NAME}\n"
        "Comment=CPU TDP & PL1/PL2 Power Profile Controller\n"
        f"Exec=/usr/bin/python3 {root / 'main.py'}\n"
        f"Icon={icon_dst}\n"
        "Terminal=false\n"
        "Type=Application\n"
        "Categories=System;Utility;HardwareSettings;\n"
        "Keywords=TDP;CPU;Power;UPS;PL1;PL2;RAPL;MSR;\n"
        f"StartupWMClass={APP_ID}\n"
    )
    desktop_path.write_text(desktop_content, encoding="utf-8")
    os.chmod(desktop_path, 0o755)

    cli_src = root / "tdpctl"
    cli_dst = bin_dir / "tdpctl"
    if cli_src.is_file():
        if cli_dst.exists() or cli_dst.is_symlink():
            cli_dst.unlink()
        cli_dst.symlink_to(cli_src)

    return True, str(desktop_path)


def install_gnome_shortcut(binding: str = "<Control><Alt>e") -> tuple[bool, str]:
    """Register global GNOME keyboard shortcut for instant Eco Cut via tdpctl."""
    gsettings = shutil.which("gsettings")
    if not gsettings:
        return False, "gsettings not available on this desktop."

    root = get_project_root()
    cli_path = next(
        (p for p in (Path("/usr/bin/tdpctl"), Path("/usr/local/bin/tdpctl")) if p.exists()),
        root / "tdpctl",
    )
    cmd = f"{cli_path} eco"
    base_schema = "org.gnome.settings-daemon.plugins.media-keys"
    item_path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/tdp-controller-eco/"
    item_schema = f"{base_schema}.custom-keybinding:{item_path}"

    try:
        res = subprocess.run(
            [gsettings, "get", base_schema, "custom-keybindings"],
            capture_output=True,
            text=True,
            check=False,
        )
        raw = res.stdout.strip()
        if raw.startswith("@as"):
            existing: list[str] = []
        else:
            import ast

            try:
                parsed = ast.literal_eval(raw)
                existing = [str(x) for x in parsed] if isinstance(parsed, list) else []
            except (ValueError, SyntaxError):
                existing = []

        if item_path not in existing:
            existing.append(item_path)
            arr_str = "[" + ", ".join(repr(x) for x in existing) + "]"
            subprocess.run(
                [gsettings, "set", base_schema, "custom-keybindings", arr_str],
                check=True,
            )

        subprocess.run([gsettings, "set", item_schema, "name", "TDP Controller Eco Cut"], check=True)
        subprocess.run([gsettings, "set", item_schema, "command", cmd], check=True)
        subprocess.run([gsettings, "set", item_schema, "binding", binding], check=True)
        return True, f"Registered Ctrl+Alt+E → {cmd}"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Failed to register GNOME shortcut: {exc}"


def run_daemon_installer() -> tuple[bool, str]:
    """Run scripts/install_system.sh via pkexec for passwordless switching & boot restore."""
    root = get_project_root()
    script = root / "scripts" / "install_system.sh"
    if not script.is_file():
        return False, f"Installer script not found: {script}"
    pkexec = shutil.which("pkexec")
    if not pkexec:
        return False, "pkexec not found. Run scripts/install_system.sh with sudo in terminal."
    user_group = subprocess.run(
        ["id", "-gn"], capture_output=True, text=True, check=False
    ).stdout.strip() or os.environ.get("USER", "root")
    try:
        res = subprocess.run(
            [pkexec, str(script), user_group],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if res.returncode == 0:
            return True, "tdp-controllerd installed and running! Switching is now instant with boot restore."
        if res.returncode in (126, 127):
            return False, "Installation cancelled or authentication denied."
        msg = (res.stderr or res.stdout or f"Exit code {res.returncode}").strip()
        return False, msg
    except subprocess.TimeoutExpired:
        return False, "Installer timed out."
    except OSError as exc:
        return False, str(exc)
