# Generic Android accessibility bridge

This package optionally uses the included open-source accessibility broadcast
bridge as a device-side adapter. It is independent of airline, phone brand,
screen size, fold state, and Android launcher. Keep the source and its license
with the skill, but build and install it on the user’s machine rather than
committing a device-specific APK or device data.

## Requirements

- An Android device with USB debugging authorized by the user.
- `adb` on `PATH`, or `A11Y_FLIGHT_ADB` pointing to the local executable.
- The accessibility service enabled by the user in Android settings.
- The target app installed; login is completed by the user when required.

## Setup

1. Build the bridge with the included Gradle wrapper:

   ```text
   gradlew.bat :app:assembleDebug
   ```

2. Install the generated debug APK locally with `adb install`.
3. Enable the service from Android accessibility settings.
4. Run a phone-agnostic smoke test:

   ```text
   python scripts/android_a11y_bridge.py status
   python scripts/android_a11y_bridge.py service --udid <runtime-serial>
   python scripts/android_a11y_bridge.py snapshot --udid <runtime-serial>
   ```

## Android compatibility

- Android 8+ is the baseline target; Android 10+ is preferred for current
  accessibility and WebView behavior.
- Honor, Huawei, Xiaomi, OPPO, vivo, Samsung, Pixel, and emulators may differ
  in battery restrictions, permission dialogs, navigation mode, font scale, or
  foldable posture. Detect the current screen and bounds at runtime.
- If an OEM blocks background service events, keep the app foreground, disable
  battery optimization for the bridge, and retry only after the user confirms
  the permission state.
- If a screen exposes no semantic labels, stop with an explicit blocked status;
  do not guess coordinates from another phone model.

## Interaction policy

Use accessibility text and current node bounds first. The generic bridge checks
screen size before coordinate taps and swipes. After app navigation or screen
rotation, re-read the hierarchy. Airline labels and result markers belong in a
higher-level adapter. Never use the bridge to enter credentials or activate a
purchase flow.

Do not put the serial, model, account, screenshots, hierarchy dumps, login
state, or local SDK path into Git. The Android adapter receives those values at
runtime only.
