# -*- coding: utf-8 -*-
"""RISO Picker - 애니메이션 피커 (M0).

사용법 (Maya 스크립트 에디터, Python):
    import riso_rig
    riso_rig.show_picker()
"""
from __future__ import absolute_import

from ..version import __version__  # noqa: F401  — 패키지 하나의 버전(riso_rig/version.py)


def show():
    """피커 창을 엽니다. 이미 열려 있으면 닫고 다시 엽니다."""
    from .ui.main_window import show_window
    return show_window()


def reload_and_show():
    """개발용: 패키지 모듈을 모두 다시 불러온 뒤 창을 엽니다."""
    import sys
    try:
        from .ui import main_window
        main_window.close_window()
    except Exception:
        pass
    for name in list(sys.modules):          # Picker 모듈만 다시 불러온다(riso_rig.picker.*)
        if name == __name__ or name.startswith(__name__ + "."):
            del sys.modules[name]
    import importlib
    return importlib.import_module(__name__).show()
