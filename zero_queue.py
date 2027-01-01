import json
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets" if (ROOT / "assets/interface.json").is_file() else ROOT
INTERFACE = json.loads((ASSETS / "interface.json").read_text(encoding="utf-8"))
TASK_NAMES = {item["entry"]: item["name"] for item in INTERFACE["task"]}
FIGHT_STAGES = {
    item["name"] for item in INTERFACE["option"]["战斗入口"]["cases"]
    if "作战模式" in item.get("option", [])
}
PINNED = ("ZeroStart", "Award")
DEFAULT_SERIAL = "127.0.0.1:16384"


def cases(option):
    return {item["name"]: item["pipeline_override"] for item in INTERFACE["option"][option]["cases"]}


@dataclass
class Task:
    entry: str
    name: str = ""
    recipient: str = "未选择"
    stage: str = "未选择"
    mode: str = "仅选关"
    times: str = "1"
    enabled: bool = False
    advance: str = "指定关数"
    stages: str = "1"

    @property
    def title(self):
        return self.name.strip() or TASK_NAMES.get(self.entry, self.entry)

    @property
    def summary(self):
        if self.entry == "Mainline":
            return f"最多 {self.stages} 关" if self.advance == "指定关数" else self.advance
        if self.entry == "Gift":
            return f"{self.recipient} · 1 件"
        if self.entry == "Battle":
            mode = f"最多 {self.times} 次" if self.mode == "指定次数" else self.mode
            return f"{self.stage} · {mode}"
        return ""

    @property
    def label(self):
        return " · ".join(filter(None, (self.title, self.summary)))

    def copy(self):
        return replace(self, name=self.title + " (副本)", enabled=False)

    def compile(self):
        if self.entry not in TASK_NAMES:
            raise ValueError("任务名称无效")
        override = {}
        if self.entry == "Mainline":
            if self.advance not in cases("主线推进"):
                raise ValueError("请选择主线推进方式")
            override.update(cases("主线推进")[self.advance])
            if self.advance == "指定关数":
                if not (self.stages.isascii() and self.stages.isdecimal()
                        and len(self.stages) <= 2 and not self.stages.startswith("0")):
                    raise ValueError("主线关数须为 1 至 99 的整数")
                override["MainCurrent"] = {"max_hit": int(self.stages)}
        elif self.entry == "Gift":
            if self.recipient == "未选择" or self.recipient not in cases("赠送角色"):
                raise ValueError("请选择赠送角色")
            override.update(cases("是否赠送")["Yes"])
            override.update(cases("赠送角色")[self.recipient])
        elif self.entry == "Battle":
            if self.stage == "未选择" or self.stage not in cases("战斗入口"):
                raise ValueError("请选择战斗入口")
            if self.mode not in cases("作战模式"):
                raise ValueError("请选择作战模式")
            if self.mode != "仅选关" and self.stage not in FIGHT_STAGES:
                raise ValueError("自动作战必须选择具体关卡")
            override.update(cases("战斗入口")[self.stage])
            override.update(cases("作战模式")[self.mode])
            if self.mode == "指定次数":
                if not (self.times.isdecimal() and len(self.times) <= 3 and 1 <= int(self.times) <= 999):
                    raise ValueError("作战次数须为 1 至 999 的整数")
                override["BattleRound"] = {"max_hit": int(self.times)}
        return self.entry, deepcopy(override)


def select_rows(rows, scope="all", index=0):
    if scope not in ("all", "one", "from"):
        raise ValueError("未知的执行范围")
    return [i for i, row in enumerate(rows) if row.enabled is True and (
        scope == "all" or (scope == "one" and i == index) or (scope == "from" and i >= index)
    )]


def compile_rows(rows, indices):
    result = []
    for i in indices:
        if rows[i].enabled is not True:
            raise ValueError("请先勾选要执行的任务")
        try:
            result.append(rows[i].compile())
        except ValueError as exc:
            raise ValueError(f"第 {i + 1} 项「{rows[i].title}」{exc}") from exc
    return result


def build_queue(tasks, recipient="未选择", stage="未选择", times=None, until_empty=False):
    if times is not None and (type(times) is not int or until_empty):
        raise ValueError("请选择指定次数或刷到精神力不足")
    if (times is not None or until_empty) and "Battle" not in tasks:
        raise ValueError("自动作战必须勾选战斗")
    mode = "刷到精神力不足" if until_empty else "指定次数" if times is not None else "仅选关"
    rows = [Task(entry, recipient=recipient, stage=stage, mode=mode, times=str(times), enabled=True)
            for entry in tasks]
    normalize(rows)
    return compile_rows(rows, select_rows(rows))


def normalize(rows):
    for key in PINNED:
        if sum(row.entry == key for row in rows) > 1:
            raise ValueError(f"「{TASK_NAMES[key]}」只能有一项")
    rows.sort(key=lambda row: {"ZeroStart": -1, "Award": 1}.get(row.entry, 0))


def move_row(rows, source, target):
    if rows[source].entry in PINNED:
        return source
    first = int(rows[0].entry == "ZeroStart")
    last = len(rows) - 1 - int(rows[-1].entry == "Award")
    target = min(last, max(first, target))
    rows.insert(target, rows.pop(source))
    return target


def load_profiles(path):
    if not path.exists():
        legacy = path.with_name("zero.json")
        old = json.loads(legacy.read_text(encoding="utf-8")) if legacy.exists() else {}
        rows = [Task(entry) for entry in TASK_NAMES]
        for row in rows:
            if row.entry == "Gift" and old.get("recipient") in cases("赠送角色"):
                row.recipient = old["recipient"]
            if row.entry == "Battle" and old.get("stage") in cases("战斗入口"):
                row.stage = old["stage"]
        return old.get("serial", DEFAULT_SERIAL), "日常", {"日常": rows}

    data = json.loads(path.read_text(encoding="utf-8"))
    profiles = {}
    for name, items in data["profiles"].items():
        rows = []
        for item in items:
            if item["entry"] not in TASK_NAMES:
                raise ValueError("配置中有未知任务")
            row = Task(**item)
            row.enabled = False
            if any(not isinstance(v, str) for k, v in asdict(row).items() if k != "enabled"):
                raise ValueError("任务参数格式无效")
            rows.append(row)
        normalize(rows)
        profiles[name] = rows
    if data["active"] not in profiles:
        raise ValueError("当前方案不存在")
    return data["serial"], data["active"], profiles


def save_profiles(path, serial, active, profiles):
    data = {"serial": serial, "active": active, "profiles": {
        name: [asdict(replace(row, enabled=False)) for row in rows]
        for name, rows in profiles.items()
    }}
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        json.dump(data, stream, ensure_ascii=False, indent=2)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
