# -*- coding: utf-8 -*-
"""ui/retarget_ui.py — RISO Retarget 창(PySide2·PySide6 공통, 도킹 가능).

· 탭: 설명서 / Retarget-Mixamo(Mixamo FBX·네임스페이스·버튼·확인할 항목·매핑 표·로그) / Plugin Setting(언어·로그·사전 설정).
· 탭 이름에 소스를 붙여 둔다 — 다른 애니메이션 소스를 붙일 때 Retarget-○○ 탭을 늘리는 구조.
· 계산은 모두 core.retarget.run()이 한다. 이 창은 옵션을 모아 넘기고, 확인할 항목(경고·오류가 있을 때만)·매핑 표·로그를 보여 준다.
· 언어는 RISO Rig와 같은 optionVar를 쓴다(utils/i18n.py). 바꾸면 창을 다시 연다.
· 내부 값(로그 레벨 "정보·진단·경고·오류")은 번역하지 않는다 — 보이는 자리에서만 tr.
· 기준 자세는 UI에 두지 않는다(자세 맞춤이 방향을 흡수해 사용자 선택이 무의미). core의 run(rest=)은
  기본값 "auto"로 남겨, 비틀림 문제 조사 때 스크립트로 비교할 수 있게 했다.
"""

import os
import html
import re
import time

# Maya 2025+는 PySide6, 2022~2024는 PySide2 — 한 코드로 둘 다 지원한다.
from ...common.qt import QtWidgets, QtCore, QtGui   # riso_rig/common/qt.py

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from ..utils import i18n
from ..utils.i18n import tr
from ..core import retarget as core
from ..core import restore as core_restore
from ..core.naming import tier_ctrls
from .manual_content import MANUAL
from ..core.naming import mapping_order_key


WINDOW_NAME = "RISORetargetDockableUI"
WINDOW_TITLE = "RISO Retarget"
_INSTANCE = None
# 로그 기록 — 창을 다시 열어도(언어 변경 등) Maya 세션 동안 전부 보존한다
_LOG_HISTORY = []

# 로그 레벨(내부 값 — 번역하지 않음) → 색
# RISO Rig의 _LOG_COLORS와 같은 색(레벨은 글자 대신 색으로만 구분)
_LEVEL_COLOR = {"정보": "#cfcfcf", "진단": "#7fa8ff", "경고": "#e0c341", "오류": "#ff6b6b", "구분": "#cfcfcf"}

_S = """
QWidget{background:#252525;color:#cccccc;font-size:12px;}
QLabel{color:#cccccc;}
QToolTip{background:#1a1a1a;color:#eee;border:1px solid #555;padding:4px 8px;font-size:11px;}
QGroupBox{border:none;margin-top:18px;padding-top:2px;color:#888;font-size:11px;}
QGroupBox::title{subcontrol-origin:margin;subcontrol-position:top left;left:4px;top:2px;padding:0 2px;}
QPushButton{background:#333;border:1px solid #4a4a4a;border-radius:3px;padding:4px 10px;color:#ccc;}
QPushButton:hover{background:#3d3d3d;border-color:#666;}
QPushButton:pressed{background:#1e1e1e;}
QPushButton:disabled{background:#2a2a2a;border-color:#3a3a3a;color:#666;}
QPushButton#btn_check{background:#2a1a3a;border-color:#5a3a7a;color:#bb88ee;font-size:13px;}
QPushButton#btn_check:hover{background:#3a2050;}
QPushButton#btn_run{background:#1a2a4a;border-color:#2a4a8a;color:#6699dd;font-size:13px;}
QPushButton#btn_run:hover{background:#243460;}
QPushButton#btn_reset{background:#3a2a1a;border-color:#7a5a3a;color:#ddaa77;font-size:13px;}
QPushButton#btn_reset:hover{background:#4a3420;}
QLineEdit{background:#1e1e1e;border:1px solid #3a3a3a;border-radius:3px;padding:3px 6px;color:#ccc;}
QLineEdit:focus{border-color:#4a6a9a;}
QComboBox{background:#333;border:1px solid #4a4a4a;border-radius:3px;padding:3px 6px;}
QComboBox QAbstractItemView{background:#252525;border:1px solid #4a4a4a;}
QCheckBox{color:#cccccc;spacing:4px;}
QCheckBox:disabled{color:#666;}
QCheckBox::indicator{width:14px;height:14px;border:1px solid #555;border-radius:2px;background:#2a2a2a;}
QCheckBox::indicator:checked{background:#3a8a5a;border-color:#55cc77;}
QSpinBox{background:#333;border:1px solid #4a4a4a;border-radius:3px;padding:2px 6px;color:#ccc;}
QSpinBox:disabled{color:#555;}
QTableWidget{background:#1a1a1a;border:1px solid #2a2a2a;gridline-color:#262626;color:#bbb;font-size:12px;
             outline:none;}
QTableWidget::item:selected{background:#1a2a4a;color:#88bbff;}
QHeaderView{background:#1a1a1a;}
QHeaderView::section{background:#222;color:#999;border:none;border-right:1px solid #2c2c2c;
                     border-bottom:1px solid #333;padding:4px 3px;font-size:11px;}
QHeaderView::section:last{border-right:none;}
QPlainTextEdit, QTextBrowser{background:#1a1a1a;border:1px solid #2a2a2a;border-radius:3px;font-size:11px;}
QTabWidget::pane{border:1px solid #3a3a3a;}
QTabBar::tab{background:#1e1e1e;border:1px solid #3a3a3a;padding:6px 18px;border-bottom:none;
             border-radius:3px 3px 0 0;color:#777;}
QTabBar::tab:selected{background:#252525;color:#cccccc;border-bottom:1px solid #252525;}
QSplitter::handle{background:#333;}
QScrollBar:vertical{background:#1e1e1e;width:7px;border-radius:3px;}
QScrollBar::handle:vertical{background:#444;border-radius:3px;min-height:20px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QScrollBar:horizontal{background:#1e1e1e;height:7px;border-radius:3px;}
QScrollBar::handle:horizontal{background:#444;border-radius:3px;min-width:20px;}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0;}
QScrollArea{border:none;background:transparent;}
"""

# 세그먼트 버튼(Blender처럼 한 줄에 붙은 사각 버튼) — 어두운 상자(_box)의 스타일이 자식까지 덮으므로
# 버튼 묶음 위젯에 직접 입힌다
_SEG_CSS = """
QPushButton#seg_l,QPushButton#seg_m,QPushButton#seg_r{background:#3a3a3a;border:1px solid #1e1e1e;border-radius:0;
    padding:3px 8px;color:#d0d0d0;}
QPushButton#seg_l{border-top-left-radius:3px;border-bottom-left-radius:3px;}
QPushButton#seg_r{border-top-right-radius:3px;border-bottom-right-radius:3px;border-left:none;}
QPushButton#seg_m{border-left:none;}
QPushButton#seg_l:hover,QPushButton#seg_m:hover,QPushButton#seg_r:hover{background:#474747;}
QPushButton#seg_l:checked,QPushButton#seg_m:checked,QPushButton#seg_r:checked{background:#4772b3;color:#ffffff;}
QPushButton#seg_l:disabled,QPushButton#seg_m:disabled,QPushButton#seg_r:disabled{background:#2c2c2c;color:#666;}
QPushButton#seg_l:checked:disabled,QPushButton#seg_m:checked:disabled,QPushButton#seg_r:checked:disabled{background:#33405a;color:#8a8a8a;}
"""

_AL_LEFT = QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter
_AL_CENTER = QtCore.Qt.AlignCenter
_OK, _WARN, _ERR = "#66cc88", "#e0c341", "#ff6b6b"     # 경고·오류는 로그와 같은 색
TRACK_OK, TRACK_WARN = 2.0, 10.0       # 오차 색 기준(도)


def _box():
    """그룹 안의 어두운 상자(RISO와 같은 톤)."""
    w = QtWidgets.QWidget()
    w.setStyleSheet("QWidget{background:#1a1a1a;}")
    lay = QtWidgets.QVBoxLayout(w)
    lay.setContentsMargins(12, 10, 12, 10)
    lay.setSpacing(6)
    return w, lay


def _group(title, parent_layout):
    grp = QtWidgets.QGroupBox(title)
    gv = QtWidgets.QVBoxLayout(grp)
    gv.setContentsMargins(0, 0, 0, 0)
    box, lay = _box()
    gv.addWidget(box)
    parent_layout.addWidget(grp)
    return lay


def _tip(title, *paras):
    """자세한 툴팁(서식 글자). 제목은 굵게, 문단은 줄을 띄운다. 폭은 고정해 긴 문장도 읽기 좋게 꺾는다.
    번역 열쇠는 문단 단위(호출하는 쪽에서 tr)."""
    body = "".join("<p style='margin:5px 0 0 0;'>{}</p>".format(html.escape(p)) for p in paras)
    return "<qt><table width='360'><tr><td><b>{}</b>{}</td></tr></table></qt>".format(html.escape(title), body)


def _hint(text):
    lb = QtWidgets.QLabel(text)
    lb.setWordWrap(True)
    lb.setStyleSheet("color:#888;font-size:11px;")
    return lb


def _scroll_page():
    """스크롤되는 탭 한 장 → (탭 위젯, 세로 레이아웃)."""
    sc = QtWidgets.QScrollArea()
    sc.setWidgetResizable(True)
    body = QtWidgets.QWidget()
    sc.setWidget(body)
    v = QtWidgets.QVBoxLayout(body)
    v.setSpacing(6)
    return sc, v


class RetargetWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):
    def __init__(self, parent=None):
        super(RetargetWindow, self).__init__(parent=parent)
        self.setObjectName(WINDOW_NAME)
        self.setWindowTitle(WINDOW_TITLE)
        self.setStyleSheet(_S)
        self._logs = _LOG_HISTORY    # (레벨, 문장) — 실행마다 지우지 않고 이어 쌓는다
        self._busy = False
        self._last_pump = 0.0
        self._build()

    # ── 화면 구성 ──────────────────────────────────────────
    def _build(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        self._tabs = QtWidgets.QTabWidget()
        outer.addWidget(self._tabs)
        self._tabs.addTab(self._build_manual(), tr("설명서"))
        self._tabs.addTab(self._build_retarget(), "Retarget-Mixamo")            # 탭 이름은 영어 고정(RISO와 같음)
        # 확장 대비: Kimodo · ActionForge 등은 "Retarget-○○" 탭을 이 아래에 하나씩 추가한다(core/retarget.py 머리 설명 참고)
        self._tabs.addTab(self._build_settings(), "Plugin Setting")
        self._tabs.setCurrentIndex(1)
        self._sync_enabled()
        self._render_log()                       # 이전 창의 기록을 다시 보여 준다

    def _build_manual(self):
        """설명서 탭 — RISO Rig와 같은 구조: 스크롤 한 화면에 글 상자가 차례로 쌓인다.
        본문은 ui/manual_content.py(언어별)."""
        sc = QtWidgets.QScrollArea()
        sc.setWidgetResizable(True)
        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        def make_box(text):
            lb = QtWidgets.QLabel(text)
            lb.setWordWrap(True)
            lb.setTextFormat(QtCore.Qt.RichText)
            lb.setStyleSheet("QLabel{background:#1a1a1a;padding:10px 12px;color:#bbb;font-size:12px;}")
            return lb

        for _key, title, boxes in (MANUAL.get(i18n.get_language()) or MANUAL["ko"]):
            if not title:                       # 제목 없는 섹션 — 그룹 없이 상자만
                for text in boxes:
                    v.addWidget(make_box(text))
                continue
            grp = QtWidgets.QGroupBox(title)
            gv = QtWidgets.QVBoxLayout(grp)
            gv.setContentsMargins(0, 0, 0, 0)
            gv.setSpacing(8)
            for text in boxes:
                gv.addWidget(make_box(text))
            v.addWidget(grp)
        v.addStretch(1)
        sc.setWidget(inner)
        return sc

    def _build_retarget(self):
        page = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(page)
        v.setContentsMargins(4, 0, 4, 4)
        v.setSpacing(6)

        # 소스·대상 — 제목·상자 없이 두 줄(설명은 설명서에)
        grid = QtWidgets.QGridLayout()
        grid.setContentsMargins(6, 8, 6, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        lb_fbx = QtWidgets.QLabel("Mixamo FBX")            # 라벨은 영어 고정(탭 이름처럼)
        lb_ns = QtWidgets.QLabel("Namespace")
        # 라벨 폭을 직접 고정하지 않는다 — 스타일(글꼴)이 입혀지기 전에 잰 폭은 Maya에서 작게 나와
        # "네임스페이"처럼 잘렸다. 격자 첫 열이 긴 라벨에 맞춰 스스로 넓어지게 둔다.

        # FBX — 칸에는 파일 이름만(Blender판과 같게), 전체 경로는 _fbx_path에 따로 두고 툴팁으로 보인다.
        # 칸은 읽기 전용 — 칸 어디를 눌러도, 칸 안 폴더 아이콘을 눌러도 파일을 고른다.
        self._fbx_path = ""
        self._ed_fbx = QtWidgets.QLineEdit()
        self._ed_fbx.setReadOnly(True)
        self._ed_fbx.setCursor(QtCore.Qt.PointingHandCursor)
        self._ed_fbx.setPlaceholderText(tr("눌러서 FBX 파일을 불러오십시오"))
        self._ed_fbx.setToolTip(tr("Mixamo에서 받은 애니메이션 FBX. 칸이나 폴더 아이콘을 누르면 파일을 고를 수 있습니다."))
        act = self._ed_fbx.addAction(self.style().standardIcon(QtWidgets.QStyle.SP_DirOpenIcon),
                                     QtWidgets.QLineEdit.TrailingPosition)
        act.setToolTip(tr("FBX 파일 불러오기"))
        act.triggered.connect(self._browse)
        self._ed_fbx.installEventFilter(self)

        self._ed_ns = QtWidgets.QLineEdit()
        self._ed_ns.setPlaceholderText(tr("레퍼런스이거나 네임스페이스가 있을 때만 입력해 주십시오 (예: char:)"))
        self._ed_ns.setToolTip(tr("리그 컨트롤 이름 앞에 붙은 네임스페이스를 콜론까지 포함해 입력합니다. 예: char:"))

        self._ed_ns.editingFinished.connect(self._refresh_scene_state)

        grid.addWidget(lb_fbx, 0, 0)
        grid.addWidget(self._ed_fbx, 0, 1)
        grid.addWidget(lb_ns, 1, 0)
        grid.addWidget(self._ed_ns, 1, 1)

        grid.setColumnStretch(1, 1)
        v.addLayout(grid)

        # 루트 모션 — 실행 전에 고르는 값이라 FBX 칸 바로 아래(Blender판과 같은 자리·같은 모양)
        #   한 줄에 붙은 사각 버튼(세그먼트) 중 하나를 고른다. 라벨 열 | 버튼 열(절반씩 꽉 차게)
        def segmented(*buttons):
            w = QtWidgets.QWidget()
            w.setStyleSheet(_SEG_CSS)
            hl = QtWidgets.QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(0)
            grp = QtWidgets.QButtonGroup(w)
            grp.setExclusive(True)
            for i, b in enumerate(buttons):
                b.setCheckable(True)
                b.setObjectName("seg_l" if i == 0 else ("seg_r" if i == len(buttons) - 1 else "seg_m"))
                b.setMinimumHeight(24)
                b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
                b.setFocusPolicy(QtCore.Qt.NoFocus)
                grp.addButton(b, i)
                hl.addWidget(b, 1)
            return w
        self._rb_body = QtWidgets.QPushButton(tr("몸통에 받기"))
        self._rb_body.setToolTip(_tip(
            tr("몸통에 받기"),
            tr("이동과 방향 전환을 모두 COG가 받습니다. 루트(마스터) 컨트롤은 움직이지 않습니다."),
            tr("엔진에서는 제자리에서 움직이는 애니메이션(In Place)처럼 root가 서 있고 골반이 이동합니다.")))
        self._rb_root = QtWidgets.QPushButton(tr("루트에 받기"))
        row_recv = segmented(self._rb_body, self._rb_root)
        self._rb_body.setChecked(True)
        self._rb_cur = QtWidgets.QPushButton(tr("현 위치"))
        self._rb_cur.setToolTip(_tip(
            tr("현 위치"),
            tr("루트 컨트롤이 지금 있는 자리에서 출발해, 소스가 움직인 만큼만 더합니다. 배치해 둔 위치가 그대로 유지됩니다.")))
        self._rb_org = QtWidgets.QPushButton(tr("원점(월드 오리진)"))
        self._rb_org.setToolTip(_tip(
            tr("원점(월드 오리진)"),
            tr("첫 프레임에 루트를 월드 원점에 두고 출발합니다. 높이와 방향은 그대로 둡니다."),
            tr("참고: 배치해 둔 위치는 바뀌지만, '리타겟 초기화'로 되돌릴 수 있습니다.")))
        row_base = segmented(self._rb_cur, self._rb_org)
        self._rb_cur.setChecked(True)
        self._ck_yaw = QtWidgets.QCheckBox(tr("진행 방향 회전도 루트로 (Yaw)"))
        self._ck_yaw.setToolTip(_tip(
            tr("진행 방향 회전도 루트로 (Yaw)"),
            tr("소스가 몸을 돌려 방향을 바꾸면, 그 회전도 루트 컨트롤이 받습니다. Maya에서는 루트 컨트롤의 Rotate Y로 들어갑니다."),
            tr("엔진에서는 언리얼 rZ · 유니티 rY로 보입니다."),
            tr("끄면: 이동만 루트가 받고, 방향 전환은 COG에 남습니다.")))
        self._lb_recv = QtWidgets.QLabel(tr("받는 곳"))
        self._lb_base = QtWidgets.QLabel(tr("루트 기준 자리"))
        box_l = _group(tr("루트 모션"), v)
        rg = QtWidgets.QGridLayout()
        rg.setContentsMargins(0, 0, 0, 0)
        rg.setHorizontalSpacing(10)
        rg.setVerticalSpacing(6)
        rg.addWidget(self._lb_recv, 0, 0)
        rg.addWidget(row_recv, 0, 1)
        rg.addWidget(self._lb_base, 1, 0)
        rg.addWidget(row_base, 1, 1)
        rg.addWidget(self._ck_yaw, 2, 0, 1, 2)
        rg.setColumnStretch(0, 1)                   # Blender처럼 라벨 절반 · 버튼 절반
        rg.setColumnStretch(1, 1)
        box_l.addLayout(rg)
        self._rb_root.toggled.connect(self._sync_root)

        row = QtWidgets.QHBoxLayout()
        self._btn_check = QtWidgets.QPushButton(tr("매핑 확인"))
        self._btn_check.setObjectName("btn_check")
        self._btn_check.setToolTip(tr("굽지 않고 매핑과 자세만 확인한 뒤 장면을 원래대로 돌립니다."))
        self._btn_run = QtWidgets.QPushButton(tr("리타겟 실행"))
        self._btn_run.setObjectName("btn_run")
        self._btn_run.setToolTip(tr("실행 전에 장면을 저장해 주십시오."))
        self._btn_reset = QtWidgets.QPushButton(tr("리타겟 초기화"))
        self._btn_reset.setObjectName("btn_reset")
        self._btn_reset.setToolTip(_tip(
            tr("리타겟 초기화"),
            tr("첫 리타겟(매핑 확인 포함) 직전 상태로 되돌립니다. 여러 번 리타겟해도 첫 리타겟 직전으로 돌아갑니다."),
            tr("되돌리는 것: 컨트롤 값·키·잠금, IKFK·Stretch, 장면 FPS·프레임 범위, '리타겟 소스 남기기'로 남은 소스."),
            tr("저장본은 장면에 들어 있어, 장면을 저장하고 다시 열어도 쓸 수 있습니다. 리타겟한 적이 없으면 꺼져 있습니다.")))
        for b in (self._btn_check, self._btn_run, self._btn_reset):
            b.setMinimumHeight(32)
            row.addWidget(b, 1)                     # 같은 크기로 나란히
        self._btn_check.clicked.connect(lambda: self._go(True))
        self._btn_run.clicked.connect(lambda: self._go(False))
        self._btn_reset.clicked.connect(self._reset)
        v.addLayout(row)

        # 확인할 항목 — 이번 실행의 경고·오류만. 없으면 숨긴다(문제가 있을 때만 나타남)
        self._grp_issue = QtWidgets.QGroupBox()
        gv = QtWidgets.QVBoxLayout(self._grp_issue)
        gv.setContentsMargins(0, 0, 0, 0)
        self._issue = QtWidgets.QTableWidget(0, 2)
        self._issue.horizontalHeader().setVisible(False)
        self._issue.verticalHeader().setVisible(False)
        self._issue.verticalHeader().setDefaultSectionSize(22)   # 한 화면에 더 많은 항목
        self._issue.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self._issue.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self._issue.setWordWrap(False)
        self._issue.setShowGrid(False)
        ih = self._issue.horizontalHeader()
        ih.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        ih.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self._issue.setToolTip(tr("항목을 누르면 문장에 나온 컨트롤·뼈 중 장면에 있는 것을 선택합니다."))
        self._issue.itemClicked.connect(self._select_issue)
        gv.addWidget(self._issue)
        self._grp_issue.setVisible(False)


        top = QtWidgets.QWidget()
        tv = QtWidgets.QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        self._tbl = QtWidgets.QTableWidget(0, 4)
        self._tbl.setHorizontalHeaderLabels([tr("소스"), tr("컨트롤"), tr("타깃 뼈"), tr("오차")])
        self._tbl.horizontalHeaderItem(3).setToolTip(tr(
            "휴식 자세에서부터 소스 뼈가 돈 만큼 타깃 뼈도 돌았는지, 애니메이션 전체에서 가장 크게 어긋난 각도입니다(FK 기준). "
            "2° 이하 초록, 10° 이하 노랑, 그 이상 빨강. 리타겟 실행 후에 표시됩니다."))
        self._tbl.verticalHeader().setVisible(False)
        self._tbl.verticalHeader().setDefaultSectionSize(26)
        self._tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self._tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self._tbl.setWordWrap(False)
        self._tbl.setShowGrid(True)                       # RISO 목록처럼 옅은 선으로 줄·열 구분(gridline-color)
        self._tbl.setFocusPolicy(QtCore.Qt.NoFocus)       # 누른 칸의 점선 테두리 없앰(행 단위 선택만)
        hh = self._tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        # 오차 열 — 고정 폭·가운데 정렬. 스크롤바가 나중에 생겨도 덮이지 않게, 스크롤바는 항상 자리를 잡아 둔다
        hh.setSectionResizeMode(3, QtWidgets.QHeaderView.Fixed)
        self._tbl.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        fm = self._tbl.fontMetrics()
        self._tbl.setColumnWidth(3, max(fm.horizontalAdvance(t) for t in (tr("오차"), "188.8°")) + 24)
        for c in range(4):                                # 머리글을 칸 내용과 같은 쪽으로 정렬
            self._tbl.horizontalHeaderItem(c).setTextAlignment(_AL_CENTER if c == 3 else _AL_LEFT)
        self._tbl.itemClicked.connect(self._select_row)
        tv.addWidget(self._tbl)
        split = QtWidgets.QSplitter(QtCore.Qt.Vertical)      # 확인할 항목 ↕ 매핑 표 — 경계를 끌어 크기 조절
        split.setChildrenCollapsible(False)
        split.addWidget(self._grp_issue)
        split.addWidget(top)
        split.setSizes([150, 400])
        v.addWidget(split, 1)

        # 로그 — RISO Rig의 공용 로그와 같은 모양(높이 76 고정, 탭 맨 아래)
        self._log = QtWidgets.QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setFixedHeight(76)
        v.addWidget(self._log)
        self._refresh_scene_state()
        return page

    def _build_settings(self):
        sc, v = _scroll_page()

        # 언어 — 어떤 언어 상태에서도 찾을 수 있게 제목은 세 언어로 고정(RISO와 같음)
        lay = _group("Language · 언어 · 言語", v)
        self._cmb_lang = QtWidgets.QComboBox()
        for code, name in i18n.LANGUAGES:
            self._cmb_lang.addItem(name, code)
        i = self._cmb_lang.findData(i18n.get_language())
        self._cmb_lang.setCurrentIndex(i if i >= 0 else 0)
        self._cmb_lang.currentIndexChanged.connect(self._on_language)
        lay.addWidget(self._cmb_lang)

        lay = _group(tr("로그"), v)
        self._ck_diag = QtWidgets.QCheckBox(tr("진단 로그 표시"))
        self._ck_diag.setToolTip(tr("매핑 목록, 뼈별 자세 맞춤 보정량 같은 자세한 로그도 보여 줍니다."))
        self._ck_diag.toggled.connect(self._render_log)
        lay.addWidget(self._ck_diag)

        # 사전 설정 — 한 묶음, 실제 처리 순서대로 준비 → 다리 → 마무리. 소제목은 작은 회색 글씨
        lay = _group(tr("사전 설정"), v)

        def sub_title(text, first=False, tip=""):
            lb = QtWidgets.QLabel(text)
            lb.setToolTip(tip)
            lb.setStyleSheet("color:#777;font-size:11px;padding-top:{}px;".format(0 if first else 6))
            lay.addWidget(lb)

        def indent(*widgets):
            box = QtWidgets.QWidget()
            bl = QtWidgets.QVBoxLayout(box)
            bl.setContentsMargins(22, 0, 0, 0)
            bl.setSpacing(6)
            for w in widgets:
                bl.addWidget(w)
            lay.addWidget(box)

        def check(text, tip, on=True):
            ck = QtWidgets.QCheckBox(text)
            ck.setToolTip(tip)
            ck.setChecked(on)
            return ck

        # 툴팁 — 무엇을 / 왜 / 끄면. 문단마다 따로 tr(번역 열쇠는 문장 단위)
        self._ck_clear = check(tr("컨트롤에 있는 기존 키 지우기"), _tip(
            tr("컨트롤에 있는 기존 키 지우기"),
            tr("리타겟할 컨트롤 채널에 이미 애니메이션 키가 있으면, 그 키를 지운 뒤 새로 굽습니다."),
            tr("끄면: 키가 하나라도 있으면 아무것도 바꾸지 않고 멈춥니다. 기존 애니메이션을 실수로 덮어쓰지 않게 하는 안전장치입니다."),
            tr("참고: 지운 키는 Ctrl+Z로 되돌릴 수 있습니다.")))
        self._ck_unlock = check(tr("FK 컨트롤의 잠긴 회전 축 풀기"), _tip(
            tr("FK 컨트롤의 잠긴 회전 축 풀기"),
            tr("팔꿈치·무릎처럼 한 축만 열려 있는(경첩) FK 컨트롤의 나머지 회전 축 잠금을 풀고, 세 축 모두에 키를 굽습니다."),
            tr("왜: 모션캡처의 팔꿈치·무릎은 옆으로도 조금씩 비틀립니다. 잠긴 채로 구우면 그 움직임이 빠져 손·발 위치가 어긋납니다."),
            tr("끄면: 잠긴 축은 굽지 않습니다. 경첩 구조를 꼭 유지해야 할 때만 끄십시오."),
            tr("참고: 푼 축은 리타겟 뒤에도 풀린 채로 남습니다.")))
        self._ck_ground = check(tr("발 접지 높이 보정"), _tip(
            tr("발 접지 높이 보정"),
            tr("소스 캐릭터와 내 캐릭터의 발목 높이 차이만큼 몸 전체를 위아래로 옮겨, 디딘 발이 땅에 정확히 닿게 합니다. FK·IK 모두에 적용됩니다."),
            tr("기준: 애니메이션 전체에서 소스 발목이 가장 낮을 때를 땅을 디딘 순간으로 봅니다."),
            tr("끄면: 점프·수영·매달리기처럼 발이 땅에 닿지 않는 동작에서는 기준이 틀어지므로 꺼 주십시오.")))
        self._ck_ik = check(tr("팔다리 IK 굽기"), _tip(
            tr("팔다리 IK 굽기"),
            tr("FK를 굽은 뒤, 팔다리 IK 컨트롤(손·발 끝, 폴벡터)에도 프레임마다 키를 굽습니다. 다리는 소스 발 위치를, 팔은 FK 결과를 따라갑니다."),
            tr("효과: 애니메이터가 IKFK를 바꿔 가며 어느 쪽으로든 수정할 수 있습니다."),
            tr("끄면: FK에만 굽고 더 빨리 끝납니다. 아래 두 옵션(디딘 발 고정, 끝나면 다리를 IK로)도 함께 꺼집니다.")))
        self._ck_lock = check(tr("디딘 발 고정"), _tip(
            tr("디딘 발 고정"),
            tr("발이 땅을 딛고 있는 구간을 스스로 찾아, 그동안 IK 발을 한 점에 고정합니다. 모션캡처에서 생기는 디딤 중 미끄러짐·떨림을 없앱니다."),
            tr("판정: 발목이 땅 가까이에 있고 거의 움직이지 않을 때를 디딤으로 봅니다(장면 FPS에 맞춰 환산)."),
            tr("참고: 구간 앞뒤는 부드럽게 섞이고, 다리가 닿지 못하면 바닥 높이를 유지한 채 필요한 만큼만 미끄러지게 합니다.")))
        self._ck_leg_ik = check(tr("끝나면 다리를 IK로"), _tip(
            tr("끝나면 다리를 IK로"),
            tr("리타겟이 끝나면 다리의 IKFK를 IK(1)로, 팔은 FK(0)로 둡니다."),
            tr("왜: 다리는 발이 땅에 붙는 IK가, 팔은 휘두르는 동작이 자연스러운 FK가 수정하기 좋습니다."),
            tr("끄면: 다리도 FK(0)로 둡니다. 두 방식 모두 키는 구워져 있으므로 언제든 바꿀 수 있습니다.")))
        self._ck_unwind = check(tr("컨트롤 공회전 정리"), _tip(
            tr("컨트롤 공회전 정리"),
            tr("이 플러그인에서 말하는 공회전은, 자세는 같은데 회전 값만 360°의 배수만큼 더 돌아가 있는 상태입니다."),
            tr("예: 뼈는 9.6°인데 컨트롤 Rotate X는 369.6°. 화면의 자세는 똑같지만, 그래프 에디터에서 곡선 전체가 360 위에 떠 있어 클린업이 불편해집니다."),
            tr("하는 일: 리타겟이 구운 컨트롤의 회전 곡선마다, 곡선 전체가 떠 있는 360°의 배수만 한 번에 내립니다(369.6° → 9.6°). 키 사이 간격은 그대로라 동작은 프레임 단위로 같습니다."),
            tr("하지 않는 일: 실제로 몸이 한 바퀴 이상 도는 회전(예: 제자리 스핀)은 지우지 않고 시작 높이만 정리합니다. 프레임 사이에서 갑자기 튀는 값은 Euler 필터가 먼저 처리합니다."),
            tr("끄면: 구운 값을 그대로 둡니다.")))
        self._ck_timeline = check(tr("타임라인 맞추기"), _tip(
            tr("타임라인 맞추기"),
            tr("Maya 재생 구간(타임 슬라이더의 시작·끝)을 불러온 애니메이션 길이에 맞춥니다."),
            tr("끄면: 지금 재생 구간을 그대로 둡니다.")))
        self._ck_keep = check(tr("리타겟 소스 남기기"), _tip(
            tr("리타겟 소스 남기기"),
            tr("리타겟이 끝난 뒤에도 불러온 소스 스켈레톤(지금은 Mixamo)을 장면에 남깁니다. 내 캐릭터와 겹쳐서 동작을 비교할 때 씁니다."),
            tr("참고: 소스는 RISO_SRC 네임스페이스에 있으며, 확인이 끝나면 직접 지워 주십시오. 기본은 꺼짐(리타겟 뒤 자동 삭제)입니다.")),
            on=False)

        sub_title(tr("준비"), first=True, tip=tr("굽기 전에 장면과 컨트롤을 정리하는 옵션입니다."))
        lay.addWidget(self._ck_clear)
        lay.addWidget(self._ck_unlock)
        sub_title(tr("다리"), tip=tr("발과 땅의 관계, IK 다리 처리에 관한 옵션입니다."))
        lay.addWidget(self._ck_ground)
        lay.addWidget(self._ck_ik)
        indent(self._ck_lock, self._ck_leg_ik)
        sub_title(tr("마무리"), tip=tr("굽기가 끝난 뒤 곡선과 장면을 정리하는 옵션입니다."))
        lay.addWidget(self._ck_unwind)
        lay.addWidget(self._ck_timeline)
        lay.addWidget(self._ck_keep)
        self._ck_ik.toggled.connect(self._sync_enabled)
        v.addStretch(1)
        return sc

    # ── 동작 ───────────────────────────────────────────────
    def eventFilter(self, obj, event):
        if obj is getattr(self, "_ed_fbx", None) and event.type() == QtCore.QEvent.MouseButtonRelease:
            QtCore.QTimer.singleShot(0, self._browse)        # 읽기 전용 칸 — 어디를 눌러도 파일 선택
        return super(RetargetWindow, self).eventFilter(obj, event)

    def enterEvent(self, event):
        # 장면이 바뀌었을 수 있다(파일 열기·초기화·Ctrl+Z) — 창에 마우스가 들어올 때 다시 본다
        if not self._busy:
            self._refresh_scene_state()
        super(RetargetWindow, self).enterEvent(event)

    def _ns(self):
        return self._ed_ns.text().strip()

    def _refresh_scene_state(self, *_):
        """장면에 따라 바뀌는 화면: 루트 모션 표기(루트/마스터)·사용 가능 여부, 초기화 버튼."""
        ns = self._ns()
        try:
            t1 = core._rig_attr_name(ns, "riso_global_tier1") or tier_ctrls(cmds.objExists, ns)[0]
        except Exception:  # noqa: BLE001
            t1 = None
        master = bool(t1) and t1.split(":")[-1].startswith("Master")
        self._rb_root.setText(tr("마스터에 받기") if master else tr("루트에 받기"))
        self._lb_base.setText(tr("마스터 기준 자리") if master else tr("루트 기준 자리"))
        self._ck_yaw.setText(tr("진행 방향 회전도 마스터로 (Yaw)") if master else tr("진행 방향 회전도 루트로 (Yaw)"))
        tip_t = tr("마스터에 받기") if master else tr("루트에 받기")
        self._rb_root.setToolTip(_tip(
            tip_t,
            tr("바닥면 이동을 루트(마스터) 컨트롤이 받고, COG에는 루트에서 본 움직임만 남깁니다. 엔진에서는 root 본이 이동합니다(루트 모션)."),
            tr("Sub 컨트롤에는 키를 넣지 않습니다 — Sub로 잡아 둔 배치는 그대로 따라갑니다."),
            tr("궤적: 소스에 루트 본이 있으면 그 궤적을 그대로, 없으면 골반 궤적을 앞뒤 0.2초 부드럽게 해서 씁니다. 높이는 COG에 남습니다.")))
        if not t1 and self._rb_root.isChecked():
            self._rb_body.setChecked(True)
        self._rb_root.setEnabled(bool(t1))
        self._sync_root()
        self._btn_reset.setEnabled(not self._busy and core_restore.has(ns))

    def _sync_root(self, *_):
        on = self._rb_root.isChecked() and self._rb_root.isEnabled()
        for w in (self._lb_base, self._rb_cur, self._rb_org, self._ck_yaw):
            w.setEnabled(on)

    def _sync_enabled(self, *_):
        ik = self._ck_ik.isChecked()
        self._ck_leg_ik.setEnabled(ik)
        self._ck_lock.setEnabled(ik)

    def _browse(self):
        r = cmds.fileDialog2(fileFilter="FBX (*.fbx)", fileMode=1, caption=tr("Mixamo FBX 선택"))
        if r:
            self._set_fbx(r[0])

    def _set_fbx(self, path):
        """실제 경로는 _fbx_path에, 칸에는 파일 이름만, 툴팁에 전체 경로."""
        self._fbx_path = path or ""
        self._ed_fbx.setText(os.path.basename(self._fbx_path))
        self._ed_fbx.setCursorPosition(0)
        self._ed_fbx.setToolTip(self._fbx_path or tr("Mixamo에서 받은 애니메이션 FBX. 칸이나 폴더 아이콘을 누르면 파일을 고를 수 있습니다."))

    def _on_language(self, idx):
        code = self._cmb_lang.itemData(idx)
        if not code or code == i18n.get_language():
            return
        i18n.set_language(code)
        QtCore.QTimer.singleShot(0, show)          # 새 언어로 창을 다시 연다

    PUMP_SEC = 0.5      # 실행 중 화면 갱신 간격 — 줄마다 processEvents를 부르면 Maya 다시 그리기가 겹쳐 느려진다

    def _on_log(self, msg, level="정보"):
        self._logs.append((level, msg))
        if level != "진단" or self._ck_diag.isChecked():
            self._append(level, msg)
        now = time.perf_counter()
        if now - self._last_pump >= self.PUMP_SEC:
            self._last_pump = now
            QtWidgets.QApplication.processEvents()

    def _append(self, level, msg):
        """RISO Rig의 _log와 같은 방식 — "▸ 문장", 레벨은 색으로만. 실행 구분 줄은 굵게."""
        fmt = QtGui.QTextCharFormat()
        fmt.setForeground(QtGui.QColor(_LEVEL_COLOR.get(level, _LEVEL_COLOR["정보"])))
        if level == "구분":
            fmt.setFontWeight(QtGui.QFont.Bold)
            text = "── {} ──".format(msg)
        else:
            text = "▸ {}".format(msg)
        cur = self._log.textCursor()
        cur.movePosition(QtGui.QTextCursor.End)
        if not self._log.document().isEmpty():
            cur.insertText("\n")
        cur.insertText(text, fmt)
        self._log.setTextCursor(cur)
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _render_log(self, *_):
        self._log.clear()
        show_diag = self._ck_diag.isChecked()
        for level, msg in self._logs:
            if level != "진단" or show_diag:
                self._append(level, msg)

    def _fill_issues(self, start):
        """이번 실행(로그 start 이후)의 경고·오류를 목록으로. 없으면 목록을 숨긴다."""
        rows = [(lv, msg) for lv, msg in self._logs[start:] if lv in ("경고", "오류")]
        self._issue.setRowCount(len(rows))
        for r, (lv, msg) in enumerate(rows):
            # 문장 앞의 "리타겟"·"건너뜀 — "를 떼어 짧게 — 언어마다 번역된 머리말로 자른다
            pre, skip = tr("리타겟"), tr("건너뜀 — ")
            text = msg[len(pre):].lstrip(" :") if msg.startswith(pre) else msg
            text = text.replace(skip, "").split("\n")[0]
            for c, val in enumerate((tr(lv), text)):
                it = QtWidgets.QTableWidgetItem(val)
                it.setData(QtCore.Qt.UserRole, msg)
                it.setToolTip(msg)
                if c == 0:
                    it.setForeground(QtGui.QColor(_ERR if lv == "오류" else _WARN))
                self._issue.setItem(r, c, it)
        self._grp_issue.setTitle(tr("확인할 항목 {p0}개 — 누르면 관련 컨트롤·뼈를 선택합니다", p0=len(rows)))
        self._grp_issue.setVisible(bool(rows))

    def _select_issue(self, item):
        msg = item.data(QtCore.Qt.UserRole) or ""
        names = []
        for tok in re.findall(r"[A-Za-z_][\w:|]*", msg):
            if tok not in names and cmds.objExists(tok):
                names.append(tok)
        if names:
            cmds.select(names, replace=True)

    def _fill_table(self, rep):
        """소스 → 컨트롤 → 타깃 뼈 → 오차(스켈레톤 트리 순서). 오차는 리타겟 실행 후에만."""
        pairs = sorted(rep.get("pairs") or [], key=lambda p: mapping_order_key(p[0]))
        track = rep.get("tracking") or {}
        rows = []
        for p in pairs:
            lab, ctrl = p[0], p[1]
            bone = p[3] if len(p) > 3 else ""
            rows.append((lab, ctrl, bone, track.get(lab), [ctrl]))
        for q in (rep.get("ik") or []):
            lab, c, pv = q[0], q[1], q[2]
            rows.append(("IK " + lab, "{} · {}".format(c, pv), q[3] if len(q) > 3 else "", None, [c, pv]))
        self._tbl.setRowCount(len(rows))
        for r, (lab, ctrl, bone, err, sel) in enumerate(rows):
            vals = (lab, ctrl, bone, "-" if err is None else "{:.1f}°".format(err))
            for c, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                it.setData(QtCore.Qt.UserRole, sel)
                it.setTextAlignment(_AL_CENTER if c == 3 else _AL_LEFT)
                if c == 3 and err is not None:
                    it.setForeground(QtGui.QColor(_OK if err <= TRACK_OK else (_WARN if err <= TRACK_WARN else _ERR)))
                self._tbl.setItem(r, c, it)

    def _select_row(self, item):
        names = [n for n in (item.data(QtCore.Qt.UserRole) or []) if cmds.objExists(n)]
        if names:
            cmds.select(names, replace=True)

    def _go(self, dry):
        if self._busy:
            return
        self._busy = True
        self._btn_check.setEnabled(False)
        self._btn_run.setEnabled(False)
        self._btn_reset.setEnabled(False)
        # 기록은 지우지 않고, 실행마다 구분 줄을 넣어 이어 쌓는다
        start = len(self._logs)
        self._on_log(tr("매핑 확인") if dry else tr("리타겟 실행"), "구분")
        rep = {}
        t0 = time.perf_counter()
        self._last_pump = t0
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            core.run(self._fbx_path.strip(),
                     ns=self._ed_ns.text().strip(),
                     keep_source=self._ck_keep.isChecked(),
                     clear_keys=self._ck_clear.isChecked(),
                     set_timeline=self._ck_timeline.isChecked(),
                     dry_run=dry,
                     log=self._on_log,
                     do_ik=self._ck_ik.isChecked(),
                     leg_ik=self._ck_leg_ik.isChecked(),
                     unlock=self._ck_unlock.isChecked(),
                     ground=self._ck_ground.isChecked(),
                     foot_lock=self._ck_lock.isChecked(),
                     unwind=self._ck_unwind.isChecked(),
                     root_motion="root" if (self._rb_root.isChecked() and self._rb_root.isEnabled()) else "body",
                     root_base="origin" if self._rb_org.isChecked() else "current",
                     root_yaw=self._ck_yaw.isChecked(),
                     report=rep)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            self._busy = False
            self._btn_check.setEnabled(True)
            self._btn_run.setEnabled(True)
            self._refresh_scene_state()
        self._on_log(tr("리타겟: 걸린 시간 {p0:.1f}초", p0=time.perf_counter() - t0))
        self._fill_issues(start)
        self._fill_table(rep)
        self._tbl.setCurrentCell(-1, -1)            # 첫 행도 바로 누를 수 있게(선택 없음)

    def _reset(self):
        """리타겟 초기화 — 확인 창 뒤 첫 리타겟 직전 상태로."""
        if self._busy:
            return
        ns = self._ns()
        info = core_restore.summary(ns)
        if info is None:
            self._refresh_scene_state()
            return
        ans = QtWidgets.QMessageBox.question(
            self, tr("리타겟 초기화"),
            tr("첫 리타겟 직전 상태로 되돌립니다(채널 {p0}개, 키 곡선 {p1}개).\n그 뒤에 넣은 키와 바꾼 값도 모두 사라집니다. 계속할까요?",
               p0=info[0], p1=info[1]),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if ans != QtWidgets.QMessageBox.Yes:
            return
        self._on_log(tr("리타겟 초기화"), "구분")
        start = len(self._logs)
        try:
            r = core_restore.restore(ns, self._on_log)
        except Exception as e:  # noqa: BLE001
            self._on_log(tr("리타겟 초기화: 되돌리지 못했습니다 — Ctrl+Z로 되돌린 뒤 로그를 붙여 주십시오({p0})", p0=e), "오류")
            r = None
        if r:
            self._on_log(tr("리타겟 초기화: 채널 {p0}개를 첫 리타겟 직전으로 되돌렸습니다(건너뜀 {p1}개)", p0=r[0], p1=r[1]),
                         "경고" if r[1] else "정보")
        self._fill_issues(start)
        self._fill_table({})
        self._tbl.setCurrentCell(-1, -1)
        self._refresh_scene_state()


def show():
    global _INSTANCE
    for ctrl in cmds.lsUI(type="workspaceControl") or []:
        if WINDOW_NAME in ctrl:
            try:
                cmds.workspaceControl(ctrl, e=True, close=True)
                cmds.deleteUI(ctrl)
            except Exception:  # noqa: BLE001
                pass
    if _INSTANCE:
        try:
            _INSTANCE.close()
            _INSTANCE.deleteLater()
        except Exception:  # noqa: BLE001
            pass
        _INSTANCE = None
    _INSTANCE = RetargetWindow()
    _INSTANCE.show(dockable=True, area="right", floating=True, width=480, height=860)
    return _INSTANCE


def close():
    global _INSTANCE
    if _INSTANCE:
        try:
            _INSTANCE.close()
            _INSTANCE.deleteLater()
        except Exception:  # noqa: BLE001
            pass
        _INSTANCE = None
