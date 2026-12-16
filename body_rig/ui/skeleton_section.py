# -*- coding: utf-8 -*-
"""ui/skeleton_section.py — 설명서 '지원하는 스켈레톤' 섹션(Maya판, Qt).

Blender판 1.5.2와 같은 내용·동작을 Qt로 다시 그린 것(설계: "RISO 설명서 '지원하는 스켈레톤' — Blender판
구현 정리 (Maya판 이식용)" 문서).
· 표·표기 변환은 Blender판과 같은 파일 core/standard_skeleton.py를 그대로 쓴다.
· 네이밍(추천·관절·세그먼트) · spine(3·5) · 표기(camel·Pascal·snake·UPPER) 세 조작은 서로 독립이고,
  트리의 이름·줄 수만 바뀐다. 그림은 spine 개수만 따른다.
· 트리의 뼈를 누르면 그림의 관절이 주황으로 강조되고, 같은 줄을 다시 누르면 해제된다.
· 장면에는 아무것도 만들지 않는다(읽기 전용). 조작 상태는 위젯 안에만.
· Maya에는 아마추어 오브젝트가 없으므로 관절 네이밍의 '(Armature)' 자리는 '(최상위 널)'로 보여 준다.
"""
from __future__ import absolute_import

import os

from ...common.qt import QtCore, QtGui, QtWidgets, QtSvg
from ..utils.i18n import tr
from ..core import standard_skeleton as SK

# ── 그림 — 좌표는 피커 장면 단위(x = 캐릭터 왼쪽이 +, y = 아래로 +), 몸은 피커 기본 배경 ──────────────
BODY_SVG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "picker", "resources", "body_default.svg")
VIEWBOX = (-324.0, 6.0, 648.0, 611.0)
JOINTS = {"head": (0, 76), "neck": (0, 117), "pelvis": (0, 266), "clavicle": (14, 140),
          "upperarm": (58, 144), "lowerarm": (108, 195), "hand": (162, 253),
          "thigh": (28, 308), "calf": (41, 395), "foot": (50, 478), "toe": (53, 500), "root": (0, 520)}
RINGS = {"head", "pelvis", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot"}
SPINE_Y = (238.0, 148.0)                        # 아래 → 위, 개수대로 고르게
FINGER_AXES = (("thumb", (171, 316), (168, 349.25)), ("index", (197.4, 315.5), (236.75, 358.6)),
               ("middle", (209.9, 306.1), (251.75, 351.1)), ("ring", (218, 294.9), (258.6, 334.9)),
               ("pinky", (223.6, 283), (251.75, 308.6)))
FINGER_T = (0.22, 0.535, 0.85)
C_BODY, C_DOT, C_RING_IN, C_LINE, C_HI = "#5E6366", "#2E3032", "#4C5154", "#3A3D40", "#FF6A2B"
KIND_MARK = {SK.OK: (u"✓", "#7fbf7f"), SK.LIMIT: (u"ⓘ", "#d9b45c"), SK.SKIP: (u"✕", "#d97a6c")}


def joint_points(spines):
    """{점 키: (x, y)} — 캐릭터 왼쪽. 오른쪽은 '키@r'로 x를 뒤집은 것."""
    pts = dict(JOINTS)
    lo, hi = SPINE_Y
    for i in range(spines):
        pts["spine_%02d" % (i + 1)] = (0.0, lo + (hi - lo) * i / float(max(1, spines - 1)))
    for f, b, t in FINGER_AXES:
        for n, k in enumerate(FINGER_T, 1):
            pts["%s_%d" % (f, n)] = (b[0] + (t[0] - b[0]) * k, b[1] + (t[1] - b[1]) * k)
    for k, (x, y) in list(pts.items()):
        if x:
            pts[k + "@r"] = (-x, y)
    return pts


def links(spines):
    """연결선(점 키 쌍) — 양쪽 팔다리·손가락 포함."""
    sp = ["pelvis"] + ["spine_%02d" % (i + 1) for i in range(spines)] + ["neck", "head"]
    out = list(zip(sp, sp[1:]))
    top = "spine_%02d" % spines
    for s in ("", "@r"):
        arm = [top, "clavicle" + s, "upperarm" + s, "lowerarm" + s, "hand" + s]
        leg = ["pelvis", "thigh" + s, "calf" + s, "foot" + s, "toe" + s]
        out += list(zip(arm, arm[1:])) + list(zip(leg, leg[1:]))
        for f, _b, _t in FINGER_AXES:
            ch = ["hand" + s] + ["%s_%d%s" % (f, n, s) for n in (1, 2, 3)]
            out += [(a, b, "finger") for a, b in zip(ch, ch[1:])]
    return out


class SkeletonFigure(QtWidgets.QWidget):
    """몸 실루엣 + 관절. highlight(점 키 목록)를 주황으로 덮어 그린다."""

    def __init__(self, parent=None):
        super(SkeletonFigure, self).__init__(parent)
        self.spines = 3
        self.hi = []
        self._svg = QtSvg.QSvgRenderer(BODY_SVG) if QtSvg is not None and os.path.isfile(BODY_SVG) else None
        self._content = None                    # 실제로 그려지는 몸·관절의 외곽(장면 좌표) — 처음 그릴 때 잼
        self.setMinimumSize(220, 220)

    def set_state(self, spines, hi):
        self.spines, self.hi = spines, list(hi or [])
        self.update()

    def content_rect(self):
        """몸 SVG에서 실제로 칠해진 영역 + 관절 점(양쪽·root 막대 포함)의 외곽(장면 좌표).
        viewBox의 위아래 여백이 달라서, 이걸 기준으로 가운데에 놓아야 몸이 트리의 정말 가운데에 온다."""
        if self._content is None:
            vx, vy, vw, vh = VIEWBOX
            xs, ys = [], []
            if self._svg is not None:
                k = 2.0                                           # 장면 1단위 = 2px로 재기
                img = QtGui.QImage(int(vw * k), int(vh * k), QtGui.QImage.Format_ARGB32)
                img.fill(0)
                p = QtGui.QPainter(img); self._svg.render(p, QtCore.QRectF(0, 0, vw * k, vh * k)); p.end()
                for y in range(0, img.height(), 2):
                    for x in range(0, img.width(), 2):
                        if (img.pixel(x, y) >> 24) & 255 > 16:
                            xs.append(vx + x / k); ys.append(vy + y / k)
            for x, y in joint_points(5).values():
                xs.append(x); ys.append(y)
            pad = 20.0                                            # 관절 고리·root 막대 두께
            self._content = (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
        return self._content

    def _xf(self):
        """장면 좌표 → 위젯 좌표 — 실제 그림 외곽을 비율 유지로 꽉 채워 가운데(가로·세로)."""
        x0, y0, x1, y1 = self.content_rect()
        s = min(self.width() / (x1 - x0), self.height() / (y1 - y0))
        ox = self.width() / 2.0 - (x0 + x1) / 2.0 * s
        oy = self.height() / 2.0 - (y0 + y1) / 2.0 * s
        return s, ox, oy

    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        s, ox, oy = self._xf()
        vx, vy, vw, vh = VIEWBOX
        if self._svg is not None:
            self._svg.render(p, QtCore.QRectF(ox + vx * s, oy + vy * s, vw * s, vh * s))
        pts = joint_points(self.spines)
        W = lambda k: QtCore.QPointF(ox + pts[k][0] * s, oy + pts[k][1] * s)  # noqa: E731
        u = (vw * s) / 900.0                                         # 문서의 px 값은 그림(viewBox 폭) 900px 기준
        for ln in links(self.spines):
            fine = len(ln) == 3
            p.setPen(QtGui.QPen(QtGui.QColor(C_LINE), max(1.0, (1.4 if fine else 2.6) * u * 3)))
            p.drawLine(W(ln[0]), W(ln[1]))
        p.setPen(QtCore.Qt.NoPen)
        for k, (x, y) in pts.items():
            base = k.split("@")[0]
            c = W(k)
            if base == "root":
                p.setBrush(QtGui.QColor(C_DOT))
                p.drawRect(QtCore.QRectF(c.x() - 60 * u, c.y() - 3 * u, 120 * u, 6 * u))
                p.drawEllipse(c, 6 * u, 6 * u)
            elif base in RINGS:
                p.setBrush(QtGui.QColor(C_DOT)); p.drawEllipse(c, 14 * u, 14 * u)
                p.setBrush(QtGui.QColor(C_RING_IN)); p.drawEllipse(c, 9 * u, 9 * u)
            elif base.split("_")[0] in SK.FINGERS:
                p.setBrush(QtGui.QColor(C_DOT)); p.drawEllipse(c, 4 * u, 4 * u)
            else:
                p.setBrush(QtGui.QColor(C_DOT)); p.drawEllipse(c, 7 * u, 7 * u)
        many = len(self.hi) > 4
        for k in self.hi:
            if k not in pts:
                continue
            c = W(k)
            base = k.split("@")[0]
            if many:
                p.setBrush(QtGui.QColor(C_HI)); p.drawEllipse(c, 7 * u, 7 * u)
            elif base in RINGS or base == "root":
                p.setBrush(QtGui.QColor(C_HI)); p.drawEllipse(c, 17 * u, 17 * u)
                p.setBrush(QtGui.QColor(C_RING_IN)); p.drawEllipse(c, 11.5 * u, 11.5 * u)
                p.setBrush(QtGui.QColor(C_HI)); p.drawEllipse(c, 5 * u, 5 * u)
            else:
                p.setBrush(QtGui.QColor(C_HI)); p.drawEllipse(c, 11 * u, 11 * u)
                p.setBrush(QtGui.QColor(C_RING_IN)); p.drawEllipse(c, 6 * u, 6 * u)
        p.end()


# ── 섹션 ────────────────────────────────────────────────────────────────────────
STYLE_LABELS = ((SK.RECOMMENDED, u"추천 네이밍"), (SK.JOINT, u"관절 네이밍"), (SK.SEGMENT, u"세그먼트 네이밍"))
SPINE_LABELS = ((3, u"spine 3개 (Only FK)"), (5, u"spine 5개 (IK+FK)"))
CASE_LABELS = (("CAMEL", "camelCase"), ("PASCAL", "PascalCase"), ("SNAKE", "snake_case"), ("UPPER", "UPPER_CASE"))
_SEG_STYLE = ("QPushButton{background:#2a2a2a;color:#aaa;border:1px solid #3a3a3a;padding:4px 10px;font-size:12px;}"
              "QPushButton:checked{background:#3d4a5c;color:#e6e6e6;border-color:#55657a;}")


class _Tree(QtWidgets.QTreeWidget):
    """두 칸 폭은 SkeletonSection._fit_width가 내용(모든 네이밍·표기 중 가장 긴 글자)에 맞춰 고정한다."""


class SkeletonSection(QtWidgets.QWidget):
    """설명서 '지원하는 스켈레톤' — 접는 머리글 + 조작 3개 + 그림·트리 + 범례."""

    def __init__(self, parent=None):
        super(SkeletonSection, self).__init__(parent)
        self.style, self.spines, self.case, self.sel = SK.RECOMMENDED, 3, "CAMEL", None
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.head = QtWidgets.QToolButton()
        self.head.setCheckable(True)
        self.head.setChecked(False)                        # Maya판은 기본 접힘(설명서 첫 화면을 짧게)
        self.head.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.head.setArrowType(QtCore.Qt.DownArrow)
        self.head.setText(tr(u"지원하는 스켈레톤"))
        self.head.setStyleSheet("QToolButton{border:none;color:#ddd;font-weight:bold;font-size:12px;}")
        self.head.toggled.connect(self._fold)
        v.addWidget(self.head)
        self.body = QtWidgets.QWidget()
        self.body.setStyleSheet("QWidget{background:#1a1a1a;}")
        bv = QtWidgets.QVBoxLayout(self.body)
        bv.setContentsMargins(10, 10, 10, 10)
        bv.setSpacing(8)
        v.addWidget(self.body)

        def seg_row(items, on):
            row = QtWidgets.QHBoxLayout(); row.setSpacing(0); row.setContentsMargins(0, 0, 0, 0)
            grp = QtWidgets.QButtonGroup(self); grp.setExclusive(True)
            btns = {}
            for val, label in items:
                b = QtWidgets.QPushButton(tr(label)); b.setCheckable(True); b.setStyleSheet(_SEG_STYLE)
                b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)   # 버튼끼리 같은 폭으로 꽉 차게
                b.clicked.connect(lambda _c=False, x=val: on(x))
                grp.addButton(b); row.addWidget(b); btns[val] = b
            return row, btns
        r1, self.style_btns = seg_row(STYLE_LABELS, self._set_style)
        r2, self.spine_btns = seg_row(SPINE_LABELS, self._set_spines)
        r3 = QtWidgets.QHBoxLayout(); r3.setContentsMargins(0, 0, 0, 0)
        self.case_box = QtWidgets.QComboBox()
        for val, label in CASE_LABELS:
            self.case_box.addItem(label, val)
        self.case_box.currentIndexChanged.connect(lambda _i: self._set_case(self.case_box.currentData()))
        self.case_box.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        r3.addWidget(self.case_box)
        # 조작 세 줄 — 왼쪽 이름표 열(네이밍 · spine · 표기)에 맞춰 같은 열에서 시작
        grid = QtWidgets.QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(6)
        for r, (text, lay) in enumerate(((u"네이밍", r1), (u"spine", r2), (u"표기", r3))):
            lab = QtWidgets.QLabel(tr(text)); lab.setStyleSheet("color:#aaa;font-size:12px;")
            grid.addWidget(lab, r, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
            grid.addLayout(lay, r, 1)
        grid.setColumnStretch(1, 1)
        self.style_btns[self.style].setChecked(True)
        self.spine_btns[self.spines].setChecked(True)

        # 격자 3줄 — ① 빈칸 | 조작, ② 그림 | 트리, ③ 빈칸 | 범례. 조작·범례가 트리 박스의 왼쪽 선에서 시작하고,
        # 그림은 트리의 세로 가운데(그림 칸 높이 = 트리 높이). 그림 40% : 오른쪽 60%.
        mid = QtWidgets.QGridLayout(); mid.setHorizontalSpacing(10); mid.setVerticalSpacing(8)
        self.fig = SkeletonFigure()
        self.tree = _Tree()
        self.tree.header().setStretchLastSection(False)   # 설명 칸이 남는 폭을 먹지 않게 — 두 칸 다 내용 폭
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(10)
        self.tree.setRootIsDecorated(False)
        self.tree.setItemsExpandable(False)
        self.tree.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.tree.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.tree.setAllColumnsShowFocus(True)
        self.tree.setFocusPolicy(QtCore.Qt.NoFocus)        # 점선 포커스 테두리 없이
        self.tree.setStyleSheet("QTreeWidget{background:#202020;color:#ccc;border:1px solid #333;font-size:11px;"
                                "selection-background-color:#4a3a30;show-decoration-selected:1;}"
                                "QTreeWidget::item{border-right:1px solid #333;padding:1px 2px;}"
                                "QTreeWidget::item:selected,QTreeWidget::item:selected:active,"
                                "QTreeWidget::item:selected:!active{background:#4a3a30;color:#fff;}"
                                "QTreeWidget::branch:selected{background:#4a3a30;}")
        self.tree.itemClicked.connect(self._on_click)
        # 그림 40% : 오른쪽 60% — Blender판은 50:50이지만 Maya 창에서 깊은 줄(손가락)의 이름이 다 보이게
        mid.addLayout(grid, 0, 1)
        mid.addWidget(self.fig, 1, 0, QtCore.Qt.AlignVCenter)
        mid.addWidget(self.tree, 1, 1)
        mid.setColumnStretch(0, 1)                        # 남는 폭은 모두 그림 칸 — 그림이 커짐
        mid.setColumnStretch(1, 0)                        # 오른쪽 칸 = 트리 내용 폭(죽은 여백 없음)
        bv.addLayout(mid)
        legend = QtWidgets.QLabel(u"<span style='color:%s'>✓</span> %s  ·  <span style='color:%s'>ⓘ</span> %s  ·  "
                                  u"<span style='color:%s'>✕</span> %s" % (
                                      KIND_MARK[SK.OK][1], tr(u"컨트롤 생성"), KIND_MARK[SK.LIMIT][1], tr(u"조건부"),
                                      KIND_MARK[SK.SKIP][1], tr(u"제외·특수 처리")))
        legend.setTextFormat(QtCore.Qt.RichText)
        legend.setStyleSheet("color:#999;font-size:11px;")
        mid.addWidget(legend, 2, 1)                       # 범례도 트리 박스와 같은 열
        self._fit_width()
        self._rebuild()
        self._fold(self.head.isChecked())                 # 시작 상태(접힘) 반영

    # 조작
    def _fold(self, on):
        self.head.setArrowType(QtCore.Qt.DownArrow if on else QtCore.Qt.RightArrow)
        self.body.setVisible(on)
        if on:                                            # 접혀 있는 동안은 줄 높이를 못 재므로 펼칠 때 다시(Maya 글꼴 기준)
            QtCore.QTimer.singleShot(0, self._fit_width)
            QtCore.QTimer.singleShot(0, self._fit)

    def _set_style(self, s):
        self.style = s; self._rebuild()

    def _set_spines(self, n):
        self.spines = n; self._rebuild()

    def _set_case(self, c):
        self.case = c or "CAMEL"; self._rebuild()

    def _on_click(self, item, _col):
        key = item.data(0, QtCore.Qt.UserRole)
        if key == self.sel:                               # 같은 줄을 다시 누르면 해제
            self.sel = None
            self.tree.clearSelection()
        else:
            self.sel = key
        self.fig.set_state(self.spines, SK.dots_of(self.sel) if self.sel else [])

    # 트리
    def display_name(self, raw):
        if raw == "(Armature)":
            return tr(u"(최상위 널)")
        return SK.case_name(raw, self.case)

    def display_note(self, key, note):
        if note == u"Root (아마추어 오브젝트)":
            return tr(u"Root (최상위 널)")
        return tr(note) if note else u""

    def tree_rows(self):
        """[(부모 줄 키 또는 None, 줄 키, 이름, 설명, 종류)] — 손가락은 '손가락 5개' 줄 아래로 묶는다."""
        es = SK.entries(self.style, self.spines)
        out, finger_row = [], False
        for e in es:
            parent = e["parent"]
            if e["group"] == "finger" and parent == "hand":
                if not finger_row:
                    out.append(("hand", SK.FINGERS_ROW, tr(u"손가락 5개"), "Finger", SK.OK))
                    finger_row = True
                parent = SK.FINGERS_ROW
            out.append((parent, e["key"], self.display_name(e["names"][self.style]),
                        self.display_note(e["key"], e["notes"][self.style]), e["kinds"][self.style]))
        return out

    def _rebuild(self):
        self.tree.clear()
        items = {}
        for parent, key, name, note, kind in self.tree_rows():
            it = QtWidgets.QTreeWidgetItem([name, u""])
            it.setData(0, QtCore.Qt.UserRole, key)
            it.setToolTip(0, name)
            if note:
                mark, color = KIND_MARK.get(kind, (u"", "#aaa"))
                it.setText(1, u"%s %s" % (mark, note))
                it.setToolTip(1, note)
                it.setForeground(1, QtGui.QBrush(QtGui.QColor(color if kind != SK.OK else "#bbb")))
            par = items.get(parent)
            (par.addChild(it) if par is not None else self.tree.addTopLevelItem(it))
            items[key] = it
        self.tree.expandAll()

        self._fit()
        QtCore.QTimer.singleShot(0, self._fit)            # 창이 뜬 뒤 실제 줄 높이로 다시(Maya 글꼴)
        if self.sel is not None and self.sel not in items:
            self.sel = None
        if self.sel is not None:
            items[self.sel].setSelected(True)
        self.fig.set_state(self.spines, SK.dots_of(self.sel) if self.sel else [])

    def _fit_width(self):
        """트리 두 칸 폭 = 3 네이밍 × 4 표기 × spine 3·5 전부 중 가장 긴 이름·설명(들여쓰기·표시 포함) — 조작을 바꿔도 폭이 들썩이지 않게."""
        self.tree.ensurePolished()
        fm = self.tree.fontMetrics()
        adv = (lambda t: fm.horizontalAdvance(t)) if hasattr(fm, "horizontalAdvance") else (lambda t: fm.width(t))
        ind = self.tree.indentation()
        keep = (self.style, self.spines, self.case)
        w0 = w1 = 0
        for st in SK.STYLES:
            for sp in SK.SPINE_OPTIONS:
                for cs in SK.CASES:
                    self.style, self.spines, self.case = st, sp, cs
                    depth = {}
                    for parent, key, name, note, kind in self.tree_rows():
                        d = depth[key] = (depth[parent] + 1) if parent in depth else 0
                        w0 = max(w0, (d + 1) * ind + adv(name))
                        if note:
                            w1 = max(w1, adv(u"%s %s" % (KIND_MARK.get(kind, (u"", ""))[0], note)))
        self.style, self.spines, self.case = keep
        w0 += 16; w1 += 16                                 # 칸 안 여백·구분선
        self.tree.setColumnWidth(0, w0)
        self.tree.setColumnWidth(1, w1)
        self.tree.setFixedWidth(w0 + w1 + 2 * self.tree.frameWidth() + 2)

    def _fit(self):
        """트리 높이 = 실제 줄 높이 합(빈 공간·스크롤 없음), 그림도 같은 높이 → 그림이 트리의 세로 가운데."""
        hs = [self.tree.visualItemRect(it).height() for it in self._iter_items()]
        if hs and min(hs) > 0:
            h = sum(hs)
        else:                                             # 아직 화면에 안 떴으면 어림값
            h = len(hs) * max(self.tree.sizeHintForRow(0), self.fontMetrics().height() + 4, 16)
        h += 2 * self.tree.frameWidth() + 2
        self.tree.setFixedHeight(int(h))
        self.fig.setFixedHeight(int(h))

    def _iter_items(self):
        it = QtWidgets.QTreeWidgetItemIterator(self.tree)
        while it.value():
            yield it.value()
            it += 1
