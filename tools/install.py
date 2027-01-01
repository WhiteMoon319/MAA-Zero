from pathlib import Path

import hashlib
import shutil
import subprocess
import sys
import zipfile
from importlib.metadata import distribution
from tempfile import TemporaryDirectory

try:
    import jsonc
except ModuleNotFoundError as e:
    raise ImportError(
        "Missing dependency 'json-with-comments' (imported as 'jsonc').\n"
        f"Install it with:\n  {sys.executable} -m pip install json-with-comments\n"
        "Or add it to your project's requirements."
    ) from e

from configure import configure_ocr_model
from mainline import compile_mainline


working_dir = Path(__file__).parent.parent.resolve()
windows_exe = "Maa Zero.exe"
icon = "MaaZero.png"
install_path = working_dir / Path("install")
version = len(sys.argv) > 1 and sys.argv[1] or "v0.0.1"

# the first parameter is self name
if sys.argv.__len__() < 4:
    print("Usage: python install.py <version> <os> <arch>")
    print("Example: python install.py v1.0.0 win x86_64")
    sys.exit(1)

os_name = sys.argv[2]
arch = sys.argv[3]
native_mumu = os_name == "win" and arch == "x86_64"
portable = len(sys.argv) == 5
if portable:
    install_path = working_dir / "build" / "MaaZero-win-x86_64"
elif os_name == "android":
    install_path = working_dir / "build" / "android" / "pi"


def install_windows_exe(source):
    with TemporaryDirectory(dir=install_path) as temp:
        branded = Path(temp) / windows_exe
        subprocess.run(["node", working_dir / "tools/embed_windows_icon.mjs", source, branded], check=True)
        branded.replace(install_path / windows_exe)


def install_local_windows(archive):
    if not native_mumu or sys.platform != "win32":
        raise ValueError("本地 MXU 构建仅支持 Windows x64")
    with open(archive, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != "c407c2336f4cab44cf0c681a0d99ef6dc2fc3b80cabb6c98a4b01f8f369bc980":
        raise ValueError("请使用官方 MXU-win-x86_64-v2.13.1.zip")
    fw = distribution("MaaFw")
    if fw.version.lstrip("v") != "6.0.0" or not fw.locate_file("maa/bin/MaaFramework.dll").is_file():
        raise ValueError("请安装 Windows 版 MaaFw 6.0.0")
    install_path.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z, TemporaryDirectory() as temp:
        install_windows_exe(z.extract("mxu.exe", temp))
        (install_path / "MXU-LICENSE").write_bytes(z.read("LICENSE"))
    runtime = install_path / "maafw"
    shutil.copytree(fw.locate_file("maa/bin"), runtime, dirs_exist_ok=True)
    shutil.copytree(distribution("MaaAgentBinary").locate_file("MaaAgentBinary"),
                    runtime / "MaaAgentBinary", dirs_exist_ok=True)
    license_path = next(f for f in fw.files if str(f).endswith("/licenses/LICENSE.md"))
    shutil.copy2(fw.locate_file(license_path), runtime / "LICENSE.md")


def install_deps():
    if not (working_dir / "deps" / "bin").exists():
        print('Please download the MaaFramework to "deps" first.')
        print('请先下载 MaaFramework 到 "deps"。')
        sys.exit(1)

    shutil.copytree(
        working_dir / "deps" / "bin",
        install_path / "maafw",
        ignore=shutil.ignore_patterns("*.node", "*MaaPiCli*"),
        dirs_exist_ok=True,
    )
    shutil.copytree(
        working_dir / "deps" / "share" / "MaaAgentBinary",
        install_path / "maafw" / "MaaAgentBinary",
        dirs_exist_ok=True,
    )


def install_resource():

    configure_ocr_model()

    shutil.copytree(
        working_dir / "assets" / "resource",
        install_path / "resource",
        dirs_exist_ok=True,
    )
    path = install_path / "resource/pipeline/mainline.json"
    graph = compile_mainline(jsonc.loads(path.read_text(encoding="utf-8")))
    path.write_text(jsonc.dumps(graph, ensure_ascii=False, indent=4), encoding="utf-8")
    shutil.copy2(
        working_dir / "assets" / "interface.json",
        install_path,
    )

    with open(install_path / "interface.json", "r", encoding="utf-8") as f:
        interface = jsonc.load(f)

    interface["version"] = version
    shutil.copy2(working_dir / "assets" / icon, install_path)
    if os_name == "android":
        interface["welcome"] = (working_dir / "Android/welcome.md").read_text(encoding="utf-8")
        interface["license"] = (
            "[Maa Zero 资源](https://github.com/WhiteMoon319/MAA-Zero) · MIT\n\n"
            "[MaaFwApp](https://github.com/Aliothmoon/MaaFwApp/tree/v0.4.2) · AGPL-3.0\n\n"
            "[MaaFramework](https://github.com/MaaXYZ/MaaFramework) · LGPL-3.0"
        )
    if native_mumu:
        interface["welcome"] += (
            "\n\nMuMu 多屏会自动查找模拟器自带的 ADB。若电脑没有可用的 ADB，"
            "请运行程序目录里的 `Install-ADB.cmd`，完成后重启 Maa Zero。"
        )
        plugin = working_dir / "controller" / "target" / "release" / "zero_mumu.dll"
        if not plugin.is_file():
            raise FileNotFoundError("请先执行 cargo build --manifest-path controller/Cargo.toml --release --locked")
        folder = install_path / "controllers"
        folder.mkdir(exist_ok=True)
        shutil.copy2(plugin, folder)
        interface["controller"].insert(0, {
            "name": "MuMu 多屏",
            "type": "Custom",
            "platforms": ["windows"],
            "display_short_side": 720,
            "custom": {"library": "controllers/zero_mumu.dll", "config": {"serial": "127.0.0.1:16384"}},
        })

    with open(install_path / "interface.json", "w", encoding="utf-8") as f:
        jsonc.dump(interface, f, ensure_ascii=False, indent=4)


def install_chores():
    if os_name == "win":
        shutil.copy2(working_dir / "Install-ADB.cmd", install_path)
    if os_name == "win" and not portable:
        for filename in ("Maa Zero.cmd", "run_zero.py", "zero_settings.py", "zero_queue.py", "requirements.txt"):
            shutil.copy2(working_dir / filename, install_path)
    readme = (working_dir / "README.md").read_text(encoding="utf-8")
    (install_path / "README.md").write_text(readme.replace(f"assets/{icon}", icon), encoding="utf-8")
    shutil.copy2(
        working_dir / "LICENSE",
        install_path,
    )


def install_agent():
    shutil.copytree(
        working_dir / "agent",
        install_path / "agent",
        dirs_exist_ok=True,
    )


if __name__ == "__main__":
    if portable:
        install_local_windows(sys.argv[4])
    elif os_name != "android":
        install_deps()
        if os_name == "win":
            install_windows_exe(install_path / windows_exe)
    install_resource()
    install_chores()
    if not portable and os_name != "android":
        install_agent()
    if portable:
        archive = install_path.with_suffix(".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            for name in (windows_exe, icon, "interface.json", "LICENSE", "MXU-LICENSE", "README.md",
                         "Install-ADB.cmd", "controllers", "resource", "maafw"):
                item = install_path / name
                for f in sorted(item.rglob("*")) if item.is_dir() else [item]:
                    if f.is_file():
                        z.write(f, f.relative_to(install_path.parent))
        print(f"Portable archive: {archive}")

    print(f"Install to {install_path} successfully.")
