"""Airline-specific route adapter built on a generic Android bridge.

The adapter opens a configured Android app and waits for the user to complete
login interactively. It never types credentials, reads password fields, saves
page source, or performs payment/order actions.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from appium import webdriver
    from appium.webdriver.common.appiumby import AppiumBy
    from appium.options.android import UiAutomator2Options
except ImportError:  # Direct ADB/accessibility commands do not need Appium.
    webdriver = None
    AppiumBy = None
    UiAutomator2Options = None


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


DEFAULT_PACKAGE = os.environ.get("A11Y_FLIGHT_APP_PACKAGE", "")
DEFAULT_SERVER = os.environ.get("A11Y_FLIGHT_APPIUM_SERVER", "http://127.0.0.1:4723")
KNOWN_ADB = Path(os.environ["A11Y_FLIGHT_ADB"]) if os.environ.get("A11Y_FLIGHT_ADB") else None
QUEUE_DIR = Path(os.environ.get("A11Y_FLIGHT_QUEUE_DIR", Path.cwd() / "queue"))
A11Y_BROADCAST_ACTION = "com.balsdon.talkback.accessibility"
A11Y_ACTION_EXTRA = "ACTION"
A11Y_TAP_ACTION = "ACTION_TAP_AT"
A11Y_SWIPE_ACTION = "ACTION_SWIPE_AT"
A11Y_PARAM_X = "PARAMETER_X"
A11Y_PARAM_Y = "PARAMETER_Y"
A11Y_PARAM_X2 = "PARAMETER_X2"
A11Y_PARAM_Y2 = "PARAMETER_Y2"
A11Y_PARAM_DURATION = "PARAMETER_DURATION"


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
    completed = subprocess.run([adb_executable(), *args], text=True, capture_output=True, encoding="utf-8", errors="replace")
    output = (completed.stdout or "") + (completed.stderr or "")
    if check and completed.returncode != 0:
        raise RuntimeError(output.strip() or f"adb 退出码 {completed.returncode}")
    return output.strip()


def accessibility_service_enabled(udid: str) -> bool:
    """Check the local, user-authorized accessibility bridge without secrets."""
    value = adb("-s", udid, "shell", "settings", "get", "secure", "enabled_accessibility_services", check=False)
    return "com.balsdon.accessibilityDeveloperService" in value


def accessibility_tap(udid: str, x: int, y: int, duration: int = 80) -> str:
    """Dispatch a tap through the installed accessibility bridge."""
    if not accessibility_service_enabled(udid):
        raise RuntimeError("辅助点击服务尚未启用，请在手机的无障碍服务中打开 Accessibility Broadcast Dev。")
    return adb(
        "-s", udid, "shell", "am", "broadcast", "--user", "0",
        "-a", A11Y_BROADCAST_ACTION,
        "-e", A11Y_ACTION_EXTRA, A11Y_TAP_ACTION,
        "--ei", A11Y_PARAM_X, str(x),
        "--ei", A11Y_PARAM_Y, str(y),
        "--ei", A11Y_PARAM_DURATION, str(duration),
    )


def accessibility_swipe(udid: str, x: int, y: int, x2: int, y2: int, duration: int = 450) -> str:
    if not accessibility_service_enabled(udid):
        raise RuntimeError("辅助点击服务尚未启用，请在手机的无障碍服务中打开 Accessibility Broadcast Dev。")
    return adb(
        "-s", udid, "shell", "am", "broadcast", "--user", "0",
        "-a", A11Y_BROADCAST_ACTION,
        "-e", A11Y_ACTION_EXTRA, A11Y_SWIPE_ACTION,
        "--ei", A11Y_PARAM_X, str(x),
        "--ei", A11Y_PARAM_Y, str(y),
        "--ei", A11Y_PARAM_X2, str(x2),
        "--ei", A11Y_PARAM_Y2, str(y2),
        "--ei", A11Y_PARAM_DURATION, str(duration),
    )


def accessibility_ui_source(udid: str) -> str:
    """Read the current accessibility hierarchy through adb."""
    adb("-s", udid, "shell", "uiautomator", "dump", "/sdcard/window.xml", check=False)
    return adb("-s", udid, "shell", "cat", "/sdcard/window.xml", check=False)


def find_visible_text_bounds(udid: str, target: str) -> tuple[int, int, int, int] | None:
    source = accessibility_ui_source(udid)
    try:
        root = ET.fromstring(source)
    except ET.ParseError:
        return None
    for element in root.iter():
        if (element.attrib.get("text") or "").strip() != target:
            continue
        bounds = parse_bounds(element.attrib.get("bounds") or "")
        if bounds and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
            return bounds
    return None


def find_visible_text_contains(udid: str, target: str) -> tuple[str, tuple[int, int, int, int]] | None:
    source = accessibility_ui_source(udid)
    try:
        root = ET.fromstring(source)
    except ET.ParseError:
        return None
    for element in root.iter():
        text = (element.attrib.get("text") or "").strip()
        bounds = parse_bounds(element.attrib.get("bounds") or "")
        if target in text and bounds and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
            return text, bounds
    return None


def devices() -> list[dict[str, str]]:
    rows = []
    for line in adb("devices", "-l").splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        rows.append({"serial": parts[0], "state": parts[1], "details": " ".join(parts[2:])})
    return rows


def ui_flags(driver: webdriver.Remote) -> dict[str, bool]:
    # Inspect only presence of generic labels. Do not print or persist the raw
    # hierarchy because it may contain the user's name, phone, or account data.
    source = driver.page_source
    return {
        "login_visible": bool(re.search(r"登录|登录/注册|会员登录", source)),
        "password_field_visible": bool(re.search(r"密码|password", source, re.I)),
        "otp_field_visible": bool(re.search(r"验证码|动态码|短信", source)),
        "home_visible": bool(re.search(r"首页|机票|航班", source)),
        "flyfly_signal_visible": bool(re.search(r"飞飞乐|666|PLUS|权益兑换", source, re.I)),
        "happy_fly_199_visible": bool(re.search(r"(?<!\d)199(?!\d)", source)),
        "plus_666_visible": bool(re.search(r"666|权益卡|权益航班|PLUS会员专享", source, re.I)),
    }


def open_session(server: str, package: str, udid: str | None) -> webdriver.Remote:
    if not package:
        raise RuntimeError("请通过 --package 或 A11Y_FLIGHT_APP_PACKAGE 指定目标 APP 包名。")
    if webdriver is None or UiAutomator2Options is None:
        raise RuntimeError("当前命令需要 Appium Python 客户端；仅使用无障碍 ADB 命令时无需安装 Appium。")
    options = UiAutomator2Options()
    options.set_capability("platformName", "Android")
    options.set_capability("appium:automationName", "UiAutomator2")
    options.set_capability("appium:deviceName", udid or "Android")
    options.set_capability("appium:appPackage", package)
    options.set_capability("appium:noReset", True)
    options.set_capability("appium:newCommandTimeout", 900)
    if udid:
        options.set_capability("appium:udid", udid)
    return webdriver.Remote(server, options=options)


def choose_device(udid: str | None) -> str:
    available = [item for item in devices() if item["state"] == "device"]
    if udid:
        if not any(item["serial"] == udid for item in available):
            raise RuntimeError(f"没有找到已授权的安卓设备: {udid}")
        return udid
    if not available:
        raise RuntimeError("没有已授权的安卓设备。请打开USB调试并在手机上确认授权弹窗。")
    if len(available) > 1:
        raise RuntimeError("发现多个安卓设备，请使用 --udid 指定目标设备。")
    return available[0]["serial"]


def cmd_device_status(_: argparse.Namespace) -> None:
    connected = devices()
    print(json.dumps({
        "device_count": len(connected),
        "devices": [{"state": item["state"]} for item in connected],
            "app_package": DEFAULT_PACKAGE or "<runtime-package>",
        "note": "设备串号仅在本次运行时使用，不写入输出。",
    }, ensure_ascii=False, indent=2))


def cmd_login(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        flags = ui_flags(driver)
        print(json.dumps({
            "device_configured": bool(udid),
            "package": args.package,
            "status": "APP_OPENED_NEEDS_USER_LOGIN",
            "ui_flags": flags,
            "message": "请在目标 APP 中自行完成登录、短信/验证码和实名确认；脚本不会读取或保存凭证。",
        }, ensure_ascii=False, indent=2))
        if args.wait_login:
            deadline = time.monotonic() + args.timeout
            previous = None
            while time.monotonic() < deadline:
                current = ui_flags(driver)
                marker = (current["login_visible"], current["home_visible"], current["flyfly_signal_visible"])
                if marker != previous:
                    print(json.dumps({"status": "WAITING_FOR_LOGIN", "ui_flags": current}, ensure_ascii=False))
                    previous = marker
                if not current["login_visible"] and current["home_visible"]:
                    print(json.dumps({"status": "USER_LOGIN_APPEARS_COMPLETE", "message": "已检测到登录页消失；下一步仍需人工确认进入飞飞乐/权益页面。"}, ensure_ascii=False))
                    return
                time.sleep(3)
            print(json.dumps({"status": "LOGIN_WAIT_TIMEOUT"}, ensure_ascii=False))
    finally:
        driver.quit()


def safe_ui_text(value: str) -> str:
    if re.search(r"您好|下午好|上午好|晚上好|先生|女士", value):
        return "<redacted-greeting>"
    # 199 is a product price, not a credential; preserve it for the user's
    # 快乐飞 classification while continuing to redact other long numbers.
    value = re.sub(r"(?<!\d)199(?!\d)", "__HAPPY_FLY_199__", value)
    value = re.sub(r"(?<!\d)666(?!\d)", "__PLUS_666__", value)
    value = re.sub(r"\d{3,}", "<redacted-number>", value)
    value = value.replace("__HAPPY_FLY_<redacted-number>__", "快乐飞199")
    value = value.replace("__PLUS_<redacted-number>__", "666权益")
    value = re.sub(r"[\w.+-]+@[\w.-]+", "<redacted-account>", value)
    if len(value) > 24:
        return "<redacted-long-text>"
    return value


def parse_bounds(value: str) -> tuple[int, int, int, int] | None:
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", value.strip())
    if not match:
        return None
    return tuple(int(item) for item in match.groups())


def click_coordinate(driver: webdriver.Remote, x: int, y: int, udid: str | None = None, force_a11y: bool = False) -> str:
    # WebView pages may expose a single non-clickable native WebView node.
    # UiAutomator2's gesture command still reaches the underlying web control.
    if force_a11y and udid:
        accessibility_tap(udid, x, y)
        return "accessibility-broadcast"
    driver.execute_script("mobile: clickGesture", {"x": x, "y": y})
    return "appium-clickGesture"


def cmd_inspect(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        rows = []
        # Parse one snapshot in memory. Re-querying individual elements on a
        # dynamic app page can produce stale element references.
        root = ET.fromstring(driver.page_source)
        for element in root.iter():
            text = (element.attrib.get("text") or "").strip()
            if not text:
                continue
            if element.attrib.get("displayed", "true") == "false":
                continue
            rows.append({
                "text": safe_ui_text(text),
                "resource_id": element.attrib.get("resource-id", ""),
                "class": element.attrib.get("class", ""),
                "clickable": element.attrib.get("clickable") == "true",
                "bounds": element.attrib.get("bounds", ""),
            })
        print(json.dumps({
            "device_configured": bool(udid),
            "package": driver.current_package,
            "activity": driver.current_activity,
            "ui_flags": ui_flags(driver),
            "visible_controls": rows,
        }, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def safe_snapshot(driver: webdriver.Remote) -> dict:
    """Return a small, credential-free state snapshot for manual learning."""
    root = ET.fromstring(driver.page_source)
    controls = []
    for element in root.iter():
        text = (element.attrib.get("text") or "").strip()
        if not text or element.attrib.get("displayed", "true") == "false":
            continue
        controls.append({
            "text": safe_ui_text(text),
            "resource_id": element.attrib.get("resource-id", ""),
            "class": element.attrib.get("class", ""),
            "clickable": element.attrib.get("clickable") == "true",
            "bounds": element.attrib.get("bounds", ""),
        })
    return {
        "activity": driver.current_activity,
        "package": driver.current_package,
        "ui_flags": ui_flags(driver),
        "visible_controls": controls,
    }


def visible_texts(snapshot: dict) -> list[str]:
    return [item["text"] for item in snapshot.get("visible_controls", []) if item.get("text")]


def classify_snapshot(snapshot: dict) -> dict:
    """Classify a sanitized APP page without saving raw hierarchy."""
    texts = visible_texts(snapshot)
    joined = "\n".join(texts)
    has_199 = "快乐飞199" in joined or bool(re.search(r"(?<!\d)199(?!\d)", joined))
    has_666 = bool(re.search(r"666权益|666|权益卡航班|PLUS会员专享|海航PLUS会员专享", joined, re.I))
    availability = []
    for marker in ("余票紧张", "有票", "无票", "售罄", "已售罄"):
        if marker in joined:
            availability.append(marker)
    if "预订" in joined:
        page_status = "DETAIL_PAGE_READY_STOP_BEFORE_BOOKING"
    elif "航班列表" in joined or "海航PLUS会员专享" in joined:
        page_status = "RESULT_OR_LIST_PAGE"
    elif "权益卡适用航班查询" in joined:
        page_status = "ROUTE_QUERY_PAGE"
    else:
        page_status = "UNKNOWN_APP_PAGE"
    return {
        "page_status": page_status,
        "plus_666_visible": has_666,
        "happy_fly_199_visible": has_199,
        "availability_markers": availability,
        "stop_before_booking": "预订" in joined,
        "activity": snapshot.get("activity"),
        "ui_flags": snapshot.get("ui_flags", {}),
        "visible_texts": texts[:80],
    }


def snapshot_fingerprint(snapshot: dict) -> str:
    # Fingerprint only sanitized visible state; never persist raw page source.
    compact = {
        "activity": snapshot["activity"],
        "ui_flags": snapshot["ui_flags"],
        "controls": [
            (item["text"], item["resource_id"], item["bounds"])
            for item in snapshot["visible_controls"]
        ],
    }
    return json.dumps(compact, ensure_ascii=False, sort_keys=True)


def cmd_learn(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    output = Path(args.output) if args.output else (
        Path(__file__).resolve().parents[4]
        / "04.海航飞飞乐"
        / "03.实时核验"
        / f"手动示范轨迹_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        print(json.dumps({
            "status": "LEARNING_STARTED",
            "message": "请在手机上按平时流程操作；采集器只记录脱敏后的页面状态，不读取或保存登录凭证。",
            "output": str(output),
            "timeout_seconds": args.timeout,
        }, ensure_ascii=False, indent=2))
        deadline = time.monotonic() + args.timeout
        previous = None
        with output.open("w", encoding="utf-8") as stream:
            while time.monotonic() < deadline:
                snapshot = safe_snapshot(driver)
                fingerprint = snapshot_fingerprint(snapshot)
                if fingerprint != previous:
                    event = {
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                        "event": "visible_state_changed",
                        "snapshot": snapshot,
                    }
                    stream.write(json.dumps(event, ensure_ascii=False) + "\n")
                    stream.flush()
                    print(json.dumps({
                        "status": "STATE_CHANGED",
                        "activity": snapshot["activity"],
                        "ui_flags": snapshot["ui_flags"],
                        "visible_texts": [item["text"] for item in snapshot["visible_controls"]],
                    }, ensure_ascii=False))
                    previous = fingerprint
                time.sleep(args.interval)
        print(json.dumps({"status": "LEARNING_FINISHED", "output": str(output)}, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def tap_visible_target(driver: webdriver.Remote, text: str, udid: str | None = None, force_a11y: bool = False) -> str:
    xpath = f"//*[@text={json.dumps(text, ensure_ascii=False)}]"
    element = driver.find_element(AppiumBy.XPATH, xpath)
    if force_a11y and udid:
        bounds = parse_bounds(element.get_attribute("bounds") or "")
        if not bounds:
            raise RuntimeError(f"控件没有可用坐标: {text}")
        left, top, right, bottom = bounds
        return click_coordinate(
            driver,
            (left + right) // 2,
            (top + bottom) // 2,
            udid=udid,
            force_a11y=True,
        )
    clickable_parent = driver.find_elements(AppiumBy.XPATH, f"{xpath}/ancestor::*[@clickable='true'][1]")
    if clickable_parent:
        clickable_parent[0].click()
        return "native-clickable-ancestor"
    if element.get_attribute("clickable") == "true":
        element.click()
        return "native-clickable"
    # A WebView-backed label is often represented as a non-clickable TextView.
    # Let Appium try the element click first; some WebView accessibility
    # bridges dispatch this correctly even when clickable=false.
    try:
        element.click()
        return "element-click-fallback"
    except Exception:
        bounds = parse_bounds(element.get_attribute("bounds") or "")
        if not bounds:
            raise RuntimeError(f"控件不可点击且没有可用坐标: {text}")
        left, top, right, bottom = bounds
        return click_coordinate(
            driver,
            (left + right) // 2,
            (top + bottom) // 2,
            udid=udid,
            force_a11y=force_a11y,
        )


def cmd_tap_text(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        click_mode = tap_visible_target(driver, args.text, udid=udid, force_a11y=args.a11y)
        time.sleep(args.wait)
        print(json.dumps({
            "device_configured": bool(udid),
            "tapped": args.text,
            "click_mode": click_mode,
            "package": driver.current_package,
            "activity": driver.current_activity,
            "ui_flags": ui_flags(driver),
        }, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def cmd_route_query(args: argparse.Namespace) -> None:
    """Open the PLUS entitlement route-query page, never the ordinary search."""
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        source = driver.page_source
        if "权益卡适用航班查询" in source:
            click_mode = "already-open"
        else:
            click_mode = tap_visible_target(driver, "查询航线")
            time.sleep(args.wait)
        page_source = driver.page_source
        print(json.dumps({
            "device_configured": bool(udid),
            "status": "PLUS_ROUTE_QUERY_OPEN" if "权益卡适用航班查询" in page_source else "PLUS_ROUTE_QUERY_NOT_CONFIRMED",
            "click_mode": click_mode,
            "package": driver.current_package,
            "activity": driver.current_activity,
            "ui_flags": ui_flags(driver),
        }, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def cmd_tap_coordinate(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        click_mode = click_coordinate(driver, args.x, args.y, udid=udid, force_a11y=args.a11y)
        time.sleep(args.wait)
        print(json.dumps({
            "device_configured": bool(udid),
            "status": "COORDINATE_TAPPED",
            "x": args.x,
            "y": args.y,
            "click_mode": click_mode,
            "package": driver.current_package,
            "activity": driver.current_activity,
            "ui_flags": ui_flags(driver),
        }, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def cmd_a11y_status(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    print(json.dumps({
        "device_configured": bool(udid),
        "service_enabled": accessibility_service_enabled(udid),
        "usage": "优先使用 tap-text；仅在当前屏幕边界已确认后使用 tap-coordinate。",
        "safety": "只做页面导航和查询，不点击预订、不付款。",
    }, ensure_ascii=False, indent=2))


def cmd_a11y_tap(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    accessibility_tap(udid, args.x, args.y, args.duration)
    print(json.dumps({
        "device_configured": bool(udid),
        "status": "ACCESSIBILITY_TAP_SENT",
        "x": args.x,
        "y": args.y,
        "duration": args.duration,
    }, ensure_ascii=False, indent=2))


def cmd_a11y_tap_text(args: argparse.Namespace) -> None:
    udid = choose_device(args.udid)
    bounds = find_visible_text_bounds(udid, args.text)
    if not bounds:
        raise RuntimeError(f"当前屏幕没有找到可见文字: {args.text}")
    left, top, right, bottom = bounds
    x = (left + right) // 2
    y = (top + bottom) // 2
    accessibility_tap(udid, x, y, args.duration)
    time.sleep(args.wait)
    print(json.dumps({
        "device_configured": bool(udid),
        "status": "ACCESSIBILITY_TEXT_TAPPED",
        "text": args.text,
        "x": x,
        "y": y,
        "bounds": f"[{left},{top}][{right},{bottom}]",
    }, ensure_ascii=False, indent=2))


def tap_a11y_text_or_fail(udid: str, text: str, wait: float = 0.6) -> None:
    bounds = find_visible_text_bounds(udid, text)
    if not bounds:
        raise RuntimeError(f"当前屏幕没有找到可见文字: {text}")
    left, top, right, bottom = bounds
    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
    time.sleep(wait)


def select_airport_from_open_picker(driver: webdriver.Remote, udid: str, keyword: str, wait: float = 0.8) -> str:
    """Select a visible airport, falling back to the selector's search box."""
    for _ in range(6):
        visible = find_visible_text_contains(udid, keyword)
        if visible:
            text, bounds = visible
            left, top, right, bottom = bounds
            accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
            time.sleep(wait)
            return text
        time.sleep(0.5)

    edit_fields = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")
    if not edit_fields:
        raise RuntimeError(f"机场选择页没有可用搜索框，无法选择: {keyword}")
    field = edit_fields[0]
    field.click()
    field.clear()
    field.send_keys(keyword)
    time.sleep(wait)
    visible = find_visible_text_contains(udid, keyword)
    if not visible:
        raise RuntimeError(f"机场搜索后没有找到匹配项: {keyword}")
    text, bounds = visible
    left, top, right, bottom = bounds
    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
    time.sleep(wait)
    return text


def current_date_field(udid: str) -> tuple[str, tuple[int, int, int, int]] | None:
    source = accessibility_ui_source(udid)
    try:
        root = ET.fromstring(source)
    except ET.ParseError:
        return None
    for element in root.iter():
        text = (element.attrib.get("text") or "").strip()
        if re.fullmatch(r"\d{4}年\d{1,2}月\d{1,2}日", text):
            bounds = parse_bounds(element.attrib.get("bounds") or "")
            if bounds and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
                return text, bounds
    return None


def choose_date_in_picker(udid: str, target_iso: str, max_swipes: int = 4) -> str:
    target = date.fromisoformat(target_iso)
    for _ in range(max_swipes + 1):
        source = accessibility_ui_source(udid)
        try:
            root = ET.fromstring(source)
        except ET.ParseError as exc:
            raise RuntimeError("无法读取日期选择器页面") from exc
        month_headers: list[tuple[int, int]] = []
        for element in root.iter():
            text = (element.attrib.get("text") or "").strip()
            bounds = parse_bounds(element.attrib.get("bounds") or "")
            if (
                text.isdigit()
                and 1 <= int(text) <= 12
                and element.attrib.get("class") == "android.view.View"
                and bounds
                and bounds[2] > bounds[0]
                and bounds[3] > bounds[1]
                and 600 <= bounds[1] <= 2300
            ):
                month_headers.append((int(text), bounds[1]))
        month_headers = sorted(set(month_headers), key=lambda item: item[1])
        for index, (month, header_top) in enumerate(month_headers):
            if month != target.month:
                continue
            next_top = month_headers[index + 1][1] if index + 1 < len(month_headers) else 2400
            for element in root.iter():
                text = (element.attrib.get("text") or "").strip()
                bounds = parse_bounds(element.attrib.get("bounds") or "")
                if text != str(target.day) or not bounds:
                    continue
                if header_top + 120 < bounds[1] < next_top and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
                    left, top, right, bottom = bounds
                    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
                    time.sleep(0.8)
                    return target_iso
        if month_headers:
            accessibility_swipe(udid, 530, 2200, 530, 800, 450)
            time.sleep(0.8)
        else:
            break
    raise RuntimeError(f"日期选择器在当前窗口内无法定位: {target_iso}")


def cmd_app_query(args: argparse.Namespace) -> None:
    """Use the local accessibility bridge to query one route and stop before booking."""
    if not args.package:
        raise RuntimeError("请通过 --package 或 A11Y_FLIGHT_APP_PACKAGE 指定目标 APP 包名。")
    udid = choose_device(args.udid)
    adb("-s", udid, "shell", "monkey", "-p", args.package, "1", check=False)
    time.sleep(args.wait)
    form_ready = False
    for _ in range(15):
        source = accessibility_ui_source(udid)
        if "选择出发地" in source and "搜索预订" in source:
            form_ready = True
            break
        if "进入PLUS会员专区" in source:
            bounds = find_visible_text_bounds(udid, "进入PLUS会员专区")
            if bounds:
                left, top, right, bottom = bounds
                accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
        elif "海航PLUS权益卡" in source and "查询机票" in source and "查询航线" not in source:
            bounds = find_visible_text_bounds(udid, "海航PLUS权益卡")
            if bounds:
                left, top, right, bottom = bounds
                accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
        elif "查询航线" in source:
            bounds = find_visible_text_bounds(udid, "查询航线")
            if bounds:
                left, top, right, bottom = bounds
                accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
        elif "海航PLUS会员专享" in source or "权益卡适用航班查询" in source:
            adb("-s", udid, "shell", "input", "keyevent", "4", check=False)
        time.sleep(args.wait)
    if not form_ready:
        raise RuntimeError("当前 APP 未进入海航 PLUS 查询页，请确认已登录并打开海航 APP。")

    overlay_source = accessibility_ui_source(udid)
    if "选择日期" in overlay_source or "出发日期" in overlay_source:
        adb("-s", udid, "shell", "input", "keyevent", "4", check=False)
        time.sleep(args.wait)

    def pick_airport(keyword: str, field_x: int) -> str:
        accessibility_tap(udid, field_x, 1723)
        time.sleep(args.wait)
        lookup_terms = [keyword]
        city_alias = re.sub(r"(浦东|虹桥|首都|大兴|宝安|天府|江北|机场)$", "", keyword).strip()
        if city_alias and city_alias not in lookup_terms:
            lookup_terms.append(city_alias)
        for _ in range(args.city_swipes + 1):
            for term in lookup_terms:
                visible = find_visible_text_contains(udid, term)
                if visible:
                    text, bounds = visible
                    left, top, right, bottom = bounds
                    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
                    time.sleep(args.wait)
                    return text
            accessibility_swipe(udid, 530, 2050, 530, 850, 500)
            time.sleep(args.wait)
        raise RuntimeError(f"机场列表滚动后仍未找到: {keyword}（尝试关键词: {'、'.join(lookup_terms)}）")

    origin_selected = pick_airport(args.origin, 276)
    destination_selected = pick_airport(args.destination, 784)
    current = current_date_field(udid)
    if not current:
        raise RuntimeError("PLUS 查询页没有找到日期控件。")
    left, top, right, bottom = current[1]
    accessibility_tap(udid, (left + right) // 2, (top + bottom) // 2)
    time.sleep(args.wait)
    choose_date_in_picker(udid, args.date, max_swipes=args.date_swipes)
    tap_a11y_text_or_fail(udid, "搜索预订", args.wait)
    time.sleep(args.result_wait)
    source = accessibility_ui_source(udid)
    texts = []
    try:
        root = ET.fromstring(source)
        for element in root.iter():
            text = (element.attrib.get("text") or "").strip()
            if text and element.attrib.get("bounds") != "[0,0][0,0]":
                texts.append(safe_ui_text(text))
    except ET.ParseError:
        pass
    joined = "\n".join(texts)
    print(json.dumps({
        "device_configured": bool(udid),
        "status": "LIVE_QUERY_SUBMITTED",
        "requested": {
            "origin": args.origin,
            "destination": args.destination,
            "date": args.date,
        },
        "selected": {
            "origin": origin_selected,
            "destination": destination_selected,
        },
        "result_page": {
            "plus_666_visible": bool(re.search(r"666权益|PLUS会员专享", joined, re.I)),
            "happy_fly_199_visible": "快乐飞199" in joined,
            "availability_markers": [marker for marker in ("余票紧张", "有票", "无票", "售罄", "已售罄") if marker in joined],
            "visible_texts": texts[:80],
        },
        "safety": "已停止在结果页，未点击预订、未付款。",
    }, ensure_ascii=False, indent=2))


def cmd_wait_and_query(args: argparse.Namespace) -> None:
    """Wait for a manually selected H5 route, then submit and classify it."""
    udid = choose_device(args.udid)
    driver = open_session(args.server, args.package, udid)
    try:
        print(json.dumps({
            "status": "WAITING_FOR_ROUTE_SELECTION",
            "origin_contains": args.origin,
            "destination_contains": args.destination,
            "date_label": args.date_label,
            "message": "请在手机上完成城市选择；匹配到目标路线和日期后将自动查询，不会进入预订。",
        }, ensure_ascii=False, indent=2))
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            source = driver.page_source
            if all(token in source for token in (args.origin, args.destination, args.date_label)):
                tap_visible_target(driver, "查询航班")
                time.sleep(args.wait)
                snapshot = safe_snapshot(driver)
                print(json.dumps({
                    "status": "LIVE_QUERY_SUBMITTED",
                    "requested": {
                        "origin": args.origin,
                        "destination": args.destination,
                        "date": args.date_label,
                    },
                    "activity": snapshot["activity"],
                    "ui_flags": snapshot["ui_flags"],
                    "visible_texts": [item["text"] for item in snapshot["visible_controls"]],
                }, ensure_ascii=False, indent=2))
                return
            time.sleep(args.interval)
        print(json.dumps({"status": "WAITING_FOR_ROUTE_TIMEOUT"}, ensure_ascii=False, indent=2))
    finally:
        driver.quit()


def date_label(iso_date: str) -> str:
    day_names = "一二三四五六日"
    value = datetime.fromisoformat(iso_date)
    return f"{value:%m月%d日}周{day_names[value.weekday()]}"


def load_queue(path: str | None) -> dict:
    if path:
        queue_path = Path(path)
    else:
        candidates = sorted(
            list(QUEUE_DIR.glob("route_queue_*.json")) + list(QUEUE_DIR.glob("飞飞乐实时核验队列_*.json")),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise RuntimeError(f"未找到航线核验队列，请先生成 route_queue_*.json。目录: {QUEUE_DIR}")
        queue_path = candidates[0]
    return json.loads(queue_path.read_text(encoding="utf-8"))


def queue_legs(queue: dict, limit: int) -> list[dict]:
    legs = []
    seen = set()
    groups = queue.get("groups", {})
    for group_name in ("full_round_trips", "outbound_666_self_paid_return", "self_paid_outbound_666_return"):
        for item in groups.get(group_name, []):
            if group_name in ("full_round_trips", "outbound_666_self_paid_return"):
                outbound = item.get("outbound") or {}
                legs.append({
                    "group": group_name,
                    "priority": item.get("priority"),
                    "rank": item.get("rank"),
                    "direction": "outbound",
                    "date": item.get("outbound_date"),
                    "date_label": date_label(item.get("outbound_date")),
                    "origin": outbound.get("origin"),
                    "destination": outbound.get("destination"),
                    "flight_no": outbound.get("flight_no"),
                    "departure_time": outbound.get("departure_time"),
                    "arrival_time": outbound.get("arrival_time"),
                    "airline": outbound.get("airline"),
                })
            if group_name in ("full_round_trips", "self_paid_outbound_666_return"):
                inbound = item.get("return") or {}
                legs.append({
                    "group": group_name,
                    "priority": item.get("priority"),
                    "rank": item.get("rank"),
                    "direction": "return",
                    "date": item.get("return_date"),
                    "date_label": date_label(item.get("return_date")),
                    "origin": inbound.get("origin"),
                    "destination": inbound.get("destination"),
                    "flight_no": inbound.get("flight_no"),
                    "departure_time": inbound.get("departure_time"),
                    "arrival_time": inbound.get("arrival_time"),
                    "airline": inbound.get("airline"),
                })
    deduped = []
    for leg in legs:
        key = (leg.get("date"), leg.get("origin"), leg.get("destination"), leg.get("flight_no"))
        if key in seen or not all(key):
            continue
        seen.add(key)
        deduped.append(leg)
        if len(deduped) >= limit:
            break
    return deduped


def leg_matches_current_page(page_source: str, leg: dict) -> bool:
    tokens = [leg.get("origin"), leg.get("destination"), leg.get("date_label")]
    return all(token and token in page_source for token in tokens)


def leg_matches_result_page(page_source: str, leg: dict) -> bool:
    date_text = datetime.fromisoformat(leg["date"]).strftime("%m-%d") if leg.get("date") else ""
    origin = (leg.get("origin") or "").replace("虹桥", "").replace("浦东", "")
    destination = (leg.get("destination") or "").replace("首都", "").replace("大兴", "").replace("宝安", "")
    return all(token and token in page_source for token in (origin, destination, date_text))


def cmd_batch_verify(args: argparse.Namespace) -> None:
    """Read the queue and serially run the safe one-leg APP query workflow."""
    queue = load_queue(args.queue)
    legs = queue_legs(queue, args.limit)
    output = Path(args.output) if args.output else (
        QUEUE_DIR / f"live_verification_{datetime.now():%Y%m%d_%H%M%S}.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    udid = choose_device(args.udid)
    results = []
    query_wait = max(0.6, min(float(args.wait), 1.5))
    for index, leg in enumerate(legs, start=1):
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "app-query",
            "--origin", str(leg["origin"]),
            "--destination", str(leg["destination"]),
            "--date", str(leg["date"]),
            "--server", args.server,
            "--package", args.package,
            "--udid", udid,
            "--wait", str(query_wait),
            "--result-wait", str(max(2.0, query_wait * 2)),
        ]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=75,
            )
        except subprocess.TimeoutExpired as exc:
            result = {
                "leg": leg,
                "live_status": "APP_QUERY_TIMEOUT",
                "reason": "本腿查询超过75秒未完成，不能据此判定无票。",
                "detail": str(exc)[:500],
            }
            results.append(result)
            print(json.dumps({
                "progress": f"{index}/{len(legs)}",
                "date": leg["date"],
                "origin": leg["origin"],
                "destination": leg["destination"],
                "live_status": result["live_status"],
            }, ensure_ascii=False))
            continue
        child_output = (completed.stdout or "").strip()
        if completed.returncode == 0:
            try:
                child_payload = json.loads(child_output)
            except json.JSONDecodeError:
                child_payload = {"status": "LIVE_QUERY_OUTPUT_UNPARSED", "raw_output": child_output[-2000:]}
            result_page = child_payload.get("result_page") or {}
            result = {
                "leg": leg,
                "live_status": "LIVE_RESULT_PAGE_CHECKED",
                "selected": child_payload.get("selected"),
                "result_page": result_page,
                "safety": child_payload.get("safety"),
            }
        else:
            detail = child_output or (completed.stderr or "").strip()
            if "未进入海航 PLUS 查询页" in detail or "页面" in detail and "加载" in detail:
                status = "APP_PAGE_CONTENT_NOT_LOADED"
            else:
                status = "CITY_DATE_AUTOMATION_BLOCKED"
            result = {
                "leg": leg,
                "live_status": status,
                "reason": "本腿自动选择/查询未完成，不能据此判定无票。",
                "detail": detail[-2000:],
            }
        results.append(result)
        if result["live_status"] != "LIVE_RESULT_PAGE_CHECKED":
            # Reset only the official APP process after a failed leg so the
            # next child query can re-enter the PLUS card; do not clear data.
            adb("-s", udid, "shell", "am", "force-stop", args.package, check=False)
            time.sleep(1.0)
        print(json.dumps({
            "progress": f"{index}/{len(legs)}",
            "date": leg["date"],
            "origin": leg["origin"],
            "destination": leg["destination"],
            "live_status": result["live_status"],
            "plus_666_visible": (result.get("result_page") or {}).get("plus_666_visible"),
            "happy_fly_199_visible": (result.get("result_page") or {}).get("happy_fly_199_visible"),
        }, ensure_ascii=False))
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "device_configured": bool(udid),
        "source_queue_range": queue.get("range"),
        "queue_live_status": queue.get("live_status"),
        "requested_limit": args.limit,
        "checked_count": len(results),
        "runtime": "serial_subprocess_app_query",
        "safety": "只查询到结果页，未点击预订、未付款。",
        "results": results,
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "BATCH_APP_QUERY_FINISHED",
        "output": str(output),
        "checked_count": len(results),
        "live_checked_count": sum(1 for item in results if item["live_status"] == "LIVE_RESULT_PAGE_CHECKED"),
        "blocked_count": sum(1 for item in results if item["live_status"] != "LIVE_RESULT_PAGE_CHECKED"),
        "note": "实时结果中的666/199和余票标记以各腿result_page为准。",
    }, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="基于通用 Android 无障碍桥接的航线 APP 适配器")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("device-status", help="列出ADB已授权设备").set_defaults(func=cmd_device_status)
    login = sub.add_parser("login", help="启动目标 APP 并等待用户手动登录")
    login.add_argument("--server", default=DEFAULT_SERVER)
    login.add_argument("--package", default=DEFAULT_PACKAGE)
    login.add_argument("--udid")
    login.add_argument("--wait-login", action="store_true")
    login.add_argument("--timeout", type=int, default=600)
    login.set_defaults(func=cmd_login)
    inspect = sub.add_parser("inspect", help="读取当前APP可见控件标签，不保存原始页面")
    inspect.add_argument("--server", default=DEFAULT_SERVER)
    inspect.add_argument("--package", default=DEFAULT_PACKAGE)
    inspect.add_argument("--udid")
    inspect.set_defaults(func=cmd_inspect)
    learn = sub.add_parser("learn", help="等待用户手动示范并记录脱敏页面状态，不保存原始页面")
    learn.add_argument("--server", default=DEFAULT_SERVER)
    learn.add_argument("--package", default=DEFAULT_PACKAGE)
    learn.add_argument("--udid")
    learn.add_argument("--timeout", type=int, default=300)
    learn.add_argument("--interval", type=float, default=1.0)
    learn.add_argument("--output")
    learn.set_defaults(func=cmd_learn)
    tap = sub.add_parser("tap-text", help="点击指定可见文字，仅用于导航，不执行购买")
    tap.add_argument("--text", required=True)
    tap.add_argument("--server", default=DEFAULT_SERVER)
    tap.add_argument("--package", default=DEFAULT_PACKAGE)
    tap.add_argument("--udid")
    tap.add_argument("--wait", type=float, default=2.0)
    tap.add_argument("--a11y", action="store_true", help="通过已授权的无障碍辅助服务点击WebView坐标")
    tap.set_defaults(func=cmd_tap_text)
    route_query = sub.add_parser("route-query", help="打开PLUS权益卡的查询航线页面，不进入普通机票查询")
    route_query.add_argument("--server", default=DEFAULT_SERVER)
    route_query.add_argument("--package", default=DEFAULT_PACKAGE)
    route_query.add_argument("--udid")
    route_query.add_argument("--wait", type=float, default=4.0)
    route_query.set_defaults(func=cmd_route_query)
    coordinate = sub.add_parser("tap-coordinate", help="点击指定设备坐标，仅用于已验证的导航控件")
    coordinate.add_argument("--x", type=int, required=True)
    coordinate.add_argument("--y", type=int, required=True)
    coordinate.add_argument("--server", default=DEFAULT_SERVER)
    coordinate.add_argument("--package", default=DEFAULT_PACKAGE)
    coordinate.add_argument("--udid")
    coordinate.add_argument("--wait", type=float, default=2.0)
    coordinate.add_argument("--a11y", action="store_true", help="通过已授权的无障碍辅助服务点击坐标")
    coordinate.set_defaults(func=cmd_tap_coordinate)
    a11y_status = sub.add_parser("a11y-status", help="检查无障碍辅助点击服务是否已启用")
    a11y_status.add_argument("--udid")
    a11y_status.set_defaults(func=cmd_a11y_status)
    a11y_tap = sub.add_parser("a11y-tap", help="通过无障碍辅助服务点击屏幕坐标")
    a11y_tap.add_argument("--x", type=int, required=True)
    a11y_tap.add_argument("--y", type=int, required=True)
    a11y_tap.add_argument("--duration", type=int, default=80)
    a11y_tap.add_argument("--udid")
    a11y_tap.set_defaults(func=cmd_a11y_tap)
    a11y_text = sub.add_parser("a11y-tap-text", help="通过无障碍服务按当前可见文字点击")
    a11y_text.add_argument("--text", required=True)
    a11y_text.add_argument("--duration", type=int, default=80)
    a11y_text.add_argument("--wait", type=float, default=1.0)
    a11y_text.add_argument("--udid")
    a11y_text.set_defaults(func=cmd_a11y_tap_text)
    app_query = sub.add_parser("app-query", help="用无障碍辅助服务自动选择城市/日期并查询；停在结果页")
    app_query.add_argument("--origin", required=True, help="出发城市或机场关键词")
    app_query.add_argument("--destination", required=True, help="到达城市或机场关键词")
    app_query.add_argument("--date", required=True, help="出发日期，YYYY-MM-DD")
    app_query.add_argument("--server", default=DEFAULT_SERVER)
    app_query.add_argument("--package", default=DEFAULT_PACKAGE)
    app_query.add_argument("--udid")
    app_query.add_argument("--wait", type=float, default=1.0)
    app_query.add_argument("--result-wait", type=float, default=5.0)
    app_query.add_argument("--city-swipes", type=int, default=24, help="找不到机场时向上滚动次数")
    app_query.add_argument("--date-swipes", type=int, default=4, help="日期选择器向上滚动次数")
    app_query.set_defaults(func=cmd_app_query)
    wait_query = sub.add_parser("wait-and-query", help="等待用户选好目标路线和日期后自动查询")
    wait_query.add_argument("--origin", required=True, help="出发城市或机场关键词")
    wait_query.add_argument("--destination", required=True, help="目的地城市或机场关键词")
    wait_query.add_argument("--date-label", required=True, help="页面上显示的日期文本")
    wait_query.add_argument("--server", default=DEFAULT_SERVER)
    wait_query.add_argument("--package", default=DEFAULT_PACKAGE)
    wait_query.add_argument("--udid")
    wait_query.add_argument("--timeout", type=int, default=300)
    wait_query.add_argument("--interval", type=float, default=1.0)
    wait_query.add_argument("--wait", type=float, default=5.0)
    wait_query.set_defaults(func=cmd_wait_and_query)
    batch = sub.add_parser("batch-verify", help="读取航线核验队列并串行核验；不会进入预订")
    batch.add_argument("--queue", help="候选队列 JSON；未提供时读取 A11Y_FLIGHT_QUEUE_DIR 下的最新队列")
    batch.add_argument("--limit", type=int, default=20)
    batch.add_argument("--output")
    batch.add_argument("--server", default=DEFAULT_SERVER)
    batch.add_argument("--package", default=DEFAULT_PACKAGE)
    batch.add_argument("--udid")
    batch.add_argument("--wait", type=float, default=4.0)
    batch.set_defaults(func=cmd_batch_verify)
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    try:
        args.func(args)
    except RuntimeError as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2)
