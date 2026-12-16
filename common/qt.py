# -*- coding: utf-8 -*-
"""PySide2 / PySide6 호환 계층 — 세 도구(Body Rig·Retarget·Picker)가 Qt를 여기서 가져온다.
Maya 2025+는 PySide6, 2022~2024는 PySide2."""
from __future__ import absolute_import

try:
    from PySide6 import QtCore, QtGui, QtWidgets  # Maya 2025+
    QT_BINDING = "PySide6"
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets  # Maya 2022~2024
    QT_BINDING = "PySide2"

try:
    if QT_BINDING == "PySide6":
        from PySide6 import QtSvg
    else:
        from PySide2 import QtSvg
except ImportError:  # SVG 모듈이 없으면 기본 배경 대신 단순 실루엣을 그립니다.
    QtSvg = None

Signal = QtCore.Signal

# QAction 위치가 바인딩마다 다릅니다 (Qt6: QtGui, Qt5: QtWidgets).
QAction = getattr(QtGui, "QAction", None) or QtWidgets.QAction


def exec_(obj, *args):
    """QMenu / QDialog 실행. PySide6는 exec, PySide2는 exec_ 입니다."""
    fn = getattr(obj, "exec", None)
    if fn is None:
        fn = obj.exec_
    return fn(*args)


def event_pos(event):
    """QMouseEvent의 위젯 좌표(QPoint)를 바인딩과 무관하게 돌려줍니다."""
    if hasattr(event, "position"):
        return event.position().toPoint()
    return event.pos()
