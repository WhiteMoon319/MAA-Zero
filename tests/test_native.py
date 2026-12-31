import sys
import unittest

from zero_queue import ASSETS, INTERFACE, ROOT, Task


class BrandingTests(unittest.TestCase):
    def test_project_identity(self):
        self.assertEqual(INTERFACE["name"], "Maa Zero")
        self.assertEqual(INTERFACE["github"], "https://github.com/WhiteMoon319/MAA-Zero")
        self.assertIn(INTERFACE["github"] + "/issues", INTERFACE["contact"])
        self.assertIn(INTERFACE["name"], INTERFACE["welcome"])
        icon = (ASSETS / INTERFACE["icon"]).read_bytes()
        self.assertEqual(icon[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(int.from_bytes(icon[16:20], "big"), 256)
        self.assertEqual(icon[16:20], icon[20:24])


class PresetTests(unittest.TestCase):
    def test_presets_are_opt_in(self):
        tasks = {t["name"]: t for t in INTERFACE["task"]}
        self.assertTrue(all(t["default_check"] is False for t in tasks.values()))
        for preset in INTERFACE["preset"]:
            rows = preset["task"]
            self.assertTrue(all(r["enabled"] is False for r in rows))
            self.assertEqual(tasks[rows[0]["name"]]["entry"], "ZeroStart")
            self.assertEqual(tasks[rows[-1]["name"]]["entry"], "Award")
            for row in rows:
                self.assertIn(row["name"], tasks)

    def test_two_battle_preset(self):
        preset = next(p for p in INTERFACE["preset"] if p["name"] == "悬赏 3 次与清障 2 次")
        stages = []
        for row in preset["task"][1:-1]:
            option = row["option"]
            task = Task("Battle", stage=option["战斗入口"], mode=option["作战模式"],
                        times=option["作战次数"]["times"])
            _, override = task.compile()
            stages.append((task.stage, override["BattleRound"]["max_hit"]))
        self.assertEqual(stages, [("悬赏·1", 3), ("清障·1", 2)])


PLUGIN = ROOT / "controller/target/release/zero_mumu.dll"


@unittest.skipUnless(sys.platform == "win32" and PLUGIN.exists(), "请先构建 Windows x64 控制器")
class ControllerTests(unittest.TestCase):
    def test_load_without_connection(self):
        from maa.controller import CustomController
        from maa.toolkit import Toolkit
        Toolkit.init_option(str(ROOT))
        controller = CustomController.from_library(PLUGIN, {"serial": "127.0.0.1:16384"})
        self.assertFalse(controller.connected)
        self.assertEqual(controller.uuid, "127.0.0.1:16384")

    def test_invalid_address_rejected(self):
        from maa.controller import CustomController
        from maa.toolkit import Toolkit
        Toolkit.init_option(str(ROOT))
        with self.assertRaises(RuntimeError):
            CustomController.from_library(PLUGIN, {"serial": "192.168.1.1:5555"})
