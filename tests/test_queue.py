import json
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from run_zero import Cancelled, cli_rows, dispatch, run
from zero_queue import TASK_NAMES, Task, compile_rows, load_profiles, move_row, normalize, save_profiles, select_rows


def result(*names, success=True):
    job = Mock(done=True, succeeded=success)
    job.wait.return_value = job
    job.get.return_value.nodes = [SimpleNamespace(name=name, completed=True) for name in names]
    return job


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.rows = cli_rows(["award", "battle:悬赏·1:3", "shop", "battle:清障·1:2", "start"],
                             "未选择", "未选择", None, False)
        self.stop = Event()
        self.log = Mock()
        self.status = Mock()
        self.tasker = Mock()

    def dispatch(self, tasks, jobs, recover=False):
        self.tasker.post_task.side_effect = jobs
        dispatch(self.tasker, compile_rows(tasks, select_rows(tasks)), self.stop, self.log, self.status, recover)

    def test_order_and_copy(self):
        self.assertEqual([r.entry for r in self.rows], ["ZeroStart", "Battle", "Shop", "Battle", "Award"])
        self.assertEqual(move_row(self.rows, 3, 0), 1)
        self.assertEqual(move_row(self.rows, 1, 4), 3)
        self.assertEqual(move_row(self.rows, 0, 3), 0)
        duplicate = self.rows[1].copy()
        self.assertFalse(duplicate.enabled)
        duplicate.stage = "清障·1"
        self.assertEqual(self.rows[1].stage, "悬赏·1")
        with self.assertRaises(ValueError):
            normalize([Task("Award"), Task("Award")])

    def test_selection(self):
        self.rows[2].enabled = False
        self.assertEqual(select_rows(self.rows, "from", 2), [3, 4])
        self.assertEqual(select_rows(self.rows, "one", 2), [])
        self.assertEqual(select_rows(self.rows, "one", 3), [3])
        self.assertEqual(select_rows(self.rows), [0, 1, 3, 4])
        with self.assertRaises(ValueError):
            compile_rows(self.rows, [2])

    def test_journal_is_opt_in_and_award_stays_last(self):
        rows = cli_rows(["award", "journal", "start"], "未选择", "未选择", None, False)
        self.assertEqual([row.entry for row in rows], ["ZeroStart", "Journal", "Award"])
        rows[1].enabled = False
        self.assertEqual(compile_rows(rows, select_rows(rows)), [("ZeroStart", {}), ("Award", {})])
        rows[1].enabled = True
        self.dispatch(rows[1:], [result("Journal", "JournalDone", "ZeroHome"),
                                 result("Award", "ZeroHome")])
        self.status.assert_any_call(0, "已跳过")

    def test_mainline_budget_is_independent_of_trial_rounds(self):
        for token, limit in [("main", 1), ("main:9", 9), ("main:all", 4294967295)]:
            row, = cli_rows([token], "未选择", "未选择", None, False)
            self.assertEqual(row.compile(), ("Mainline", {"MainCurrent": {"max_hit": limit}}))
        for count in ("0", "-1", "100", "3.0", "abc", ""):
            with self.assertRaises(ValueError):
                Task("Mainline", stages=count).compile()
        with self.assertRaises(ValueError):
            Task("Mainline", advance="").compile()

    def test_empty_never_connects(self):
        with patch("run_zero.Toolkit.init_option") as init:
            run(None, None, [])
            init.assert_not_called()

    def test_all_subsets(self):
        for mask in range(1 << len(TASK_NAMES)):
            rows = [Task(entry, recipient="洛无愿", stage="悬赏·1", enabled=bool(mask & (1 << i)))
                    for i, entry in enumerate(TASK_NAMES)]
            queue = compile_rows(rows, select_rows(rows))
            self.assertEqual([entry for entry, _ in queue], [row.entry for row in rows if row.enabled])

    def test_preflight(self):
        tasks = [Task("ZeroStart", enabled=True), Task("Gift", enabled=True)]
        with self.assertRaises(ValueError):
            self.dispatch(tasks, [])
        self.tasker.post_task.assert_not_called()
        for times in ("0", "3.5", "-2", "1000", " "):
            with self.assertRaises(ValueError):
                Task("Battle", stage="悬赏·1", mode="指定次数", times=times).compile()
        with self.assertRaises(ValueError):
            Task("Battle", stage="主航线", mode="刷到精神力不足").compile()

    def test_multi_stage(self):
        rows = [self.rows[1], self.rows[3], self.rows[4]]
        self.dispatch(rows, [
            result("Battle", "BattleWon", "BattleWon", "BattleWon", "BattleLimit", "ZeroHome"),
            result("Battle", "BattleWon", "BattleLow", "ZeroHome"), result("Award", "ZeroHome")
        ])
        calls = self.tasker.post_task.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["Battle", "Battle", "Award"])
        a, b = [c.args[1] for c in calls[:2]]
        self.assertEqual(a["BattleRound"]["max_hit"], 3)
        self.assertEqual(b["BattleRound"]["max_hit"], 2)
        self.assertNotEqual(a["BattleResultStage"], b["BattleResultStage"])
        self.status.assert_any_call(0, "胜利 3 局")
        self.status.assert_any_call(1, "胜利 1 局")

    def test_preview_waits_only_if_followed_by_a_task(self):
        preview = Task("Battle", stage="协力试炼", enabled=True)
        self.dispatch([preview], [result("Battle", "BattlePreview")])
        self.assertEqual(self.tasker.post_task.call_count, 1)
        self.tasker.reset_mock()
        self.dispatch([preview, self.rows[-1]], [
            result("Battle", "BattlePreview"), result("WaitAfterBattle", "ZeroHome"),
            result("Award", "ZeroHome")
        ])
        self.assertEqual([c.args[0] for c in self.tasker.post_task.call_args_list],
                         ["Battle", "WaitAfterBattle", "Award"])

    def test_safe_recovery(self):
        self.dispatch(self.rows[2::2], [
            result("Shop", "ShopOpen", success=False),
            result("RecoverHome", "ZeroHome"), result("Award", "ZeroHome")
        ], True)
        self.status.assert_any_call(0, "失败跳过")
        self.assertEqual(self.tasker.post_task.call_args_list[1].args[1]["RecoverHome"]["next"],
                         ["ZeroHome", "ShopBack"])

    def test_recovery_requires_home(self):
        with self.assertRaises(RuntimeError):
            self.dispatch(self.rows[2::2], [
                result("Shop", "ShopOpen", success=False), result("RecoverHome", "ShopBack")
            ], True)
        self.assertEqual(self.tasker.post_task.call_count, 2)

    def test_never_retry_consumption(self):
        for row, action in [(self.rows[1], "BattleDeploy"), (self.rows[2], "ShopFree"),
                            (Task("Gift", recipient="洛无愿", enabled=True), "GiftSubmit")]:
            self.tasker.reset_mock()
            with self.assertRaises(RuntimeError):
                self.dispatch([row, self.rows[-1]], [result(row.entry, action, success=False)], True)
            self.assertEqual(self.tasker.post_task.call_count, 1)

    def test_cancellation(self):
        self.stop.set()
        with self.assertRaises(Cancelled):
            self.dispatch(self.rows, [])
        self.tasker.post_task.assert_not_called()

    def test_persistence_and_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queues.json"
            old = path.with_name("zero.json")
            old.write_text(json.dumps({"recipient": "洛无愿", "stage": "悬赏·1"}), encoding="utf-8")
            serial, active, profiles = load_profiles(path)
            self.assertEqual(profiles[active][2].recipient, "洛无愿")
            self.assertEqual(profiles[active][4].mode, "仅选关")
            profiles["作战"] = self.rows
            save_profiles(path, serial, "作战", profiles)
            _, active, read = load_profiles(path)
            self.assertEqual(active, "作战")
            self.assertEqual(len(read), 2)
            self.assertEqual(select_rows(read[active]), [])
            self.assertEqual(read[active][1].times, "3")
            self.assertEqual(read[active][3].stage, "清障·1")
            self.assertTrue(self.rows[1].enabled)
            self.assertTrue(old.exists())


if __name__ == "__main__":
    unittest.main()
