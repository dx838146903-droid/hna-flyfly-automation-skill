"""Sanitize a JSON queue or result report before cross-Agent handoff."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


SENSITIVE_KEY = re.compile(
    r"(?:password|passwd|otp|验证码|token|cookie|authorization|secret|密码|"
    r"phone|手机号|身份证|证件号|passport|护照|visa|签证|order|订单|account|"
    r"账号|device|设备|udid|serial|串号|raw|原始|screenshot|截图|hierarchy|层级)",
    re.IGNORECASE,
)
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
LONG_NUMBER = re.compile(r"(?<!\d)\d{8,}(?!\d)")


def scrub_text(value: str) -> str:
    value = EMAIL.sub("[REDACTED_EMAIL]", value)
    value = PHONE.sub("[REDACTED_PHONE]", value)
    return LONG_NUMBER.sub("[REDACTED_NUMBER]", value)


def scrub(value: Any, key: str = "") -> Any:
    if SENSITIVE_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(item_key): scrub(item_value, str(item_key)) for item_key, item_value in value.items()}
    if isinstance(value, list):
        return [scrub(item, key) for item in value]
    if isinstance(value, str):
        return scrub_text(value)
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Sanitize a JSON queue or result report")
    parser.add_argument("--input", help="Input JSON; defaults to stdin")
    parser.add_argument("--output", help="Output JSON; defaults to stdout")
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    payload = scrub(json.loads(raw))
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
