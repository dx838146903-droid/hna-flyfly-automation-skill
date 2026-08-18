# Release checklist

1. 修改两个 Skill 的版本号并重新生成 ZIP。
2. 执行 Python 编译、Skill 校验、隐私扫描和 ZIP 扫描。
3. 确认不含个人资料、账号状态、Cookie、Token、截图或本地绝对路径。
4. 提交到 `main`，创建同名 SemVer tag，再创建 GitHub Release。
5. Release 说明只描述海航飞飞乐能力，不混入未公开商业产品或通用航司产品。

## English checklist

1. Bump both Skill versions and rebuild the ZIP packages.
2. Run Python compilation, Skill validation, privacy scanning, and ZIP scanning.
3. Confirm that no personal data, account state, cookies, tokens, screenshots, or
   absolute local paths are included.
4. Push `main`, create the matching SemVer tag, and create the GitHub Release.
5. Keep the Release focused on HNA FlyFly capabilities; do not include unpublished
   commercial-product or carrier-neutral product material.
