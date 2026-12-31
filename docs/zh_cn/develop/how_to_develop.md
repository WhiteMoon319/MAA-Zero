# 开发 Maa Zero

## 准备环境

```powershell
git clone https://github.com/WhiteMoon319/MAA-Zero.git
Set-Location MAA-Zero
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r tools/requirements.txt
```

实机识别和打包还需要 OCR 模型。下载 [PP-OCRv6 small](https://download.maafw.xyz/MaaCommonAssets/OCR/ppocr_v6/ppocr_v6-small.zip)，解压到 `assets/resource/model/ocr/`，或执行以下命令从子模块复制。

```powershell
git submodule update --init assets/MaaCommonAssets
.\.venv\Scripts\python.exe tools/configure.py
```

## 修改任务

| 位置 | 用途 |
| --- | --- |
| `assets/interface.json` | MXU 任务入口、参数、预设与项目信息 |
| `assets/resource/pipeline/` | 启动、航务、送礼、商店和作战流程 |
| `controller/src/` | Windows x64 MuMu 多屏控制器 |
| `zero_queue.py`、`run_zero.py`、`zero_settings.py` | 开发用任务队列、命令行和配置窗口 |
| `tools/install.py` | 安装资源、注入原生控制器、生成便携包 |

新增任务默认关闭。未选择的任务不得打开入口。识别坐标使用 1280 × 720 基准，消耗资源前核对当前页面和目标，结果不明确时停止。将每日航务领奖保留为独立的收尾任务。

## 离线验证

Windows 原生控制器需要 Rust MSVC 工具链和 Visual Studio C++ 生成工具。

```powershell
cargo test --locked --manifest-path controller/Cargo.toml
cargo build --release --locked --manifest-path controller/Cargo.toml
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 tools/validate_schema.py --schema-dir deps/tools
```

离线测试通过后再按 [README](../../../README.md) 构建。提交时说明验证范围，参考 [PR 规范](pull_request_guidelines.md) 和 [项目配置](custom_configure.md)。
