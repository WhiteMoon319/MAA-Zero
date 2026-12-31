import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from threading import Event

from maa.context import ContextEventSink
from maa.controller import AdbController
from maa.define import LoggingLevelEnum, MaaAdbInputMethodEnum, MaaAdbScreencapMethodEnum
from maa.event_sink import NotificationType
from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit


from zero_queue import (
    ASSETS, DEFAULT_SERIAL, ROOT, TASK_NAMES, Task, build_queue, cases, compile_rows, normalize, select_rows,
)


GAME = "cn.yomio.zeroera/com.yomio.zeroera.CustomUnityPlayerActivity"


class Cancelled(RuntimeError):
    pass


def check_stop(stop):
    if stop.is_set():
        raise Cancelled("队列已停止。")


def shell(adb, serial, *args):
    result = subprocess.run(
        [adb, "-s", serial, "shell", *args],
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        capture_output=True, timeout=15, encoding="utf-8", errors="replace",
    )
    if result.returncode or "Error:" in result.stderr:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "ADB 命令失败")
    return result.stdout


def game_display(adb, serial):
    windows = shell(adb, serial, "dumpsys", "window", "displays")
    logical = None
    for line in windows.splitlines():
        header = re.search(r"Display: mDisplayId=(\d+)", line)
        if header:
            logical = header[1]
        if "mCurrentFocus=" in line and GAME in line:
            return logical
    return None


def launch(adb, serial, activity, stop, log):
    logical = game_display(adb, serial)
    if logical is None:
        if not activity:
            raise RuntimeError("游戏不在前台，未选择启动游戏。")
        check_stop(stop)
        log("正在启动《赤潮：零纪元》…")
        shell(adb, serial, "am", "start", "-n", activity)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if logical is not None:
            displays = shell(adb, serial, "dumpsys", "display")
            for block in re.split(r"(?m)^\s*mDisplayId=", displays):
                if block.splitlines()[:1] == [logical]:
                    physical = re.search(r"mPrimaryDisplayDevice=.*?\(local:(\d+)\)", block)
                    if physical:
                        return logical, physical[1]
        stop.wait(1)
        check_stop(stop)
        logical = game_display(adb, serial)
    raise RuntimeError("未找到游戏的 Unity 窗口和对应屏幕，请检查 MuMu 或首次启动提示。")


def report_progress(nodes, log=print):
    found = {}
    for node in nodes:
        if node.name not in ("InspectTop", "InspectBottom"):
            continue
        fields = node.recognition.best_result.sub_results[1:]
        texts = [getattr(field.best_result.sub_results[0].best_result, "text", "") for field in fields]
        for title, value in zip(texts[::2], texts[1::2]):
            if title and re.fullmatch(r"\d+/\d+", value):
                found[title] = value
    for title, value in found.items():
        log(f"  {title}  {value}")
    if len(found) < 6:
        log(f"仅识别到 {len(found)} 条进度，未识别的项目不推断完成状态。")


class BattleProgress(ContextEventSink):
    def __init__(self, log=print):
        self.log = log
        self.wins = 0

    def on_node_action(self, context, noti_type, detail):
        if noti_type != NotificationType.Succeeded:
            return
        if detail.name == "BattleDeploy":
            self.log(f"第 {self.wins + 1} 局已点击出战，等待结算。")
        elif detail.name == "BattleWon":
            self.wins += 1
            self.log(f"第 {self.wins} 局胜利，返回关卡核对精神力。")


def submit(tasker, entry, override, stop):
    check_stop(stop)
    job = tasker.post_task(entry, override)
    while not job.done:
        if stop.wait(0.1):
            tasker.post_stop().wait()
            raise Cancelled("队列已停止。")
    check_stop(stop)
    return job.wait()


class NavigationError(RuntimeError):
    pass


def execute(tasker, entry, override, stop=None, log=print):
    job = submit(tasker, entry, override, stop or Event())
    detail = job.get()
    nodes = [node for node in detail.nodes if node.completed] if detail else []
    names = [node.name for node in nodes]
    last = names[-1] if names else "无"
    if "BattleFailed" in names:
        raise RuntimeError("作战失败，已停止队列。")
    if not job.succeeded or not nodes:
        progress = f"已确认胜利 {names.count('BattleWon')} 局。" if entry == "Battle" else ""
        message = f"{entry} 未完成，最后成功节点为 {last}。{progress}"
        attempted = {node.name for node in detail.nodes} if detail else set()
        if not nodes or attempted.intersection({"BattleDeploy", "GiftSubmit", "ShopFree", "DailyClaim"}):
            raise RuntimeError(message)
        raise NavigationError(message)
    if entry == "Battle":
        if override["BattleDecision"]["next"] == ["BattlePreview"] and last == "BattlePreview":
            log("已打开选关页面，没有开战。")
            return
        if last != "ZeroHome" or not {"BattleLow", "BattleLimit"}.intersection(names):
            raise RuntimeError(f"作战结束于 {last}，无法确认完成状态。")
        reason = "精神力不足 30" if "BattleLow" in names else "已达到指定次数"
        log(f"本次胜利 {names.count('BattleWon')} 局，{reason}，已返回主页面。")
        return f"胜利 {names.count('BattleWon')} 局" if "BattleWon" in names else "体力不足"
    if last != "ZeroHome":
        raise RuntimeError(f"{entry} 结束于 {last}，没有确认主页面。")
    if entry == "Inspect":
        report_progress(nodes, log)
    elif entry == "Gift":
        if "GiftVerified" in names:
            log("赠送成功，剩余次数降至 4/5。")
        elif "GiftAlready" in names:
            log("今日已有赠送记录，跳过。")
            return "已跳过"
        else:
            raise RuntimeError("未能确认赠送状态。")
    elif entry == "Shop":
        if "ShopFree" not in names:
            log("免费礼遇已售罄。")
            return "已跳过"
        log("已领取免费礼遇。")
    elif entry == "Award":
        score = next((node.recognition.best_result.text for node in nodes if node.name == "DailyScore"), None)
        log(f"已确认 {names.count('DailyDismiss')} 次奖励弹窗。" + (f"本日活跃 {score}/100。" if score else ""))


def recover_home(tasker, entry, override, stop):
    routes = {
        "Inspect": ["DailyBack"],
        "Shop": ["ShopBack"],
        "Gift": ["GiftReturn", "GiftCloseHearts"],
        "Battle": ["BattleHome"],
    }
    if entry not in routes:
        return False
    route = {"next": ["ZeroHome", *routes[entry]], "timeout": 5000}
    job = submit(tasker, "RecoverHome", {**override, "RecoverHome": route}, stop)
    detail = job.get()
    return bool(job.succeeded and detail and detail.nodes and detail.nodes[-1].name == "ZeroHome"
                and detail.nodes[-1].completed)


def dispatch(tasker, queue, stop, log, status, recover=False):
    progress = BattleProgress(log)
    sink_id = tasker.add_context_sink(progress)
    try:
        for index, (entry, override) in enumerate(queue):
            check_stop(stop)
            progress.wins = 0
            status(index, "执行中")
            label = TASK_NAMES[entry]
            if entry == "Battle" and "BattleStage" in override:
                for stage, values in cases("战斗入口").items():
                    if values.get("BattleStage") == override["BattleStage"]:
                        label += f" · {stage}"
                        break
            log(f"[{index + 1}/{len(queue)}] {label}")
            try:
                result = execute(tasker, "ZeroWait" if entry == "ZeroStart" else entry, override, stop, log)
                if entry == "Battle" and override["BattleDecision"]["next"] == ["BattlePreview"] and index + 1 < len(queue):
                    status(index, "等回首页")
                    log("等待你手动返回主页面，最多 15 分钟，期间不点击。")
                    execute(tasker, "WaitAfterBattle", {}, stop, log)
                status(index, result or "已完成")
            except NavigationError as exc:
                if recover and index + 1 < len(queue) and recover_home(tasker, entry, override, stop):
                    log(f"{exc} 已确认回到首页，跳过此项。")
                    status(index, "失败跳过")
                    continue
                raise
    finally:
        if sink_id is not None:
            tasker.remove_context_sink(sink_id)
    log("所选任务已结束。")


def run(adb, serial, queue, *, stop=None, log=print, status=lambda i, state: None, recover=False):
    if not queue:
        return
    stop = stop or Event()
    check_stop(stop)
    if not serial.strip():
        raise ValueError("请填写模拟器地址")
    Toolkit.init_option(str(ROOT))
    Tasker.set_stdout_level(LoggingLevelEnum.Error)
    Tasker.set_save_on_error(False)
    resource = Resource()
    bundle = ASSETS / "resource"
    for filename in ("det.onnx", "keys.txt", "rec.onnx"):
        if not (bundle / "model" / "ocr" / filename).is_file():
            raise RuntimeError(f"缺少 OCR 文件 {filename}，请按 README 安装模型。")
    if not resource.post_bundle(bundle).wait().succeeded:
        raise RuntimeError("MaaFw 无法加载资源。")
    activity = None
    if queue[0][0] == "ZeroStart":
        activity = resource.get_node_data("ZeroStart")["action"]["param"]["package"]
    check_stop(stop)
    logical, physical = launch(adb, serial, activity, stop, log)
    log(f"已定位 {serial} 的游戏屏幕 {logical}，等待主页面…")
    prefix = ["{ADB}", "-s", "{ADB_SERIAL}"]
    touch = (
        f"dumpsys window displays | sed -n '/Display: mDisplayId={logical} /,/mCurrentFocus=/p' "
        f"| grep -F 'mCurrentFocus=Window' | grep -qF '{GAME}' && "
        f"input touchscreen -d {logical} swipe "
    )
    controller = AdbController(
        adb, serial,
        screencap_methods=MaaAdbScreencapMethodEnum.Encode,
        input_methods=MaaAdbInputMethodEnum.AdbShell,
        config={"command": {
            "ScreencapEncode": [*prefix, "exec-out", f"screencap -p -d {physical}"],
            "Click": [*prefix, "shell", touch + "{X} {Y} {X} {Y} 120"],
            "Swipe": [*prefix, "shell", touch + "{X1} {Y1} {X2} {Y2} {DURATION}"],
        }},
    )
    controller.set_screenshot_target_short_side(720)
    if not controller.post_connection().wait().succeeded:
        raise RuntimeError("MaaFw 连接失败，请检查 ADB 和游戏屏幕。")
    tasker = Tasker()
    if not tasker.bind(resource, controller) or not tasker.inited:
        raise RuntimeError("MaaFw 初始化失败。")
    dispatch(tasker, queue, stop, log, status, recover)


def cli_rows(tasks, recipient, stage, times, until_empty):
    commands = {"start": "ZeroStart", "inspect": "Inspect", "gift": "Gift", "shop": "Shop",
                "battle": "Battle", "award": "Award"}
    if (times is not None or until_empty or stage != "未选择") and "battle" not in tasks:
        raise ValueError("全局作战选项只能与单独的 battle 参数搭配")
    rows = []
    for token in tasks:
        match token.split(":"):
            case ["battle", target, count] if count == "all" or count.isdecimal():
                mode = "刷到精神力不足" if count == "all" else "指定次数"
                row = Task("Battle", stage=target, mode=mode, times=count)
            case ["battle"]:
                mode = "刷到精神力不足" if until_empty else "指定次数" if times is not None else "仅选关"
                row = Task("Battle", stage=stage, mode=mode, times=str(times))
            case [command] if command in commands:
                row = Task(commands[command], recipient=recipient)
            case _:
                raise ValueError(f"未知任务 {token}，指定关卡可用 battle:悬赏·1:3")
        row.enabled = True
        rows.append(row)
    normalize(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Maa Zero · 赤潮：零纪元")
    parser.add_argument(
        "tasks", nargs="*", metavar="TASK",
        help="可组合 start 启动、inspect 查进度、gift 送礼、shop 免费礼遇、battle 作战、award 领奖。多关卡可写 battle:悬赏·1:3 battle:清障·1:all",
    )
    parser.add_argument("--recipient", choices=list(cases("赠送角色")), default="未选择")
    parser.add_argument("--stage", choices=list(cases("战斗入口")), default="未选择")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--times", type=int, help="使用当前编队自动作战 1 至 999 次，每次消耗 30 精神力")
    mode.add_argument("--until-empty", action="store_true", help="连续作战到精神力不足 30，不补体力")
    parser.add_argument("--dry-run", action="store_true", help="仅显示选中的队列，不连接设备")
    parser.add_argument("--recover", action="store_true", help="导航失败时仅在确认已回首页后跳过此项")
    parser.add_argument("--adb", default="adb", help="ADB 可执行文件路径")
    parser.add_argument("--serial", default=DEFAULT_SERIAL, help="MuMu 的 ADB 地址")
    args = parser.parse_args()
    if not args.tasks:
        print("未选择任务，不连接设备。用 --help 查看选项。")
        return
    try:
        rows = cli_rows(args.tasks, args.recipient, args.stage, args.times, args.until_empty)
        queue = compile_rows(rows, select_rows(rows))
    except ValueError as error:
        parser.error(str(error))
    if args.dry_run:
        for row in rows:
            print(row.label)
        return
    adb = shutil.which(args.adb)
    if not adb:
        parser.error("找不到 adb，请用 --adb 指定路径。")
    try:
        run(adb, args.serial, queue, recover=args.recover)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        sys.exit(f"Maa Zero 执行失败，{error}")


if __name__ == "__main__":
    main()
