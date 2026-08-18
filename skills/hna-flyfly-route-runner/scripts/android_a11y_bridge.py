"""Generic Android accessibility bridge for any user-authorized app.

This module is deliberately app-agnostic. It uses ADB plus the optional
Accessibility Broadcast Dev service and emits sanitized JSON only. Airline
workflow labels belong in a higher-level adapter, not in this bridge.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from android_a11y_core import (  # noqa: E402
    accessibility_service_enabled,
    accessibility_swipe,
    accessibility_tap,
    accessibility_ui_source,
    choose_device,
    devices,
    target_kind,
    find_visible_text_contains,
    parse_bounds,
    safe_ui_text,
    adb,
)


def device_size(udid: str) -> tuple[int, int]:
    output = adb("-s", udid, "shell", "wm", "size", check=False)
    match = re.search(r"(\d+)x(\d+)", output)
    if not match:
        raise RuntimeError("无法读取 Android 屏幕尺寸，不能安全计算手势坐标。")
    return int(match.group(1)), int(match.group(2))


def dump_visible(udid: str) -> list[dict[str, object]]:
    source = accessibility_ui_source(udid)
    try:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(source)
    except ET.ParseError:
        return []
    rows = []
    for element in root.iter():
        text = (element.attrib.get("text") or "").strip()
        if not text or element.attrib.get("displayed", "true") == "false":
            continue
        bounds = element.attrib.get("bounds", "")
        rows.append({
            "text": safe_ui_text(text),
            "class": element.attrib.get("class", ""),
            "resource_id": element.attrib.get("resource-id", ""),
            "clickable": element.attrib.get("clickable") == "true",
            "bounds": bounds,
        })
    return rows[:120]


def cmd_status(_: argparse.Namespace) -> None:
    connected = devices()
    target_counts = {"emulator": 0, "device": 0}
    for item in connected:
        target_counts[target_kind(item["serial"], item.get("details", ""))] += 1
    print(json.dumps({
        "device_count": len(connected),
        "devices": [{"state": item["state"]} for item in connected],
        "target_counts": target_counts,
        "bridge": "adb_accessibility_broadcast",
        "serials_emitted": False,
    }, ensure_ascii=False, indent=2))


def cmd_service(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid, args.target)
    print(json.dumps({
        "device_configured": bool(udid),
        "service_enabled": accessibility_service_enabled(udid),
        "serial_emitted": False,
    }, ensure_ascii=False, indent=2))


def cmd_launch(args: argparse.Namespace) -> None:
    if not args.package:
        raise RuntimeError("请通过 --package 或 A11Y_FLIGHT_APP_PACKAGE 指定目标 APP 包名。")
    udid = choose_device(args.udid, args.target)
    adb("-s", udid, "shell", "monkey", "-p", args.package, "1", check=False)
    time.sleep(args.wait)
    print(json.dumps({
        "status": "APP_LAUNCHED",
        "package": args.package,
        "device_configured": bool(udid),
    }, ensure_ascii=False, indent=2))


def cmd_snapshot(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid, args.target)
    print(json.dumps({
        "status": "ACCESSIBILITY_SNAPSHOT_READ",
        "screen_size": device_size(udid),
        "visible_controls": dump_visible(udid),
        "serial_emitted": False,
    }, ensure_ascii=False, indent=2))


def cmd_tap_text(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid, args.target)
    visible = find_visible_text_contains(udid, args.text)
    if not visible:
        raise RuntimeError(f"当前屏幕没有找到可见文字: {args.text}")
    selected, bounds = visible
    left, top, right, bottom = bounds
    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2, args.duration)
    time.sleep(args.wait)
    print(json.dumps({
        "status": "ACCESSIBILITY_TEXT_TAPPED",
        "matched_text": safe_ui_text(selected),
        "target_text": safe_ui_text(args.text),
        "bounds": f"[{left},{top}][{right},{bottom}]",
        "serial_emitted": False,
    }, ensure_ascii=False, indent=2))


def cmd_tap(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid, args.target)
    width, height = device_size(udid)
    if not 0 <= args.x <= width or not 0 <= args.y <= height:
        raise RuntimeError(f"坐标超出当前屏幕范围 {width}x{height}，已拒绝点击。")
    accessibility_tap(udid, args.x, args.y, args.duration)
    print(json.dumps({
        "status": "ACCESSIBILITY_TAP_SENT",
        "x": args.x,
        "y": args.y,
        "screen_size": [width, height],
        "serial_emitted": False,
    }, ensure_ascii=False, indent=2))


def cmd_swipe(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid, args.target)
    width, height = device_size(udid)
    values = (args.x, args.y, args.x2, args.y2)
    if any(value < 0 for value in values) or args.x > width or args.x2 > width or args.y > height or args.y2 > height:
        raise RuntimeError(f"手势坐标超出当前屏幕范围 {width}x{height}，已拒绝执行。")
    accessibility_swipe(udid, args.x, args.y, args.x2, args.y2, args.duration)
    print(json.dumps({
        "status": "ACCESSIBILITY_SWIPE_SENT",
        "screen_size": [width, height],
        "serial_emitted": False,
    }, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="通用 Android 无障碍桥接，不绑定航司或手机品牌")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="检查 ADB 设备数量，不输出设备串号").set_defaults(func=cmd_status)
    service = sub.add_parser("service", help="检查无障碍辅助服务状态")
    service.add_argument("--udid")
    service.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    service.set_defaults(func=cmd_service)
    launch = sub.add_parser("launch", help="启动任意已安装 Android APP")
    launch.add_argument("--package", default=os.environ.get("A11Y_FLIGHT_APP_PACKAGE", ""))
    launch.add_argument("--udid")
    launch.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    launch.add_argument("--wait", type=float, default=1.5)
    launch.set_defaults(func=cmd_launch)
    snapshot = sub.add_parser("snapshot", help="读取脱敏的可见无障碍控件")
    snapshot.add_argument("--udid")
    snapshot.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    snapshot.set_defaults(func=cmd_snapshot)
    tap_text = sub.add_parser("tap-text", help="按可见文字点击任意 APP 控件")
    tap_text.add_argument("--text", required=True)
    tap_text.add_argument("--udid")
    tap_text.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    tap_text.add_argument("--duration", type=int, default=80)
    tap_text.add_argument("--wait", type=float, default=0.8)
    tap_text.set_defaults(func=cmd_tap_text)
    tap = sub.add_parser("tap", help="在当前屏幕边界内按坐标点击")
    tap.add_argument("--x", type=int, required=True)
    tap.add_argument("--y", type=int, required=True)
    tap.add_argument("--udid")
    tap.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    tap.add_argument("--duration", type=int, default=80)
    tap.set_defaults(func=cmd_tap)
    swipe = sub.add_parser("swipe", help="在当前屏幕边界内执行滑动")
    for name in ("x", "y", "x2", "y2"):
        swipe.add_argument(f"--{name}", type=int, required=True)
    swipe.add_argument("--udid")
    swipe.add_argument("--target", choices=("any", "emulator", "device"), default="any")
    swipe.add_argument("--duration", type=int, default=450)
    swipe.set_defaults(func=cmd_swipe)
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    try:
        args.func(args)
    except RuntimeError as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)
