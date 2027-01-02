<p align="center"><img src="assets/MaaZero.png" width="108" height="108" alt="Maa Zero 航标"></p>
<h1 align="center">Maa Zero</h1>
<p align="center">《赤潮：零纪元》日常助手</p>
<p align="center">
  <a href="https://github.com/WhiteMoon319/MAA-Zero/releases">版本下载</a> ·
  <a href="https://github.com/WhiteMoon319/MAA-Zero/issues/new/choose">反馈问题</a> ·
  <a href="https://github.com/WhiteMoon319/MAA-Zero/blob/main/docs/zh_cn/develop/how_to_develop.md">参与开发</a>
</p>

按需勾选送礼、商店免费礼遇和作战，最后统一领取每日航务奖励。Windows x64 版使用 [MXU](https://github.com/MaaXYZ/MXU)、[MaaFramework](https://github.com/MaaXYZ/MaaFramework) 和 Rust 多屏控制器，源码另提供 Python 队列窗口和命令行。

## Android 本机版

沿用 [MAA-Meow](https://github.com/Aliothmoon/MAA-Meow) 的前台与后台运行方式，使用同一作者的 [MaaFwApp v0.4.2](https://github.com/Aliothmoon/MaaFwApp/tree/v0.4.2) 和 MaaFramework 6.0.0。需要 Android 9 以上的 64 位系统。手机通常选 arm64，模拟器可选 x86_64，universal 测试包兼容两者。

1. 先在游戏中完成登录。按应用提示设置权限，选择已启动的 [Shizuku](https://shizuku.rikka.app/zh-hans/guide/setup/) 或已有的 Root 并授权。授权前可查看界面和配置。截图与输入在本机完成，无需电脑常驻。Shizuku 的启动方式取决于系统版本。
2. 推荐 Android 10 以上使用后台虚拟屏，选择 720P 或 1080P。把「启动游戏并进入主页面」放在队首并勾选，让游戏在目标屏启动。切换屏幕可能重启游戏。前台浮窗模式请保持游戏为 16:9 横屏，避免遮挡操作区域。
3. 从「日常队列」选择需要的任务。送礼须开启赠送并选择角色。自动推主线会跳过剧情，作战沿用当前编队且不补体力。运行前核对勾选，统一领奖放在最后。勿同时运行电脑端。

包名为 `com.whitemoon319.maazero`，由 `Android/application-id.gradle` 统一设置。正式版证书 SHA-256 为 `412562e6140fe75737d920cae73a239a0205cc9e635593f0c11bb4dcef20fa4b`。从同包名的调试版切换到正式版，请先备份任务设置，再卸载调试版。旧包名的配置与授权需要重新设置。应用内更新请选择 GitHub。

本地测试包使用调试签名。准备 JDK 17 或 21、Android SDK 37、NDK、CMake 3.22.1、GitHub CLI 和 Python 环境。在仓库根目录运行以下命令。

```powershell
git submodule update --init assets/MaaCommonAssets
.\.venv\Scripts\python.exe -m pip install -r tools/requirements.txt
.\.venv\Scripts\python.exe -X utf8 Android/build.py v0.3.2-preview.4
```

构建脚本将项目资源写入 `build/android/pi`，在 `build/mobile` 缓存上游工程，校验 APK 后输出到 `build/`。资源随 APK 更新。安卓客户端源码和许可证见 [MaaFwApp](https://github.com/Aliothmoon/MaaFwApp/tree/v0.4.2)（AGPL-3.0）。

## Windows x64 免 Python 版

1. 解压整个文件夹，保留 `Maa Zero.exe`、`MaaZero.png`、`controllers`、`maafw`、`resource` 和 `interface.json` 的相对位置。电脑需有 WebView2。MuMu 自带 ADB 时可直接使用。
2. 在 MuMu 内完成游戏首次登录。使用 16:9 横屏，默认端口为 `127.0.0.1:16384`。其他 MuMu 实例请将包内 `interface.json` 的 `custom.config.serial` 改为对应的本机回环地址。
3. 双击 `Maa Zero.exe`。MXU 2.13.1 在 Windows 启动时会请求管理员权限，取消后可用普通权限继续。选择「MuMu 多屏」。该控制器只连接配置的本机实例，游戏没有在前台时请勾选启动任务。
4. 初始队列为空。在添加任务面板应用「日常队列」或「悬赏 3 次与清障 2 次」，逐项勾选。送礼另需打开「是否赠送」并选择角色。两组作战最多消耗 150 精神力。预设中的任务均默认关闭，MXU 会保存你之后的勾选和排序，运行前请复核。
5. MXU 按队列顺序执行。手动编辑时请将启动放最前、领奖放最后。仅选关后还要继续领奖时，开启「等待回首页」，选关后手动返回首页即可继续。等待期间只识别首页，最长 15 分钟。

连接时若指定实例未在线，MuMu 多屏控制器会尝试一次 `adb connect` 并复查状态。截图优先读取原始像素，兼容模式使用 PNG。每张有效截图最多用于一次输入，超过 10 秒或触摸屏、截图屏、分辨率、前台窗口不匹配时拒绝输入。请勿在运行期间手动操作或同时使用多个控制窗口。断线后请确认游戏画面和已执行的操作，再重新连接。

MXU 和 Python 队列窗口分别管理配置。MXU 使用通用任务日志，Python 窗口另有逐条航务进度和失败恢复功能。

### 找不到 ADB 时

MuMu 多屏控制器和 Python 启动器依次检查 `MAA_ZERO_ADB` 指定的绝对路径、程序目录下的 `adb/platform-tools` 和 `platform-tools`、PATH、MuMu 注册表安装目录、Android SDK。显式指定的路径无效时停止。Python 命令行的 `--adb` 优先级最高。

若电脑没有可用的 ADB，可双击 `Install-ADB.cmd`。确认许可后从 Google 下载 Platform-Tools 37.0.0，核对 SHA-256 后解压到本目录的 `adb/platform-tools`。不会覆盖已有目录或修改系统 PATH。完成后重启 Maa Zero。也可手动解压[官方平台工具](https://developer.android.com/tools/releases/platform-tools)到程序目录。

## Python 队列窗口和命令行

在 MuMu 中完成首次登录，保持 16:9 横屏。开发环境为 1920 × 1080、Python 3.14 和 MaaFw 6.0.0。在项目目录打开 PowerShell 运行以下命令。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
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
| 启动游戏 | 识别标题、唤醒待机或从主航线章节地图返回。首次看到首页后等待 3.5 秒再确认。识别到加载时等待最多 15 分钟，识别到游戏资源下载提示及预计大小时自动确认一次，可能消耗流量。登录仍需手动完成。 |
| 查看每日航务进度 | 查看上下两屏并输出识别到的进度，不代替执行任务，不领奖。 |
| 是否赠送 | 选择角色后核对详情页和赠送面板的名字。剩余次数为 5/5 时赠送游戏预选礼物一件，核对变为 4/5。若剩余 0 至 4 次则跳过。仅使用通讯里的送礼面板，不聊天。 |
| 商店 | 只处理标有「免费」的每日登录礼遇，售罄即返回。不购买商品，不执行花费 10000 贝里的航务。 |
| 战斗 | 可查看主航线、协力试炼，或选择悬赏·1 至 2、清障·1、长街·1 至 4、倨傲·1 至 4、怒锁·1，共 12 关。请先确认关卡已解锁。 |
| 自动推主线并跳过剧情 | 从当前进度推关，默认 1 关。可选 1 至 99 关或推到精神力不足。只在这个任务中跳过主线剧情。 |
| 领取手记每日搜获 | 独立勾选。依次检查每日搜获和远洋馈赠。只有「一键领取」显示正数才点击，每页最多一次，复核数量消失后继续。不切换周常、不提升里程、不解锁图志。旧队列可通过「添加任务」加入。 |
| 统一领取每日航务 | 核对上下两屏，领取后重新读列表。按当前活跃分数和档位标签判断每一档，只领取达标奖励。不会打开手记或补做任务。 |

### 自动推主线并跳过剧情

在「添加任务」中单独勾选。原「协力试炼与主航线」中的「主航线」仍只导航。请先设置好游戏内编队与自动战斗。队列可以从首页、主航线总图或没有展开详情的章节地图开始。

第一关从总图的「当前进度」进入。任务在本次运行中记录章节和关号。通关后，直接在章节地图识别黄色「当前」旁的关号，匹配同章下一关才点击，再核对详情。找不到标记、章节变化或关号不符时返回总图重新定位。下次启动重新读游戏进度，不沿用上次的关号。

剧情关也计入关数上限，战斗中的剧情不另计。只允许显示消耗 10 精神力的主线作战。失败停在结算页，不重试、不补充、不改编队。关数用完或精神力不足会尝试回首页。遇到不认识的页面、剧情选项或费用时，请观察提示并手动处理。识别范围为 1 至 99 章、每章 1 至 99 关。

### 协力试炼作战模式

- **仅选关** 为默认值，停在所选页面。若还有后续任务，本地启动器会等你手动回首页，最长 15 分钟。
- **指定次数** 可填 1 至 999，例如填 5 最多打五局。精神力不足 30 时提前结束。
- **刷到精神力不足** 每局结算后重新识别剩余精神力，低于 30 即停止，不补体力、不等待恢复。

连刷由 Maa Zero 逐局执行。请事先在游戏内选好编队和战斗设置。脚本核对关卡、精神力和 30 点消耗后进入编队页，再核对关卡和消耗，使用当前编队出战。战斗中不切换队伍、技能或倍速。只有识别到对应关卡「作战胜利」才退出结算并判断下一局。正常结束后自动回首页，继续已勾选的领奖。失败、识别超时或出现未知弹窗时停止队列。窗口的「停止」无法撤回已发出的点击。

## 命令行

任务按输入顺序执行，启动固定最前，领奖固定最后。同类任务可重复配置。下列带 `--dry-run` 的命令只预览队列，移除此参数才会实际执行并可能消耗资源。

```powershell
.\.venv\Scripts\python.exe run_zero.py start
.\.venv\Scripts\python.exe run_zero.py inspect
.\.venv\Scripts\python.exe run_zero.py main:3 --dry-run
.\.venv\Scripts\python.exe run_zero.py main:all --dry-run
.\.venv\Scripts\python.exe run_zero.py start gift shop battle award --recipient 洛无愿 --stage 悬赏·1 --times 5 --dry-run
.\.venv\Scripts\python.exe run_zero.py battle award --stage 清障·1 --until-empty --dry-run
.\.venv\Scripts\python.exe run_zero.py start battle:悬赏·1:3 battle:清障·1:2 award --dry-run
.\.venv\Scripts\python.exe run_zero.py battle:悬赏·1:3 battle:清障·1:all award --dry-run
.\.venv\Scripts\python.exe run_zero.py start battle:长街·2:2 battle:倨傲·1:1 journal award --dry-run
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
.\.venv\Scripts\python.exe tools/install.py v0.3.2 win x86_64 .\MXU-win-x86_64-v2.13.1.zip
```

## 验证范围

运行 `.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v` 执行离线队列测试。测试使用 MaaFramework 和模拟识别结果检查执行顺序、停止条件与点击次数，不连接设备。章节地图返回首页分支尚未实机点击验证。

若已手动连接 MuMu 且游戏在前台，可用下列命令验证原始截图、PNG 回退和输入前的屏幕检查。检查成功时仅执行 `echo`，不发送触摸事件。

```powershell
$env:ZERO_TEST_SERIAL = "127.0.0.1:16384"
cargo test --manifest-path controller/Cargo.toml --locked read_only_screen_guards -- --ignored --nocapture
```

已在 MuMu 验证五类试炼的 12 个关卡名、详情和 30 精神力消耗识别。仅悬赏·1 有此前的出战样本，其胜利画面来自玩家重新编队后的对局。连续作战与体力不足分支经过离线测试。MuMu 实测远洋馈赠一键领取成功，专用结算弹窗已用实机截图回放验证。每日航务已验证 80 活跃、前四档已领时正常退出。每日搜获及活跃档位有奖可领时的完整流程仍待实测。

项目基于 [MaaPracticeBoilerplate](https://github.com/MaaXYZ/MaaPracticeBoilerplate)，采用 [MIT 许可证](LICENSE)。
