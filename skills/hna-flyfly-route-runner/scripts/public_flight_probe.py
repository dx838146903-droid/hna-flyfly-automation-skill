"""Drive a safe live-verification session for FlyFly candidates.

This bridge deliberately does not accept or store passwords, OTPs, cookies, or
payment data. It opens a temporary agent-browser session, lets the user log in
interactively, and can fill the public HNA flight-search form. The public web
form is ordinary-fare search; PLUS/666 availability is reported only when the
page itself exposes an explicit product signal.

The same queue format is intended to be reused by an Android/Appium adapter
when a device or emulator with the HNA app is connected.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


MATCHER_PATH = Path(__file__).with_name("route_matcher.py")
QUEUE_DIR = Path(os.environ.get("A11Y_FLIGHT_QUEUE_DIR", Path.cwd() / "queue"))
HNA_HOME = "https://www.hnair.com/"
HNA_LOGIN = "https://new.hnair.com/hainanair/ibe/common/login.do"
SESSION = os.environ.get("A11Y_FLIGHT_BROWSER_SESSION", "flight-live")


def load_matcher():
    spec = importlib.util.spec_from_file_location("flyfly_matcher", MATCHER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载匹配器: {MATCHER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def agent_command() -> list[str]:
    path = shutil.which("agent-browser")
    if path is None:
        raise RuntimeError("未找到 agent-browser，请先安装浏览器自动化运行时。")
    if path.lower().endswith(".ps1"):
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if pwsh is None:
            raise RuntimeError("找到了 agent-browser.ps1，但没有可用的 PowerShell。")
        return [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path]
    return [path]


def browser(*args: str, check: bool = True) -> str:
    command = agent_command() + ["--session", SESSION, *args]
    completed = subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace")
    output = (completed.stdout or "") + (completed.stderr or "")
    if check and completed.returncode != 0:
        raise RuntimeError(output.strip() or f"agent-browser 退出码 {completed.returncode}")
    return output.strip()


def grouped_queue(start: date, end: date, limit: int, bases: tuple[str, ...], matcher=None) -> dict[str, Any]:
    matcher = matcher or load_matcher()
    result = matcher.match(start, end, bases)
    groups = {}
    for key in ("full_round_trips", "outbound_666_self_paid_return", "self_paid_outbound_666_return"):
        groups[key] = [
            item
            for item in matcher.grouped_for_display(result[key])[:limit]
        ]
    return {
        "generated_at": result["generated_at"],
        "range": result["range"],
        "source": "local_route_matcher",
        "live_status": "NOT_QUERIED",
        "note": "本队列只含航线规则候选；PLUS/666库存必须在登录后的官方页面或APP中核验。",
        "groups": groups,
    }


def cmd_prepare(args: argparse.Namespace) -> None:
    matcher = load_matcher()
    if args.route_dir:
        matcher.ROUTE_DIR = Path(args.route_dir)
    if args.visited_file:
        matcher.DESTINATIONS_PATH = Path(args.visited_file)
    queue = grouped_queue(
        date.fromisoformat(args.start),
        date.fromisoformat(args.end),
        args.limit,
        tuple(args.bases),
        matcher,
    )
    text = json.dumps(queue, ensure_ascii=False, indent=2)
    if args.output:
        output = Path(args.output).resolve()
    else:
        QUEUE_DIR.mkdir(parents=True, exist_ok=True)
        output = QUEUE_DIR / f"route_queue_{args.start}_{args.end}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text + "\n", encoding="utf-8")
    print(f"已生成无凭证核验队列: {output}")
    print(f"完整往返 {len(queue['groups']['full_round_trips'])} 条，单程组合各取前 {args.limit} 条。")


def cmd_open(_: argparse.Namespace) -> None:
    print(browser("--headed", "open", HNA_HOME))
    print("浏览器已打开。请在浏览器页面中自行登录；不要把密码、验证码或Cookie发送给脚本。")


def cmd_login(_: argparse.Namespace) -> None:
    print(browser("--headed", "open", HNA_LOGIN))
    print("登录页已打开。请在浏览器页面中完成登录和短信/验证码确认，然后再运行 status。")


def cmd_status(_: argparse.Namespace) -> None:
    url = browser("get", "url")
    body = browser("get", "text", "body")
    login_page = "/login.do" in url or "会员密码登录" in body
    logged_out_header = "登录注册" in body and "退出" not in body
    print(json.dumps({
        "session": SESSION,
        "url": url,
        "login_required": login_page or logged_out_header,
        "message": "请在浏览器中完成登录" if login_page or logged_out_header else "页面未显示登录拦截；仍需确认是否已进入PLUS专区",
    }, ensure_ascii=False, indent=2))


def cmd_device_status(_: argparse.Namespace) -> None:
    adb = shutil.which("adb")
    appium = shutil.which("appium")
    devices: list[str] = []
    if adb:
        completed = subprocess.run([adb, "devices"], text=True, capture_output=True, encoding="utf-8", errors="replace")
        devices = [line.strip() for line in completed.stdout.splitlines()[1:] if line.strip()]
    print(json.dumps({
        "adb": adb or "NOT_FOUND",
        "appium": appium or "NOT_FOUND",
        "devices": devices,
        "app_adapter_ready": bool(adb and appium and devices),
        "message": "可继续开发安卓APP适配器" if adb and appium and devices else "当前没有可用的安卓设备桥接，先使用网页会话或手动APP核验",
    }, ensure_ascii=False, indent=2))


def cmd_search_web(args: argparse.Namespace) -> None:
    """Fill the public ordinary-fare search form; never claims PLUS stock."""
    print(browser("--headed", "open", HNA_HOME))
    browser("fill", "#from_city1", args.origin)
    browser("press", "Enter")
    browser("fill", "#to_city1", args.destination)
    browser("press", "Enter")
    browser("wait", "1500")
    selection = browser(
        "eval",
        "JSON.stringify({from:document.querySelector('#from_city1')?.dataset.sel,to:document.querySelector('#to_city1')?.dataset.sel})",
    )
    try:
        selection_data = json.loads(selection)
        if isinstance(selection_data, str):
            selection_data = json.loads(selection_data)
    except json.JSONDecodeError:
        selection_data = {}
    if selection_data.get("from") != "1" or selection_data.get("to") != "1":
        result = {
            "source": "hna_public_web",
            "origin": args.origin,
            "destination": args.destination,
            "date": args.date,
            "return_date": args.return_date,
            "live_status": "WEB_CITY_SELECTION_NOT_CONFIRMED",
            "note": "官网城市联想没有完成选中，未提交查询；PLUS/666仍需APP或专属权益页面核验。",
        }
        if args.output:
            Path(args.output).resolve().write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    browser("find", "text", "往返", "click", "--exact")
    browser("fill", "#flightBeginDate1", args.date)
    if args.return_date:
        browser("fill", "#flightEndDate1", args.return_date)
    browser("press", "Escape")
    # The site's datepicker can cover the visual button; invoke the same DOM
    # click handler after the fields are filled.
    browser("eval", "document.querySelector('#ticket-1 .btn-search')?.click(); 'submitted'")
    browser("wait", "--load", "networkidle")
    url = browser("get", "url")
    body = browser("get", "text", "body")
    signal_words = [word for word in ("PLUS", "666", "随心飞", "权益兑换") if word in body]
    submitted = url.rstrip("#/") != HNA_HOME.rstrip("#/")
    result = {
        "source": "hna_public_web",
        "origin": args.origin,
        "destination": args.destination,
        "date": args.date,
        "return_date": args.return_date,
        "url": url,
        "plus_signal": signal_words,
        "live_status": "PLUS_SIGNAL_VISIBLE" if signal_words else ("ORDINARY_WEB_RESULT" if submitted else "WEB_FORM_NOT_SUBMITTED"),
        "note": "官网普通机票查询结果不能证明666/PLUS实时余票；请以APP或专属权益页面为准。",
    }
    if args.output:
        Path(args.output).resolve().write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="飞飞乐登录后实时核验桥接")
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare", help="生成无凭证候选核验队列")
    prepare.add_argument("--start", required=True, help="Range start, YYYY-MM-DD")
    prepare.add_argument("--end", required=True, help="Range end, YYYY-MM-DD")
    prepare.add_argument("--limit", type=int, default=20)
    prepare.add_argument("--base", action="append", dest="bases", required=True, help="Repeatable departure/base city")
    prepare.add_argument("--route-dir", help="Directory containing route workbooks")
    prepare.add_argument("--visited-file", help="Optional JSON file with visited destinations")
    prepare.add_argument("--output")
    prepare.set_defaults(func=cmd_prepare)

    sub.add_parser("open", help="打开海航官网的有头浏览器会话").set_defaults(func=cmd_open)
    sub.add_parser("login", help="打开海航会员登录页，登录由用户手动完成").set_defaults(func=cmd_login)
    sub.add_parser("status", help="检查当前浏览器页面是否仍要求登录").set_defaults(func=cmd_status)
    sub.add_parser("device-status", help="检查安卓/APP自动化桥接是否就绪").set_defaults(func=cmd_device_status)

    search = sub.add_parser("search-web", help="自动填写官网普通机票查询，不代表PLUS库存")
    search.add_argument("--origin", required=True)
    search.add_argument("--destination", required=True)
    search.add_argument("--date", required=True)
    search.add_argument("--return-date")
    search.add_argument("--output")
    search.set_defaults(func=cmd_search_web)
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    args.func(args)
