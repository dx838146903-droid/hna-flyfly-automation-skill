# Personal data and runtime boundary

公开仓库只保存通用代码和占位符。Agent 只有在用户明确授权本地运行时输入时，才可
读取完成当前任务所需的最少字段；使用后不得复制到 Git、日志、截图、记忆或 Release。

允许作为本地运行时输入但禁止提交的内容包括航线表、访问记忆、家庭城市、设备串号、
登录状态和订单信息。密码、验证码、Cookie、Token、支付密钥和证件原件永远不进入
Skill 输入示例或共享记忆。

## English

The public repository contains only generic code and placeholders. With explicit user
authorization, an Agent may read the minimum fields needed from local runtime input;
after use, those fields must not be copied to Git, logs, screenshots, memory, or a
Release.

Route files, visited-place memory, family locations, device serials, login state, and
orders may be runtime-only inputs but must never be committed. Passwords, OTPs, cookies,
tokens, payment keys, and identity documents must never appear in examples or shared
memory.
