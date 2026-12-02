# -*- coding: utf-8 -*-
"""RISO 설치(대체 방법) — Maya 스크립트 에디터(Python 탭)에서 이 파일 내용을 실행하거나,
이 파일을 뷰포트에 끌어다 놓으십시오(Maya가 onMayaDroppedPythonFile을 부름).
보통은 install_riso.mel을 끌어다 놓으면 됩니다."""
import importlib


def _install():
    import riso_rig.install.shelf as shelf      # riso_rig 폴더가 scripts 폴더에 있어야 함
    importlib.reload(shelf)
    return shelf.install()


def onMayaDroppedPythonFile(*_args):
    _install()


if __name__ == "__main__":
    _install()
