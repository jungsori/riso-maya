# -*- coding: utf-8 -*-
"""RISO 설치 — 지금 선택된 셸프 탭에 버튼 3개(RISO Body Rig · RISO Retarget · RISO Picker)를 넣는다.

전제: 사용자가 riso_rig 폴더를 Maya scripts 폴더(예: 문서\\maya\\scripts 또는 문서\\maya\\2022\\scripts)에
넣었다. scripts 폴더는 Maya가 켜질 때부터 Python 경로에 있으므로, Maya를 켠 채로 넣어도 바로 된다.
· 버튼은 설치하는 순간 선택돼 있는 셸프 탭에 들어간다(탭을 새로 만들지 않는다).
· 여러 번 실행해도 겹치지 않는다 — 그 탭에 이미 있는 RISO 버튼은 지우고 다시 넣는다.
· RISO 버튼 판별: docTag "RISO", 또는 명령이 "import riso_rig" + "riso_rig.show_…"인 버튼.
· 예전 설치가 만든 탭(RISO_BodyRig · RISO_Retarget · RISO_Picker)은 안에 RISO 버튼만 있으면 지운다.
· 셸프는 저장해서 다음에 Maya를 켜도 남는다.
· 아이콘은 riso_rig/icons/의 SVG(또는 같은 이름의 PNG). 없으면 Maya 기본 아이콘 + 짧은 글자.
"""
from __future__ import absolute_import

import os

PACKAGE = "riso_rig"
BUTTONS = (
    # 버튼 글자,        아이콘 이름(확장자 없이), 겹쳐 쓰는 글자, 실행 함수
    ("RISO Body Rig", "riso_body_rig", "Body", "show_body_rig"),
    ("RISO Retarget", "riso_retarget", "RT",   "show_retarget"),
    ("RISO Picker",   "riso_picker",   "Pick", "show_picker"),
)
DOC_TAG = "RISO"
OLD_TABS = ("RISO_BodyRig", "RISO_Retarget", "RISO_Picker")   # 예전 설치(탭 3개 방식)가 만든 탭
FALLBACK_ICON = "pythonFamily.png"

# 설치 안내는 언어를 고르기 전에 나오므로 한국어 · English · 日本語를 한꺼번에 보여 준다.
MESSAGES = {
    "bad_name": (u"폴더 이름이 '{pkg}'이어야 합니다(지금: {now}). 압축을 푼 폴더 이름을 바꿔 주십시오.",
                 u"The folder must be named '{pkg}' (now: {now}). Please rename the unzipped folder.",
                 u"フォルダ名は '{pkg}' である必要があります(現在: {now})。解凍したフォルダの名前を変更してください。"),
    "bad_place": (u"riso_rig 폴더를 Maya scripts 폴더에 넣은 뒤 다시 끌어다 놓아 주십시오.\n"
                  u"(예: 문서\\maya\\scripts\\riso_rig)",
                  u"Put the riso_rig folder in the Maya scripts folder, then drag and drop the installer again.\n"
                  u"(e.g. Documents\\maya\\scripts\\riso_rig)",
                  u"riso_rig フォルダを Maya の scripts フォルダに入れてから、もう一度ドラッグ＆ドロップしてください。\n"
                  u"(例: ドキュメント\\maya\\scripts\\riso_rig)"),
    "here": (u"지금 위치: {path}", u"Current location: {path}", u"現在の場所: {path}"),
    "done": (u"RISO 설치 완료 — 셸프 탭 '{shelf}'에 버튼 3개(Body Rig · Retarget · Picker)를 넣었습니다.",
             u"RISO installed — added 3 buttons (Body Rig · Retarget · Picker) to the shelf tab '{shelf}'.",
             u"RISO のインストール完了 — シェルフタブ '{shelf}' にボタンを 3 つ(Body Rig · Retarget · Picker)追加しました。"),
    "version": (u"버전 {v}", u"Version {v}", u"バージョン {v}"),
}


def message(key, **kw):
    """한국어 · English · 日本語를 한 칸씩 띄워 한꺼번에."""
    return u"\n\n".join(t.format(**kw) for t in MESSAGES[key])


def package_dir():
    """riso_rig 폴더(이 파일의 두 단계 위)."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check_location(pkg_dir=None, sys_path=None):
    """→ (ok, 메시지). riso_rig 폴더의 부모가 Python 경로(=scripts 폴더 등)에 있어야
    다음에 Maya를 켰을 때도 셸프 버튼이 riso_rig를 찾는다."""
    import sys
    pkg_dir = os.path.normcase(os.path.abspath(pkg_dir or package_dir()))
    if os.path.basename(pkg_dir) != os.path.normcase(PACKAGE):
        return False, message("bad_name", pkg=PACKAGE, now=os.path.basename(pkg_dir))
    parent = os.path.dirname(pkg_dir)
    paths = [os.path.normcase(os.path.abspath(p)) for p in (sys_path if sys_path is not None else sys.path) if p]
    if parent not in paths:
        return False, message("bad_place") + u"\n\n" + u"\n".join(t.format(path=pkg_dir) for t in MESSAGES["here"])
    return True, u""


def button_command(func):
    """셸프 버튼이 실행할 Python — 패키지 이름으로만 부른다(설치 위치와 무관)."""
    return "import %s\n%s.%s()" % (PACKAGE, PACKAGE, func)


ICON_EXTS = (".svg", ".png")    # SVG 먼저(화면 배율에서도 선명), 없으면 PNG


def icon_for(name, pkg_dir=None):
    """riso_rig/icons/{name}.svg → .png → 없으면 Maya 기본 아이콘. → (경로, 아이콘 파일이 있는지)."""
    for ext in ICON_EXTS:
        p = os.path.join(pkg_dir or package_dir(), "icons", name + ext)
        if os.path.isfile(p):
            return p.replace("\\", "/"), True
    return FALLBACK_ICON, False


def is_riso_button(doc_tag, command):
    """RISO가 만든 셸프 버튼인지(다시 설치·정리용)."""
    cmd = command or ""
    return doc_tag == DOC_TAG or ("import %s" % PACKAGE in cmd and "%s.show_" % PACKAGE in cmd)


def _buttons_in(cmds, shelf):
    return [b for b in (cmds.shelfLayout(shelf, q=True, childArray=True) or [])
            if cmds.objectTypeUI(b) == "shelfButton"]


def _is_ours(cmds, button):
    try:
        return is_riso_button(cmds.shelfButton(button, q=True, docTag=True),
                              cmds.shelfButton(button, q=True, command=True))
    except Exception:  # noqa: BLE001
        return False


def install(show_dialog=True):
    """지금 선택된 셸프 탭에 RISO 버튼 3개를 넣는다. → (ok, 메시지)."""
    import maya.cmds as cmds
    import maya.mel as mel
    ok, msg = check_location()
    if not ok:
        if show_dialog:
            cmds.confirmDialog(title="RISO", message=msg, button=["OK"])
        return False, msg
    top = mel.eval("$_riso_tmp = $gShelfTopLevel")
    # 예전 설치가 만든 탭 — 안에 RISO 버튼만 있으면 지운다(사용자가 다른 버튼을 넣었으면 둔다)
    for old in OLD_TABS:
        if cmds.shelfLayout(old, exists=True):
            kids = _buttons_in(cmds, old)
            if all(_is_ours(cmds, b) for b in kids):
                cmds.deleteUI(old, layout=True)
    tabs = cmds.shelfTabLayout(top, q=True, childArray=True) or []
    if not tabs:
        mel.eval('addNewShelfTab "RISO"')                 # 셸프 탭이 하나도 없으면 하나 만든다
        tabs = cmds.shelfTabLayout(top, q=True, childArray=True) or []
    shelf = cmds.shelfTabLayout(top, q=True, selectTab=True) or tabs[0]
    for b in _buttons_in(cmds, shelf):                    # 다시 설치 — 이 탭의 RISO 버튼은 지우고 새로
        if _is_ours(cmds, b):
            cmds.deleteUI(b)
    for label, icon_name, overlay, func in BUTTONS:
        icon, has_icon = icon_for(icon_name)
        cmds.shelfButton(parent=shelf, label=label, annotation=label, image=icon, image1=icon,
                         imageOverlayLabel="" if has_icon else overlay, docTag=DOC_TAG,
                         command=button_command(func), sourceType="python")
    try:
        mel.eval('saveAllShelves "%s"' % top)
    except Exception:  # noqa: BLE001
        pass
    try:
        from ..version import RISO_VERSION
    except Exception:  # noqa: BLE001
        RISO_VERSION = ""
    msg = u"\n\n".join(
        d.format(shelf=shelf) + (u"\n" + v.format(v=RISO_VERSION) if RISO_VERSION else u"")
        for d, v in zip(MESSAGES["done"], MESSAGES["version"]))
    if show_dialog:
        cmds.confirmDialog(title="RISO", message=msg, button=["OK"])
    print(msg)
    return True, msg
