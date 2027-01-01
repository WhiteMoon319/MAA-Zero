import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

import run_zero


class AdbDiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.name = "adb.exe" if os.name == "nt" else "adb"
        for mock in (patch.object(run_zero, "ROOT", self.root),
                     patch.object(run_zero, "mumu_dirs", return_value=[self.root / "MuMu/nx_main"]),
                     patch.dict(os.environ, {"PATH": str(self.root / "bin"),
                                             "ANDROID_HOME": str(self.root / "sdk")}, clear=True)):
            mock.start()
            self.addCleanup(mock.stop)

    def make_adb(self, folder):
        file = self.root / folder / self.name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch(mode=0o755)
        return str(file)

    def test_order(self):
        self.assertIsNone(run_zero.resolve_adb())
        for directory in ("sdk/platform-tools", "MuMu/nx_main", "bin", "platform-tools", "adb/platform-tools"):
            path = self.make_adb(directory)
            self.assertEqual(run_zero.resolve_adb(), path)

    @patch("run_zero.adb_command")
    def test_connect_only_requested_local_instance(self, command):
        for other in ("phone", "192.168.0.1:5555", "127.0.0.1:0", "127.0.0.1:65536"):
            run_zero.connect_local("adb", other)
        command.assert_not_called()
        addr = "127.0.0.1:16384"
        command.side_effect = [Mock(stdout="offline"), Mock(), Mock(stdout="device\n")]
        run_zero.connect_local("adb", addr)
        state = call("adb", addr, "get-state")
        self.assertEqual(command.call_args_list, [state, call("adb", addr, "connect", addr), state])

    def test_explicit_path_has_priority_and_fails_closed(self):
        adb = self.make_adb("bin")
        os.environ["MAA_ZERO_ADB"] = self.make_adb("custom tools")
        self.assertEqual(run_zero.resolve_adb(), os.environ["MAA_ZERO_ADB"])
        self.assertEqual(run_zero.resolve_adb(adb), adb)
        os.environ["MAA_ZERO_ADB"] = str(self.root / "missing.exe")
        self.assertIsNone(run_zero.resolve_adb())
        self.assertIsNone(run_zero.resolve_adb(os.environ["MAA_ZERO_ADB"]))
