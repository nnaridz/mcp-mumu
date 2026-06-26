import json
import logging
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("mcp-mumu.controller")

MUMU_SEARCH_PATHS = [
    r"C:\Program Files\Netease\MuMuPlayer\nx_main",
    r"C:\Program Files (x86)\Netease\MuMuPlayer\nx_main",
    r"D:\Program Files\Netease\MuMuPlayer\nx_main",
    r"D:\Netease\MuMuPlayer\nx_main",
]


def find_mumu() -> Optional[Path]:
    for p in MUMU_SEARCH_PATHS:
        path = Path(p)
        if path.exists() and (path / "mumu-cli.exe").exists():
            return path
    return None


@dataclass
class MuMuResult:
    success: bool
    stdout: str
    stderr: str
    returncode: int
    command: str
    elapsed_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "elapsed_ms": self.elapsed_ms,
        }


class MuMuController:
    def __init__(self, mumu_path: Optional[str] = None):
        if mumu_path:
            self.base_path = Path(mumu_path)
        else:
            detected = find_mumu()
            if not detected:
                raise FileNotFoundError(
                    "MuMu Player 12 not found. Install or pass --mumu-path."
                )
            self.base_path = detected

        self.cli = self.base_path / "mumu-cli.exe"
        self.adb = self.base_path / "adb.exe"

        if not self.cli.exists():
            raise FileNotFoundError(f"mumu-cli.exe not found in {self.base_path}")

        self._adb_connected: set[int] = set()
        logger.info(f"MuMu Player detected: {self.base_path}")

    def adb_addr(self, vmindex: int = 0) -> str:
        return f"127.0.0.1:{16384 + vmindex * 32}"

    def ensure_adb(self, vmindex: int = 0) -> None:
        if vmindex in self._adb_connected:
            return
        addr = self.adb_addr(vmindex)
        self._exec([str(self.adb), "connect", addr], timeout=10)
        self._adb_connected.add(vmindex)

    def _exec(self, cmd: list[str], timeout: int = 30) -> MuMuResult:
        cmd_str = " ".join(cmd)
        start = time.time()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
            )
            elapsed = int((time.time() - start) * 1000)
            return MuMuResult(
                success=proc.returncode == 0,
                stdout=proc.stdout.strip(),
                stderr=proc.stderr.strip(),
                returncode=proc.returncode,
                command=cmd_str,
                elapsed_ms=elapsed,
            )
        except subprocess.TimeoutExpired:
            elapsed = int((time.time() - start) * 1000)
            return MuMuResult(False, "", f"Timeout after {timeout}s", -1, cmd_str, elapsed)
        except Exception as e:
            elapsed = int((time.time() - start) * 1000)
            return MuMuResult(False, "", str(e), -1, cmd_str, elapsed)

    def _cli(self, *args: str, timeout: int = 30) -> MuMuResult:
        return self._exec([str(self.cli), *args], timeout)

    def _adb_cmd(self, vmindex: int, *args: str, timeout: int = 30) -> MuMuResult:
        self.ensure_adb(vmindex)
        addr = self.adb_addr(vmindex)
        return self._exec([str(self.adb), "-s", addr, *args], timeout)

    def _adb_shell(self, vmindex: int, shell_cmd: str, timeout: int = 30) -> MuMuResult:
        return self._adb_cmd(vmindex, "shell", shell_cmd, timeout=timeout)

    def _cli_json(self, *args: str, timeout: int = 30) -> Any:
        r = self._cli(*args, timeout=timeout)
        if not r.success and not r.stdout:
            return {"error": r.stderr or "Command failed", **r.to_dict()}
        try:
            return json.loads(r.stdout)
        except json.JSONDecodeError:
            return {"raw": r.stdout, **r.to_dict()}

    def list_instances(self) -> Any:
        return self._cli_json("info", "--vmindex", "all")

    def create(self, count: int = 1) -> MuMuResult:
        return self._cli("create", "--number", str(count))

    def clone(self, vmindex: int, count: int = 1) -> MuMuResult:
        return self._cli("clone", "--vmindex", str(vmindex), "--number", str(count))

    def delete(self, vmindex: int) -> MuMuResult:
        return self._cli("delete", "--vmindex", str(vmindex))

    def rename(self, vmindex: int, name: str) -> MuMuResult:
        return self._cli("rename", "--vmindex", str(vmindex), "--name", name)

    def start(self, vmindex: int) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "launch")

    def stop(self, vmindex: int) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "shutdown")

    def reboot(self, vmindex: int) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "restart")

    def export_vm(self, vmindex: int, dirpath: str, name: str = "", zip_it: bool = False) -> MuMuResult:
        args = ["export", "--vmindex", str(vmindex), "--dir", dirpath]
        if name:
            args.extend(["--name", name])
        if zip_it:
            args.append("--zip")
        return self._cli(*args)

    def import_vm(self, path: str) -> MuMuResult:
        return self._cli("import", "--path", path)

    def settings_get(self, vmindex: Optional[int] = None) -> Any:
        args = ["setting"]
        if vmindex is not None:
            args.extend(["--vmindex", str(vmindex)])
        args.append("--all")
        return self._cli_json(*args)

    def settings_get_writable(self, vmindex: Optional[int] = None) -> Any:
        args = ["setting"]
        if vmindex is not None:
            args.extend(["--vmindex", str(vmindex)])
        args.append("--all_writable")
        return self._cli_json(*args)

    def settings_set(self, vmindex: Optional[int], key: str, value: str) -> MuMuResult:
        args = ["setting"]
        if vmindex is not None:
            args.extend(["--vmindex", str(vmindex)])
        args.extend(["--key", key, "--value", value])
        return self._cli(*args)

    def _settings_set_batch(self, vmindex: Optional[int], pairs: dict[str, str]) -> MuMuResult:
        args = ["setting"]
        if vmindex is not None:
            args.extend(["--vmindex", str(vmindex)])
        for k, v in pairs.items():
            args.extend(["--key", k, "--value", v])
        return self._cli(*args)

    def set_resolution(self, vmindex: int, width: int, height: int, dpi: int) -> MuMuResult:
        return self._settings_set_batch(vmindex, {
            "resolution_width.custom": str(float(width)),
            "resolution_height.custom": str(float(height)),
            "resolution_dpi.custom": str(float(dpi)),
        })

    def set_cpu(self, vmindex: int, cores: int) -> MuMuResult:
        return self.settings_set(vmindex, "vm_cpu", str(cores))

    def set_ram(self, vmindex: int, gb: float) -> MuMuResult:
        return self.settings_set(vmindex, "vm_mem", str(float(gb)))

    def set_device(self, vmindex: int, brand: str = "", model: str = "", miit: str = "") -> MuMuResult:
        pairs = {}
        if brand:
            pairs["phone_brand"] = brand
        if model:
            pairs["phone_model"] = model
        if miit:
            pairs["phone_miit"] = miit
        return self._settings_set_batch(vmindex, pairs)

    def set_root(self, vmindex: int, enabled: bool) -> MuMuResult:
        return self.settings_set(vmindex, "root_permission", "true" if enabled else "false")

    def set_fps(self, vmindex: int, fps: int) -> MuMuResult:
        return self.settings_set(vmindex, "max_frame_rate", str(fps))

    def _simulate_set(self, vmindex: int, key: str, value: str) -> MuMuResult:
        args = ["simulation", "--vmindex", str(vmindex), "--simu_key", key, "--simu_value", value]
        return self._cli(*args)

    def spoof_identity(self, vmindex: int, imei: str = "", mac: str = "", android_id: str = "") -> dict[str, MuMuResult]:
        results = {}
        if imei:
            results["imei"] = self._simulate_set(vmindex, "imei", imei)
        if mac:
            results["mac_address"] = self._simulate_set(vmindex, "mac_address", mac)
        if android_id:
            results["android_id"] = self._simulate_set(vmindex, "android_id", android_id)
        return results

    def app_install(self, vmindex: int, apk_path: str) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "app", "install", "--apk", apk_path)

    def app_uninstall(self, vmindex: int, package: str) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "app", "uninstall", "--package", package)

    def app_launch(self, vmindex: int, package: str) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "app", "launch", "--package", package)

    def app_close(self, vmindex: int, package: str) -> MuMuResult:
        return self._cli("control", "--vmindex", str(vmindex), "app", "close", "--package", package)

    def app_info(self, vmindex: int, package: str) -> Any:
        return self._cli_json("control", "--vmindex", str(vmindex), "app", "info", "--package", package)

    def app_list(self, vmindex: int) -> Any:
        return self._cli_json("control", "--vmindex", str(vmindex), "app", "info", "--installed")

    def app_clear_data(self, vmindex: int, package: str) -> MuMuResult:
        return self._adb_shell(vmindex, f"pm clear {package}")

    def tap(self, vmindex: int, x: int, y: int) -> MuMuResult:
        return self._adb_shell(vmindex, f"input tap {x} {y}")

    def swipe(self, vmindex: int, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300) -> MuMuResult:
        return self._adb_shell(vmindex, f"input swipe {x1} {y1} {x2} {y2} {duration_ms}")

    def long_press(self, vmindex: int, x: int, y: int, duration_ms: int = 1500) -> MuMuResult:
        return self._adb_shell(vmindex, f"input swipe {x} {y} {x} {y} {duration_ms}")

    def text_input(self, vmindex: int, text: str) -> MuMuResult:
        escaped = text.replace(" ", "%s").replace("&", "\\&").replace("<", "\\<").replace(">", "\\>")
        return self._cli("adb", "--vmindex", str(vmindex), "--cmd", f"input_text {escaped}")

    def key_event(self, vmindex: int, keycode: int) -> MuMuResult:
        return self._adb_shell(vmindex, f"input keyevent {keycode}")

    def press_home(self, vmindex: int) -> MuMuResult:
        return self.key_event(vmindex, 3)

    def press_back(self, vmindex: int) -> MuMuResult:
        return self.key_event(vmindex, 4)

    def press_recent(self, vmindex: int) -> MuMuResult:
        return self.key_event(vmindex, 187)

    def scroll_down(self, vmindex: int) -> MuMuResult:
        return self._adb_shell(vmindex, "input swipe 500 1500 500 500 300")

    def scroll_up(self, vmindex: int) -> MuMuResult:
        return self._adb_shell(vmindex, "input swipe 500 500 500 1500 300")

    def rotate_screen(self, vmindex: int, rotation: str = "left") -> MuMuResult:
        rot_map = {"left": "1", "right": "3", "portrait": "0", "landscape": "1", "reverse_portrait": "2", "reverse_landscape": "3"}
        r = rot_map.get(rotation, "0")
        self._adb_shell(vmindex, "settings put system accelerometer_rotation 0")
        return self._adb_shell(vmindex, f"settings put system user_rotation {r}")

    def rotate_reset(self, vmindex: int) -> MuMuResult:
        return self._adb_shell(vmindex, "settings put system accelerometer_rotation 1")

    def volume(self, vmindex: int, action: str = "up") -> MuMuResult:
        key_map = {"up": 24, "down": 25, "mute": 164}
        return self.key_event(vmindex, key_map.get(action, 24))

    def shake(self, vmindex: int) -> MuMuResult:
        return self._adb_shell(vmindex, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false")

    def screenshot_save(self, vmindex: int, local_path: str) -> MuMuResult:
        remote = "/sdcard/mcp_mumu_screen.png"
        r = self._adb_shell(vmindex, f"screencap -p {remote}")
        if not r.success:
            return r
        return self._adb_cmd(vmindex, "pull", remote, local_path)

    def screenshot_base64(self, vmindex: int) -> MuMuResult:
        remote = "/sdcard/mcp_mumu_screen.png"
        r = self._adb_shell(vmindex, f"screencap -p {remote}")
        if not r.success:
            return r
        return self._adb_shell(vmindex, f"base64 {remote}")

    def screen_size(self, vmindex: int) -> dict[str, str]:
        size = self._adb_shell(vmindex, "wm size")
        density = self._adb_shell(vmindex, "wm density")
        return {
            "size": size.stdout.replace("Physical size: ", ""),
            "density": density.stdout.replace("Physical density: ", ""),
        }

    def network_info(self, vmindex: int) -> dict[str, str]:
        ip = self._adb_shell(vmindex, "ip addr show wlan0")
        routes = self._adb_shell(vmindex, "ip route")
        return {"interfaces": ip.stdout, "routes": routes.stdout}

    def public_ip(self, vmindex: int) -> MuMuResult:
        return self._adb_shell(vmindex, "curl -s --max-time 5 ifconfig.me")

    def gps_set(self, vmindex: int, latitude: float, longitude: float) -> MuMuResult:
        return self._adb_shell(
            vmindex,
            f"am start-foreground-service -n com.example.mocklocation/.MockLocationService --es lat {latitude} --es lon {longitude}",
        )

    def airplane_mode(self, vmindex: int, enabled: bool) -> MuMuResult:
        val = "1" if enabled else "0"
        self._adb_shell(vmindex, f"settings put global airplane_mode_on {val}")
        return self._adb_shell(
            vmindex,
            f"am broadcast -a android.intent.action.AIRPLANE_MODE --ez state {str(enabled).lower()}",
        )

    def wifi_toggle(self, vmindex: int, enabled: bool) -> MuMuResult:
        val = "enable" if enabled else "disable"
        return self._adb_shell(vmindex, f"svc wifi {val}")

    def shell(self, vmindex: int, command: str, timeout: int = 30) -> MuMuResult:
        self.ensure_adb(vmindex)
        addr = self.adb_addr(vmindex)
        return self._exec([str(self.adb), "-s", addr, "shell", command], timeout=timeout)

    def push(self, vmindex: int, local_path: str, remote_path: str) -> MuMuResult:
        self.ensure_adb(vmindex)
        addr = self.adb_addr(vmindex)
        return self._exec([str(self.adb), "-s", addr, "push", local_path, remote_path])

    def pull(self, vmindex: int, remote_path: str, local_path: str) -> MuMuResult:
        self.ensure_adb(vmindex)
        addr = self.adb_addr(vmindex)
        return self._exec([str(self.adb), "-s", addr, "pull", remote_path, local_path])

    def logcat(self, vmindex: int, lines: int = 100, package: str = "", level: str = "") -> MuMuResult:
        cmd = f"logcat -d -t {lines}"
        if package:
            cmd += f" --pid=$(pidof {package})"
        if level:
            cmd += f" *:{level}"
        return self._adb_shell(vmindex, cmd)

    def prop_get(self, vmindex: int, key: str) -> MuMuResult:
        return self._adb_shell(vmindex, f"getprop {key}")

    def prop_set(self, vmindex: int, key: str, value: str) -> MuMuResult:
        return self._adb_shell(vmindex, f"setprop {key} {value}")

    def boot_ready(self, vmindex: int, timeout: int = 120) -> dict[str, Any]:
        self.start(vmindex)
        self.ensure_adb(vmindex)
        start = time.time()
        while time.time() - start < timeout:
            r = self._adb_shell(vmindex, "getprop sys.boot_completed")
            if r.success and "1" in r.stdout:
                elapsed = int((time.time() - start) * 1000)
                return {"ready": True, "elapsed_ms": elapsed}
            time.sleep(2)
        return {"ready": False, "error": f"Boot not completed within {timeout}s"}

    def fresh_start_app(self, vmindex: int, package: str) -> dict[str, dict[str, Any]]:
        close_r = self.app_close(vmindex, package)
        clear_r = self.app_clear_data(vmindex, package)
        launch_r = self.app_launch(vmindex, package)
        return {"close": close_r.to_dict(), "clear": clear_r.to_dict(), "launch": launch_r.to_dict()}

    def batch_install(self, vmindex: int, apk_paths: list[str]) -> list[dict[str, Any]]:
        results = []
        for apk in apk_paths:
            r = self.app_install(vmindex, apk)
            results.append({"apk": apk, **r.to_dict()})
        return results

    def monkey_test(self, vmindex: int, package: str, events: int = 1000, throttle: int = 100) -> MuMuResult:
        return self._adb_shell(
            vmindex,
            f"monkey -p {package} --throttle {throttle} -v {events}",
            timeout=events * throttle // 1000 + 30,
        )
