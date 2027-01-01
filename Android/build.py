"""Build a universal local test APK using the same PI and native libraries as CI."""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from verify import verify


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "build/mobile/MaaFwApp"
SHELL_TAG = "v0.4.2"
FRAMEWORK_TAG = "v6.0.0"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def build(tag):
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[\w.-]+)?", tag):
        raise ValueError("示例版本号 v0.3.2-preview.3")
    run(sys.executable, ROOT / "tools/install.py", tag, "android", "universal")
    marker = APP / ".shell-tag"
    if not marker.exists():
        APP.mkdir(parents=True, exist_ok=True)
        if any(APP.iterdir()):
            raise RuntimeError(f"已存在未知版本工程，请先移走 {APP}")
        archive = APP.parent / f"MaaFwApp-{SHELL_TAG}.tar.gz"
        run("gh", "release", "download", SHELL_TAG, "-R", "Aliothmoon/MaaFwApp",
            "--archive", "tar.gz", "-O", archive, "--clobber")
        run("tar", "-xzf", archive, "--strip-components=1", "-C", APP)
        marker.write_text(SHELL_TAG)
    if marker.read_text().strip() != SHELL_TAG:
        raise RuntimeError(f"MaaFwApp 版本已变化，请先移走 {APP}")
    cache = APP / ".maa-cache"
    cache.mkdir(exist_ok=True)
    for arch in ("aarch64", "x86_64"):
        name = f"MAA-android-{arch}-{FRAMEWORK_TAG}.zip"
        if not (cache / name).is_file():
            run("gh", "release", "download", FRAMEWORK_TAG, "-R", "MaaXYZ/MaaFramework",
                "-p", name, "-D", cache)
    run(sys.executable, "scripts/setup_maa_framework.py", "--skip-download", "--tag", FRAMEWORK_TAG, cwd=APP)
    env = dict(os.environ, PI_PROFILE=str(ROOT / "Android/pi-profile.yaml"), BUILD_VERSION_NAME=tag[1:])
    run(APP / ("gradlew.bat" if os.name == "nt" else "gradlew"),
        "--init-script", ROOT / "Android/application-id.gradle", ":app:assembleDebug",
        "--max-workers=4", cwd=APP, env=env)
    apk, = (APP / "app/build/outputs/apk/debug").glob("*.apk")
    verify(apk, "universal", tag)
    dest = ROOT / f"build/MaaZero-android-universal-{tag}-debug.apk"
    shutil.copy2(apk, dest)
    print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    build(parser.parse_args().version)
