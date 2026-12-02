# -*- coding: utf-8 -*-
"""피커 캔버스. 확대·이동과 마우스 입력을 맡고, 실제 동작은 신호로 넘깁니다."""
from __future__ import absolute_import

from ..compat.qt import QtCore, QtGui, QtWidgets, Signal, event_pos
from .item import PickerButtonItem, PickerBackgroundItem, GRID

_MIN_SCALE = 0.2
_MAX_SCALE = 6.0
_FRAME_MAX_SCALE = 2.0  # 버튼이 적을 때 전체 보기가 과하게 확대되지 않도록
_SCENE_EXTENT = 10000.0
_BG = QtGui.QColor("#2B2B2B")
_GRID_COLOR = QtGui.QColor(255, 255, 255, 14)
_GRID_STEP = 16


class PickerView(QtWidgets.QGraphicsView):
    # (PickerButtonItem 또는 None, shift, ctrl)
    itemClicked = Signal(object, bool, bool)
    # (PickerButtonItem 또는 None, scene QPointF, global QPoint)
    contextRequested = Signal(object, object, object)
    deleteRequested = Signal()
    exitMoveRequested = Signal()
    # [PickerButtonItem] — 이동 모드에서 버튼을 옮기고 손을 뗐을 때 한 번
    itemsMoved = Signal(object)
    # 이동 모드에서 버튼 끌기를 시작함 / 끌었지만 제자리(되돌리기 기록을 취소)
    moveStarted = Signal()
    moveCancelled = Signal()
    # 마우스가 피커 위로 들어옴 — Maya에서 바꾼 컨트롤 색을 다시 읽는 때
    entered = Signal()
    # ([PickerButtonItem], shift, ctrl) — 사용 모드 드래그(박스) 선택
    marqueeSelected = Signal(object, bool, bool)

    def __init__(self, parent=None):
        super(PickerView, self).__init__(parent)
        self._scene = QtWidgets.QGraphicsScene(self)
        half = _SCENE_EXTENT / 2.0
        self._scene.setSceneRect(-half, -half, _SCENE_EXTENT, _SCENE_EXTENT)
        self.setScene(self._scene)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)   # 피커 화면을 감싸는 테두리 없음

        self._edit_mode = False
        self._panning = False
        self._pan_last = QtCore.QPoint()
        # 사용 모드 왼쪽 버튼: 누른 자리에서 조금이라도 끌면 드래그 선택, 아니면 클릭
        self._press_pos = None
        self._rubber = None
        self._move = None
        # 사용자가 확대·이동하기 전까지는 창 크기가 바뀔 때마다 전체 보기를 다시 맞춥니다.
        self._auto_fit = True
        self._background = None

        self.setRenderHint(QtGui.QPainter.Antialiasing, True)
        self.setTransformationAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QtWidgets.QGraphicsView.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QtWidgets.QGraphicsView.SmartViewportUpdate)
        self.setDragMode(QtWidgets.QGraphicsView.NoDrag)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.centerOn(0.0, 0.0)

    # ------------------------------------------------------------ 상태
    def set_edit_mode(self, enabled):
        self._edit_mode = bool(enabled)
        self._press_pos = None
        self._move = None
        if self._rubber is not None:
            self._rubber.hide()
            self._rubber.deleteLater()
            self._rubber = None
        self.setDragMode(QtWidgets.QGraphicsView.NoDrag)   # 박스·끌기는 직접 처리
        if not self._edit_mode:
            self._scene.clearSelection()
        self.viewport().update()

    def button_items(self):
        return [i for i in self._scene.items() if isinstance(i, PickerButtonItem)]

    def selected_button_items(self):
        return [i for i in self._scene.selectedItems() if isinstance(i, PickerButtonItem)]

    def set_background(self, shapes):
        """페이지 배경(실루엣) 도형을 바꿉니다. 비어 있으면 지웁니다."""
        if not shapes:
            if self._background is not None:
                self._scene.removeItem(self._background)
                self._background = None
            return
        if self._background is None:
            self._background = PickerBackgroundItem(shapes)
            self._scene.addItem(self._background)
        else:
            self._background.set_shapes(shapes)

    @property
    def auto_fit(self):
        return self._auto_fit

    def frame_all(self):
        """전체 보기. 부르면 자동 맞춤도 다시 켭니다."""
        self._auto_fit = True
        items = [i for i in self.button_items() if i.isVisible()]   # 숨긴 버튼(Addbone 끄기 등)은 빼고 맞춤
        if not items:
            self.resetTransform()
            self.centerOn(0.0, 0.0)
            return
        rect = QtCore.QRectF()
        for item in items:
            rect = rect.united(item.sceneBoundingRect())
        if self._background is not None:
            rect = rect.united(self._background.sceneBoundingRect())
        rect.adjust(-24.0, -24.0, 24.0, 24.0)
        self.fitInView(rect, QtCore.Qt.KeepAspectRatio)
        scale = self.transform().m11()
        if scale > _FRAME_MAX_SCALE:
            self.scale(_FRAME_MAX_SCALE / scale, _FRAME_MAX_SCALE / scale)
        self._clamp_scale()

    def _button_at(self, view_pos):
        for item in self.items(view_pos):
            if isinstance(item, PickerButtonItem):
                return item
        return None

    def _clamp_scale(self):
        scale = self.transform().m11()
        if scale > _MAX_SCALE:
            self.scale(_MAX_SCALE / scale, _MAX_SCALE / scale)
        elif scale < _MIN_SCALE:
            self.scale(_MIN_SCALE / scale, _MIN_SCALE / scale)

    # ------------------------------------------------------------ 마우스
    # 평소: 왼쪽 클릭·드래그 = Maya 선택, 가운데 = 화면 이동.
    # 이동 모드: 버튼 위에서 왼쪽 또는 가운데 버튼으로 끌면 버튼 이동(골라 둔 버튼은 함께),
    #           빈 곳 왼쪽 드래그 = 버튼 고르기(박스), 빈 곳 가운데 = 화면 이동.
    # 끌기는 Qt 기본 이동 기능을 쓰지 않고 여기서 직접 처리합니다(도킹 패널에서도 끊기지 않게).
    def mousePressEvent(self, event):
        button = event.button()
        pos = event_pos(event)
        if self._edit_mode and button in (QtCore.Qt.LeftButton, QtCore.Qt.MiddleButton):
            gi = self._button_at(pos)
            if gi is not None:
                shift, ctrl = self._flags(event)
                if button == QtCore.Qt.LeftButton and (shift or ctrl):
                    gi.setSelected(not gi.isSelected())      # Shift·Ctrl 클릭 = 고르기 토글
                    event.accept()
                    return
                if not gi.isSelected():
                    self._scene.clearSelection()
                    gi.setSelected(True)
                self.moveStarted.emit()
                self._move = {"button": button, "start": self.mapToScene(pos),
                              "items": [(it, QtCore.QPointF(it.pos())) for it in self.selected_button_items()]}
                self.viewport().setCursor(QtCore.Qt.SizeAllCursor)
                event.accept()
                return
            if button == QtCore.Qt.LeftButton:
                shift, ctrl = self._flags(event)
                if not (shift or ctrl):
                    self._scene.clearSelection()
                self._press_pos = pos
                event.accept()
                return
        if button == QtCore.Qt.MiddleButton:
            self._panning = True
            self._auto_fit = False
            self._pan_last = pos
            self.viewport().setCursor(QtCore.Qt.ClosedHandCursor)
            event.accept()
            return
        if button == QtCore.Qt.LeftButton and not self._edit_mode:
            # 클릭인지 드래그인지는 놓을 때 정합니다(Maya 뷰포트와 같음).
            self._press_pos = pos
            event.accept()
            return
        super(PickerView, self).mousePressEvent(event)

    @staticmethod
    def _flags(event):
        mods = event.modifiers()
        return bool(mods & QtCore.Qt.ShiftModifier), bool(mods & QtCore.Qt.ControlModifier)

    def _rubber_rect(self, pos):
        return QtCore.QRect(self._press_pos, pos).normalized()

    def mouseMoveEvent(self, event):
        if self._move is not None:
            d = self.mapToScene(event_pos(event)) - self._move["start"]
            # 이동량만 그리드에 맞춥니다 — 그리드 밖에 놓인 버튼을 함께 옮겨도 간격이 유지됩니다.
            delta = QtCore.QPointF(round(d.x() / GRID) * GRID, round(d.y() / GRID) * GRID)
            for item, origin in self._move["items"]:
                item.setPos(origin + delta)
            event.accept()
            return
        if self._panning:
            pos = event_pos(event)
            delta = pos - self._pan_last
            self._pan_last = pos
            hbar = self.horizontalScrollBar()
            vbar = self.verticalScrollBar()
            hbar.setValue(hbar.value() - delta.x())
            vbar.setValue(vbar.value() - delta.y())
            event.accept()
            return
        if self._press_pos is not None:
            pos = event_pos(event)
            if self._rubber is None:
                if (pos - self._press_pos).manhattanLength() < QtWidgets.QApplication.startDragDistance():
                    event.accept()
                    return
                self._rubber = QtWidgets.QRubberBand(QtWidgets.QRubberBand.Rectangle, self.viewport())
                self._rubber.show()
            self._rubber.setGeometry(self._rubber_rect(pos))
            event.accept()
            return
        super(PickerView, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._move is not None and event.button() == self._move["button"]:
            moved = [item for item, origin in self._move["items"] if item.pos() != origin]
            self._move = None
            self.viewport().unsetCursor()
            if moved:
                self.itemsMoved.emit(moved)      # 다 옮긴 뒤 한 번만 알림(제목 갱신 등)
            else:
                self.moveCancelled.emit()
            event.accept()
            return
        if self._panning and event.button() == QtCore.Qt.MiddleButton:
            self._panning = False
            self.viewport().unsetCursor()
            event.accept()
            return
        if self._press_pos is not None and event.button() == QtCore.Qt.LeftButton:
            shift, ctrl = self._flags(event)
            if self._rubber is not None:
                rect = self._rubber_rect(event_pos(event))
                self._rubber.hide()
                self._rubber.deleteLater()
                self._rubber = None
                # 박스에 조금이라도 걸친 버튼(Maya 드래그 선택과 같음)
                hits = [i for i in self.items(rect, QtCore.Qt.IntersectsItemShape)
                        if isinstance(i, PickerButtonItem)]
                if self._edit_mode:
                    for item in hits:
                        item.setSelected(True)
                else:
                    self.marqueeSelected.emit(hits, shift, ctrl)
            elif not self._edit_mode:
                self.itemClicked.emit(self._button_at(self._press_pos), shift, ctrl)
            self._press_pos = None
            event.accept()
            return
        super(PickerView, self).mouseReleaseEvent(event)

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120.0
        if not steps:
            return
        factor = 1.15 ** steps
        scale = self.transform().m11()
        new_scale = max(_MIN_SCALE, min(_MAX_SCALE, scale * factor))
        factor = new_scale / scale
        self.scale(factor, factor)
        self._auto_fit = False
        event.accept()

    def enterEvent(self, event):
        super(PickerView, self).enterEvent(event)
        self.entered.emit()

    def resizeEvent(self, event):
        super(PickerView, self).resizeEvent(event)
        if self._auto_fit:
            self.frame_all()

    def showEvent(self, event):
        super(PickerView, self).showEvent(event)
        if self._auto_fit:
            # 도킹 직후에는 크기가 한 번 더 바뀌므로, 이벤트 루프가 돈 뒤에 맞춥니다.
            QtCore.QTimer.singleShot(0, self._refit_if_auto)

    def _refit_if_auto(self):
        if self._auto_fit:
            self.frame_all()

    def contextMenuEvent(self, event):
        pos = event.pos()
        self.contextRequested.emit(self._button_at(pos), self.mapToScene(pos), event.globalPos())
        event.accept()

    def keyPressEvent(self, event):
        key = event.key()
        if key == QtCore.Qt.Key_F:
            self.frame_all()
            event.accept()
            return
        if self._edit_mode and key == QtCore.Qt.Key_Escape:
            self.exitMoveRequested.emit()
            event.accept()
            return
        if self._edit_mode and key in (QtCore.Qt.Key_Delete, QtCore.Qt.Key_Backspace):
            self.deleteRequested.emit()
            event.accept()
            return
        super(PickerView, self).keyPressEvent(event)

    # ------------------------------------------------------------ 배경
    def drawBackground(self, painter, rect):
        painter.fillRect(rect, _BG)
        if not self._edit_mode:
            return
        painter.setPen(QtGui.QPen(_GRID_COLOR, 0))
        left = int(rect.left()) - (int(rect.left()) % _GRID_STEP)
        top = int(rect.top()) - (int(rect.top()) % _GRID_STEP)
        lines = []
        x = left
        while x < rect.right():
            lines.append(QtCore.QLineF(x, rect.top(), x, rect.bottom()))
            x += _GRID_STEP
        y = top
        while y < rect.bottom():
            lines.append(QtCore.QLineF(rect.left(), y, rect.right(), y))
            y += _GRID_STEP
        painter.drawLines(lines)
