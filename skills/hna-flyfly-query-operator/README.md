# hna-flyfly-query-operator

本仓库对外推广的旗舰 Skill：控制用户授权的 Android 模拟器或真机打开海航
APP，选择出发地、目的地和日期，读取脱敏的 666、快乐飞 199 和余票标记，然后
在预订前停止。

## 它解决什么问题

- Agent 规划好航段后，自动进入官方 APP 查询。
- 支持模拟器和 Android 真机。
- 逐日、逐航段执行，保留超时和页面阻塞状态。
- 返回可交给其他 Agent 的脱敏 JSON。

## 快速开始

```powershell
python scripts/android_a11y_bridge.py status
python scripts/android_a11y_bridge.py service --target emulator
python scripts/a11y_flight_runner.py app-query `
  --origin <origin-airport> --destination <destination-airport> `
  --date YYYY-MM-DD --package <verified-hna-package> --udid <runtime-udid>
```

批量核验使用私有队列路径运行 `batch-verify`。航线队列、访问记忆、设备串号、
登录状态和个人资料不能进入仓库。

## 安全边界

用户本人在官方 APP 内完成登录、短信验证码、实名确认和最终购票。Skill 不读取
或保存密码、验证码、Cookie、Token、身份证、护照、订单或支付信息，也不点击预订、
购票、提交订单和支付控件。

## 本仓库内的相关包

- 规划候选：`hna-flyfly-route-runner`

通用航司 Android 能力属于独立仓库，不是本产品线的安装前置依赖。

## English summary

This Skill launches the authorized HNA app on an Android emulator or physical device,
selects origin, destination, and date, reads sanitized 666/Happy Fly 199 markers, and
stops before booking. Login, OTP, identity confirmation, order submission, and payment
remain user-controlled. Runtime queues and device identifiers are never committed.
