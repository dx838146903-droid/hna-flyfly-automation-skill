---
name: hna-flyfly-query-operator
description: Standalone Hainan Airlines FlyFly query-control Skill for Android emulators and physical devices. Use it to launch the authorized HNA app, select an origin, destination, and date through accessibility, read sanitized FlyFly/666/快乐飞199 result markers, run serial checks, and stop before booking or payment. It does not plan routes or store credentials.
---

# HNA FlyFly Query Operator

## Agent installation

Install the Python client used by APP navigation commands:

```powershell
python -m pip install -r requirements.txt
```

APP navigation commands also require the Appium server and UiAutomator2 driver:

```powershell
npm install --global appium
appium driver install uiautomator2
appium
```

ADB-only status and accessibility commands do not require Appium. The Agent
must also verify `adb`, an installed HNA APP, and the included
accessibility bridge. Build the bridge from
`external/accessibility-broadcast-dev` with
`gradlew.bat :app:assembleDebug`, install the generated debug APK locally,
and ask the user to enable the service. The user completes login and consent
in the official APP. No credentials or device data belong in the Skill.

This Skill is the execution layer for an already-selected route. It is separate
from route planning and route-table matching. An Agent supplies the origin,
destination, date, device target, and optional queue; this Skill controls the
HNA APP and returns a sanitized result.

## What this Skill owns

- Android Emulator or physical-device target selection.
- HNA APP launch and accessibility navigation.
- Origin, destination, and date selection.
- Result-page classification for 666, 快乐飞199, PLUS, and availability markers.
- Serial batch execution, bounded recovery, timeout reporting, and safe stop.
- Credential-free JSON output for the next Agent.

It does not own route ranking, personal travel memory, route workbooks, login
credentials, OTPs, payment, or order submission.

## Software boundary

The public interface is this SKILL and its JSON contract. Internal modules are
kept replaceable:

- android_a11y_core.py: generic ADB target and accessibility primitives;
- android_a11y_bridge.py: generic command-line device control;
- a11y_flight_runner.py: HNA-specific navigation and result adapter;
- sanitize_result.py: cross-Agent output sanitizer.

An Agent calls the Skill contract and never reads private workspace files. A
different airline can replace only the HNA adapter while reusing the Android
core. See references/architecture.md.

## Runtime prerequisites

1. Install the official HNA APP in the emulator or on the phone.
2. Install and enable the included accessibility bridge.
3. Use ADB from PATH or set A11Y_FLIGHT_ADB.
4. Let the user manually complete HNA login, OTP, identity confirmation, and
   consent.
5. Pass the runtime APP package with --package. Do not hardcode personal
   devices or local paths.

The HNA package is normally com.rytong.hnair, but the installed package must be
verified at runtime.

## Single query

    python scripts/android_a11y_bridge.py status
    python scripts/android_a11y_bridge.py service --target emulator
    python scripts/a11y_flight_runner.py app-query \
      --origin <origin-airport> --destination <destination-airport> \
      --date YYYY-MM-DD --package com.rytong.hnair \
      --udid <runtime-serial>

The query must reach the result page before any availability marker is
considered evidence. The output preserves requested and selected values and
reports:

- plus_666_visible;
- happy_fly_199_visible;
- availability_markers;
- live_status;
- failure reason when the result page was not reached.

## Batch query

    python scripts/a11y_flight_runner.py batch-verify \
      --queue <private-queue-json> --package com.rytong.hnair \
      --udid <runtime-serial> --limit <n>

Run one leg at a time on one target. Do not infer no inventory from a failed
screen transition. Preserve APP_PAGE_CONTENT_NOT_LOADED,
CITY_DATE_AUTOMATION_BLOCKED, and APP_QUERY_TIMEOUT as explicit statuses.

## Emulator and physical-device modes

Use target=emulator for an Android Studio AVD, target=device for a physical
phone, or pass an explicit ADB serial. Emulator use is preferred for repeatable
development and regression tests. A real device may still be required when HNA
enforces device integrity, SMS, location, biometric, or Play Services checks.

## Safety boundary

Never click or invoke controls labelled 预订, 立即购买, 提交订单, 支付, 确认出票,
Book, Pay, or equivalent. Stop before booking and payment. Never type, read, or
save passwords, OTPs, cookies, identity documents, account data, order data, or
payment data.

## Release boundary

This package is independently installable as a Skill and bundles its Android
runtime. The route planner remains a separate Skill. Keep all route queues,
screenshots, raw hierarchies, device serials, and local profiles outside Git.
Run Python compilation, quick_validate.py, and a sensitive-string scan before
publishing.
