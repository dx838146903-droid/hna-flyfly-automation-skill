# Release checklist

1. 修改两个 Skill 的版本号并重新生成 ZIP。
2. 执行 Python 编译、Skill 校验、隐私扫描和 ZIP 扫描。
3. 确认不含个人资料、账号状态、Cookie、Token、截图或本地绝对路径。
4. 使用 `python tools/build_release.py` 生成发布 ZIP；不要直接压缩工作区。
5. 确认 ZIP 不含 `__pycache__`、`*.pyc`、`.git`、APK、AAB、本机路径和个人资料。
6. 提交到 `main`，创建同名 SemVer tag，再创建 GitHub Release。
7. Release 说明只描述海航飞飞乐能力，不混入未公开商业产品或通用航司产品。

## English checklist

1. Bump both Skill versions and rebuild the ZIP packages.
2. Run Python compilation, Skill validation, privacy scanning, and ZIP scanning.
3. Confirm that no personal data, account state, cookies, tokens, screenshots, or
   absolute local paths are included.
4. Run `python tools/build_release.py`; do not archive the workspace directly.
5. Confirm that ZIPs contain no `__pycache__`, `*.pyc`, `.git`, APK/AAB files,
   machine-local paths, or personal data.
6. Push `main`, create the matching SemVer tag, and create the GitHub Release.
7. Keep the Release focused on HNA FlyFly capabilities; do not include unpublished
   commercial-product or carrier-neutral product material.
