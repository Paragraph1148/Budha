"""Every Python module in the package is installed by Meson."""

import re
from pathlib import Path

PACKAGE = Path(__file__).parent.parent / "budha"


def test_every_module_is_listed_in_its_meson_build():
    missing = []
    for directory in [PACKAGE, *(p for p in PACKAGE.rglob("*") if p.is_dir())]:
        modules = sorted(p.name for p in directory.glob("*.py"))
        if not modules:
            continue
        build = directory / "meson.build"
        listed = set(re.findall(r"'([^']+\.py)'", build.read_text())) if build.exists() else set()
        missing += [str(directory / m) for m in modules if m not in listed]

    assert missing == []
