# Maa Zero 项目配置

- `assets/interface.json` 中的 `name` 和 `version` 组成 MXU 标题。打包时版本取自构建参数。
- `assets/MaaZero.svg` 是图标源文件，`assets/MaaZero.png` 是 256 × 256 的运行时图标。修改后请同步导出 PNG。MXU 的标题栏、托盘、关于页和 Python 窗口共用该文件。
- Windows 打包时，`tools/embed_windows_icon.mjs` 将 SVG 渲染为 16 到 256 像素的图标，嵌入 `Maa Zero.exe` 后逐项校验。资源管理器读取这组图标。运行便携版无需安装 Node.js。
- Windows 压缩包使用 `MaaZero-win-x86_64-<版本>.zip` 命名，运行入口为 `Maa Zero.exe`。本地构建的 ZIP 文件名省略版本号。
- `.github/ISSUE_TEMPLATE/` 提供中英文反馈入口。请勿要求提交完整配置或含个人信息的截图。
- `.github/cliff.toml` 从约定式提交生成发布说明。项目仓库为 [WhiteMoon319/MAA-Zero](https://github.com/WhiteMoon319/MAA-Zero)。
- Mirror 酱上传工作流默认关闭。平台开通后，按官方接入 PR 核对资源 ID、支持平台和发布包名。当前草案从仓库变量 `MIRRORCHYAN_RID` 读取资源 ID，上传令牌仅存放在 Actions Secret `MirrorChyanUploadToken` 中。
