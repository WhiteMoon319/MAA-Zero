# Maa Zero 常见问题

## MuMu 已打开，为什么连接不上？

Windows x64 版请选择「MuMu 多屏」。确认模拟器已开启 ADB，且 `adb.exe` 已加入 PATH。默认连接 `127.0.0.1:16384`，多开实例请在 `interface.json` 的 `custom.config.serial` 中填写对应的本机地址。

## 已连接，为什么没有开始任务？

新队列和预设中的任务默认关闭。先勾选需要的项目，并确认游戏已登录且横屏比例为 16:9。未勾选启动时，请先手动回到主页面。送礼需要打开赠送开关并选择角色，作战需要指定入口。

## 如何只选关，不自动出战？

在「协力试炼与主航线」里选定关卡，保留「仅选关」。若还有后续任务，在 MXU 中开启「等待回首页」，处理完后手动回到首页。等待期间不会点击。

## 识别结果不确定时怎么办？

停止队列，核对游戏内的精神力、赠送次数和奖励状态，再决定是否重试。可以向 [Maa Zero 反馈问题](https://github.com/WhiteMoon319/MAA-Zero/issues/new/choose)，附上任务顺序、出错时间和脱敏后的日志片段。请遮住 UID、账号和密钥。

## 从源码运行时缺少 OCR 模型怎么办？

按 [开发说明](how_to_develop.md) 准备模型。检查 `assets/resource/model/ocr/` 中是否直接包含 `det.onnx`、`rec.onnx` 和 `keys.txt`。打包版的对应目录为 `resource/model/ocr/`。
