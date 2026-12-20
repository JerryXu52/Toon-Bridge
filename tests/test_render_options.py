"""Render settings that reach Blender's command line (pure Python, no Maya, no Blender).

    python3 -m unittest tests.test_render_options
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import PySide6  # noqa: F401
except ImportError:
    # launcher.py defines its Qt render job at import time; plain Python (CI) has no Qt. The functions
    # tested here do not use it, so a stand-in with the two names the class body needs is enough.
    import types
    qt = types.ModuleType("PySide6")
    qt.QtCore = types.SimpleNamespace(QObject=object, Signal=lambda *a, **k: None)
    sys.modules["PySide6"] = qt
from toon_bridge import launcher  # noqa: E402

HELP = """Blender 5.3.1
Blender GPU Device Listing (Vulkan):
Pass an Index or Device-ID to '--gpu-device'.
  Index  Device-ID    Name
  0      10de/24e0/0  NVIDIA GeForce RTX 3070 Ti Laptop GPU
  1      8086/46a6/1  Intel(R) Iris(R) Xe Graphics
"""


class DeviceArgsTest(unittest.TestCase):
    def test_defaults_add_nothing(self):
        self.assertEqual(launcher.device_args({}), [])
        self.assertEqual(launcher.device_args({"gpu_backend": "auto", "gpu_device": "", "threads": 0}), [])

    def test_backend(self):
        self.assertEqual(launcher.device_args({"gpu_backend": "opengl"}), ["--gpu-backend", "opengl"])
        self.assertEqual(launcher.device_args({"gpu_backend": "vulkan"}), ["--gpu-backend", "vulkan"])

    def test_a_device_needs_vulkan(self):
        self.assertEqual(launcher.device_args({"gpu_device": "10de/24e0/0"}),
                         ["--gpu-backend", "vulkan", "--gpu-device", "10de/24e0/0"])
        # OpenGL cannot pick a device: the backend wins and the device is left out
        self.assertEqual(launcher.device_args({"gpu_backend": "opengl", "gpu_device": "10de/24e0/0"}),
                         ["--gpu-backend", "opengl"])

    def test_threads(self):
        self.assertEqual(launcher.device_args({"threads": 6}), ["--threads", "6"])

    def test_parse_device_list(self):
        self.assertEqual(launcher.parse_gpu_devices(HELP),
                         [("10de/24e0/0", "NVIDIA GeForce RTX 3070 Ti Laptop GPU"),
                          ("8086/46a6/1", "Intel(R) Iris(R) Xe Graphics")])
        self.assertEqual(launcher.parse_gpu_devices("no devices\n"), [])

    def test_command_reads_the_shot(self):
        import json
        import tempfile
        d = tempfile.mkdtemp()
        shot = os.path.join(d, "shot.json")
        with open(shot, "w") as f:
            json.dump({"settings": {"gpu_device": "8086/46a6/1", "threads": 4}}, f)
        cmd = launcher.build_command(shot, frame=3, blender="blender")
        self.assertEqual(cmd[:7], ["blender", "--gpu-backend", "vulkan", "--gpu-device", "8086/46a6/1",
                                   "--threads", "4"])
        self.assertEqual(cmd[7:9], ["-b", "--factory-startup"])
        self.assertEqual(cmd[-2:], ["--frame", "3"])


if __name__ == "__main__":
    unittest.main()
