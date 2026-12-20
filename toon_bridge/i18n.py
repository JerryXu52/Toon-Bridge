"""Interface language: English, Simplified Chinese, Spanish.

    from toon_bridge.i18n import tr
    label = tr("Render")                      # -> "渲染" / "Renderizar"
    text = tr("Render frame %d") % 40         # translate the format, then fill it in

The English text is the key. Each language is a JSON file in toon_bridge/locales
({"English text": "translation"}); text missing from a file stays English, so a
new string never breaks the UI. tests/test_i18n.py checks every tr("...") in the
code has a translation, with the same %-placeholders.

The choice is kept in the Maya preference (optionVar) toonBridgeLanguage. Until
the user picks one, Toon Bridge follows Maya's own interface language.
Blender's own names (node types, sockets) stay as Blender shows them.
"""
import json
import os

try:
    import maya.cmds as cmds
except ImportError:          # pure-Python tests, or Blender
    cmds = None

LANGUAGES = [("en", "English"), ("zh_CN", "简体中文"), ("es", "Español")]
CODES = [c for c, _ in LANGUAGES]
OPTION_VAR = "toonBridgeLanguage"
LOCALE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")

_current = None
_catalogs = {}


def catalog(code):
    """{english: translation} for a language ({} for English)."""
    if code == "en":
        return {}
    if code not in _catalogs:
        path = os.path.join(LOCALE_DIR, code + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                _catalogs[code] = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
        except (OSError, ValueError):
            _catalogs[code] = {}
    return _catalogs[code]


def _maya_language():
    """Maya's interface language as one of CODES (Maya in Chinese -> zh_CN), else None."""
    if cmds is None:
        return None
    try:
        lang = (cmds.about(uiLanguage=True) or "").replace("-", "_")
    except Exception:
        return None
    if lang.startswith("zh"):
        return "zh_CN"
    if lang.startswith("es"):
        return "es"
    return None


def language():
    """The current language code."""
    global _current
    if _current is None:
        code = os.environ.get("TOON_BRIDGE_LANG")
        if not code and cmds is not None:
            try:
                if cmds.optionVar(exists=OPTION_VAR):
                    code = cmds.optionVar(query=OPTION_VAR)
            except Exception:
                code = None
        _current = code if code in CODES else (_maya_language() or "en")
    return _current


def set_language(code, save=True):
    """Switch the language for text built from now on (open windows must be rebuilt)."""
    global _current
    if code not in CODES:
        raise ValueError("unknown language %r (use %s)" % (code, ", ".join(CODES)))
    _current = code
    if save and cmds is not None:
        try:
            cmds.optionVar(stringValue=(OPTION_VAR, code))
        except Exception:
            pass
    return code


def tr(text):
    """The text in the current language (English if there is no translation)."""
    return catalog(language()).get(text, text) or text


def language_name(code):
    return dict(LANGUAGES).get(code, code)


def say(text):
    """Print to Maya's Script Editor or a console. A Chinese Windows console is GBK and cannot show
    every character (✔, ✖, …); print what it can rather than raise in the middle of a render."""
    import sys
    try:
        print(text)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(text.encode(enc, "replace").decode(enc, "replace"))
