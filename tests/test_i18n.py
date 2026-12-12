import ast
import re
import string
from pathlib import Path

import pytest

from kplay_gui import i18n

PACKAGE = Path(__file__).parent.parent / "kplay_gui"


@pytest.fixture(autouse=True)
def restore_language():
    before = i18n.language
    yield
    i18n.set_language(before)


@pytest.mark.parametrize("env, expected", [
    ({"LANG": "tr_TR.UTF-8"}, "tr"),
    ({"LANG": "en_US.UTF-8"}, "en"),
    ({"LANG": "de_DE.UTF-8"}, "en"),
    ({}, "en"),
    ({"LANG": "tr_TR.UTF-8", "LC_MESSAGES": "en_GB.UTF-8"}, "en"),
    ({"LANG": "en_US.UTF-8", "LANGUAGE": "tr:en"}, "tr"),
    ({"LANG": "tr_TR.UTF-8", "KPLAY_LANG": "en"}, "en"),
])
def test_language_follows_system_locale_with_override(env, expected):
    assert i18n.detect(env) == expected


def test_translates_only_when_turkish():
    i18n.set_language("en")
    assert i18n.tr("Search") == "Search"
    i18n.set_language("tr")
    assert i18n.tr("Search") == "Ara"


def marked_texts():
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr"
                    and node.args and isinstance(node.args[0], ast.Constant)):
                yield node.args[0].value


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_every_marked_text_has_a_turkish_version_with_the_same_fields():
    texts = set(marked_texts())
    assert len(texts) > 30
    assert sorted(texts - i18n.TURKISH.keys()) == []
    for text in texts:
        assert fields(text) == fields(i18n.TURKISH[text]), text


def test_no_turkish_text_is_left_outside_the_translation_table():
    leftovers = []
    for path in PACKAGE.rglob("*.py"):
        if path.name == "i18n.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings
                    and re.search("[çğışöüÇĞİŞÖÜ]", node.value)
                    and "sözleri" not in node.value):  # başlık temizleme deseni
                leftovers.append(f"{path.name}: {node.value}")
    assert leftovers == []
