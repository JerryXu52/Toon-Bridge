"""Unit tests for what runs around a render (pure Python)."""
import argparse
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for qt in ("PySide6", "PySide2"):                 # launcher only needs the names when there is no Qt here
    if qt == "PySide6":
        try:
            import PySide6  # noqa: F401
            break
        except ImportError:
            m = types.ModuleType("PySide6")
            m.QtCore = types.SimpleNamespace(QObject=object, Signal=lambda *a: None)
            sys.modules["PySide6"] = m
from toon_bridge import batch, launcher, report  # noqa: E402


class FramesTest(unittest.TestCase):
    def test_frame_range(self):
        self.assertEqual(batch.frame_range("12"), (12, 12))
        self.assertEqual(batch.frame_range("1-48"), (1, 48))
        self.assertEqual(batch.frame_range("-5-10"), (-5, 10))
        for bad in ("", "a", "10-1", "1-2-3"):
            with self.assertRaises(argparse.ArgumentTypeError):
                batch.frame_range(bad)


class UnfinishedTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "frames"))
        self.touch("scene.abc", 100)
        with open(os.path.join(self.dir, "shot.json"), "w") as f:
            json.dump({"frame_start": 1, "frame_end": 4, "alembic": "scene.abc"}, f)
        os.utime(os.path.join(self.dir, "shot.json"), (1000, 1000))

    def touch(self, name, when):
        p = os.path.join(self.dir, *name.split("/"))
        open(p, "w").close()
        os.utime(p, (when, when))

    def test_counts_only_this_renders_frames(self):
        self.assertIsNone(launcher.unfinished(self.dir))
        self.touch("frames/toon.0001.png", 900)                   # left from an earlier render
        self.assertIsNone(launcher.unfinished(self.dir))
        self.touch("frames/toon.0002.png", 1100)
        self.assertEqual(launcher.unfinished(self.dir), (1, 4))
        for n in (1, 3, 4):
            self.touch("frames/toon.%04d.png" % n, 1100)
        self.assertIsNone(launcher.unfinished(self.dir))          # all there

    def test_folder_without_a_shot(self):
        self.assertIsNone(launcher.unfinished(tempfile.mkdtemp()))


class BlenderPathTest(unittest.TestCase):
    def test_windows_finds_the_newest(self):
        base = r"C:\Program Files\Blender Foundation\Blender %s\blender.exe"
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(launcher.shutil, "which", return_value=None), \
                mock.patch.object(launcher.glob, "glob", return_value=[base % "4.5", base % "5.3", base % "5.10"]):
            self.assertEqual(next(launcher._candidates()), base % "5.10")

    def test_linux_uses_the_path(self):
        with mock.patch.object(sys, "platform", "linux"), \
                mock.patch.object(launcher.shutil, "which", return_value="/usr/bin/blender"):
            self.assertEqual(list(launcher._candidates()), ["/usr/bin/blender"])


class ReportTest(unittest.TestCase):
    def test_home_folder_is_hidden(self):
        home = os.path.expanduser("~")
        self.assertEqual(report.without_home("x %s/a" % home), "x ~/a")
        self.assertNotIn(json.dumps(home)[1:-1], report.without_home(json.dumps({"p": home})))

    def test_version(self):
        self.assertRegex(report.version(), r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
