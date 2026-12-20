"""Every interface string has a Chinese and a Spanish translation (pure Python, no Maya).

    python3 tests/test_i18n.py            run the checks
    python3 tests/test_i18n.py --missing  list untranslated strings (for translators)

Strings are found by reading the code: every tr("...") literal, plus the English
keys that reach tr() indirectly (style names, demo names, pre-flight titles,
Look Editor node titles and help, inspector labels, look names in looks.json).
"""
import ast
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from toon_bridge import i18n  # noqa: E402

PKG = os.path.join(REPO, "toon_bridge")
FILES = ["ui.py", "render_settings.py", "menu.py", "look_editor.py", "graph_editor.py", "preflight.py", "launcher.py",
         os.path.join("..", "demo", "autoplay_demo.py")]
PLACEHOLDER = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdfr%]")


def _tree(name):
    with open(os.path.join(PKG, name), encoding="utf-8") as f:
        return ast.parse(f.read())


def _assigned(tree, var):
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == var for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(var)


def _str_arg(call, i=0):
    if len(call.args) > i and isinstance(call.args[i], ast.Constant) and isinstance(call.args[i].value, str):
        return call.args[i].value
    return None


def source_strings():
    keys = set()
    for name in FILES:
        tree = _tree(name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if fn in ("tr", "_slider", "_color"):       # the inspector helpers call tr(label)
                s = _str_arg(node)
                if s:
                    keys.add(s)
            if fn == "Result":                           # pre-flight titles are shown as tr(title)
                s = _str_arg(node)
                if s:
                    keys.add(s)
    le = _tree("look_editor.py")
    keys.update(v[0] for v in _assigned(le, "LAYOUT").values())
    keys.update(_assigned(le, "HELP").values())
    keys.update([_assigned(le, "STR")[1], _assigned(le, "MULT")[1], _assigned(le, "FULL_HINT")])
    keys.update(["Duplicate", "New", "Rename", "Delete"])          # look library buttons, tr(text)
    keys.update(label for label, _f in _assigned(_tree("menu.py"), "DEMOS"))
    rs = _tree("render_settings.py")
    for var in ("SIZES", "SHADOWS", "SAMPLE_PRESETS", "EXR_CODECS", "TIFF_CODECS", "OUTPUTS"):
        keys.update(label for label, _v in _assigned(rs, var))
    keys.update(tip for _l, _f, tip in _assigned(rs, "FORMAT_LABELS"))     # shown as tr(tip)
    keys.update(_assigned(rs, "DEPTH_LABELS").values())
    styles = _assigned(_tree("styles.py"), "STYLES")
    keys.update(s[k] for s in styles.values() for k in ("label", "blurb"))
    with open(os.path.join(REPO, "blender", "looks.json"), encoding="utf-8") as f:
        keys.update(v["label"] for k, v in json.load(f).items() if not k.startswith("_") and "label" in v)
    return keys


class I18nTest(unittest.TestCase):
    def test_catalogs_cover_every_string(self):
        keys = source_strings()
        self.assertGreater(len(keys), 200)
        for code in i18n.CODES[1:]:
            missing = sorted(k for k in keys if not i18n.catalog(code).get(k))
            self.assertEqual(missing, [], "%s is missing %d strings" % (code, len(missing)))

    def test_placeholders_match(self):
        """Same %-placeholders in the same order (positional formatting fills them in order)."""
        for code in i18n.CODES[1:]:
            for en, text in i18n.catalog(code).items():
                self.assertEqual(PLACEHOLDER.findall(en), PLACEHOLDER.findall(text), "%s: %r" % (code, en))

    def test_no_stale_entries(self):
        keys = source_strings()
        for code in i18n.CODES[1:]:
            stale = sorted(set(i18n.catalog(code)) - keys)
            self.assertEqual(stale, [], "%s has entries the code no longer uses" % code)

    def test_switching(self):
        try:
            i18n.set_language("zh_CN", save=False)
            self.assertEqual(i18n.tr("Render"), "渲染")
            i18n.set_language("es", save=False)
            self.assertEqual(i18n.tr("Render frame %d") % 40, "Renderizar fotograma 40")
            i18n.set_language("en", save=False)
            self.assertEqual(i18n.tr("Render"), "Render")
            self.assertEqual(i18n.tr("text nobody translated"), "text nobody translated")
            with self.assertRaises(ValueError):
                i18n.set_language("fr", save=False)
        finally:
            i18n.set_language("en", save=False)


if __name__ == "__main__":
    if "--missing" in sys.argv:
        ks = source_strings()
        for c in i18n.CODES[1:]:
            miss = sorted(k for k in ks if not i18n.catalog(c).get(k))
            print("%s: %d missing" % (c, len(miss)))
            for k in miss:
                print("   ", json.dumps(k, ensure_ascii=False))
        sys.exit(0)
    unittest.main()
