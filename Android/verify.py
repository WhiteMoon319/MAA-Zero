"""Check the APK payload after Gradle packaging, before distribution."""

import json
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile


def verify(apk, abi, tag):
    metadata = Path(apk).with_name("output-metadata.json")
    if json.loads(metadata.read_text(encoding="utf-8"))["applicationId"] != "com.whitemoon319.maazero":
        raise ValueError("Android 应用包名不正确")
    with ZipFile(apk) as package:
        for target in (["arm64-v8a", "x86_64"] if abi == "universal" else [abi]):
            for lib in ("MaaFramework", "MaaAndroidNativeControlUnit", "onnxruntime"):
                package.getinfo(f"lib/{target}/lib{lib}.so")
        archive = package.read("assets/pi.zip")
    with ZipFile(BytesIO(archive)) as pi:
        interface = json.loads(pi.read("interface.json"))
        if interface["version"] != tag or "Shizuku" not in interface["welcome"]:
            raise ValueError("APK 的项目版本或欢迎说明与安卓构建不一致")
        if interface.get("agent") or [c["type"] for c in interface["controller"]] != ["Adb"]:
            raise ValueError("安卓端需要单独的 Adb 声明，由本机控制器接管")
        tasks = interface["task"] + [t for p in interface["preset"] for t in p["task"]]
        if any(t.get("enabled", t.get("default_check")) is not False for t in tasks):
            raise ValueError("任务和预设必须默认关闭")
        nodes = {}
        for name in pi.namelist():
            if name.startswith("resource/pipeline/") and name.endswith(".json"):
                nodes.update(json.loads(pi.read(name)))
        for task in interface["task"]:
            if task["entry"] not in nodes:
                raise ValueError(task["entry"])
        start = nodes["ZeroStart"]
        if start["action"] != "StartApp" or start["package"].split("/")[0] != "cn.yomio.zeroera":
            raise ValueError("虚拟屏缺少游戏启动入口")
        if nodes["MainRemember14"]["anchor"]["MainExpected"] != "MainNext15":
            raise ValueError("主线关号未编译")
        for model in ("det.onnx", "rec.onnx", "keys.txt"):
            pi.getinfo("resource/model/ocr/" + model)
        for icon in ("current", "eye", "log", "play", "skip"):
            pi.getinfo(f"resource/image/mainline/{icon}.png")
        print(f"{abi} {tag}: {len(interface['task'])} tasks, {len(nodes)} nodes")


if __name__ == "__main__":
    verify(*sys.argv[1:])
