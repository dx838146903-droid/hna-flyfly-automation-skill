# HNA FlyFly Automation Skill

面向海航飞飞乐、666 权益和快乐飞 199 查询场景的独立开源 Skill。

An independent open-source Skill family for Hainan Airlines FlyFly, 666 benefits,
and Happy Fly 199 query workflows.

本仓库只服务海航飞飞乐受众，不包含任何未公开的商业产品，也不包含通用航司产品。

This repository is dedicated to the HNA FlyFly audience. It does not include any
unpublished commercial product or carrier-neutral airline tooling.

## 包含内容 | Included

- `hna-flyfly-route-runner`：读取运行时航线表、应用权益和日期规则、生成候选。
- `hna-flyfly-query-operator`：控制官方海航 APP 查询城市、日期和 666/199 结果。
- `hna-flyfly-route-runner`: reads runtime route data, applies benefit/date rules,
  and generates candidates.
- `hna-flyfly-query-operator`: controls the authorized HNA app to query cities,
  dates, and 666/199 result markers.

两个 Skill 可以分别安装；规划和实时查询也可以由不同 Agent 分工调用。
The two Skills can be installed independently and invoked by separate Agents.

## 不包含内容 | Excluded

- 不包含任何商业产品、数据库、旅行记忆和商业化代码。
- 不包含身份证、护照、签证、订单、联系方式、账号、Cookie、Token 或设备信息。
- 不绕过登录、验证码、风控，不点击预订、提交订单或支付。
- No commercial product code, database, travel memory, or monetization logic.
- No identity documents, passport/visa data, orders, contacts, accounts, cookies,
  tokens, or device identifiers.
- No login, OTP, risk-control, booking, order submission, or payment bypass.

用户在官方 APP 内完成登录和最终购票；本项目只生成候选和读取结果页。
The user completes login and final purchase in the official app; this project only
generates candidates and reads result pages.

## 快速开始 | Quick start

进入对应目录，阅读其中的 `SKILL.md` 和 `README.md`。运行时通过参数提供航线表、
设备串号和海航 APP 包名；这些信息不写入仓库。

### 给 Agent 的装载方式 | Agent loading

Agent should download the latest ZIP from
[Releases](https://github.com/dx838146903-droid/hna-flyfly-automation-skill/releases/latest),
extract the requested Skill, load its `SKILL.md`, and install the local
`requirements.txt` before running it. The route Skill needs `openpyxl`; the
query Skill needs `Appium-Python-Client` for APP navigation. Android SDK/ADB,
the Appium server with the UiAutomator2 driver, the bridge APK, the official HNA
APP, and user-authorized login remain local prerequisites. ADB-only status
commands do not require Appium.

把下面这段作为 Agent 的启动指令：

```text
请根据这个 Git 仓库的 README 和最新 Release，自动选择并装载适合当前任务的 Skill，完成依赖安装和环境检查。遇到安装权限、手机授权、无障碍服务、登录验证码或支付操作时暂停并提示我，不要代替我购票或支付。
```

Use this startup instruction with an Agent:

```text
Read this repository's README and latest Release, choose and load the Skill that matches my task, then install dependencies and check the environment. Pause and ask me when installation permission, phone authorization, accessibility service, login/OTP, or payment is required. Do not book or pay on my behalf.
```

```powershell
# route planner
python -m pip install -r requirements.txt
python scripts/route_matcher.py --help

# APP query operator
python -m pip install -r requirements.txt
python scripts/a11y_flight_runner.py device-status
# APP navigation only: install and start Appium separately
npm install --global appium
appium driver install uiautomator2
appium
```

发布维护者使用 `python tools/build_release.py` 重新生成干净 ZIP；构建器会排除
`__pycache__`、字节码、APK、AAB、`.git` 和本机缓存。

Enter the relevant Skill directory and read its `SKILL.md` and `README.md`. Supply
route data, device serial, and the HNA app package at runtime; never commit them.

```powershell
python skills/hna-flyfly-route-runner/scripts/route_matcher.py --help
python skills/hna-flyfly-query-operator/scripts/a11y_flight_runner.py --help
```

## 发布与兼容性 | Releases and compatibility

发布 ZIP 位于 [Releases](https://github.com/dx838146903-droid/hna-flyfly-automation-skill/releases/latest)。
文档以中文优先，同时提供英文对应说明；脚本、JSON 契约和 Agent 入口使用稳定的
英文标识，便于国内外开发者和不同 Agent 复用。

Download ZIP packages from [Releases](https://github.com/dx838146903-droid/hna-flyfly-automation-skill/releases/latest).
Chinese is the primary documentation language, with equivalent English guidance.
Scripts, JSON contracts, and Agent entry points use stable English identifiers for
cross-language and cross-Agent reuse.

提交前执行 Python 编译、Skill 校验、敏感信息扫描和 ZIP 扫描。
Run Python compilation, Skill validation, sensitive-data scanning, and ZIP scanning
before submitting changes.
