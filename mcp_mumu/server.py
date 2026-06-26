import json
import logging
import os
import sys
import tempfile
from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from mcp_mumu.mumu_controller import MuMuController

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger("mcp-mumu")

mcp = FastMCP("mcp-mumu", instructions="MCP Server for AI agents to control MuMu Player 12 Android emulator")

_ctrl: Optional[MuMuController] = None


def ctrl() -> MuMuController:
    global _ctrl
    if _ctrl is None:
        _ctrl = MuMuController()
    return _ctrl


def _r(result: Any) -> str:
    if isinstance(result, dict):
        return json.dumps(result, indent=2, ensure_ascii=False, default=str)
    if hasattr(result, "to_dict"):
        return json.dumps(result.to_dict(), indent=2, ensure_ascii=False, default=str)
    if hasattr(result, "stdout"):
        return result.stdout or result.stderr or "OK"
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)


@mcp.tool()
def mumu_list() -> str:
    """List all MuMu Player instances with status, PID, ADB port."""
    return _r(ctrl().list_instances())


@mcp.tool()
def mumu_create(count: int = 1) -> str:
    """Create new MuMu Player VM instance(s)."""
    return _r(ctrl().create(count))


@mcp.tool()
def mumu_clone(vmindex: int = 0, count: int = 1) -> str:
    """Clone an existing MuMu Player instance."""
    return _r(ctrl().clone(vmindex, count))


@mcp.tool()
def mumu_delete(vmindex: int = 0) -> str:
    """Delete a MuMu Player instance."""
    return _r(ctrl().delete(vmindex))


@mcp.tool()
def mumu_start(vmindex: int = 0) -> str:
    """Start/boot a MuMu Player instance."""
    return _r(ctrl().start(vmindex))


@mcp.tool()
def mumu_stop(vmindex: int = 0) -> str:
    """Stop/shutdown a MuMu Player instance."""
    return _r(ctrl().stop(vmindex))


@mcp.tool()
def mumu_reboot(vmindex: int = 0) -> str:
    """Reboot a MuMu Player instance."""
    return _r(ctrl().reboot(vmindex))


@mcp.tool()
def mumu_settings_get(vmindex: Optional[int] = None) -> str:
    """Get all settings for an instance (or global if vmindex is null)."""
    return _r(ctrl().settings_get(vmindex))


@mcp.tool()
def mumu_settings_get_writable(vmindex: Optional[int] = None) -> str:
    """Get all writable settings keys."""
    return _r(ctrl().settings_get_writable(vmindex))


@mcp.tool()
def mumu_settings_set(vmindex: Optional[int], key: str, value: str) -> str:
    """Set a single setting value."""
    return _r(ctrl().settings_set(vmindex, key, value))


@mcp.tool()
def mumu_set_resolution(vmindex: int, width: int, height: int, dpi: int) -> str:
    """Set display resolution (380-4096px, 10-960 DPI)."""
    return _r(ctrl().set_resolution(vmindex, width, height, dpi))


@mcp.tool()
def mumu_set_cpu(vmindex: int, cores: int) -> str:
    """Set CPU cores (1-12)."""
    return _r(ctrl().set_cpu(vmindex, cores))


@mcp.tool()
def mumu_set_ram(vmindex: int, gb: float) -> str:
    """Set RAM in GB (0.75-16)."""
    return _r(ctrl().set_ram(vmindex, gb))


@mcp.tool()
def mumu_set_device(vmindex: int, brand: str = "", model: str = "", miit: str = "") -> str:
    """Set device brand, model, and codename."""
    return _r(ctrl().set_device(vmindex, brand, model, miit))


@mcp.tool()
def mumu_spoof_identity(vmindex: int, imei: str = "", mac: str = "", android_id: str = "") -> str:
    """Spoof IMEI, MAC address, and Android ID. Use 'random' to auto-generate."""
    return _r(ctrl().spoof_identity(vmindex, imei, mac, android_id))


@mcp.tool()
def mumu_set_root(vmindex: int, enabled: bool = True) -> str:
    """Enable or disable root permission."""
    return _r(ctrl().set_root(vmindex, enabled))


@mcp.tool()
def mumu_set_fps(vmindex: int, fps: int = 60) -> str:
    """Set maximum frame rate."""
    return _r(ctrl().set_fps(vmindex, fps))


@mcp.tool()
def mumu_app_install(vmindex: int, apk_path: str) -> str:
    """Install an APK file on the emulator."""
    return _r(ctrl().app_install(vmindex, apk_path))


@mcp.tool()
def mumu_app_uninstall(vmindex: int, package: str) -> str:
    """Uninstall an app from the emulator."""
    return _r(ctrl().app_uninstall(vmindex, package))


@mcp.tool()
def mumu_app_launch(vmindex: int, package: str) -> str:
    """Launch an app on the emulator."""
    return _r(ctrl().app_launch(vmindex, package))


@mcp.tool()
def mumu_app_close(vmindex: int, package: str) -> str:
    """Force close an app on the emulator."""
    return _r(ctrl().app_close(vmindex, package))


@mcp.tool()
def mumu_app_info(vmindex: int, package: str) -> str:
    """Get info about a specific installed app."""
    return _r(ctrl().app_info(vmindex, package))


@mcp.tool()
def mumu_app_list(vmindex: int) -> str:
    """List all installed third-party apps."""
    return _r(ctrl().app_list(vmindex))


@mcp.tool()
def mumu_app_clear_data(vmindex: int, package: str) -> str:
    """Clear all data for an app (reset to fresh install state)."""
    return _r(ctrl().app_clear_data(vmindex, package))


@mcp.tool()
def mumu_tap(vmindex: int, x: int, y: int) -> str:
    """Tap at screen coordinates."""
    return _r(ctrl().tap(vmindex, x, y))


@mcp.tool()
def mumu_swipe(vmindex: int, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300) -> str:
    """Swipe from one point to another."""
    return _r(ctrl().swipe(vmindex, x1, y1, x2, y2, duration_ms))


@mcp.tool()
def mumu_long_press(vmindex: int, x: int, y: int, duration_ms: int = 1500) -> str:
    """Long press at screen coordinates."""
    return _r(ctrl().long_press(vmindex, x, y, duration_ms))


@mcp.tool()
def mumu_text_input(vmindex: int, text: str) -> str:
    """Type text into the focused input field."""
    return _r(ctrl().text_input(vmindex, text))


@mcp.tool()
def mumu_key_event(vmindex: int, keycode: int) -> str:
    """Send a key event by Android keycode (3=home, 4=back, 66=enter, 67=delete, 187=recent)."""
    return _r(ctrl().key_event(vmindex, keycode))


@mcp.tool()
def mumu_press_home(vmindex: int) -> str:
    """Press the Home button."""
    return _r(ctrl().press_home(vmindex))


@mcp.tool()
def mumu_press_back(vmindex: int) -> str:
    """Press the Back button."""
    return _r(ctrl().press_back(vmindex))


@mcp.tool()
def mumu_press_recent(vmindex: int) -> str:
    """Open recent apps / overview."""
    return _r(ctrl().press_recent(vmindex))


@mcp.tool()
def mumu_scroll_down(vmindex: int) -> str:
    """Scroll down on the screen."""
    return _r(ctrl().scroll_down(vmindex))


@mcp.tool()
def mumu_scroll_up(vmindex: int) -> str:
    """Scroll up on the screen."""
    return _r(ctrl().scroll_up(vmindex))


@mcp.tool()
def mumu_rotate(vmindex: int, direction: str = "left") -> str:
    """Rotate screen (left, right, portrait, landscape, reverse_portrait, reverse_landscape)."""
    return _r(ctrl().rotate_screen(vmindex, direction))


@mcp.tool()
def mumu_rotate_reset(vmindex: int) -> str:
    """Reset screen to auto-rotation mode."""
    return _r(ctrl().rotate_reset(vmindex))


@mcp.tool()
def mumu_volume(vmindex: int, action: str = "up") -> str:
    """Control volume (up, down, mute)."""
    return _r(ctrl().volume(vmindex, action))


@mcp.tool()
def mumu_shake(vmindex: int) -> str:
    """Simulate device shake (accelerometer event)."""
    return _r(ctrl().shake(vmindex))


@mcp.tool()
def mumu_screenshot(vmindex: int, output_path: str = "") -> str:
    """Take a screenshot and save to a local file."""
    if not output_path:
        output_path = os.path.join(tempfile.gettempdir(), f"mumu_screenshot_{vmindex}.png")
    return _r(ctrl().screenshot_save(vmindex, output_path))


@mcp.tool()
def mumu_screenshot_base64(vmindex: int) -> str:
    """Take a screenshot and return as base64 string."""
    return _r(ctrl().screenshot_base64(vmindex))


@mcp.tool()
def mumu_screen_size(vmindex: int) -> str:
    """Get screen dimensions and density."""
    return _r(ctrl().screen_size(vmindex))


@mcp.tool()
def mumu_network_info(vmindex: int) -> str:
    """Get network interface and routing information."""
    return _r(ctrl().network_info(vmindex))


@mcp.tool()
def mumu_public_ip(vmindex: int) -> str:
    """Get the public IP address of the emulator."""
    return _r(ctrl().public_ip(vmindex))


@mcp.tool()
def mumu_gps_set(vmindex: int, latitude: float, longitude: float) -> str:
    """Set mock GPS location."""
    return _r(ctrl().gps_set(vmindex, latitude, longitude))


@mcp.tool()
def mumu_airplane_mode(vmindex: int, enabled: bool = True) -> str:
    """Toggle airplane mode."""
    return _r(ctrl().airplane_mode(vmindex, enabled))


@mcp.tool()
def mumu_wifi_toggle(vmindex: int, enabled: bool = True) -> str:
    """Toggle WiFi on/off."""
    return _r(ctrl().wifi_toggle(vmindex, enabled))


@mcp.tool()
def mumu_shell(vmindex: int, command: str, timeout: int = 30) -> str:
    """Execute an ADB shell command on the emulator."""
    return _r(ctrl().shell(vmindex, command, timeout))


@mcp.tool()
def mumu_push(vmindex: int, local_path: str, remote_path: str) -> str:
    """Push a file from host to emulator."""
    return _r(ctrl().push(vmindex, local_path, remote_path))


@mcp.tool()
def mumu_pull(vmindex: int, remote_path: str, local_path: str) -> str:
    """Pull a file from emulator to host."""
    return _r(ctrl().pull(vmindex, remote_path, local_path))


@mcp.tool()
def mumu_logcat(vmindex: int, lines: int = 100, package: str = "", level: str = "") -> str:
    """Capture device logcat."""
    return _r(ctrl().logcat(vmindex, lines, package, level))


@mcp.tool()
def mumu_prop_get(vmindex: int, key: str) -> str:
    """Get an Android system property."""
    return _r(ctrl().prop_get(vmindex, key))


@mcp.tool()
def mumu_prop_set(vmindex: int, key: str, value: str) -> str:
    """Set an Android system property."""
    return _r(ctrl().prop_set(vmindex, key, value))


@mcp.tool()
def mumu_export(vmindex: int, dirpath: str, name: str = "", zip_it: bool = False) -> str:
    """Export a VM instance as .mumudata file."""
    return _r(ctrl().export_vm(vmindex, dirpath, name, zip_it))


@mcp.tool()
def mumu_import(path: str) -> str:
    """Import a .mumudata file as a new VM instance."""
    return _r(ctrl().import_vm(path))


@mcp.tool()
def mumu_boot_ready(vmindex: int = 0, timeout: int = 120) -> str:
    """Start a VM and wait until Android is fully booted."""
    return _r(ctrl().boot_ready(vmindex, timeout))


@mcp.tool()
def mumu_fresh_start_app(vmindex: int, package: str) -> str:
    """Force stop, clear data, then launch an app (fresh start)."""
    return _r(ctrl().fresh_start_app(vmindex, package))


@mcp.tool()
def mumu_batch_install(vmindex: int, apk_paths: list[str]) -> str:
    """Install multiple APK files sequentially."""
    return _r(ctrl().batch_install(vmindex, apk_paths))


@mcp.tool()
def mumu_monkey_test(vmindex: int, package: str, events: int = 1000, throttle: int = 100) -> str:
    """Run Android monkey test (random UI events) on an app."""
    return _r(ctrl().monkey_test(vmindex, package, events, throttle))


@mcp.tool()
def mumu_rename(vmindex: int, name: str) -> str:
    """Rename a MuMu Player instance."""
    return _r(ctrl().rename(vmindex, name))


def main():
    import argparse
    parser = argparse.ArgumentParser(description="mcp-mumu — MuMu Player 12 MCP Server")
    parser.add_argument("--mumu-path", type=str, help="Path to MuMu Player nx_main directory")
    parser.add_argument("--list-tools", action="store_true", help="List all tools and exit")
    args = parser.parse_args()

    if args.mumu_path:
        global _ctrl
        _ctrl = MuMuController(args.mumu_path)

    if args.list_tools:
        tools = mcp._tool_manager._tools
        print(f"\nmcp-mumu v1.0.0 — {len(tools)} tools\n")
        for name in sorted(tools.keys()):
            t = tools[name]
            doc = (t.description or "").split("\n")[0][:70]
            print(f"  {name:35s} {doc}")
        return

    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
