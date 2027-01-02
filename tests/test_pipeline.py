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

from zero_queue import ASSETS, FIGHT_STAGES, ROOT, Task, cases
from tools.mainline import compile_mainline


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

    def swipe(self, x1, y1, x2, y2, duration):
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
        self.assertEqual(len(FIGHT_STAGES), 12)
        for stage in ("主航线", "协力试炼", *sorted(FIGHT_STAGES)):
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
        for stage in sorted(FIGHT_STAGES):
            times = 3 if stage == "悬赏·1" else 2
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

    def test_mainline_story_and_limit(self):
        entry, options = Task("Mainline", stages="2").compile()
        nodes = self.replay(entry, options)
        self.assertEqual(nodes.count("MainStory"), 2)
        self.assertEqual(nodes.count("MainSkipConfirm"), 2)
        self.assertNotIn("MainDeploy", nodes)
        self.assertEqual(nodes[-2:], ["MainLimit", "ZeroHome"])
        nodes = self.replay(entry, options, ["MainSkipConfirm", "MainReward", "MainFinish"], success=False)
        self.assertEqual(nodes[-1], "MainSkip")
        self.assertNotIn((794, 521), self.controller.clicks)
        nodes = self.replay(entry, options, ["MainSkipConfirm", "MainReward"])
        self.assertEqual(nodes.count("MainFinish"), 2)
        self.assertNotIn((794, 521), self.controller.clicks)

    def test_mainline_uses_chapter_marker_and_falls_back_to_progress(self):
        entry, options = Task("Mainline", stages="2").compile()
        # Start on the chapter map. Go to the overview once, then take the
        # chapter shortcut. Simulate the overview match only on the first pass.
        options["MainLocate"] = {"max_hit": 1}
        nodes = self.replay(entry, options, ["MainOpen", "MainStartMap", "MainStory", "MainLow",
                                             "MainFailed", "MainReward"])
        self.assertEqual(nodes.count("MainRecord"), 2)
        self.assertEqual(nodes.count("MainNext"), 1)
        self.assertEqual(nodes.count("MainDeploy"), 2)
        self.assertNotIn("MainChapter", nodes)
        self.assertEqual(nodes[-2:], ["MainLimit", "ZeroHome"])
        self.assertEqual(self.graph["MainCurrent"]["next"][-1], "MainChapter")
        self.assertEqual(self.graph["MainChapter"]["next"], ["MainLocate"])

    def test_mainline_victory_low_energy_and_unrecognized_result(self):
        entry, options = Task("Mainline").compile()
        nodes = self.replay(entry, options, ["MainStory", "MainLow", "MainFailed", "MainReward"])
        self.assertEqual(nodes.count("MainDeploy"), 1)
        self.assertIn("MainWon", nodes)
        self.assertEqual(nodes[-2:], ["MainLimit", "ZeroHome"])
        nodes = self.replay(entry, options, ["MainStory"])
        self.assertEqual(nodes[-3:], ["MainLow", "MainLowHome", "ZeroHome"])
        self.assertNotIn("MainDeploy", nodes)
        nodes = self.replay(entry, options, ["MainStory", "MainLow", "MainWon", "MainFailed", "MainSkip"],
                            success=False)
        self.assertEqual(nodes.count("MainDeploy"), 1)
        self.assertEqual(nodes[-1], "MainWait")

    def test_mainline_does_not_open_other_modules(self):
        for name, node in self.graph.items():
            if name.startswith("Main"):
                for target in node.get("next", []):
                    self.assertTrue(target.startswith("Main") or target in ("ZeroHome", "[Anchor]MainFollowing"))
            else:
                self.assertFalse(any(target.startswith("Main") for target in node.get("next", [])))

    def test_packaged_mainline_keeps_the_expected_chapter_and_stage(self):
        import re
        graph = compile_mainline({k: v for k, v in self.graph.items() if k.startswith("Main")})
        self.assertEqual(graph["MainCurrent"]["next"], ["MainLocate", "[Anchor]MainSameChapter", "MainChapter"])
        self.assertEqual(graph["MainChapterId3"]["anchor"]["MainSameChapter"], "MainSameChapter3")
        self.assertEqual(graph["MainSameChapter3"]["next"], ["[Anchor]MainExpected", "MainChapter"])
        for stage in range(1, 99):
            target = graph[f"MainRemember{stage}"]["anchor"]["MainExpected"]
            shortcut = graph[target]
            pattern, = shortcut["all_of"][1]["expected"]
            self.assertTrue(re.fullmatch(pattern, f"3-{stage + 1}"))
            self.assertFalse(re.fullmatch(pattern, f"3-{stage}"))
            self.assertEqual(shortcut["next"], [f"MainRemember{stage + 1}"])
        self.assertEqual(graph["MainRemember99"]["anchor"]["MainExpected"], "MainChapter")
        self.assertIn("MainNext", self.graph)
        self.assertTrue(Resource().override_pipeline(graph))

    def test_chapter_home_is_only_reachable_from_startup(self):
        callers = {name for name, node in self.graph.items()
                   if "ZeroChapterHome" in node.get("next", [])}
        self.assertEqual(callers, {"ZeroWait"})
        nodes = self.replay("ZeroWait", {}, ["ZeroDownload", "ZeroHomeCandidate", "ZeroEnter", "ZeroWake",
                                             "ZeroManual", "ZeroLoading"], success=False)
        self.assertEqual(nodes, ["ZeroWait", "ZeroChapterHome", "ZeroWait"])
        self.assertEqual(self.controller.clicks, [(235, 42)])
        self.assertEqual(self.replay("ZeroWait", {}, ["ZeroDownload"]), ["ZeroWait", "ZeroHomeCandidate", "ZeroHome"])
        self.assertEqual(self.controller.clicks, [])

    def test_transient_home_is_not_enough(self):
        self.replay("ZeroWait", {}, ["ZeroDownload", "ZeroHome", "ZeroManual", "ZeroLoading"], success=False)
        self.assertEqual(self.controller.clicks, [])
        for key in ("ZeroManual", "ZeroLoading"):
            self.assertNotIn("action", self.graph[key])
            self.assertGreater(self.graph[key]["timeout"], 120000)

    def test_every_stage_checks_the_same_name_before_deploy_and_at_result(self):
        import re
        for stage in FIGHT_STAGES:
            options = cases("战斗入口")[stage]
            for key in ("TrialLabel", "BattleStage", "BattleTeamStage", "BattleResultStage"):
                pattern, = options[key]["expected"]
                self.assertEqual({name for name in FIGHT_STAGES if re.fullmatch(pattern, name)}, {stage})
        self.assertEqual(self.graph["TrialLevel"]["all_of"], ["TrialMapTitle", "TrialLabel"])
        self.assertEqual(self.graph["TrialReady"]["all_of"], ["BattleStage", "BattleCost"])

    def test_locked_reward_never_counts_as_claimed(self):
        import re
        for tier in range(20, 101, 20):
            gate = f"DailyReached{tier}"
            for key in (f"DailyChecked{tier}", f"DailyTier{tier}"):
                self.assertIn(gate, self.graph[key]["all_of"])
            page, label, score = self.graph[gate]["all_of"]
            self.assertEqual((page, label), ("DailyPage", f"DailyLabel{tier}"))
            for value in range(0, 121, 20):
                self.assertEqual(bool(re.fullmatch(score["expected"][0], str(value))), value >= tier)

    def test_download_returns_to_startup_once(self):
        nodes = self.replay("ZeroWait", {})
        self.assertEqual(nodes.count("ZeroDownload"), 1)
        self.assertEqual(self.controller.clicks, [(816, 525)])
        self.assertEqual(nodes[-1], "ZeroHome")

    def test_journal_checks_both_pages_before_claiming(self):
        for claim, page in [("JournalClaimDaily", "JournalDaily"), ("JournalClaimGifts", "JournalGifts")]:
            self.assertIn(page, self.graph[claim]["all_of"])
        nodes = self.replay("Journal", {}, ["JournalClaimDaily", "JournalClaimGifts"])
        self.assertEqual(nodes[-3:], ["JournalToGifts", "JournalDone", "ZeroHome"])
        self.assertNotIn((1116, 650), self.controller.clicks)
        nodes = self.replay("Journal", {})
        self.assertEqual(nodes.count("JournalReward"), 2)
        self.assertEqual(self.controller.clicks.count((1116, 650)), 2)
        self.assertEqual(nodes[-2:], ["JournalDone", "ZeroHome"])

    def test_journal_never_reclicks_an_unchanged_button(self):
        for missing in ("JournalToGifts", "JournalDone"):
            nodes = self.replay("Journal", {}, [missing, "JournalReward"], success=False)
            self.assertEqual(nodes.count("JournalClaimDaily"), 1)
            self.assertEqual(nodes.count("JournalClaimGifts"), int(missing == "JournalDone"))

    def test_activity_stops_at_current_score(self):
        for score in range(0, 101, 20):
            misses = [f"DailyStop{tier}" for tier in range(0, score, 20)]
            nodes = self.replay("DailyPending", {}, misses)
            self.assertEqual(nodes[-3:], ["DailyScore", "DailyBack", "ZeroHome"])
            self.assertEqual("DailyScroll100" in nodes, score == 100)
            self.assertEqual([node for node in nodes if node.startswith("DailyChecked")],
                             [f"DailyChecked{tier}" for tier in range(20, score + 1, 20)])

    def test_activity_requires_check_after_claim(self):
        nodes = self.replay("DailyPending", {}, ["DailyStop0", "DailyChecked20"], success=False)
        self.assertEqual(nodes[-2:], ["DailyTier20", "DailyTierDismiss"])
        self.assertEqual(self.controller.clicks.count((465, 636)), 1)

    def test_daily_scans_both_pages_before_tiers(self):
        claims = ["DailyClaim", *[f"DailyClaim{n}" for n in range(2, 7)]]
        nodes = self.replay("DailyCheck", {}, claims)
        self.assertEqual(nodes, ["DailyCheck", "DailyScanBottom", "DailyPending", "DailyStop0",
                                 "DailyScore", "DailyBack", "ZeroHome"])
        for index, claim in enumerate(claims):
            nodes = self.replay("DailyCheck", {}, claims[:index] + ["DailyDismiss"], success=False)
            self.assertEqual(nodes[-1], claim)
            self.assertEqual(len(self.controller.clicks), 1)
