# -*- coding: utf-8 -*-
"""RISO Picker 메인 창 (도킹 가능).

C1 구성: 메뉴 막대 · 캐릭터 탭(네임스페이스마다 하나) · 도킹 메뉴.
- RISO 탭: 장면의 RISO 리그마다 자동 생성. 네임스페이스 고정. 리그 파일 옆 JSON이 있으면 그걸 불러옴.
- 범용 탭: RISO가 아닌 리그용. 네임스페이스를 콤보박스로 고르고 JSON을 직접 열고 저장.
"""
from __future__ import absolute_import

import json
import os

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from ..compat.qt import QtCore, QtGui, QtWidgets, QAction, exec_
from .. import i18n
from ..i18n import tr
from ..core import model as pmodel
from ..core import fileio
from ..core import naming
from ..core import background as pbg
from ..core.selection_rules import mode_from_modifiers, plan_selection, plan_marquee, coverage_state, FULL
from ..bridge import maya_bridge as bridge
from ..riso import detector as riso_detector
from ..riso import template as riso_template
from ..riso import sync as riso_sync
from ..riso import match as riso_match
riso_match.register_alias()     # 생성 맞추기 코드(from riso_picker import match)를 그대로 실행해도 되게
from .canvas import PickerView
from .item import PickerButtonItem, GRID
from .picker_tab import PickerTab, new_state_id
from . import script_dialog

WINDOW_OBJECT_NAME = "risoPickerWindow"
WORKSPACE_CONTROL = WINDOW_OBJECT_NAME + "WorkspaceControl"
OPT_DOCK = "riso_picker_dock"                # channel | right | left | float
DOCK_DEFAULT = "channel"
CHANNEL_BOX = "ChannelBoxLayerEditor"
OPT_AB_VISIBLE = "riso_picker_addbone_visible"   # 새 탭 기본값: Addbone 표시
GROUP_COLOR = "#7D7D7D"   # 사용자 묶음 버튼 기본 색
UNDO_LIMIT = 50           # 피커 되돌리기 단계(탭마다)
SCRIPT_COLOR = "#5B5FA8"  # 스크립트 버튼 기본 색
_SCRIPT_NOTICED = set()   # 스크립트 버튼 알림을 이미 띄운 파일(마야 세션 동안 한 번)

# 상자형 탭 — 탭마다 테두리, 선택한 탭은 밝게, 탭 줄 아래 경계선
TAB_STYLE = """
QTabBar { background: #2B2B2B; }
QTabBar::tab {
    background: #3A3A3A; color: #BDBDBD;
    border: none; border-radius: 0px;
    padding: %(pad)s; margin-right: 1px; min-width: 40px; min-height: 16px;   /* 닫기 버튼 유무와 상관없이 같은 높이 */
}
QTabBar::tab:hover:!selected { background: #444444; color: #E0E0E0; }
QTabBar::tab:selected { background: #5A5A5A; color: #FFFFFF; }
QTabBar QToolButton { background: transparent; color: #BDBDBD; border: none; }
QTabBar QToolButton:hover { color: #FFFFFF; background: #6A6A6A; border-radius: 2px; }
"""


def carry_user_items(old_doc, new_doc):
    """사용자가 만든 버튼(user=True)을 새 문서의 같은 이름 페이지로 옮깁니다(없으면 새 페이지).
    id는 새 문서 기준으로 다시 매깁니다. → (새 문서, 옮긴 개수)"""
    moved = 0
    for page in old_doc.pages:
        users = [i for i in page.items if i.user]
        if not users:
            continue
        target = None
        for p in new_doc.pages:
            if p.name == page.name:
                target = p
                break
        if target is None:
            target = pmodel.PickerPage(page.name)
            new_doc.pages.append(target)
        for item in users:
            item.id = new_doc.next_item_id()
            target.items.append(item)
            moved += 1
    # 사용자 배경 이미지도 같은 이름 페이지로(지우면 새 기본 배경으로 돌아가게 replaced는 새 것으로)
    for page in old_doc.pages:
        entry = pbg.image_entry(page.background)
        if entry is None:
            continue
        for p in new_doc.pages:
            if p.name == page.name:
                kept = dict(entry)
                kept["replaced"] = [sh for sh in (p.background or []) if sh.get("type") != "image"]
                p.background = [kept]
                break
    return new_doc, moved

_INSTANCE = None


# ==================================================================== 도킹
def get_dock_pref():
    if cmds.optionVar(exists=OPT_DOCK):
        value = cmds.optionVar(q=OPT_DOCK)
        if value in ("channel", "right", "left", "float"):
            return value
    return DOCK_DEFAULT


def apply_dock(where):
    """워크스페이스 컨트롤을 원하는 자리에 붙입니다. 실패하면 떠 있는 창으로 둡니다."""
    ctrl = WORKSPACE_CONTROL
    if not cmds.workspaceControl(ctrl, q=True, exists=True):
        return
    try:
        if where == "float":
            cmds.workspaceControl(ctrl, e=True, floating=True)
        elif where == "channel" and cmds.workspaceControl(CHANNEL_BOX, q=True, exists=True):
            cmds.workspaceControl(ctrl, e=True, tabToControl=(CHANNEL_BOX, -1))
        else:
            side = "left" if where == "left" else "right"
            cmds.workspaceControl(ctrl, e=True, dockToMainWindow=(side, False))
        cmds.workspaceControl(ctrl, e=True, r=True)
    except RuntimeError as exc:
        bridge.warn("dock failed (%s): %s" % (where, exc))


class RisoPickerWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    def __init__(self, parent=None):
        super(RisoPickerWindow, self).__init__(parent=parent)
        self.setObjectName(WINDOW_OBJECT_NAME)
        self.resize(420, 620)

        self._tabs = []        # [PickerTab] — char_bar 순서와 같음
        self._cur = -1
        self._items = {}       # item id -> PickerButtonItem (현재 탭·현재 페이지)
        self._index = {}       # item id -> [해석된 긴 이름]
        self._cleaned = False
        self._restoring = False   # 장면에서 탭을 복원하는 동안은 다시 저장하지 않음
        self._page_map = [0]      # 페이지 줄 순서 → 문서 페이지 번호(숨긴 페이지 제외)

        self._watcher = bridge.SceneWatcher()
        # 선택 변경 콜백이 연달아 와도 처리는 한 번만 합니다.
        self._sel_timer = QtCore.QTimer(self)
        self._sel_timer.setSingleShot(True)
        self._sel_timer.setInterval(0)
        self._sel_timer.timeout.connect(self._on_selection_changed)

        self._build_ui()
        self._refresh_namespaces()
        self._restore_session()          # 이 장면에서 열어 두었던 탭(없으면 빈 상태)
        self._switch_tab(0)
        self._retranslate()
        self._watcher.start(self._sel_timer.start, self._on_scene_changed, self._on_new_scene)

    # ================================================================ 현재 탭
    @property
    def tab(self):
        if 0 <= self._cur < len(self._tabs):
            return self._tabs[self._cur]
        return None

    # 기존 코드·시험과의 호환용 바로가기
    @property
    def doc(self):
        return self.tab.doc if self.tab else None

    @property
    def namespace(self):
        return self.tab.namespace if self.tab else ""

    @property
    def dirty(self):
        return self.tab.dirty if self.tab else False

    @property
    def path(self):
        return self.tab.path if self.tab else None

    # ================================================================ UI 구성
    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)       # 피커 영역이 창 끝까지(감싸는 여백 없음)
        layout.setSpacing(0)                         # 줄 사이 틈도 없음

        # 메뉴 막대
        self.menubar = QtWidgets.QMenuBar(self)
        layout.setMenuBar(self.menubar)
        self.menu_file = self._menubar_menu("File")
        self.act_new_tab = self._menu_action(self.menu_file)
        self.act_open = self._menu_action(self.menu_file)
        self.menu_file.addSeparator()
        self.act_undo = self._menu_action(self.menu_file)
        self.act_redo = self._menu_action(self.menu_file)
        for act in (self.act_undo, self.act_redo):
            act.setShortcutContext(QtCore.Qt.WidgetWithChildrenShortcut)
        self.menu_file.addSeparator()
        self.act_save = self._menu_action(self.menu_file)
        self.act_save_as = self._menu_action(self.menu_file)
        self.menu_file.addSeparator()
        self.act_rename_tab = self._menu_action(self.menu_file)
        self.act_close_tab = self._menu_action(self.menu_file)
        self.menu_file.addSeparator()
        self.act_frame = self._menu_action(self.menu_file)       # 단축키 F가 메뉴에 함께 보임
        self.act_frame.setShortcut(QtGui.QKeySequence("F"))
        self.act_frame.setShortcutContext(QtCore.Qt.WidgetWithChildrenShortcut)
        # 단축키는 항목이 창 위젯에 붙어 있어야 창 안 어디서나 동작합니다(메뉴에만 붙으면 메뉴가 열려 있을 때만).
        for act in (self.act_frame, self.act_undo, self.act_redo):
            self.addAction(act)

        self.menu_window = self._menubar_menu("Window")
        self.act_dock = {}
        for key in ("channel", "right", "left", "float"):
            self.act_dock[key] = self._menu_action(self.menu_window)
            self.act_dock[key].setData(key)
        self.menu_settings = self._menubar_menu("Settings")
        self.act_ab_visible = self._menu_action(self.menu_settings)
        self.act_ab_visible.setCheckable(True)
        self.menu_settings.addSeparator()
        self.act_bg_set = self._menu_action(self.menu_settings)      # 지금 페이지의 배경 이미지
        self.act_bg_clear = self._menu_action(self.menu_settings)
        self.menu_lang = self._menubar_menu("Language")
        self.lang_group = QtGui.QActionGroup(self) if hasattr(QtGui, "QActionGroup") else QtWidgets.QActionGroup(self)
        self.lang_group.setExclusive(True)
        self.act_lang = {}
        for code, name in i18n.LANGUAGES:
            act = self._menu_action(self.menu_lang, name)
            act.setData(code)
            act.setCheckable(True)
            act.setChecked(code == i18n.get_language())
            self.lang_group.addAction(act)
            self.act_lang[code] = act

        # 캐릭터 탭
        self.char_bar = QtWidgets.QTabBar(self)
        self.char_bar.setExpanding(False)
        self.char_bar.setDocumentMode(False)
        self.char_bar.setDrawBase(False)
        self.char_bar.setStyleSheet(TAB_STYLE % {"pad": "3px 10px"})
        self.char_bar.setUsesScrollButtons(True)
        self.char_bar.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        layout.addWidget(self.char_bar)

        # 네임스페이스 줄 (범용 탭만)
        self.ns_row = QtWidgets.QWidget(self)
        row = QtWidgets.QHBoxLayout(self.ns_row)
        row.setContentsMargins(4, 2, 4, 2)         # 글자가 창 끝에 붙지 않게 이 줄만 살짝
        self.lbl_ns = QtWidgets.QLabel()
        self.cmb_ns = QtWidgets.QComboBox()
        self.cmb_ns.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cmb_ns.setMinimumContentsLength(8)
        row.addWidget(self.lbl_ns)
        row.addWidget(self.cmb_ns, 1)
        layout.addWidget(self.ns_row)

        # 알림 띠 (리그 없음 · 리그 바뀜 · 지원하지 않는 버전)
        self.banner = QtWidgets.QFrame(self)
        self.banner.setStyleSheet("QFrame{background:#5A4A1E;border-radius:3px;} QLabel{color:#F3E3B5;}")
        brow = QtWidgets.QHBoxLayout(self.banner)
        brow.setContentsMargins(6, 3, 3, 3)
        self.lbl_banner = QtWidgets.QLabel()
        self.lbl_banner.setWordWrap(True)
        self.btn_banner = QtWidgets.QPushButton()
        brow.addWidget(self.lbl_banner, 1)
        brow.addWidget(self.btn_banner)
        layout.addWidget(self.banner)

        # 페이지 전환 (Body / Extra)
        self.page_bar = QtWidgets.QTabBar(self)
        self.page_bar.setExpanding(False)
        self.page_bar.setDrawBase(False)
        self.page_bar.setStyleSheet(TAB_STYLE % {"pad": "3px 10px"})   # 피커 탭과 같은 크기(누르기 쉽게)
        layout.addWidget(self.page_bar)

        # 이동 모드 알림 띠 — 지금 버튼을 옮기는 상태라는 걸 항상 보이게
        self.move_banner = QtWidgets.QFrame(self)
        self.move_banner.setStyleSheet("QFrame{background:#1E4A5A;border-radius:3px;} QLabel{color:#CFEAF3;}")
        mrow = QtWidgets.QHBoxLayout(self.move_banner)
        mrow.setContentsMargins(6, 3, 3, 3)
        self.lbl_move = QtWidgets.QLabel()
        self.lbl_move.setWordWrap(True)
        self.lbl_move.setTextFormat(QtCore.Qt.RichText)      # 제목 굵게 + 항목마다 줄바꿈(<br>)
        mrow.addWidget(self.lbl_move, 1)
        self.move_banner.setVisible(False)
        layout.addWidget(self.move_banner)
        self._move_mode = False

        self.view = PickerView(self)
        layout.addWidget(self.view, 1)

        # 탭이 하나도 없을 때 보이는 안내
        self.empty_hint = QtWidgets.QLabel(self)
        self.empty_hint.setAlignment(QtCore.Qt.AlignCenter)
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setStyleSheet("QLabel{background:#2B2B2B;color:#9A9A9A;border:none;}")
        layout.addWidget(self.empty_hint, 1)

        # 상태 문구는 화면에 띄우지 않습니다(경고·정보는 스크립트 에디터에 남음).
        self.lbl_status = QtWidgets.QLabel()
        self.lbl_status.setVisible(False)

        # 연결
        self.act_new_tab.triggered.connect(self._file_new_tab)
        self.act_open.triggered.connect(self._file_open)
        self.act_save.triggered.connect(self._file_save)
        self.act_save_as.triggered.connect(self._file_save_as)
        self.act_close_tab.triggered.connect(lambda: self._close_tab(self._cur))
        self.act_rename_tab.triggered.connect(lambda: self._rename_tab(self._cur))
        self.act_undo.triggered.connect(self._undo)
        self.act_redo.triggered.connect(self._redo)
        self.view.moveStarted.connect(self._record)
        self.view.moveCancelled.connect(self._drop_record)
        self.char_bar.tabBarDoubleClicked.connect(self._rename_tab)
        self.char_bar.customContextMenuRequested.connect(self._on_tab_context)
        self.act_frame.triggered.connect(self.view.frame_all)
        # lambda(기본값 인자)로 연결하지 않습니다 — PySide2(Maya 2022)에서 클릭해도 불리지 않는 경우가 있어,
        # 메뉴의 triggered(QAction) 신호 하나로 받고 항목에 달아 둔 데이터로 구분합니다.
        self.menu_window.triggered.connect(self._on_window_action)
        self.lang_group.triggered.connect(self._on_language_action)
        self.char_bar.currentChanged.connect(self._on_char_tab_changed)
        self.act_ab_visible.triggered.connect(self._toggle_addbone_visible)
        self.act_bg_set.triggered.connect(self._set_bg_image)
        self.act_bg_clear.triggered.connect(self._clear_bg_image)
        self.cmb_ns.currentIndexChanged.connect(self._on_namespace_changed)
        self.btn_banner.clicked.connect(self._rebuild_riso_tab)
        self.page_bar.currentChanged.connect(self._on_page_changed)
        self.view.itemClicked.connect(self._on_item_clicked)
        self.view.marqueeSelected.connect(self._on_marquee)
        self.view.contextRequested.connect(self._on_context)
        self.view.deleteRequested.connect(self._delete_selected)
        self.view.exitMoveRequested.connect(lambda: self._set_edit_mode(False))
        self.view.itemsMoved.connect(lambda _items: self._set_dirty(True))
        self.view.entered.connect(self._refresh_colors)    # Maya에서 색을 바꾼 뒤 피커로 오면 반영

    def _menubar_menu(self, title):
        """창이 주인인 메뉴를 만들어 메뉴 막대에 붙입니다. menubar.addMenu(text)로 만들면 메뉴 막대가 주인이라,
        Maya 도킹 패널(PySide2)에서 C++ 쪽 메뉴가 먼저 정리되어 'already deleted'가 날 수 있습니다."""
        menu = QtWidgets.QMenu(title, self)
        self.menubar.addMenu(menu)
        return menu

    def _menu_action(self, menu, text=""):
        """창이 주인인 메뉴 항목을 만들어 메뉴에 붙입니다. menu.addAction(text)로 만들면 메뉴가 주인이라,
        Maya 도킹 패널에서 메뉴 막대가 정리될 때 항목이 C++ 쪽에서 먼저 지워질 수 있습니다(PySide2)."""
        act = QAction(text, self)
        menu.addAction(act)
        return act

    def _retranslate(self):
        self.menu_file.setTitle("File")            # 메뉴 제목은 언어와 상관없이 영어
        self.act_new_tab.setText(tr("file_new_tab"))
        self.act_open.setText(tr("file_open"))
        self.act_save.setText(tr("file_save"))
        self.act_save_as.setText(tr("file_save_as"))
        self.act_close_tab.setText(tr("file_close_tab"))
        self.act_rename_tab.setText(tr("picker_rename_tab"))
        self.act_undo.setText(tr("menu_undo"))
        self.act_redo.setText(tr("menu_redo"))
        self.act_frame.setText("Frame All")                # File 메뉴는 영어 고정
        self.empty_hint.setText(tr("empty_hint"))
        self.menu_window.setTitle("Window")
        self.menu_settings.setTitle("Settings")
        self.act_ab_visible.setText(tr("opt_addbone_visible"))
        self.act_bg_set.setText(tr("menu_bg_set"))
        self.act_bg_clear.setText(tr("menu_bg_clear"))
        for key in self.act_dock:
            self.act_dock[key].setText(tr("dock_" + key))
        self.menu_lang.setTitle("Language")      # 언어와 상관없이 영어로 고정(찾기 쉽게)
        self.lbl_ns.setText("Namespace")
        self.lbl_move.setText(tr("move_banner"))
        self.btn_banner.setText(tr("banner_rebuild"))
        if self.cmb_ns.count():
            self.cmb_ns.setItemText(0, tr("ns_none"))
        for i in range(len(self._tabs)):
            self._update_tab_label(i)
        for gi in self._items.values():
            gi.setToolTip(self._tooltip(gi.model))
        self._update_banner()
        self._set_status(tr("status_ready"))
        self._update_title()

    def _update_title(self):
        title = tr("window_title")          # 선택한 탭은 제목에 표시하지 않음
        self.setWindowTitle(title)
        try:
            if cmds.workspaceControl(WORKSPACE_CONTROL, q=True, exists=True):
                cmds.workspaceControl(WORKSPACE_CONTROL, e=True, label=title)
        except RuntimeError:
            pass

    def _set_status(self, text):
        self.lbl_status.setText(text)

    def _set_dirty(self, value=True, tab=None):
        tab = tab or self.tab
        if tab is None or tab.dirty == value:
            return
        tab.dirty = value
        self._update_tab_label(self._tabs.index(tab))
        self._update_title()

    # ================================================================ 탭
    def _next_default_name(self):
        used = set(t.default_name for t in self._tabs)
        n = 1
        while tr("tab_default", n=n) in used:
            n += 1
        return tr("tab_default", n=n)

    def _add_tab(self, tab):
        self._tabs.append(tab)
        self.char_bar.blockSignals(True)
        try:
            self.char_bar.addTab("")
        finally:
            self.char_bar.blockSignals(False)
        self._update_tab_label(len(self._tabs) - 1)
        self._save_session()
        return len(self._tabs) - 1

    def _update_tab_label(self, i):
        tab = self._tabs[i]
        if not tab.default_name and not tab.custom_name and not tab.namespace \
                and not (tab.path and not tab.is_riso):
            tab.default_name = self._next_default_name()   # 기본 이름이 실제로 보일 때만 번호(Picker1 …)
        self.char_bar.setTabText(i, tab.title())
        tip = tr("ns_label") + ": " + (tab.namespace or tr("ns_none"))
        if tab.rig is not None:
            tip += "\nRISO " + str(tab.rig.version)
        if tab.path:
            tip += "\n" + tab.path
        self.char_bar.setTabToolTip(i, tip)
        color = QtGui.QColor("#9A9A9A") if (tab.missing or tab.unsupported) else QtGui.QColor()
        self.char_bar.setTabTextColor(i, color)
        side = QtWidgets.QTabBar.RightSide
        if self.char_bar.tabButton(i, side) is None:
            btn = QtWidgets.QToolButton(self.char_bar)
            btn.setText(u"\u00d7")
            btn.setAutoRaise(True)
            btn.setFixedSize(16, 16)
            btn.clicked.connect(self._on_close_button)        # lambda 기본값 인자 대신 sender()로(PySide2)
            self.char_bar.setTabButton(i, side, btn)

    def _on_tab_context(self, pos):
        i = self.char_bar.tabAt(pos)
        if i < 0:
            return
        menu = QtWidgets.QMenu(self)
        menu.addAction(tr("picker_rename_tab"), lambda: self._rename_tab(i))
        menu.addAction(tr("file_close_tab"), lambda: self._close_tab(i))
        exec_(menu, self.char_bar.mapToGlobal(pos))

    def _rename_tab(self, i):
        """탭 이름 바꾸기. 비우면 기본 이름(네임스페이스·Picker1 등)으로 돌아갑니다. 장면에 기억됩니다."""
        if not (0 <= i < len(self._tabs)):
            return
        tab = self._tabs[i]
        text, ok = QtWidgets.QInputDialog.getText(
            self, tr("picker_rename_tab"), tr("tab_rename_label"), QtWidgets.QLineEdit.Normal, tab.display_name())
        if not ok:
            return
        tab.custom_name = text.strip() or None
        self._update_tab_label(i)
        self._save_session()

    def _on_close_button(self, *_):
        self._close_tab_by_button(self.sender())

    def _close_tab_by_button(self, btn):
        side = QtWidgets.QTabBar.RightSide
        for i in range(self.char_bar.count()):
            if self.char_bar.tabButton(i, side) is btn:
                self._close_tab(i)
                return

    def _remove_tab(self, i):
        self._tabs.pop(i)
        self.char_bar.blockSignals(True)
        try:
            self.char_bar.removeTab(i)
        finally:
            self.char_bar.blockSignals(False)

    def _close_tab(self, i):
        if not (0 <= i < len(self._tabs)):
            return
        tab = self._tabs[i]
        if tab.dirty:
            answer = QtWidgets.QMessageBox.question(
                self, tr("confirm_title"), tr("confirm_close_tab"),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
            if answer != QtWidgets.QMessageBox.Yes:
                return
        cur = self._cur
        self._remove_tab(i)
        if i < cur:
            cur -= 1          # 앞쪽 탭이 빠지면 현재 탭 번호가 하나 당겨집니다.
        self._switch_tab(min(cur, len(self._tabs) - 1))
        self._save_session()

    def _on_char_tab_changed(self, idx):
        if idx >= 0 and idx != self._cur:
            self._switch_tab(idx)

    def _update_actions(self, has_tab):
        """탭이 있어야 쓸 수 있는 메뉴 항목 켜고 끄기. 항목에 문제가 있어도 피커 화면 갱신은 막지 않습니다."""
        for act in (self.act_save, self.act_save_as, self.act_rename_tab, self.act_close_tab, self.act_frame):
            try:
                act.setEnabled(has_tab)
            except RuntimeError as exc:      # C++ 쪽에서 이미 지워진 항목
                bridge.warn("menu action unavailable: %s" % exc)

    def _update_empty_state(self):
        """탭이 없으면 안내만 보이고, 있으면 네임스페이스 줄·피커가 보입니다."""
        has = bool(self._tabs)
        self.empty_hint.setVisible(not has)
        self.view.setVisible(has)
        self.ns_row.setVisible(has)
        self._update_actions(has)
        if not has:
            self.page_bar.setVisible(False)
            self.banner.setVisible(False)
            if self._move_mode:
                self._set_edit_mode(False)

    def _switch_tab(self, idx):
        if not self._tabs:
            self._cur = -1
            self._clear_items()
            self._update_empty_state()
            self._update_settings_menu()
            self._update_undo_actions()
            self._update_title()
            return
        idx = max(0, min(idx, len(self._tabs) - 1))
        self._cur = idx
        self.char_bar.blockSignals(True)
        try:
            self.char_bar.setCurrentIndex(idx)
        finally:
            self.char_bar.blockSignals(False)
        tab = self.tab
        self._update_empty_state()
        self._select_namespace_in_combo(tab.namespace)
        self.view.setEnabled(not (tab.missing or tab.unsupported))
        self._update_banner()
        self._rebuild_scene()
        self._update_settings_menu()
        self._update_undo_actions()
        self._update_title()

    def _new_tab(self, namespace=""):
        """탭을 만들고 그 네임스페이스의 RISO 리그를 찾아 연결합니다. → 탭 번호"""
        tab = PickerTab(namespace=namespace)
        idx = self._add_tab(tab)
        self._attach_rig(tab)
        self._update_tab_label(idx)
        self._switch_tab(idx)
        self._save_session()
        return idx

    def _file_new_tab(self):
        """파일 > 새 탭. 캐릭터 컨트롤을 골라 두었으면 그 네임스페이스로 시작합니다."""
        return self._new_tab(bridge.namespace_of_selection() or "")

    # ================================================================ RISO 리그 연결
    def _attach_rig(self, tab):
        """탭의 네임스페이스에서 RISO 리그를 찾아 연결합니다.
        탭이 비어 있으면 RISO 피커를 만들고(리그 파일 옆 JSON이 있으면 불러옴),
        버튼이 이미 있으면 배치는 그대로 두고 리그와의 차이만 확인합니다."""
        try:
            rig = riso_detector.find_rig(tab.namespace)
        except Exception as exc:  # 판별 실패가 피커 전체를 막지 않게 합니다.
            bridge.warn("RISO detect failed: %s" % exc)
            rig = None
        riso_doc = bool(tab.doc.extra.get("riso"))
        tab.rig = rig
        tab.unsupported = bool(rig is not None and not rig.supported)
        tab.missing = rig is None and riso_doc
        tab.stale = []
        if rig is None or not rig.supported:
            return
        path = riso_sync.default_json_path(riso_detector.rig_file(rig.node))
        if not any(True for _ in tab.doc.all_items()):
            ns_label = rig.namespace or tr("ns_none")
            if path and os.path.isfile(path):
                try:
                    tab.doc = fileio.load(path)
                    bridge.info(tr("riso_tab_loaded", ns=ns_label, path=path))
                    self._notice_scripts(tab.doc, path)
                except fileio.PickerFileError as exc:
                    bridge.warn(tr("riso_tab_load_failed", ns=ns_label, err=exc))
                    tab.doc = self._build_riso_doc(rig)
            else:
                tab.doc = self._build_riso_doc(rig)
            tab.page_index = 0
            tab.path = path          # 아직 파일이 없어도 저장하면 여기에 씁니다.
            self._reset_history(tab)
        elif not tab.path:
            tab.path = path
        tab.stale = riso_sync.check(tab.doc, rig)

    def _rebuild_riso_tab(self):
        """알림 띠의 '다시 만들기': 리그가 바뀌었을 때 배치를 새로 만듭니다(직접 만든 버튼은 유지)."""
        tab = self.tab
        if tab is None or tab.rig is None or tab.missing or tab.unsupported:
            return
        if tab.dirty and not self._confirm_discard():
            return
        self._record()                                        # 다시 만들기도 되돌릴 수 있게
        opts = self._opts()
        new_doc = riso_template.build_document(tab.rig)
        new_doc.extra["riso"]["options"] = dict(opts)        # 다시 만들어도 이 탭의 설정 유지
        tab.doc, kept = carry_user_items(tab.doc, new_doc)
        tab.page_index = 0
        tab.stale = []
        tab.dirty = False
        self._set_dirty(True)
        self._switch_tab(self._cur)
        msg = tr("riso_rebuilt", ns=tab.namespace or tr("ns_none"), n=sum(1 for _ in tab.doc.all_items()))
        if kept:
            msg += " " + tr("status_user_kept", n=kept)
        bridge.info(msg)
        self._set_status(msg)

    def _update_banner(self):
        tab = self.tab
        text, can_rebuild = "", False
        if tab is not None:
            if tab.missing:
                text = tr("banner_missing", ns=tab.namespace or tr("ns_none"))
            elif tab.unsupported:
                text = tr("riso_unsupported", v=tab.rig.version if tab.rig else "?")
            elif tab.stale:
                parts = []
                for reason in tab.stale:
                    if reason[0] == "version":
                        parts.append(tr("banner_stale_version", old=reason[1], new=reason[2]))
                    elif reason[0] == "new":
                        parts.append(tr("banner_stale_new", n=reason[1]))
                text, can_rebuild = " ".join(parts), True
        self.lbl_banner.setText(text)
        self.btn_banner.setVisible(can_rebuild)
        self.banner.setVisible(bool(text))

    # ================================================================ Settings: Addbone 옵션
    @staticmethod
    def _default_opt(name):
        return bool(cmds.optionVar(q=name)) if cmds.optionVar(exists=name) else True

    def _opts(self, tab=None):
        """탭(문서)의 Addbone 옵션. 저장된 값이 없으면 둘 다 켜짐."""
        tab = tab or self.tab
        stored = ((tab.doc.extra.get("riso") or {}).get("options") or {}) if tab else {}
        return {"addbone_visible": bool(stored.get("addbone_visible", True))}

    def _set_opt(self, key, value):
        riso = self.tab.doc.extra.setdefault("riso", {})
        riso.setdefault("options", {})[key] = bool(value)

    def _build_riso_doc(self, rig):
        """새 RISO 피커 — 마지막으로 쓴 Addbone 설정을 기본값으로."""
        doc = riso_template.build_document(rig)          # Addbone은 항상 별도 'Addbone' 페이지
        doc.extra["riso"]["options"] = {"addbone_visible": self._default_opt(OPT_AB_VISIBLE)}
        return doc

    @staticmethod
    def _is_addbone(model):
        return model.extra.get(riso_template.TAG_KEY) == riso_template.TAG_ADDBONE

    def _addbone_names(self):
        names = set()
        for item in self.tab.doc.all_items():
            if self._is_addbone(item):
                names.update(item.targets)
        return names

    def _effective_targets(self, model):
        """All 버튼은 Addbone을 숨기면 Addbone 컨트롤을 빼고 선택합니다."""
        if model.extra.get(riso_template.ROLE_KEY) == riso_template.ROLE_ALL and not self._opts()["addbone_visible"]:
            hidden = self._addbone_names()
            return [t for t in model.targets if t not in hidden]
        return model.targets

    def _has_addbone(self, tab):
        if tab.rig is not None and (tab.rig.addbone or tab.rig.globals.get("addbone_set")):
            return True
        return any(self._is_addbone(i) for i in tab.doc.all_items())

    def _update_settings_menu(self):
        tab = self.tab
        opts = self._opts()
        has = tab is not None and self._has_addbone(tab)
        try:
            self.act_bg_set.setEnabled(tab is not None)
            self.act_bg_clear.setEnabled(tab is not None and pbg.image_entry(self._page().background) is not None)
            self.act_ab_visible.blockSignals(True)
            self.act_ab_visible.setChecked(opts["addbone_visible"])
            self.act_ab_visible.blockSignals(False)
            self.act_ab_visible.setEnabled(has)
        except RuntimeError as exc:
            bridge.warn("menu action unavailable: %s" % exc)

    def _toggle_addbone_visible(self, on):
        if self.tab is None:
            return
        self._record()
        self._set_opt("addbone_visible", on)
        cmds.optionVar(iv=(OPT_AB_VISIBLE, 1 if on else 0))
        self._set_dirty(True)
        self._rebuild_scene()

    # ================================================================ 장면에 열어 둔 탭
    def _save_session(self):
        if self._restoring:
            return
        bridge.save_session([{"ns": t.namespace, "name": t.custom_name or "",
                              "path": t.path if (t.path and not t.is_riso) else ""} for t in self._tabs])

    def _restore_session(self):
        self._restoring = True
        try:
            for entry in bridge.load_session():
                tab = PickerTab(namespace=entry.get("ns") or "")
                tab.custom_name = entry.get("name") or None
                path = entry.get("path") or ""
                if path and os.path.isfile(path):
                    try:
                        tab.doc = fileio.load(path)
                        tab.path = path
                        self._notice_scripts(tab.doc, path)
                    except fileio.PickerFileError:
                        pass
                self._add_tab(tab)
                self._attach_rig(tab)
            for i in range(len(self._tabs)):
                self._update_tab_label(i)
        finally:
            self._restoring = False

    def _on_new_scene(self):
        """장면 열기·새 장면: 지금 탭을 모두 닫고 그 장면에 기억된 탭을 엽니다."""
        if self._move_mode:
            self._set_edit_mode(False)
        self._ask_save_dirty(cancellable=False)         # 장면 열기는 피커가 멈출 수 없어 취소 없음
        while self._tabs:
            self._remove_tab(len(self._tabs) - 1)
        self._cur = -1
        self._refresh_namespaces()
        self._restore_session()
        self._switch_tab(0)

    # ================================================================ 네임스페이스
    def _refresh_namespaces(self):
        current = self.tab.namespace if self.tab is not None else ""
        self.cmb_ns.blockSignals(True)
        try:
            self.cmb_ns.clear()
            self.cmb_ns.addItem(tr("ns_none"), "")
            for ns in bridge.list_namespaces():
                self.cmb_ns.addItem(ns, ns)
            idx = self.cmb_ns.findData(current)
            self.cmb_ns.setCurrentIndex(max(idx, 0))
        finally:
            self.cmb_ns.blockSignals(False)

    def _select_namespace_in_combo(self, namespace):
        idx = self.cmb_ns.findData(namespace)
        if idx < 0:
            self._refresh_namespaces()
            idx = self.cmb_ns.findData(namespace)
        self.cmb_ns.blockSignals(True)
        try:
            self.cmb_ns.setCurrentIndex(max(idx, 0))
        finally:
            self.cmb_ns.blockSignals(False)

    def _set_namespace(self, namespace):
        if self.tab is None:
            return
        self._select_namespace_in_combo(namespace)
        self._on_namespace_changed(self.cmb_ns.currentIndex())

    def _on_namespace_changed(self, idx):
        """탭의 네임스페이스를 바꾸면 그 네임스페이스의 리그를 다시 찾습니다(빈 탭이면 피커를 만듦)."""
        tab = self.tab
        if tab is None:
            return
        tab.namespace = self.cmb_ns.itemData(idx) or ""
        self._attach_rig(tab)
        self._update_tab_label(self._cur)
        self._switch_tab(self._cur)
        self._save_session()

    def _on_scene_changed(self):
        """레퍼런스 추가·로드·언로드·삭제: 열어 둔 탭마다 리그를 다시 찾습니다(새 탭은 만들지 않음)."""
        self._refresh_namespaces()
        for i, tab in enumerate(self._tabs):
            self._attach_rig(tab)
            self._update_tab_label(i)
        self._switch_tab(self._cur)

    def _on_selection_changed(self):
        self._refresh_highlight()

    # ================================================================ 페이지 · 장면 구성
    def _page(self):
        tab = self.tab
        tab.page_index = max(0, min(tab.page_index, len(tab.doc.pages) - 1))
        return tab.doc.pages[tab.page_index]

    def _rebuild_pages(self):
        pages = self.tab.doc.pages
        hide_ab = not self._opts()["addbone_visible"]
        self._page_map = [i for i, p in enumerate(pages)
                          if not (hide_ab and p.name == riso_template.ADDBONE_PAGE)] or [0]
        if self.tab.page_index not in self._page_map:
            self.tab.page_index = self._page_map[0]
        self.page_bar.blockSignals(True)
        try:
            while self.page_bar.count():
                self.page_bar.removeTab(0)
            for i in self._page_map:
                self.page_bar.addTab(pages[i].name)
            self.page_bar.setCurrentIndex(self._page_map.index(self.tab.page_index))
        finally:
            self.page_bar.blockSignals(False)
        self.page_bar.setVisible(len(self._page_map) > 1)

    def _on_page_changed(self, idx):
        if idx < 0 or idx >= len(self._page_map) or self._page_map[idx] == self.tab.page_index:
            return
        self.tab.page_index = self._page_map[idx]
        self._rebuild_items()
        self._update_settings_menu()

    def _rebuild_scene(self):
        """탭이나 문서가 바뀌었을 때: 페이지 줄과 버튼을 모두 다시 만듭니다."""
        self._page()
        self._rebuild_pages()
        self._rebuild_items()

    def _clear_items(self):
        scene = self.view.scene()
        for gi in list(self._items.values()):
            scene.removeItem(gi)
        self._items = {}
        self._index = {}
        self.view.set_background([])

    def _rebuild_items(self):
        scene = self.view.scene()
        for gi in list(self._items.values()):
            scene.removeItem(gi)
        self._items = {}
        self._index = {}
        self.view.set_background(self._page().background)
        for model_item in self._page().items:
            self._add_graphics_item(model_item)
        self._rebuild_index()
        self._refresh_colors()
        self._refresh_highlight()
        self.view.frame_all()

    def _add_graphics_item(self, model_item):
        gi = PickerButtonItem(model_item)
        gi.fit_to_label()                      # 글자 길이에 맞춘 폭(이름을 바꿔도 다시 맞춤)
        if self._is_addbone(model_item) and not self._opts()["addbone_visible"]:
            gi.setVisible(False)               # Addbone 표시를 끄면 숨김(지우지 않아 위치·색 유지)
        gi.set_edit_mode(self._move_mode)
        gi.setToolTip(self._tooltip(model_item))
        gi.moved.connect(self._on_item_moved)
        self.view.scene().addItem(gi)
        self._items[model_item.id] = gi
        return gi

    def _rebuild_index(self, item_ids=None):
        ids = item_ids if item_ids is not None else list(self._items)
        for item_id in ids:
            gi = self._items.get(item_id)
            if gi is not None:
                self._index[item_id] = bridge.resolve(self._effective_targets(gi.model), self.namespace).found
        for item_id in list(self._index):
            if item_id not in self._items:
                del self._index[item_id]

    def _refresh_colors(self, item_ids=None):
        """color_link 버튼은 대상 컨트롤의 실제 색으로 그립니다(못 읽으면 저장된 색)."""
        ids = item_ids if item_ids is not None else list(self._items)
        for item_id in ids:
            gi = self._items.get(item_id)
            if gi is None:
                continue
            color = None
            if gi.model.color_link:
                found = self._index.get(item_id) or []
                if found:
                    color = bridge.control_color(found[0])
            gi.set_display_color(color)

    def _refresh_highlight(self):
        selected = set(bridge.current_selection())
        for item_id, gi in self._items.items():
            gi.set_state(coverage_state(self._index.get(item_id, []), selected))

    def _tooltip(self, model_item):
        if self._is_script(model_item):
            script = model_item.extra.get("script") or {}
            lines = [ln for ln in (script.get("code") or "").splitlines() if ln.strip()]
            head = tr("script_tip", lang="MEL" if script.get("lang") == "mel" else "Python")
            return head + ("\n" + lines[0][:80] if lines else "")
        if not model_item.targets:
            text = tr("tip_targets_none")
        else:
            first = model_item.targets[0]
            rest = len(model_item.targets) - 1
            text = tr("tip_targets_more", first=first, n=rest) if rest else first
        if model_item.shape == "circle" and model_item.label:
            text = model_item.label + "\n" + text      # 원 안에 글자가 안 들어가 이름을 툴팁에
        return text

    @staticmethod
    def _label_of(model_item):
        return model_item.label or model_item.id

    # ================================================================ 선택 (사용 모드)
    def _on_item_clicked(self, gi, shift, ctrl):
        mode = mode_from_modifiers(shift, ctrl)
        current = bridge.current_selection()

        if gi is None:  # 빈 곳 클릭: Maya처럼 수정키가 없으면 선택 해제
            bridge.apply_plan(plan_selection(mode, [], current))
            return

        model_item = gi.model
        label = self._label_of(model_item)
        if self._is_script(model_item):
            self._run_script(model_item)
            return
        if not model_item.targets:
            self._set_status(tr("tip_targets_none"))
            return

        result = bridge.resolve(self._effective_targets(model_item), self.namespace)
        self._index[model_item.id] = result.found

        if not result.found:
            msg = tr("warn_all_missing", label=label)
            bridge.warn(msg)
            self._set_status(msg)
            return
        if result.missing:
            bridge.warn(tr("warn_missing", label=label, n=len(result.missing),
                           names=", ".join(result.missing)))
        if result.ambiguous:
            bridge.warn(tr("warn_ambiguous", names=", ".join(result.ambiguous)))

        bridge.apply_plan(plan_selection(mode, result.found, current))

        if result.missing:
            self._set_status(tr("status_missing", n=len(result.missing)))
        else:
            self._set_status(tr("status_done", label=label,
                                n=len(bridge.current_selection())))

    def _on_marquee(self, items, shift, ctrl):
        """드래그 선택: 걸친 버튼들의 대상을 페이지 순서대로 모아 한 번에 선택합니다."""
        mode = mode_from_modifiers(shift, ctrl)
        current = bridge.current_selection()
        order = dict((m.id, n) for n, m in enumerate(self._page().items))
        items = sorted((gi for gi in items if not self._is_script(gi.model)), key=lambda gi: order.get(gi.model.id, 0))

        found, missing, ambiguous = [], [], []
        for gi in items:
            result = bridge.resolve(self._effective_targets(gi.model), self.namespace)
            self._index[gi.model.id] = result.found
            found.extend(result.found)
            missing.extend(result.missing)
            ambiguous.extend(result.ambiguous)
        found, missing = naming.unique(found), naming.unique(missing)

        if missing:
            bridge.warn(tr("warn_missing", label=tr("marquee_label"), n=len(missing),
                           names=", ".join(missing)))
        if ambiguous:
            bridge.warn(tr("warn_ambiguous", names=", ".join(naming.unique(ambiguous))))
        if items and not found:
            msg = tr("warn_all_missing", label=tr("marquee_label"))
            bridge.warn(msg)
            self._set_status(msg)
            return
        # 빈 곳만 드래그: 수정키가 없으면 Maya처럼 선택 해제, 있으면 아무것도 안 함
        bridge.apply_plan(plan_marquee(mode, found, current))
        if missing:
            self._set_status(tr("status_missing", n=len(missing)))
        else:
            self._set_status(tr("status_marquee", b=len(items), n=len(bridge.current_selection())))

    # ================================================================ 편집 모드
    def _set_edit_mode(self, enabled):
        """이동 모드 켜기·끄기. 켜져 있을 때만 버튼을 끌어 옮길 수 있습니다."""
        enabled = bool(enabled)
        self._move_mode = enabled
        self.view.set_edit_mode(enabled)
        for gi in self._items.values():
            gi.set_edit_mode(enabled)
        self.move_banner.setVisible(enabled)
        # 되돌리기 단축키는 이동 모드에서만 — 평소 Ctrl+Z 는 Maya(자세) 되돌리기에 맡김
        try:
            if enabled:
                self.act_undo.setShortcuts([QtGui.QKeySequence("Ctrl+Z")])
                self.act_redo.setShortcuts([QtGui.QKeySequence("Ctrl+Y"), QtGui.QKeySequence("Ctrl+Shift+Z")])
            else:
                self.act_undo.setShortcuts([])
                self.act_redo.setShortcuts([])
        except RuntimeError as exc:
            bridge.warn("menu action unavailable: %s" % exc)
        if enabled:
            self.view.setFocus()

    def _targets_for(self, gi):
        """우클릭한 버튼 기준으로 삭제·색 변경을 함께 적용할 버튼들.
        - 이동 모드: 골라 둔 버튼들(우클릭한 버튼이 그중 하나일 때)
        - 평소: 선택으로 강조된 버튼들(우클릭한 버튼이 강조돼 있을 때). 컨트롤 하나짜리 버튼을
          우클릭했으면 All 같은 묶음 버튼은 빼서, FK 하나 지우려다 묶음까지 지워지지 않게 합니다.
        - 그 밖: 우클릭한 버튼 하나"""
        if gi is None:
            return []
        if self._move_mode:
            if gi.isSelected():
                return self.view.selected_button_items() or [gi]
            return [gi]
        if gi.state != FULL:
            return [gi]
        single = len(gi.model.targets) == 1
        order = dict((m.id, n) for n, m in enumerate(self._page().items))
        picked = [x for x in self._items.values()
                  if x.state == FULL and (not single or len(x.model.targets) == 1)]
        return sorted(picked, key=lambda x: order.get(x.model.id, 0)) or [gi]

    def _on_item_moved(self, _gi):
        self._set_dirty(True)

    def _on_context(self, gi, scene_pos, global_pos):
        """우클릭 메뉴는 하나. 맨 위에서 이동 모드를 켜고 끄고, 아래는 버튼 위/빈 곳에 따라 편집 항목."""
        menu = QtWidgets.QMenu(self)
        act_move = menu.addAction(tr("move_mode"))
        act_move.setCheckable(True)
        act_move.setChecked(self._move_mode)
        act_move.triggered.connect(self._set_edit_mode)
        menu.addSeparator()
        if gi is not None:
            if self._move_mode and not gi.isSelected():
                self.view.scene().clearSelection()
                gi.setSelected(True)
            if self._is_script(gi.model):
                menu.addAction(tr("menu_edit_script"), lambda: self._edit_script(gi))
            menu.addAction(tr("menu_rename"), lambda: self._rename(gi))
            menu.addAction(tr("menu_color"), lambda: self._change_color(gi))
            if not self._is_script(gi.model):
                menu.addAction(tr("menu_replace_targets"), lambda: self._replace_targets(gi))
                menu.addAction(tr("menu_print_targets"), lambda: self._print_targets(gi))
            menu.addSeparator()
            menu.addAction(tr("menu_delete"), lambda: self._delete_items(self._targets_for(gi)))
        else:
            menu.addAction(tr("menu_make_button"), lambda: self._add_from_selection(scene_pos))
            menu.addAction(tr("menu_make_script"), lambda: self._add_script_button(scene_pos))
            menu.addSeparator()
            menu.addAction(tr("menu_frame"), self.view.frame_all)
        exec_(menu, global_pos)

    # ================================================================ 피커 전용 되돌리기
    def _record(self):
        """바꾸기 직전 상태를 기록합니다(다시 실행 기록은 지움)."""
        tab = self.tab
        if tab is None:
            return
        tab.undo.append((json.dumps(tab.doc.to_dict()), tab.page_index, tab.state_id))
        del tab.undo[:-UNDO_LIMIT]
        tab.redo = []
        tab.state_id = new_state_id()
        self._update_undo_actions()

    def _drop_record(self):
        """끌었지만 제자리 — 방금 기록을 취소합니다."""
        tab = self.tab
        if tab is None or not tab.undo:
            return
        _snap, _page, tab.state_id = tab.undo.pop()
        self._update_undo_actions()

    def _reset_history(self, tab):
        """새 문서(불러오기·새로 만들기): 기록을 비우고 지금 상태를 '저장된 상태'로."""
        tab.undo, tab.redo = [], []
        tab.state_id = new_state_id()
        tab.saved_id = tab.state_id
        self._update_undo_actions()

    def _undo(self):
        self._step(True)

    def _redo(self):
        self._step(False)

    def _step(self, back):
        tab = self.tab
        if tab is None:
            return
        src, dst = (tab.undo, tab.redo) if back else (tab.redo, tab.undo)
        if not src:
            return
        dst.append((json.dumps(tab.doc.to_dict()), tab.page_index, tab.state_id))
        snap, page, tab.state_id = src.pop()
        tab.doc = pmodel.PickerDocument.from_dict(json.loads(snap))
        tab.page_index = page
        if tab.rig is not None and tab.rig.supported:
            tab.stale = riso_sync.check(tab.doc, tab.rig)
        tab.dirty = tab.state_id != tab.saved_id     # 저장한 시점으로 돌아오면 수정 표시도 사라짐
        self._update_tab_label(self._cur)
        self._switch_tab(self._cur)

    def _update_undo_actions(self):
        tab = self.tab
        try:
            self.act_undo.setEnabled(bool(tab and tab.undo))
            self.act_redo.setEnabled(bool(tab and tab.redo))
        except RuntimeError as exc:
            bridge.warn("menu action unavailable: %s" % exc)

    # ================================================================ 사용자 배경 이미지
    def _bg_target_rect(self, page):
        """새 이미지를 맞출 자리: 지금 배경(기본 그림)의 범위 → 버튼들의 범위 → 없음."""
        from .item import PickerBackgroundItem
        rect = QtCore.QRectF()
        for sh in page.background or []:
            r = PickerBackgroundItem._shape_rect(sh)
            if r is not None and sh.get("type") != "image":
                rect = rect.united(r)
        if rect.isEmpty():
            for gi in self._items.values():
                rect = rect.united(gi.sceneBoundingRect())
            if not rect.isEmpty():
                rect = rect.adjusted(-20, -20, 20, 20)
        return None if rect.isEmpty() else (rect.x(), rect.y(), rect.width(), rect.height())

    def _set_bg_image(self):
        """지금 페이지의 배경을 사용자 이미지로. 이미지는 피커 JSON 안에 함께 저장됩니다."""
        if self.tab is None:
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, tr("bg_pick_title"), self._start_dir(), tr("bg_filter"))
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except (IOError, OSError) as exc:
            QtWidgets.QMessageBox.critical(self, tr("err_title"), tr("bg_read_failed", err=exc))
            return
        img = QtGui.QImage()
        if not img.loadFromData(raw):
            QtWidgets.QMessageBox.critical(self, tr("err_title"), tr("bg_not_image", path=path))
            return
        if len(raw) > pbg.SIZE_WARN_BYTES:
            answer = QtWidgets.QMessageBox.question(
                self, tr("confirm_title"), tr("bg_too_big", mb="%.1f" % (len(raw) / 1048576.0)),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
            if answer != QtWidgets.QMessageBox.Yes:
                return
        page = self._page()
        old = pbg.restore(page.background)                      # 이미 이미지가 있으면 원래 배경 기준
        target = self._bg_target_rect(pmodel.PickerPage(page.name, background=old)) \
            or (0.0, 0.0, float(img.width()), float(img.height()))
        rect = pbg.fit_rect(img.width(), img.height(), target)
        self._record()
        page.background = [pbg.make_entry(raw, path, rect, old)]
        self._set_dirty(True)
        self._rebuild_items()
        self._update_settings_menu()

    def _clear_bg_image(self):
        page = self._page() if self.tab else None
        if page is None or pbg.image_entry(page.background) is None:
            return
        self._record()
        page.background = pbg.restore(page.background)
        self._set_dirty(True)
        self._rebuild_items()
        self._update_settings_menu()

    # ================================================================ 스크립트 버튼
    @staticmethod
    def _is_script(model):
        return model.action == "script"

    def _ns_prefix(self):
        return (self.namespace + ":") if self.namespace else ""

    def _run_script(self, model):
        script = model.extra.get("script") or {}
        code = script.get("code") or ""
        if not code.strip():
            return
        if self._is_generated_match(model):
            self._run_match(model)
            return
        err = bridge.run_script(script.get("lang") or "python", code, self._ns_prefix())
        if err:
            bridge.warn(tr("script_failed", label=model.label) + "\n" + err)

    def _add_script_button(self, scene_pos):
        """빈 곳 우클릭 > 스크립트 버튼 만들기."""
        if self.tab is None:
            return
        result = script_dialog.edit_script(self, tr("script_default_name"), "python", "")
        if result is None:
            return
        label, lang, code = result
        x, y = round(scene_pos.x() / GRID) * GRID, round(scene_pos.y() / GRID) * GRID
        self._insert_item(pmodel.PickerItem(
            self.doc.next_item_id(), label=label or tr("script_default_name"), targets=[],
            pos=(x - 12, y - 9), size=(24, 18), color=SCRIPT_COLOR, action="script",
            extra={"script": {"lang": lang, "code": code}}, user=True))

    def _edit_script(self, gi):
        script = gi.model.extra.get("script") or {}
        result = script_dialog.edit_script(self, gi.model.label, script.get("lang") or "python",
                                           script.get("code") or "")
        if result is None:
            return
        label, lang, code = result
        self._record()
        gi.model.label = label or gi.model.label
        gi.model.extra["script"] = {"lang": lang, "code": code}
        gi.fit_to_label()
        gi.setToolTip(self._tooltip(gi.model))
        gi.refresh_from_model()
        self._set_dirty(True)

    def _run_match(self, model):
        """피커가 만든 IK/FK 맞추기 버튼 — 코드를 실행하지 않고 내부 함수를 부른다(riso/match.py)."""
        import traceback
        pid, mode = model.extra.get("limb"), model.extra.get("match")
        try:
            ok, key, info = riso_match.run(self._ns_prefix(), pid, mode, limb=model.extra.get("limb_ctrls"))
        except Exception:  # 맞추기 오류가 피커를 멈추지 않게
            bridge.warn(tr("match_failed", label=model.label) + "\n" + traceback.format_exc())
            return
        if ok:
            msg = tr("match_done", limb=pid, mode=model.label, pos="%.4f" % info["pos"], rot="%.3f" % info["rot"],
                     n=info["n"], keyed=tr("match_keyed") if info.get("keyed") else "")
            bridge.info(msg)
        else:
            msg = tr(key, **info)
            bridge.warn(msg)
        self._set_status(msg)

    @staticmethod
    def _is_generated_match(model):
        """피커가 만든 IK/FK 맞추기 버튼인지 — 역할과 코드가 생성 코드와 글자 하나까지 같을 때만
        (Blender판과 같은 규칙). 코드를 고친 버튼은 일반 스크립트로 실행한다."""
        if model.extra.get(riso_template.ROLE_KEY) != riso_template.ROLE_MATCH:
            return False
        script = model.extra.get("script") or {}
        expected = riso_template.match_code(model.extra.get("limb"), model.extra.get("match"))
        return expected is not None and script.get("lang") == "python" and script.get("code") == expected

    @staticmethod
    def _is_generated_ikfk(model):
        """피커가 만든 IK/FK 전환 버튼인지 — 코드가 만들어 둔 전환 코드와 글자 하나까지 같을 때만."""
        if model.extra.get(riso_template.ROLE_KEY) != riso_template.ROLE_IKFK:
            return False
        script = model.extra.get("script") or {}
        expected = riso_template.ikfk_code(model.extra.get("switch"))
        return expected is not None and script.get("lang") == "mel" and script.get("code") == expected

    def _notice_scripts(self, doc, path):
        """스크립트 버튼이 든 피커 파일을 처음 열 때 한 번 알립니다(남이 준 파일의 코드도 누르면 실행되므로)."""
        if not path or path in _SCRIPT_NOTICED:
            return
        n = sum(1 for i in doc.all_items() if self._is_script(i) and not self._is_generated_ikfk(i)
                and not self._is_generated_match(i))
        if n:
            _SCRIPT_NOTICED.add(path)
            QtWidgets.QMessageBox.information(self, tr("script_notice_title"), tr("script_notice", n=n, path=path))

    def _add_from_selection(self, scene_pos):
        """현재 선택으로 버튼을 만듭니다. 이름을 묻고(기본값: 컨트롤 하나면 그 이름, 여러 개면 '묶음'),
        컨트롤 하나면 그 컨트롤 색을 따라가고 여러 개면 회색. 누른 자리를 중심으로 놓습니다."""
        targets, raw = bridge.selection_from_scene()
        if not targets:
            bridge.warn(tr("warn_no_selection"))
            self._set_status(tr("warn_no_selection"))
            return
        single = len(targets) == 1
        default = naming.leaf_name(targets[0]) if single else tr("group_default")
        text, ok = QtWidgets.QInputDialog.getText(
            self, tr("button_make_title"), tr("rename_label"), QtWidgets.QLineEdit.Normal, default)
        if not ok:
            return
        label = text.strip() or default
        ns = naming.namespace_of(raw[0])
        if ns and not self.namespace and not self.tab.is_riso:
            self._set_namespace(ns)     # 네임스페이스를 아직 안 정한 판이면 고른 대상의 네임스페이스로
        x, y = round(scene_pos.x() / GRID) * GRID, round(scene_pos.y() / GRID) * GRID
        self._insert_item(pmodel.PickerItem(
            self.doc.next_item_id(), label=label, targets=targets,
            pos=(x - 12, y - 9), size=(24, 18),          # 폭은 이름 길이에 맞춰 다시 정해짐(중심 유지)
            color=pmodel.DEFAULT_COLOR if single else GROUP_COLOR,
            color_link=single, user=True))
        self._set_status(tr("status_button_made", label=label, n=len(targets)))

    def _insert_item(self, model_item):
        self._record()
        self._page().items.append(model_item)
        self._add_graphics_item(model_item)
        self._rebuild_index([model_item.id])
        self._refresh_colors([model_item.id])
        self._refresh_highlight()
        self._set_dirty(True)

    def _after_targets_changed(self, gi):
        if len(gi.model.targets) != 1:
            gi.model.color_link = False      # 묶음이 되면 컨트롤 색 대신 버튼 색
        gi.setToolTip(self._tooltip(gi.model))
        self._rebuild_index([gi.model.id])
        self._refresh_colors([gi.model.id])
        self._refresh_highlight()
        self._set_dirty(True)

    def _rename(self, gi):
        text, ok = QtWidgets.QInputDialog.getText(
            self, tr("rename_title"), tr("rename_label"),
            QtWidgets.QLineEdit.Normal, gi.model.label)
        if ok:
            self._record()
            gi.model.label = text
            gi.fit_to_label()
            gi.setToolTip(self._tooltip(gi.model))
            gi.refresh_from_model()
            self._set_dirty(True)

    def _change_color(self, gi):
        targets = self._targets_for(gi)
        color = QtWidgets.QColorDialog.getColor(QtGui.QColor(gi.model.color), self)
        if not color.isValid():
            return
        self._record()
        for item in targets:
            item.model.color = color.name()
            item.model.color_link = False      # 직접 고른 색이 우선 — 컨트롤 색 연동을 끕니다
            item.set_display_color(None)
            item.refresh_from_model()
        self._set_dirty(True)

    def _replace_targets(self, gi):
        targets, _raw = bridge.selection_from_scene()
        if not targets:
            bridge.warn(tr("warn_no_selection"))
            self._set_status(tr("warn_no_selection"))
            return
        self._record()
        gi.model.targets = targets
        self._after_targets_changed(gi)

    def _print_targets(self, gi):
        lines = [tr("info_targets", label=self._label_of(gi.model), n=len(gi.model.targets))]
        lines.extend("    " + t for t in gi.model.targets)
        bridge.info("\n".join(lines))

    def _delete_selected(self):
        """이동 모드에서 Delete 키: 골라 둔 버튼들을 지웁니다."""
        self._delete_items(self.view.selected_button_items())

    def _delete_items(self, targets):
        targets = [gi for gi in targets if gi is not None]
        if not targets:
            return
        answer = QtWidgets.QMessageBox.question(
            self, tr("confirm_title"), tr("confirm_delete", n=len(targets)),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        if answer != QtWidgets.QMessageBox.Yes:
            return
        self._record()
        for gi in targets:
            self._page().remove(gi.model.id)
            self.view.scene().removeItem(gi)
            self._items.pop(gi.model.id, None)
            self._index.pop(gi.model.id, None)
        self._set_dirty(True)

    # ================================================================ 파일
    def _confirm_discard(self):
        if not self.dirty:
            return True
        answer = QtWidgets.QMessageBox.question(
            self, tr("confirm_title"), tr("confirm_discard"),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        return answer == QtWidgets.QMessageBox.Yes

    def _start_dir(self):
        return os.path.dirname(self.path) if self.path else ""

    def _file_open(self):
        """JSON을 현재 탭에 불러옵니다(RISO 탭이면 네임스페이스는 그대로)."""
        if not self._confirm_discard():
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, tr("file_open"), self._start_dir(), tr("file_filter"))
        if path:
            if self.tab is None:
                self._new_tab(bridge.namespace_of_selection() or "")
            self._load(path, quiet=False)

    def _file_save(self):
        """→ 저장했으면 True"""
        if not self.path:
            return self._file_save_as()
        return self._save(self.path)

    def _file_save_as(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, tr("file_save_as"), self._start_dir(), tr("file_filter"))
        if not path:
            return False
        if not path.lower().endswith(".json"):
            path += ".json"
        return self._save(path)

    # ================================================================ 저장 안 한 편집 보호
    def _ask_save_dirty(self, cancellable):
        """수정한 탭이 있으면 저장할지 묻습니다. cancellable이면 '취소'도 있고, 취소하면 False.
        저장 위치가 없는 탭은 다른 이름으로 저장 창이 뜹니다."""
        dirty = [t for t in self._tabs if t.dirty]
        if not dirty:
            return True
        QMB = QtWidgets.QMessageBox
        buttons = QMB.Save | QMB.Discard | (QMB.Cancel if cancellable else QMB.NoButton)
        answer = QMB.question(self, tr("confirm_title"),
                              tr("confirm_unsaved", names=", ".join(t.display_name() for t in dirty)),
                              buttons, QMB.Save)
        if answer == QMB.Cancel:
            return False
        if answer == QMB.Save:
            cur = self._cur
            for t in dirty:
                self._switch_tab(self._tabs.index(t))
                if not self._file_save() and cancellable:      # 다른 이름으로 저장을 취소하면 닫기도 취소
                    self._switch_tab(cur)
                    return False
            self._switch_tab(cur)
        for t in dirty:
            t.dirty = False          # 같은 일로 두 번 묻지 않게
        return True

    def _load(self, path, quiet):
        tab = self.tab
        try:
            doc = fileio.load(path)
        except fileio.SchemaVersionError as exc:
            if not quiet:
                QtWidgets.QMessageBox.critical(self, tr("err_title"), tr("err_schema", v=exc.found))
            return False
        except fileio.PickerFileError as exc:
            if not quiet:
                QtWidgets.QMessageBox.critical(self, tr("err_title"), tr("err_load", err=exc))
            return False
        tab.doc = doc
        tab.path = path
        tab.page_index = 0
        tab.dirty = False
        self._reset_history(tab)
        self._notice_scripts(doc, path)
        self._attach_rig(tab)            # 리그와 비교(리그가 바뀌었으면 알림 띠)
        self._save_session()
        self._update_tab_label(self._cur)
        self._switch_tab(self._cur)
        if not quiet:
            bridge.info(tr("info_opened", path=path))
        return True

    def _save(self, path):
        tab = self.tab
        try:
            fileio.save(tab.doc, path)
        except fileio.PickerFileError as exc:
            QtWidgets.QMessageBox.critical(
                self, tr("err_title"), tr("err_save", err=exc) + "\n\n" + tr("err_save_hint"))
            return False
        tab.path = path
        tab.saved_id = tab.state_id
        self._save_session()
        tab.dirty = True  # _set_dirty가 라벨을 갱신하도록
        self._set_dirty(False)
        self._update_tab_label(self._cur)
        bridge.info(tr("info_saved", path=path))
        return True

    # ================================================================ 도킹 · 언어
    def _dock(self, where):
        cmds.optionVar(sv=(OPT_DOCK, where))
        apply_dock(where)

    def _on_window_action(self, act):
        key = act.data()
        if key in self.act_dock:
            self._dock(key)

    def _on_language_action(self, act):
        self._set_language(act.data())

    def _set_language(self, code):
        """언어 바꾸기. 도중에 오류가 나면 조용히 멈추지 않고 스크립트 에디터에 남깁니다."""
        try:
            i18n.set_language(code)
            self.act_lang[code].setChecked(True)
            self._refresh_namespaces()
            self._retranslate()
        except Exception:  # Maya에서만 나는 문제를 찾을 수 있게
            import traceback
            bridge.warn("language switch failed:\n" + traceback.format_exc())

    # ================================================================ 정리
    def cleanup(self):
        if self._cleaned:
            return
        self._cleaned = True
        self._watcher.stop()
        self._sel_timer.stop()
        try:
            if cmds.workspaceControl(WORKSPACE_CONTROL, q=True, exists=True) and \
                    cmds.workspaceControl(WORKSPACE_CONTROL, q=True, floating=True):
                cmds.optionVar(sv=(OPT_DOCK, "float"))  # 끌어서 떼어 냈다면 다음에도 떠 있게
        except RuntimeError:
            pass

    def dockCloseEventTriggered(self):
        if not self._cleaned:
            self._ask_save_dirty(cancellable=False)       # 이미 닫힌 뒤라 취소 없음
        self.cleanup()

    def closeEvent(self, event):
        if not self._cleaned and not self._ask_save_dirty(cancellable=True):
            event.ignore()                                 # 취소 → 창을 닫지 않음
            return
        self.cleanup()
        super(RisoPickerWindow, self).closeEvent(event)


def close_window():
    global _INSTANCE
    if _INSTANCE is not None:
        try:
            _INSTANCE._ask_save_dirty(cancellable=False)  # 셸프로 다시 열기 등 — 저장할지만 묻기
        except Exception:
            pass
        try:
            _INSTANCE.cleanup()
        except Exception:
            pass
        _INSTANCE = None
    if cmds.workspaceControl(WORKSPACE_CONTROL, q=True, exists=True):
        cmds.workspaceControl(WORKSPACE_CONTROL, e=True, close=True)
    # retain=False이면 close 순간 컨트롤이 삭제되므로, 남아 있을 때만 지웁니다.
    if cmds.workspaceControl(WORKSPACE_CONTROL, q=True, exists=True):
        cmds.deleteUI(WORKSPACE_CONTROL, control=True)


def show_window():
    global _INSTANCE
    close_window()
    _INSTANCE = RisoPickerWindow()
    _INSTANCE.show(dockable=True, floating=True, retain=False)
    apply_dock(get_dock_pref())
    _INSTANCE._update_title()
    return _INSTANCE
