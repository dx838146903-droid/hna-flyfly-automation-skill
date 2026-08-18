# Changelog

## 0.1.4

- 在 README 增加可直接交给 Agent 的中英文启动指令。
- 明确安装权限、手机授权、无障碍服务、登录验证码和支付操作的暂停边界。

English: Added copy-ready Chinese and English Agent startup instructions and
clarified the pause boundary for installation permissions, phone authorization,
accessibility, login/OTP, and payment actions.

## 0.1.3

- 为路线规划 Skill 声明 `openpyxl`，为 APP 查询 Skill 声明 Appium Python 客户端。
- 增加 Agent 下载、装载和运行时前置条件说明。
- 增加可复现打包脚本，发布 ZIP 自动排除 `__pycache__`、字节码和本机文件。

English: Declared the runtime Python dependencies, documented Agent loading and
Android prerequisites, and added reproducible packaging that excludes caches,
bytecode, and machine-local files.

## 0.1.2

- 全部公开技术文档增加英文对应说明，保持中文优先。
- 更新两个 Skill 的运行时版本和发布 ZIP。

English: Added complete English counterparts to the Chinese-first public technical
documentation and refreshed both Skill versions and release ZIPs.

## 0.1.1

- 从综合旅游自动化仓库拆出海航飞飞乐独立产品线。
- 保留候选规划和官方 APP 实时查询两个可独立安装的 Skill。
- 明确与未公开商业项目、通用航司自动化的边界。
- 完成公开仓库脱敏和发布 ZIP 重打包。

English: Split the HNA FlyFly line from the former travel automation repository,
kept planning and safe official-app query as independent Skills, clarified the
unpublished-product boundary, and rebuilt sanitized release ZIPs.
