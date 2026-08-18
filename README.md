# HNA FlyFly Automation Skill

面向海航飞飞乐、666 权益和快乐飞 199 查询场景的独立开源 Skill。

本仓库只服务海航飞飞乐受众，不包含旅忆 TravelMemo，也不包含通用航司产品。
它适合希望用 Agent 生成候选航段、再通过用户授权的 Android 模拟器或真机核验
官方 APP 结果的开发者。

## 包含内容

- `hna-flyfly-route-runner`：读取运行时航线表、应用权益和日期规则、生成候选。
- `hna-flyfly-query-operator`：控制官方海航 APP 查询城市、日期和 666/199 结果。

两个 Skill 可以分别安装；规划和实时查询也可以由不同 Agent 分工调用。

## 不包含内容

- 不包含旅忆 APP、数据库、旅行记忆和商业化代码。
- 不包含身份证、护照、签证、订单、联系方式、账号、Cookie、Token 或设备信息。
- 不绕过登录、验证码、风控，不点击预订、提交订单或支付。

用户在官方 APP 内完成登录和最终购票；本项目只生成候选和读取结果页。

## 快速开始

进入对应目录，阅读其中的 `SKILL.md` 和 `README.md`。运行时通过参数提供航线表、
设备串号和海航 APP 包名；这些信息不写入仓库。

```powershell
python skills/hna-flyfly-route-runner/scripts/route_matcher.py --help
python skills/hna-flyfly-query-operator/scripts/a11y_flight_runner.py --help
```

## 发布

发布 ZIP 位于 [Releases](https://github.com/dx838146903-droid/hna-flyfly-automation-skill/releases)。
提交前执行 Python 编译、Skill 校验、敏感信息扫描和 ZIP 扫描。

