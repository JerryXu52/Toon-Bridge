"""Looks guessed from object names: whole words only (pure Python, no Maya).    python3 tests/test_styles.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from toon_bridge import styles  # noqa: E402


class RoleTest(unittest.TestCase):
    def test_roles(self):
        for role, names in {
            "skin": ("head_geo", "Head", "L_hand_GEO", "leftEar", "|grp|char:face1"),
            "eyes": ("L_eye", "eyeBall_L", "iris"),
            "ground": ("ground", "streetFloor", "bld_top", "RoofTop", "roof_top"),
            "default": ("Door_Rear_L", "Headlight_Lens", "Handle_Cup", "Tires_Rear", "Surface", "Headliner",
                        "Gearcase", "Handbrake", "laptop", "Airplane_wing"),
        }.items():
            for n in names:
                self.assertEqual(styles.role_of(n), role, n)


if __name__ == "__main__":
    unittest.main()
