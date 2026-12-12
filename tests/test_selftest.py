import re
from pathlib import Path

from kplay_gui import selftest

UI = Path(__file__).parent.parent / "kplay_gui" / "ui"


def test_selftest_checks_every_icon_the_interface_uses():
    used = {name for path in UI.glob("*.py")
            for name in re.findall(r'"([a-z][a-z-]*-symbolic)"', path.read_text(encoding="utf-8"))}
    assert used and sorted(used - set(selftest.ICONS)) == []
