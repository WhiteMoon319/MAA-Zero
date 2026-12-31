"""Run the actual MaaFramework graph with synthetic recognition and no device."""
import json
import time
import unittest

import numpy as np
from maa.controller import CustomController
from maa.define import LoggingLevelEnum
from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit

from zero_queue import ASSETS, ROOT, Task, cases


class OfflineController(CustomController):
    def connect(self):
        return True

    def get_features(self):
        return 0

    def request_uuid(self):
        return "offline"

    def screencap(self):
        return np.zeros((720, 1280, 3), dtype=np.uint8)

    def click(self, x, y):
        self.clicks.append((x, y))
        return True


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Toolkit.init_option(str(ROOT))
        Tasker.set_stdout_level(LoggingLevelEnum.Off)
        Tasker.set_save_on_error(False)
        cls.resource = Resource()
        path = ASSETS / "resource/pipeline"
        cls.graph = {}
        for file in path.glob("*.json"):
            cls.graph.update(json.loads(file.read_text(encoding="utf8")))
        cls.controller = OfflineController()
        cls.tasker = Tasker()
        if not (cls.resource.post_pipeline(path).wait().succeeded
                and cls.controller.post_connection().wait().succeeded
                and cls.tasker.bind(cls.resource, cls.controller)):
            raise RuntimeError("离线控制器初始化失败")

    def replay(self, entry, options, misses=(), success=True):
        self.controller.clicks = []
        # Preserve next, max_hit and the actions themselves. Only substitute the
        # screen recognizers and shorten delays, including the manual wait.
        override = {name: {**options.get(name, {}), "recognition": "DirectHit",
                           "inverse": name in misses, "pre_delay": 0, "post_delay": 0,
                           "timeout": 150, "rate_limit": 20}
                    for name in self.graph}
        job = self.tasker.post_task(entry, override)
        deadline = time.monotonic() + 8
        while not job.done:
            if time.monotonic() > deadline:
                self.tasker.post_stop().wait()
                self.fail("Pipeline 未正常终止")
            time.sleep(0.01)
        job.wait()
        nodes = [n.name for n in job.get().nodes if n.completed]
        self.assertEqual(job.succeeded, success, nodes)
        return nodes

    def test_unselected_never_opens_module(self):
        for name, options, expected in [
            ("Battle", cases("战斗入口")["未选择"], ["Battle"]),
            ("Gift", cases("是否赠送")["No"], ["Gift"]),
            ("Gift", {**cases("是否赠送")["Yes"], **cases("赠送角色")["未选择"]},
             ["Gift", "GiftArmed"]),
        ]:
            self.assertEqual(self.replay(name, options), expected)
            self.assertEqual(self.controller.clicks, [])

    def test_preview_wait_is_passive(self):
        for stage in ("主航线", "协力试炼", "悬赏·1", "清障·1"):
            with self.subTest(stage=stage):
                entry, options = Task("Battle", stage=stage).compile()
                plain = self.replay(entry, options)
                self.assertEqual(plain[-1], "BattlePreview")
                self.assertNotIn("BattleRound", plain)
                count = len(self.controller.clicks)
                options.update(cases("等待回首页")["Yes"])
                self.assertEqual(self.replay(entry, options), plain + ["WaitAfterBattle", "ZeroHome"])
                self.assertEqual(len(self.controller.clicks), count)
                self.assertEqual(self.replay(entry, options, ["ZeroHome"], success=False),
                                 plain + ["WaitAfterBattle"])
                self.assertEqual(len(self.controller.clicks), count)

    def test_repeat_limit_and_energy_stop(self):
        for stage, times in (("悬赏·1", 3), ("清障·1", 2)):
            entry, options = Task("Battle", stage=stage, mode="指定次数", times=str(times)).compile()
            nodes = self.replay(entry, options, ["BattleLow"])
            for name in ("BattleRound", "BattleDeploy", "BattleWon"):
                self.assertEqual(nodes.count(name), times, nodes)
            self.assertEqual(nodes[-3:], ["BattleLimit", "BattleHome", "ZeroHome"])
            entry, options = Task("Battle", stage=stage, mode="刷到精神力不足").compile()
            nodes = self.replay(entry, options, ["BattleRound"])
            self.assertNotIn("BattleDeploy", nodes)
            self.assertEqual(nodes[-3:], ["BattleLow", "BattleHome", "ZeroHome"])

    def test_unknown_result_never_redeploys(self):
        entry, options = Task("Battle", stage="悬赏·1", mode="指定次数", times="3").compile()
        nodes = self.replay(entry, options, ["BattleWon", "BattleFailed"], success=False)
        self.assertEqual(nodes.count("BattleDeploy"), 1)
        self.assertNotIn("BattleHome", nodes)

    def test_chapter_home_is_only_reachable_from_startup(self):
        callers = {name for name, node in self.graph.items()
                   if "ZeroChapterHome" in node.get("next", [])}
        self.assertEqual(callers, {"ZeroWait", "ZeroWake"})
        nodes = self.replay("ZeroWait", {}, ["ZeroHome", "ZeroEnter", "ZeroWake"], success=False)
        self.assertEqual(nodes, ["ZeroWait", "ZeroChapterHome"])
        self.assertEqual(self.controller.clicks, [(235, 42)])
        self.assertEqual(self.replay("ZeroWait", {}), ["ZeroWait", "ZeroHome"])
        self.assertEqual(self.controller.clicks, [])
