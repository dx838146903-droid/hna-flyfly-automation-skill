"""App-agnostic ADB and accessibility primitives for Android."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


KNOWN_ADB = Path(os.environ["A11Y_FLIGHT_ADB"]) if os.environ.get("A11Y_FLIGHT_ADB") else None
A11Y_BROADCAST_ACTION = "com.balsdon.talkback.accessibility"


def adb_executable() -> str:
    configured = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    candidates = []
    if configured:
        candidates.append(Path(configured) / "platform-tools" / "adb.exe")
    found = shutil.which("adb")
    if found:
        candidates.append(Path(found))
    if KNOWN_ADB:
        candidates.append(KNOWN_ADB)
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise RuntimeError("未找到 adb，请先配置 Android SDK platform-tools。")


def adb(*args: str, check: bool = True) -> str:
    completed = subprocess.run(
        [adb_executable(), *args],
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    if check and completed.returncode != 0:
        raise RuntimeError(output.strip() or f"adb exit code {completed.returncode}")
    return output.strip()


def devices() -> list[dict[str, str]]:
    rows = []
    for line in adb("devices", "-l").splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2:
            rows.append({"serial": parts[0], "state": parts[1], "details": " ".join(parts[2:])})
    return rows


def target_kind(serial: str, details: str = "") -> str:
    """Classify an ADB target without exposing its serial to output."""
    value = f"{serial} {details}".casefold()
    return "emulator" if serial.casefold().startswith("emulator-") or "emulator" in value else "device"


def choose_device(udid: str | None, target: str = "any") -> str:
    available = [item for item in devices() if item["state"] == "device"]
    if udid:
        selected = next((item for item in available if item["serial"] == udid), None)
        if selected is None:
            raise RuntimeError("指定的 Android 设备未处于已授权状态。")
        if target != "any" and target_kind(selected["serial"], selected.get("details", "")) != target:
            raise RuntimeError(f"指定目标不是要求的 Android target: {target}")
        return udid
    if target != "any":
        available = [item for item in available if target_kind(item["serial"], item.get("details", "")) == target]
    if len(available) == 1:
        return available[0]["serial"]
    if not available:
        raise RuntimeError(f"没有符合 target={target} 的已授权 Android 设备。")
    raise RuntimeError(f"发现多个 target={target}，请使用 --udid 指定目标设备。")


def accessibility_service_enabled(udid: str) -> bool:
    value = adb("-s", udid, "shell", "settings", "get", "secure", "enabled_accessibility_services", check=False)
    return "com.balsdon.accessibilityDeveloperService" in value


def _ensure_service(udid: str) -> None:
    if not accessibility_service_enabled(udid):
        raise RuntimeError("无障碍辅助服务尚未启用，请先在 Android 设置中启用。")


def accessibility_tap(udid: str, x: int, y: int, duration: int = 80) -> str:
    _ensure_service(udid)
    return adb(
        "-s", udid, "shell", "am", "broadcast", "--user", "0",
        "-a", A11Y_BROADCAST_ACTION,
        "-e", "ACTION", "ACTION_TAP_AT",
        "--ei", "PARAMETER_X", str(x),
        "--ei", "PARAMETER_Y", str(y),
        "--ei", "PARAMETER_DURATION", str(duration),
    )


def accessibility_swipe(udid: str, x: int, y: int, x2: int, y2: int, duration: int = 450) -> str:
    _ensure_service(udid)
    return adb(
        "-s", udid, "shell", "am", "broadcast", "--user", "0",
        "-a", A11Y_BROADCAST_ACTION,
        "-e", "ACTION", "ACTION_SWIPE_AT",
        "--ei", "PARAMETER_X", str(x),
        "--ei", "PARAMETER_Y", str(y),
        "--ei", "PARAMETER_X2", str(x2),
        "--ei", "PARAMETER_Y2", str(y2),
        "--ei", "PARAMETER_DURATION", str(duration),
    )


def accessibility_ui_source(udid: str) -> str:
    adb("-s", udid, "shell", "uiautomator", "dump", "/sdcard/window.xml", check=False)
    return adb("-s", udid, "shell", "cat", "/sdcard/window.xml", check=False)


def parse_bounds(value: str) -> tuple[int, int, int, int] | None:
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", value.strip())
    return tuple(int(item) for item in match.groups()) if match else None


def find_visible_text_contains(udid: str, target: str) -> tuple[str, tuple[int, int, int, int]] | None:
    try:
        root = ET.fromstring(accessibility_ui_source(udid))
    except ET.ParseError:
        return None
    for element in root.iter():
        text = (element.attrib.get("text") or "").strip()
        bounds = parse_bounds(element.attrib.get("bounds") or "")
        if target.casefold() in text.casefold() and bounds and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
            return text, bounds
    return None


def safe_ui_text(value: str) -> str:
    if re.search(r"您好|先生|女士|welcome|hello", value, re.I):
        return "<redacted-greeting>"
    value = re.sub(r"1[3-9]\d{9}", "<redacted-phone>", value)
    value = re.sub(r"[\w.+-]+@[\w.-]+", "<redacted-account>", value)
    value = re.sub(r"\d{8,}", "<redacted-number>", value)
    return value[:120]
