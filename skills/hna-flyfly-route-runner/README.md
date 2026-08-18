# hna-flyfly-route-runner

海航飞飞乐规划与核验适配层。它负责读取运行时航线表、按优先级生成候选、
处理权益和屏蔽期规则，并把候选交给 Android 查询层做实时核验。

## 适用场景

- 读取用户本地航线表并生成候选行程。
- 区分回家路线、未访问目的地和已访问目的地优先级。
- 组合周末或多段路线，并标记待实时核验项目。

## 快速开始

```powershell
python scripts/route_matcher.py --start YYYY-MM-DD --end YYYY-MM-DD `
  --route-dir <private-route-dir> --base <departure-city> --format json

python scripts/public_flight_probe.py prepare --start YYYY-MM-DD --end YYYY-MM-DD `
  --route-dir <private-route-dir> --output <private-queue-json>
```

真实航线表、访问记忆、家庭城市、队列和日期只作为本地运行时输入，不能提交
到 Git。普通网页结果不等同于飞飞乐权益库存。

## 与查询 Skill 的关系

本包负责规划和候选生成；`hna-flyfly-query-operator` 负责已选航段的 Android
APP 查询。查询必须逐腿串行，只有真正到达结果页才记录 666、快乐飞 199 或余票
标记，并在预订前停止。两个 Skill 都包含所需的 Android 运行时脚本，不要求安装
通用航司仓库。

## English summary

This Skill reads runtime route data, applies FlyFly benefit and date rules, ranks
candidates, and hands selected legs to the HNA query Skill. It must verify one leg at
a time, record 666/Happy Fly 199 markers only on a real result page, and stop before
booking. Route files, travel history, family locations, and device details are
runtime-only inputs.
