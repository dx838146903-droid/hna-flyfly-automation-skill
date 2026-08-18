---
name: hna-flyfly-route-runner
description: Hainan Airlines FlyFly/666 route-planning and safe live-verification adapter for Android. Use it to read a runtime route workbook, rank Thursday-to-Sunday candidates, query the user-authorized HNA app through accessibility, classify visible 666/快乐飞199/availability signals, and stop before booking, payment, or ticket confirmation.
---

# HNA FlyFly Route Runner

## Agent installation

Install the package requirements before running the matcher:

```powershell
python -m pip install -r requirements.txt
```

The route workbook and visited-city JSON are runtime inputs. Keep them outside
the Skill directory and never commit them. If the Agent downloads this Skill
from the Release asset, extract the ZIP, load this `SKILL.md`, and run the
installation command from the extracted Skill directory.

This edition is independently installable. It bundles the Android runtime
required for zero-dependency HNA use and declares the bundled core version in
release.json. The same HNA adapter can target an Android Emulator or a physical
phone.

This is the carrier-specific skill. It contains the FlyFly route rules and HNA
APP adapter. The required Android primitives are bundled in this repository; the
carrier-neutral Android profile workflow is maintained separately and is not a
dependency of this HNA product line.

## Package contract

- `scripts/route_matcher.py` reads runtime route workbooks and optional visited
  destination JSON, excludes configured 666 blackout windows, and ranks P0 home,
  P1 unvisited candidate, and P2 visited destinations.
- `scripts/public_flight_probe.py` prepares a credential-free queue and can fill
  HNA’s ordinary public fare search. Ordinary web results never prove FlyFly
  inventory.
- `scripts/a11y_flight_runner.py` is the HNA Android adapter. It selects airport
  and date through the user-authorized accessibility bridge and stops at the
  result page.
- `scripts/android_a11y_bridge.py` is the bundled generic Android primitive so
  this skill can run standalone on different Android brands.
- `scripts/sanitize_result.py` removes sensitive fields before handoff.

## Runtime inputs

Keep route files, visited/home data, device serials, login state, and personal
travel facts outside this package. Supply them at runtime:

- `A11Y_FLIGHT_ROUTE_DIR`: route workbook directory;
- `A11Y_FLIGHT_VISITED_FILE`: optional visited destination JSON;
- `A11Y_FLIGHT_QUEUE_DIR`: queue/result directory;
- `A11Y_FLIGHT_ADB`: optional `adb` executable;
- `A11Y_FLIGHT_APP_PACKAGE`: HNA package, or pass `--package` explicitly;
- `--udid`: runtime Android device serial, never committed.

The public HNA Android package default is not embedded so the package remains
portable; pass `--package com.rytong.hnair` at runtime after verifying the
installed app.

## Candidate and live workflow

1. Prepare candidates from the local workbook with repeatable `--base` values
   and optional `--home-city` values.
2. Review the JSON queue and preserve its priority, dates, and route fields.
3. Confirm ADB and the accessibility bridge.
4. Let the user manually complete HNA login, OTP, identity confirmation, and
   consent inside the official app.
5. Run one route query or a strictly serial batch. Re-read the hierarchy after
   every screen transition; select dates from visible month/day nodes, never a
   fixed coordinate copied from another phone.
6. Record `快乐飞199`, `666`, `海航PLUS会员专享`, and availability markers only
   when the result page is actually reached.
7. Stop before `预订`, `立即购买`, `提交订单`, `支付`, or `确认出票`.

## Commands

```text
python scripts/route_matcher.py --start YYYY-MM-DD --end YYYY-MM-DD \
  --route-dir <private-route-dir> --visited-file <private-visited-json> \
  --base <departure-city> --home-city <home-city> --format json

python scripts/public_flight_probe.py prepare --start YYYY-MM-DD --end YYYY-MM-DD \
  --route-dir <private-route-dir> --visited-file <private-visited-json> \
  --base <departure-city> --output <private-queue-json>

python scripts/android_a11y_bridge.py status
python scripts/android_a11y_bridge.py service --target emulator
python scripts/a11y_flight_runner.py app-query \
  --origin <origin-airport> --destination <destination-airport> --date YYYY-MM-DD \
  --package com.rytong.hnair --udid <runtime-serial>
python scripts/a11y_flight_runner.py batch-verify \
  --queue <private-queue-json> --package com.rytong.hnair \
  --udid <runtime-serial> --limit <n>
```

Use an Android Emulator serial such as emulator-5554 with the HNA adapter when
the app accepts emulator integrity and login requirements. Use target=device or
the physical phone serial for final live-inventory verification when emulator
compatibility is uncertain.

## Status rules

- `LIVE_RESULT_PAGE_CHECKED`: the requested route reached the HNA result page;
  inspect `plus_666_visible`, `happy_fly_199_visible`, and
  `availability_markers`.
- `APP_PAGE_CONTENT_NOT_LOADED`: expected HNA page did not load after bounded
  recovery.
- `CITY_DATE_AUTOMATION_BLOCKED`: city or date selection failed.
- `APP_QUERY_TIMEOUT`: the route exceeded its limit.
- A blocked or timed-out route is not “no ticket”. Preserve it for retry.

## Privacy and release boundary

Do not store passwords, OTPs, cookies, tokens, identity documents, passport or
visa numbers, phone numbers, device serials, account data, order data, or
payment data in the skill or shared Agent memory. The HNA product markers and
public app package are business adapter data, not user credentials.

Run Python compilation, `quick_validate.py`, a sensitive-string scan, and a
package-artifact scan before publishing. Retain the open-source bridge license.
