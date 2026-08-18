"""Match FlyFly 666 routes across the travel memory and route workbooks.

The matcher produces three types of opportunities:
1. Full Thursday-evening/Sunday-evening 666 round trips.
2. 666 outbound legs with a self-paid return.
3. 666 return legs with a self-paid outbound.

It is deliberately a read-only planner. It never logs in, stores credentials,
queries payment state, or places an order.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass, asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable

from openpyxl import load_workbook


ROUTE_DIR = Path(os.environ.get("A11Y_FLIGHT_ROUTE_DIR", Path.cwd() / "routes"))
DESTINATIONS_PATH = Path(os.environ["A11Y_FLIGHT_VISITED_FILE"]) if os.environ.get("A11Y_FLIGHT_VISITED_FILE") else None

VISITED = "已访问"
UNKNOWN_CITY = "未知城市"
PRODUCT_666 = "666"
BASES: tuple[str, ...] = ()
HOME_CITIES: tuple[str, ...] = ()
DEFAULT_BLOCKED_WINDOWS = (
    ("07-01", "08-31", "summer"),
    ("05-01", "05-07", "may_day"),
    ("10-01", "10-07", "national_day"),
)


@dataclass(frozen=True)
class Route:
    source: str
    airline: str
    flight_no: str
    origin: str
    destination: str
    departure_time: str
    arrival_time: str
    operating_days: str
    product: str
    note: str


def text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def normalize_city(value: Any) -> str:
    city = text(value)
    for suffix in ("国际机场", "国际", "机场", "首都", "大兴", "虹桥", "浦东", "特别行政区", "自治州", "地区", "盟", "市"):
        city = city.replace(suffix, "")
    return city.strip()


def minutes(value: Any) -> int | None:
    match = re.search(r"(\d{1,2}):(\d{2})", text(value))
    if not match:
        match = re.search(r"(\d{1,2})(\d{2})$", text(value))
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))


def has_666(route: Route) -> bool:
    return PRODUCT_666 in set(route.product.replace("、", " ").split())


def is_666_time(route: Route) -> bool:
    if not has_666(route):
        return False
    departure = minutes(route.departure_time)
    return departure is not None and (departure >= 20 * 60 or departure < 8 * 60)


def is_outbound_666(route: Route) -> bool:
    return is_666_time(route) and (minutes(route.departure_time) or -1) >= 20 * 60


def is_return_666(route: Route) -> bool:
    return is_666_time(route)


def date_windows(note: str, year: int) -> tuple[date | None, date | None]:
    starts: list[date] = []
    ends: list[date] = []
    for month, day in re.findall(r"(\d{1,2})\.(\d{1,2})\s*(?:始|起)", note):
        starts.append(date(year, int(month), int(day)))
    for month, day in re.findall(r"(\d{1,2})\.(\d{1,2})\s*(?:止|前)", note):
        ends.append(date(year, int(month), int(day)))
    for month, day, end_month, end_day in re.findall(
        r"(\d{1,2})\.(\d{1,2})\s*[~至-]\s*(\d{1,2})\.(\d{1,2})", note
    ):
        starts.append(date(year, int(month), int(day)))
        ends.append(date(year, int(end_month), int(end_day)))
    return (max(starts) if starts else None, min(ends) if ends else None)


def date_allowed(route: Route, travel_date: date) -> bool:
    if has_666(route):
        for start_text, end_text, _ in blocked_windows():
            start_month, start_day = (int(part) for part in start_text.split("-"))
            end_month, end_day = (int(part) for part in end_text.split("-"))
            if date(travel_date.year, start_month, start_day) <= travel_date <= date(travel_date.year, end_month, end_day):
                return False
    start, end = date_windows(route.note, travel_date.year)
    return (start is None or travel_date >= start) and (end is None or travel_date <= end)


def blocked_windows() -> tuple[tuple[str, str, str], ...]:
    """Return configurable MM-DD blackout windows for the fare product."""
    raw = os.environ.get("A11Y_FLIGHT_BLOCKED_WINDOWS")
    if not raw:
        return DEFAULT_BLOCKED_WINDOWS
    try:
        values = json.loads(raw)
    except json.JSONDecodeError:
        return DEFAULT_BLOCKED_WINDOWS
    parsed = []
    for item in values if isinstance(values, list) else []:
        if not isinstance(item, dict):
            continue
        start = text(item.get("start"))
        end = text(item.get("end"))
        label = text(item.get("label")) or "configured"
        if re.fullmatch(r"\d{2}-\d{2}", start) and re.fullmatch(r"\d{2}-\d{2}", end):
            parsed.append((start, end, label))
    return tuple(parsed) or DEFAULT_BLOCKED_WINDOWS


def source_workbooks() -> list[Path]:
    return sorted(ROUTE_DIR.glob("*.xlsx"), key=lambda path: path.stat().st_mtime, reverse=True)


def header_index(headers: list[str]) -> dict[str, int]:
    aliases = {
        "airline": ("航司", "航空公司"),
        "flight_no": ("航班号", "航班"),
        "origin": ("出发城市", "出发", "起飞城市"),
        "destination": ("到达城市", "到达", "目的地", "降落城市"),
        "departure_time": ("起飞时间", "起飞", "起飞时刻"),
        "arrival_time": ("到达时间", "降落", "降落时间"),
        "operating_days": ("班期", "班期/日期", "运行日"),
        "product": ("产品", "适用产品", "适用舱位"),
        "note": ("日期备注", "备注", "说明", "日期说明"),
    }
    index: dict[str, int] = {}
    for field, names in aliases.items():
        for name in names:
            if name in headers:
                index[field] = headers.index(name)
                break
    return index


def load_routes(path: Path) -> list[Route]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    routes: list[Route] = []
    for worksheet_index, worksheet in enumerate(workbook.worksheets):
        # Keep the current route table and summer/autumn table. Exclude winter,
        # spring, historical and presentation sheets from route matching.
        if worksheet_index != 0 and worksheet.title not in {"海航夏秋", "航线表"}:
            continue
        rows = worksheet.iter_rows(values_only=True)
        try:
            header_row = next(rows)
        except StopIteration:
            continue
        headers = [text(value) for value in header_row]
        index = header_index(headers)
        required = {"airline", "flight_no", "origin", "destination", "departure_time", "operating_days", "product"}
        if not required.issubset(index):
            continue
        for row in rows:
            if not any(value not in (None, "") for value in row):
                continue
            value = lambda field: row[index[field]] if index[field] < len(row) else ""
            route = Route(
                source=path.name,
                airline=text(value("airline")),
                flight_no=text(value("flight_no")),
                origin=text(value("origin")),
                destination=text(value("destination")),
                departure_time=text(value("departure_time")),
                arrival_time=text(value("arrival_time")),
                operating_days=text(value("operating_days")),
                product=text(value("product")),
                note=text(value("note")) if "note" in index else "",
            )
            if route.origin and route.destination and route.flight_no:
                routes.append(route)
    return routes


def load_visited_cities() -> set[str]:
    visited: set[str] = set()
    if DESTINATIONS_PATH and DESTINATIONS_PATH.exists():
        data = json.loads(DESTINATIONS_PATH.read_text(encoding="utf-8"))
        for item in data:
            if text(item.get("status")) != VISITED:
                continue
            city = normalize_city(item.get("city"))
            if city and city not in {normalize_city(UNKNOWN_CITY), "未知"}:
                visited.add(city)
    return visited


def priority(destination: str, visited: set[str], home_cities: tuple[str, ...] = HOME_CITIES) -> tuple[str, int]:
    city = normalize_city(destination)
    if any(home in city for home in home_cities):
        return "P0_HOME", 0
    if city in visited:
        return "P2_VISITED", 2
    return "P1_UNVISITED_CANDIDATE", 1


def thursday_sundays(start: date, end: date) -> list[tuple[date, date]]:
    current = start
    while current.weekday() != 3:
        current += timedelta(days=1)
    pairs: list[tuple[date, date]] = []
    while current <= end:
        sunday = current + timedelta(days=3)
        if sunday <= end:
            pairs.append((current, sunday))
        current += timedelta(days=7)
    return pairs


def base_match(city: str, base: str) -> bool:
    return normalize_city(city).startswith(normalize_city(base))


def route_key(route: Route) -> tuple[str, ...]:
    return (route.flight_no, route.origin, route.destination, route.departure_time, route.arrival_time, route.operating_days, route.product)


def unique_routes(routes: Iterable[Route]) -> list[Route]:
    seen: set[tuple[str, ...]] = set()
    result: list[Route] = []
    for route in routes:
        key = route_key(route)
        if key in seen:
            continue
        seen.add(key)
        result.append(route)
    return result


def match(start: date, end: date, bases: tuple[str, ...] = BASES, home_cities: tuple[str, ...] = HOME_CITIES) -> dict[str, Any]:
    routes = unique_routes(route for workbook in source_workbooks() for route in load_routes(workbook))
    visited = load_visited_cities()
    dates = thursday_sundays(start, end)
    full: list[dict[str, Any]] = []
    outbound_only: list[dict[str, Any]] = []
    inbound_only: list[dict[str, Any]] = []

    for base in bases:
        for thursday, sunday in dates:
            outbound = [route for route in routes if is_outbound_666(route) and "4" in route.operating_days and base_match(route.origin, base) and date_allowed(route, thursday)]
            inbound = [route for route in routes if is_return_666(route) and "7" in route.operating_days and base_match(route.destination, base) and date_allowed(route, sunday)]
            used_out: set[tuple[str, ...]] = set()
            used_in: set[tuple[str, ...]] = set()
            for go in outbound:
                for back in inbound:
                    # Route tables mix city and airport labels, for example
                    # "北京" and "北京首都". Join on normalized city names.
                    if normalize_city(go.destination) != normalize_city(back.origin):
                        continue
                    label, rank = priority(go.destination, visited, home_cities)
                    full.append({
                        "priority": label,
                        "rank": rank,
                        "base": base,
                        "destination": go.destination,
                        "outbound_date": thursday.isoformat(),
                        "return_date": sunday.isoformat(),
                        "outbound": asdict(go),
                        "return": asdict(back),
                        "return_mode": "FLYFLY_666",
                    })
                    used_out.add(route_key(go))
                    used_in.add(route_key(back))
            for route in outbound:
                if route_key(route) in used_out:
                    continue
                label, rank = priority(route.destination, visited, home_cities)
                outbound_only.append({
                    "priority": label,
                    "rank": rank,
                    "base": base,
                    "destination": route.destination,
                    "outbound_date": thursday.isoformat(),
                    "return_date": sunday.isoformat(),
                    "outbound": asdict(route),
                    "self_paid_leg": "return",
                })
            for route in inbound:
                if route_key(route) in used_in:
                    continue
                label, rank = priority(route.origin, visited, home_cities)
                inbound_only.append({
                    "priority": label,
                    "rank": rank,
                    "base": base,
                    "destination": route.origin,
                    "outbound_date": thursday.isoformat(),
                    "return_date": sunday.isoformat(),
                    "return": asdict(route),
                    "self_paid_leg": "outbound",
                })
    key = lambda item: (item["rank"], item["outbound_date"], item["base"], item["destination"], item.get("outbound", {}).get("departure_time", item.get("return", {}).get("departure_time", "")))
    return {
        "generated_at": date.today().isoformat(),
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "blackout": [f"666: {start}-{end} ({label})" for start, end, label in blocked_windows()],
        "bases": list(bases),
        "route_workbooks": [path.name for path in source_workbooks()],
        "visited_city_count": len(visited),
        "full_round_trips": sorted(full, key=key),
        "outbound_666_self_paid_return": sorted(outbound_only, key=key),
        "self_paid_outbound_666_return": sorted(inbound_only, key=key),
    }


def presentation_score(item: dict[str, Any]) -> tuple[int, int, int, int, str]:
    """Prefer higher destination priority and family-friendly times."""
    outbound = item.get("outbound", {})
    returned = item.get("return", {})
    outbound_minutes = minutes(outbound.get("departure_time", "")) or 0
    return_minutes = minutes(returned.get("departure_time", "")) if returned else None
    if return_minutes is None:
        return_rank = 1
    elif 20 * 60 <= return_minutes <= 23 * 60 + 30:
        return_rank = 0
    elif return_minutes < 8 * 60:
        return_rank = 1
    else:
        return_rank = 2
    return (
        item["rank"],
        return_rank,
        abs(outbound_minutes - 21 * 60),
        abs((return_minutes or 21 * 60) - 21 * 60),
        item["destination"],
    )


def grouped_for_display(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse duplicate flight variants while keeping the full JSON output."""
    groups: dict[tuple[str, ...], dict[str, Any]] = {}
    for item in items:
        group_key = (
            item["priority"],
            item["base"],
            normalize_city(item["destination"]),
            item["outbound_date"],
            item["return_date"],
            item.get("self_paid_leg", ""),
        )
        current = groups.get(group_key)
        if current is None or presentation_score(item) < presentation_score(current):
            groups[group_key] = item
    return sorted(groups.values(), key=presentation_score)


def print_markdown(result: dict[str, Any], limit: int) -> None:
    print(f"# 飞飞乐路线匹配 {result['range']['start']} 至 {result['range']['end']}")
    print("\n规则：P0 回家 > P1 旅行记忆未找到 > P2 已访问；666 仅取 20:00—08:00，并排除暑期、五一、十一。")
    for title, key in (("完整 666 往返", "full_round_trips"), ("666 去程 + 自购回程", "outbound_666_self_paid_return"), ("自购去程 + 666 回程", "self_paid_outbound_666_return")):
        print(f"\n## {title}")
        raw_items = result[key]
        items = grouped_for_display(raw_items)[:limit]
        print(f"\n全量组合 {len(raw_items)} 条，按城市/日期去重后 {len(grouped_for_display(raw_items))} 条。")
        if not items:
            print("\n暂无匹配。")
            continue
        for item in items:
            go = item.get("outbound", {})
            back = item.get("return", {})
            print(f"\n- {item['priority']} | {item['outbound_date']} → {item['return_date']} | {item['base']} → {item['destination']}")
            if go:
                print(f"  - 去程 {go.get('flight_no')} {go.get('origin')}→{go.get('destination')} {go.get('departure_time')}-{go.get('arrival_time')} [{go.get('source')}]")
            if back:
                print(f"  - 回程 {back.get('flight_no')} {back.get('origin')}→{back.get('destination')} {back.get('departure_time')}-{back.get('arrival_time')} [{back.get('source')}]")
            if item.get("self_paid_leg"):
                print(f"  - 另一程：自购{item['self_paid_leg']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Match FlyFly 666 route combinations")
    parser.add_argument("--start", required=True, help="Range start, YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="Range end, YYYY-MM-DD")
    parser.add_argument("--route-dir", help="Directory containing route workbooks; defaults to A11Y_FLIGHT_ROUTE_DIR or ./routes")
    parser.add_argument("--visited-file", help="Optional JSON file with visited destinations")
    parser.add_argument("--base", action="append", dest="bases", required=True, help="Repeatable departure/base city")
    parser.add_argument("--home-city", action="append", dest="home_cities", default=[], help="Optional repeatable home city for P0")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    global ROUTE_DIR, DESTINATIONS_PATH
    if args.route_dir:
        ROUTE_DIR = Path(args.route_dir)
    if args.visited_file:
        DESTINATIONS_PATH = Path(args.visited_file)
    result = match(
        date.fromisoformat(args.start),
        date.fromisoformat(args.end),
        tuple(args.bases),
        tuple(args.home_cities),
    )
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_markdown(result, args.limit)


if __name__ == "__main__":
    main()
