# Public Skill architecture

The package has one public entry point and two internal layers.

    Agent
      -> hna-flyfly-query-operator SKILL contract
      -> HNA adapter: requested leg, page navigation, result markers
      -> Android core: ADB target, accessibility hierarchy, semantic tap
      -> emulator or physical Android target

The Agent provides only runtime inputs:

- origin;
- destination;
- date;
- APP package;
- emulator/device target or explicit ADB serial;
- optional queue path.

The Skill returns sanitized JSON. It does not read travel memory, identity
documents, account files, cookies, or local route folders unless the Agent
explicitly supplies a runtime queue path.

The HNA adapter is intentionally the only carrier-specific module. The Android
core does not contain HNA labels, FlyFly products, personal cities, device
models, or user paths.
