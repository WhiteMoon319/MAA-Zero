<p align="center"><img src="assets/MaaZero.png" width="108" height="108" alt="Maa Zero 航标"></p>
<h1 align="center">Maa Zero</h1>
<p align="center">《赤潮：零纪元》日常助手</p>
<p align="center">
  <a href="https://github.com/WhiteMoon319/MAA-Zero/releases">版本下载</a> ·
  <a href="https://github.com/WhiteMoon319/MAA-Zero/issues/new/choose">反馈问题</a> ·
  <a href="https://github.com/WhiteMoon319/MAA-Zero/blob/main/docs/zh_cn/develop/how_to_develop.md">参与开发</a>
</p>

按需勾选送礼、商店免费礼遇和作战，最后统一领取每日航务奖励。Windows x64 版使用 [MXU](https://github.com/MaaXYZ/MXU)、[MaaFramework](https://github.com/MaaXYZ/MaaFramework) 和 Rust 多屏控制器，源码另提供 Python 队列窗口和命令行。

## Windows x64 免 Python 版

1. 解压整个文件夹，保留 `Maa Zero.exe`、`MaaZero.png`、`controllers`、`maafw`、`resource` 和 `interface.json` 的相对位置。电脑需有 WebView2 和已加入 PATH 的 Android 平台工具。
2. 在 MuMu 内完成游戏首次登录和资源下载。使用 16:9 横屏，默认端口为 `127.0.0.1:16384`。其他 MuMu 实例请将包内 `interface.json` 的 `custom.config.serial` 改为对应的本机回环地址。
3. 双击 `Maa Zero.exe`。MXU 2.13.1 在 Windows 启动时会请求管理员权限，取消后可用普通权限继续。选择「MuMu 多屏」。该控制器只连接配置的本机实例，游戏没有在前台时请勾选启动任务。
4. 初始队列为空。在添加任务面板应用「日常队列」或「悬赏 3 次与清障 2 次」，逐项勾选。送礼另需打开「是否赠送」并选择角色。两组作战最多消耗 150 精神力。预设中的任务均默认关闭，MXU 会保存你之后的勾选和排序，运行前请复核。
5. MXU 按队列顺序执行。手动编辑时请将启动放最前、领奖放最后。仅选关后还要继续领奖时，开启「等待回首页」，选关后手动返回首页即可继续。等待期间只识别首页，最长 15 分钟。

连接时若指定实例未在线，MuMu 多屏控制器会尝试一次 `adb connect` 并复查状态。截图优先读取原始像素，兼容模式使用 PNG。每张有效截图最多用于一次输入，超过 10 秒或触摸屏、截图屏、分辨率、前台窗口不匹配时拒绝输入。请勿在运行期间手动操作或同时使用多个控制窗口。断线后请确认游戏画面和已执行的操作，再重新连接。

MXU 和 Python 队列窗口分别管理配置。MXU 使用通用任务日志，Python 窗口另有逐条航务进度和失败恢复功能。

## Python 队列窗口和命令行

在 MuMu 中完成首次登录和资源下载，保持 16:9 横屏。开发环境为 1920 × 1080、Python 3.14 和 MaaFw 6.0.0。将 Android 平台工具中的 `adb.exe` 加入 PATH。在项目目录打开 PowerShell 运行以下命令。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
adb connect 127.0.0.1:16384
& ".\Maa Zero.cmd"
```

从源码运行时，下载 [PP-OCRv6 small](https://download.maafw.xyz/MaaCommonAssets/OCR/ppocr_v6/ppocr_v6-small.zip)，解压到 `assets/resource/model/ocr/`。该目录应直接包含 `det.onnx`、`keys.txt` 和 `rec.onnx`。发布包使用 `resource/model/ocr/` 下的模型。

## 选择任务

打开窗口时所有任务均未勾选。未选任务不会入队，空队列不连接设备。启动固定在开头，统一领奖固定在末尾，两项都需要单独勾选。

1. 点任务名称编辑右侧参数。点击左侧方框或按空格勾选。拖动行或点击「上移」「下移」排序。
2. 例如设置「悬赏·1」打 3 次，再点「复制」，将副本切换到「清障·1」，重新选「指定次数」并填 2。勾选两行和统一领奖。切换关卡会将该行重置为仅选关。
3. 点「预览队列」检查参数和顺序。点击「执行所选任务」按顺序运行。也可以「仅运行此项」或「从这里开始」，两者均只执行已勾选的任务。
4. 「另存方案」复制整套设置。「保存」、开始执行及正常关闭时会将地址、顺序、名称和各项参数写入 `config/queues.json`。首次打开会读取旧版 `config/zero.json`，保留原文件。新建、复制的任务默认不勾选，切换方案和重开窗口会清空勾选。

| 任务 | 勾选后执行的操作 |
| --- | --- |
| 启动游戏 | 启动游戏、识别标题、唤醒待机时钟或尝试从主航线章节地图返回主页面。未勾选时请先停在游戏主页面。 |
| 查看每日航务进度 | 查看上下两屏并输出识别到的进度，不代替执行任务，不领奖。 |
| 是否赠送 | 选择角色后核对详情页和赠送面板的名字。剩余次数为 5/5 时赠送游戏预选礼物一件，核对变为 4/5。若剩余 0 至 4 次则跳过。仅使用通讯里的送礼面板，不聊天。 |
| 商店 | 只处理标有「免费」的每日登录礼遇，售罄即返回。不购买商品，不执行花费 10000 贝里的航务。 |
| 战斗 | 可查看主航线、协力试炼，或选择「悬赏·1」「清障·1」设置作战模式。 |
| 统一领取每日航务 | 最后进入每日航务，领取可领的任务奖励和活跃奖励，返回首页。 |

### 作战模式

- **仅选关** 为默认值，停在所选页面。若还有后续任务，本地启动器会等你手动回首页，最长 15 分钟。
- **指定次数** 可填 1 至 999，例如填 5 最多打五局。精神力不足 30 时提前结束。
- **刷到精神力不足** 每局结算后重新识别剩余精神力，低于 30 即停止，不补体力、不等待恢复。

连刷由 Maa Zero 逐局执行。请事先在游戏内选好编队和战斗设置。脚本核对关卡、精神力和 30 点消耗后进入编队页，再核对关卡和消耗，使用当前编队出战。战斗中不切换队伍、技能或倍速。只有识别到对应关卡「作战胜利」才退出结算并判断下一局。正常结束后自动回首页，继续已勾选的领奖。失败、识别超时或出现未知弹窗时停止队列。窗口的「停止」无法撤回已发出的点击。

## 命令行

任务按输入顺序执行，启动固定最前，领奖固定最后。同类任务可重复配置。下列带 `--dry-run` 的命令只预览队列，移除此参数才会实际执行并可能消耗资源。

```powershell
.\.venv\Scripts\python.exe run_zero.py start
.\.venv\Scripts\python.exe run_zero.py inspect
.\.venv\Scripts\python.exe run_zero.py start gift shop battle award --recipient 洛无愿 --stage 悬赏·1 --times 5 --dry-run
.\.venv\Scripts\python.exe run_zero.py battle award --stage 清障·1 --until-empty --dry-run
.\.venv\Scripts\python.exe run_zero.py start battle:悬赏·1:3 battle:清障·1:2 award --dry-run
.\.venv\Scripts\python.exe run_zero.py battle:悬赏·1:3 battle:清障·1:all award --dry-run
```

用 `--serial` 指定已连接的模拟器地址，用 `--adb` 指定 adb.exe 路径。MuMu 多屏模式请使用本项目的窗口或命令行，启动器按游戏 Unity 窗口匹配触摸屏和截图屏。单屏设备可以使用 [通用 UI 配置](assets/interface.json)。失败时可检查 `debug/maafw.log`，分享前请先移除个人信息。

默认遇到异常停止。可选「导航失败时尝试回首页」或 `--recover`，仅在已选的进度查看、商店、送礼、战斗模块中尝试已知返回路径。确认主页后标记失败并跳过该项。出战、送礼、领取免费礼遇结果不明时停止，不重复提交。此选项不会处理未知弹窗。

## 本地构建 Windows x64 免 Python 版

构建机使用上述 Python 环境、Node.js 22 或更新版本、Rust MSVC 工具链和 Visual Studio C++ 生成工具。下载 [MXU v2.13.1 官方压缩包](https://github.com/MaaXYZ/MXU/releases/download/v2.13.1/MXU-win-x86_64-v2.13.1.zip) 后执行以下命令。脚本校验压缩包 SHA-256，将 Maa Zero 图标嵌入 EXE，使用 MaaFw 6.0.0 包中的原生 DLL，输出到 `build/MaaZero-win-x86_64.zip`。

```powershell
.\.venv\Scripts\python.exe -m pip install -r tools/requirements.txt
npm ci --ignore-scripts
cargo test --locked --manifest-path controller/Cargo.toml
cargo build --release --locked --manifest-path controller/Cargo.toml
.\.venv\Scripts\python.exe tools/install.py v0.3.1 win x86_64 .\MXU-win-x86_64-v2.13.1.zip
```

## 验证范围

运行 `.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v` 执行离线队列测试。测试使用 MaaFramework 和模拟识别结果检查执行顺序、停止条件与点击次数，不连接设备。章节地图返回首页分支尚未实机点击验证。

若已手动连接 MuMu 且游戏在前台，可用下列命令验证原始截图、PNG 回退和输入前的屏幕检查。检查成功时仅执行 `echo`，不发送触摸事件。

```powershell
$env:ZERO_TEST_SERIAL = "127.0.0.1:16384"
cargo test --manifest-path controller/Cargo.toml --locked read_only_screen_guards -- --ignored --nocapture
```

已在 MuMu 验证启动、进入主页、每日航务领奖及悬赏·1 的选关和出战。悬赏·1 胜利结算画面来自玩家重新编队后的对局。多局循环和体力不足分支使用实机截图回放验证，未在账号上连续刷多局。清障·1 仅验证到关卡详情。实际送出礼物、领取未售罄的免费礼遇及各档活跃奖励还需实机验证。

项目基于 [MaaPracticeBoilerplate](https://github.com/MaaXYZ/MaaPracticeBoilerplate)，采用 [MIT 许可证](LICENSE)。
