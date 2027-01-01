import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from zero_settings import ZeroWindow


class WindowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.ui = ZeroWindow(self.root, Path(directory.name) / "queues.json")
        self.root.update()

    def select(self, index):
        self.ui.tree.selection_set(str(index))
        self.root.update()

    def wait_worker(self):
        deadline = time.monotonic() + 5
        while self.ui.stop is not None and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.025)
        self.assertIsNone(self.ui.stop)

    def test_mainline_limits(self):
        ui = self.ui
        index = next(i for i, row in enumerate(ui.rows) if row.entry == "Mainline")
        self.select(index)
        self.assertFalse(ui.rows[index].enabled)
        ui.fields["stages"][1].set("5")
        self.assertEqual(ui.rows[index].compile()[1]["MainCurrent"]["max_hit"], 5)
        ui.fields["advance"][1].set("推到精神力不足")
        self.assertTrue(ui.fields["stages"][2].instate(["disabled"]))
        self.assertEqual(ui.rows[index].compile()[1]["MainCurrent"]["max_hit"], 4294967295)

    def test_copy_and_switch(self):
        ui = self.ui
        self.assertTrue(ui.buttons["执行所选任务"].instate(["disabled"]))
        self.select(4)
        ui.toggle()
        ui.fields["stage"][1].set("悬赏·1")
        ui.fields["mode"][1].set("指定次数")
        ui.fields["times"][1].set("3")
        ui.copy()
        self.root.update()
        self.assertFalse(ui.rows[5].enabled)
        ui.fields["stage"][1].set("清障·1")
        self.assertEqual(ui.rows[5].mode, "仅选关")
        self.assertEqual(ui.rows[4].times, "3")
        with patch("zero_settings.simpledialog.askstring", return_value="周末"):
            ui.duplicate_profile()
        self.assertFalse(any(r.enabled for r in ui.rows))
        ui.rows[4].times = "6"
        ui.switch("日常")
        self.assertEqual(ui.rows[4].times, "3")
        self.assertFalse(any(r.enabled for r in ui.rows))

    @patch("zero_settings.resolve_adb", return_value="offline")
    @patch("zero_settings.run")
    def test_scope_and_preview(self, runner, which):
        ui = self.ui
        self.select(2)
        ui.toggle()
        ui.launch()
        runner.assert_not_called()
        self.assertIn("请选择赠送角色", ui.output.get("1.0", "end"))
        ui.fields["recipient"][1].set("洛无愿")
        award = next(i for i, row in enumerate(ui.rows) if row.entry == "Award")
        self.select(award)
        ui.toggle()
        ui.launch(preview=True)
        runner.assert_not_called()
        which.assert_not_called()
        self.select(3)
        ui.launch("one")
        runner.assert_not_called()
        ui.launch("from")
        self.wait_worker()
        self.assertEqual(runner.call_args.args[2], [("Award", {})])
        self.select(2)
        ui.launch("one")
        self.wait_worker()
        self.assertEqual([k for k, _ in runner.call_args.args[2]], ["Gift"])
        self.assertEqual(ui.states[award], "未参与")
