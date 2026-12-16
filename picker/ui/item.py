# -*- coding: utf-8 -*-
"""피커 버튼 그래픽 아이템. 모델(PickerItem) 하나를 화면에 그립니다."""
from __future__ import absolute_import

from ..compat.qt import QtCore, QtGui, QtWidgets, QtSvg, Signal
from .. import resources
from ..core.selection_rules import NONE, PARTIAL, FULL

GRID = 4.0

# 노랑·민트처럼 눈에 아주 밝은 색은 살짝 낮춰서 그리고(빨강·파랑 같은 색은 그대로), 글씨는 검게.
SOFTEN_LUMINANCE = 0.6      # 이 휘도보다 밝은 색만 낮춤
SOFTEN_SATURATION = 0.85
SOFTEN_VALUE = 0.88
DARK_TEXT_LUMINANCE = 0.45  # 바탕 휘도가 이보다 높으면 검은 글씨


def luminance(color):
    """사람 눈에 보이는 밝기(상대 휘도, 0~1). 순수 노랑 0.93, 시안 0.79, 빨강 0.21, 파랑 0.07."""
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(color.redF()) + 0.7152 * lin(color.greenF()) + 0.0722 * lin(color.blueF())


def soften(color):
    """휘도가 높은 색만 채도·명도를 조금 낮춥니다."""
    if luminance(color) <= SOFTEN_LUMINANCE:
        return QtGui.QColor(color)
    h, s, v, a = color.getHsvF()
    out = QtGui.QColor()
    out.setHsvF(max(h, 0.0), s * SOFTEN_SATURATION, v * SOFTEN_VALUE, a)
    return out


LABEL_POINT_SIZE = 7.5
LABEL_PAD, LABEL_MIN_W = 12.0, 24.0
SCRIPT_MARK_W = 8.0      # 스크립트 버튼 왼쪽 ▶ 표시 자리


def label_font():
    font = QtGui.QFont(QtWidgets.QApplication.font())
    font.setPointSizeF(LABEL_POINT_SIZE)
    return font


def text_color(fill):
    return QtGui.QColor("#111111") if luminance(fill) > DARK_TEXT_LUMINANCE else QtGui.QColor("#F2F2F2")
_MARGIN = 3.0

_GI = QtWidgets.QGraphicsItem


class PickerButtonItem(QtWidgets.QGraphicsObject):
    """사용 모드: 클릭은 뷰가 가로채서 처리합니다.
    편집 모드: Qt 기본 이동·선택을 쓰고, 위치는 GRID에 맞춥니다."""

    moved = Signal(object)

    def __init__(self, model_item, parent=None):
        super(PickerButtonItem, self).__init__(parent)
        self.model = model_item
        self._state = NONE
        self._display_color = None   # 대상 컨트롤에서 읽은 색(모델에는 저장하지 않음)
        self._hover = False
        self._edit_mode = False
        self.setAcceptHoverEvents(True)
        self.setFlag(_GI.ItemSendsGeometryChanges, True)
        self.setPos(QtCore.QPointF(*model_item.pos))
        self.setZValue(1.0)

    # ------------------------------------------------------------ 상태
    def set_edit_mode(self, enabled):
        self._edit_mode = bool(enabled)
        self.setFlag(_GI.ItemIsMovable, False)          # 끌기는 캔버스가 직접 처리
        self.setFlag(_GI.ItemIsSelectable, self._edit_mode)
        if not self._edit_mode:
            self.setSelected(False)
        self.update()

    @property
    def state(self):
        """강조 상태(NONE·PARTIAL·FULL) — 대상 컨트롤이 Maya에서 선택된 정도."""
        return self._state

    def set_state(self, state):
        if state != self._state:
            self._state = state
            self.update()

    def set_display_color(self, color):
        if color != self._display_color:
            self._display_color = color
            self.update()

    @property
    def is_script(self):
        return self.model.action == "script"

    def fit_to_label(self):
        """글자가 있는 사각 버튼은 글자 폭에 맞춰 가로 길이를 정합니다(중심은 그대로). 바뀌었으면 True."""
        if self.model.shape == "circle" or not self.model.label:
            return False
        metrics = QtGui.QFontMetricsF(label_font())
        mark = SCRIPT_MARK_W if self.is_script else 0.0
        width = max(LABEL_MIN_W, round(metrics.horizontalAdvance(self.model.label) + LABEL_PAD + mark, 1))
        w, h = self.model.size
        if abs(width - w) < 0.5:
            return False
        if self.model.extra.get("anchor") == "left":
            x = self.model.pos[0]                         # 왼쪽 끝 고정(줄 맞춤이 필요한 머리 버튼 등)
        else:
            x = self.model.pos[0] + w / 2.0 - width / 2.0  # 가운데 고정
        self.prepareGeometryChange()
        self.model.size = (width, h)
        self.setPos(QtCore.QPointF(x, self.model.pos[1]))
        self.update()
        return True

    def refresh_from_model(self):
        self.prepareGeometryChange()
        self.update()

    # ------------------------------------------------------------ 그리기
    def boundingRect(self):
        w, h = self.model.size
        return QtCore.QRectF(-_MARGIN, -_MARGIN, w + _MARGIN * 2, h + _MARGIN * 2)

    def paint(self, painter, option, widget=None):
        w, h = self.model.size
        rect = QtCore.QRectF(0.0, 0.0, w, h)
        base = soften(QtGui.QColor(self._display_color or self.model.color))

        if self._state == FULL:
            fill = base.lighter(160)
        elif self._state == PARTIAL:
            fill = base.lighter(125)
        else:
            fill = QtGui.QColor(base)
        if self._hover:
            fill = fill.lighter(112)

        if self._state == FULL:
            pen = QtGui.QPen(QtGui.QColor("#FFFFFF"), 2.0)
        elif self._state == PARTIAL:
            pen = QtGui.QPen(QtGui.QColor("#FFFFFF"), 1.5, QtCore.Qt.DashLine)
        else:
            pen = QtGui.QPen(base.darker(170), 1.0)

        circle = self.model.shape == "circle"
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setPen(pen)
        painter.setBrush(fill)
        if circle:
            painter.drawEllipse(rect)
        else:
            painter.drawRoundedRect(rect, 3.0, 3.0)

        if self._edit_mode and self.isSelected():
            painter.setPen(QtGui.QPen(QtGui.QColor("#FFD54A"), 1.0, QtCore.Qt.DashLine))
            painter.setBrush(QtCore.Qt.NoBrush)
            if circle:
                painter.drawEllipse(rect.adjusted(-2.0, -2.0, 2.0, 2.0))
            else:
                painter.drawRect(rect.adjusted(-2.0, -2.0, 2.0, 2.0))

        text_rect = rect
        if self.is_script and not circle:
            # 스크립트 버튼: 왼쪽에 작은 ▶ 표시, 글자는 그만큼 오른쪽으로
            mid = h / 2.0
            tri = QtGui.QPolygonF([QtCore.QPointF(4.0, mid - 3.5), QtCore.QPointF(4.0, mid + 3.5),
                                   QtCore.QPointF(9.0, mid)])
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor(text_color(fill)))
            painter.drawPolygon(tri)
            text_rect = rect.adjusted(SCRIPT_MARK_W, 0.0, 0.0, 0.0)
        if self.model.label and h >= 11 and (not circle or w >= 24):
            font = label_font()
            painter.setFont(font)
            painter.setPen(text_color(fill))
            metrics = QtGui.QFontMetrics(font)
            text = metrics.elidedText(self.model.label, QtCore.Qt.ElideRight, int(text_rect.width() - 6))
            painter.drawText(text_rect, QtCore.Qt.AlignCenter, text)

    def shape(self):
        """클릭·드래그 판정 영역. 원형 버튼은 원 안만 맞습니다."""
        path = QtGui.QPainterPath()
        w, h = self.model.size
        if self.model.shape == "circle":
            path.addEllipse(QtCore.QRectF(-1.0, -1.0, w + 2.0, h + 2.0))
        else:
            path.addRect(QtCore.QRectF(0.0, 0.0, w, h))
        return path

    # ------------------------------------------------------------ 이벤트
    def hoverEnterEvent(self, event):
        self._hover = True
        self.update()
        super(PickerButtonItem, self).hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover = False
        self.update()
        super(PickerButtonItem, self).hoverLeaveEvent(event)

    def itemChange(self, change, value):
        if change == _GI.ItemPositionHasChanged:
            pos = self.pos()
            self.model.pos = (pos.x(), pos.y())        # 알림은 손을 뗀 뒤 캔버스가 한 번만
        if change == _GI.ItemSelectedHasChanged:
            self.update()
        return super(PickerButtonItem, self).itemChange(change, value)


class PickerBackgroundItem(QtWidgets.QGraphicsItem):
    """페이지 배경(실루엣). 선택·클릭되지 않고 버튼 뒤에 깔립니다."""

    COLOR = QtGui.QColor(160, 160, 160, 58)

    def __init__(self, shapes, parent=None):
        super(PickerBackgroundItem, self).__init__(parent)
        self.setZValue(-100.0)
        self.setAcceptedMouseButtons(QtCore.Qt.NoButton)
        self.setAcceptHoverEvents(False)
        self._shapes = []
        self._rect = QtCore.QRectF()
        self.set_shapes(shapes)

    _renderer_cache = {}
    _image_cache = {}

    @classmethod
    def _image(cls, data):
        """JSON 안에 넣은 이미지(base64) → QImage. 같은 데이터는 한 번만 풉니다. 못 읽으면 None."""
        if not data:
            return None
        key = hash(data)
        if key in cls._image_cache:
            return cls._image_cache[key]
        import base64
        img = None
        try:
            raw = base64.b64decode(data)
            q = QtGui.QImage()
            if q.loadFromData(raw):
                img = q
        except (ValueError, TypeError):
            img = None
        cls._image_cache[key] = img
        return img

    @classmethod
    def _renderer(cls, name):
        """리소스 SVG 렌더러(한 번 읽으면 재사용). 못 읽으면 None."""
        if name in cls._renderer_cache:
            return cls._renderer_cache[name]
        renderer = None
        full = resources.path(name)
        if QtSvg is not None and full:
            r = QtSvg.QSvgRenderer(full)
            if r.isValid():
                renderer = r
        cls._renderer_cache[name] = renderer
        return renderer

    def set_shapes(self, shapes):
        self.prepareGeometryChange()
        shapes = list(shapes or [])
        self._svgs = []
        self._images = []                       # 사용자 배경 이미지(JSON 안에 들어 있음)
        for sh in shapes:
            if sh.get("type") == "image":
                img = self._image(sh.get("data"))
                rect = self._shape_rect(sh)
                if img is not None and rect is not None:
                    self._images.append((img, rect, float(sh.get("opacity", 1.0))))
                continue
            if sh.get("type") == "svg":
                renderer = self._renderer(sh.get("resource"))
                rect = self._shape_rect(sh)
                if renderer is not None and rect is not None:
                    self._svgs.append((renderer, rect, float(sh.get("opacity", 1.0))))
        # SVG 배경을 그릴 수 있으면 fallback 실루엣은 그리지 않습니다.
        self._shapes = [sh for sh in shapes if sh.get("type") not in ("svg", "image")
                        and not ((self._svgs or self._images) and sh.get("fallback"))]
        rect = QtCore.QRectF()
        for sh in self._shapes:
            r = self._shape_rect(sh)
            if r is not None:
                rect = rect.united(r)
        for _renderer, r, _o in self._svgs + self._images:
            rect = rect.united(r)
        self._rect = rect
        self.update()

    @property
    def uses_svg(self):
        return bool(self._svgs)

    @property
    def uses_image(self):
        return bool(self._images)

    @staticmethod
    def _shape_rect(sh):
        try:
            kind = sh.get("type")
            if kind == "circle":
                (x, y), r = sh["c"], float(sh["r"])
                return QtCore.QRectF(x - r, y - r, r * 2, r * 2)
            if kind == "line":
                (x1, y1), (x2, y2), wd = sh["p1"], sh["p2"], float(sh.get("width", 1)) / 2.0
                return QtCore.QRectF(QtCore.QPointF(min(x1, x2) - wd, min(y1, y2) - wd),
                                     QtCore.QPointF(max(x1, x2) + wd, max(y1, y2) + wd))
            if kind in ("rect", "svg", "image"):
                x, y, w, h = sh["rect"]
                return QtCore.QRectF(x, y, w, h)
        except (KeyError, TypeError, ValueError):
            return None
        return None

    def boundingRect(self):
        return self._rect

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        for img, rect, opacity in self._images:
            painter.save()
            painter.setOpacity(opacity)
            painter.drawImage(rect, img)
            painter.restore()
        for renderer, rect, opacity in self._svgs:
            painter.save()
            painter.setOpacity(opacity)
            renderer.render(painter, rect)
            painter.restore()
        for sh in self._shapes:
            try:
                kind = sh.get("type")
                if kind == "circle":
                    painter.setPen(QtCore.Qt.NoPen)
                    painter.setBrush(self.COLOR)
                    painter.drawEllipse(self._shape_rect(sh))
                elif kind == "rect":
                    painter.setPen(QtCore.Qt.NoPen)
                    painter.setBrush(self.COLOR)
                    rad = float(sh.get("radius", 0))
                    painter.drawRoundedRect(self._shape_rect(sh), rad, rad)
                elif kind == "line":
                    pen = QtGui.QPen(self.COLOR, float(sh.get("width", 1)))
                    pen.setCapStyle(QtCore.Qt.RoundCap)
                    painter.setPen(pen)
                    painter.setBrush(QtCore.Qt.NoBrush)
                    painter.drawLine(QtCore.QPointF(*sh["p1"]), QtCore.QPointF(*sh["p2"]))
            except (KeyError, TypeError, ValueError):
                continue
