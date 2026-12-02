# -*- coding: utf-8 -*-
"""Maya 연결: 네임스페이스 해석, 선택 실행, 콜백 관리."""
from __future__ import absolute_import

import maya.cmds as cmds
import maya.api.OpenMaya as om

from ..core import naming

LOG_PREFIX = "[RISO Picker] "
_IGNORED_NAMESPACES = ("UI", "shared")


# ---------------------------------------------------------------- 로그
def info(message):
    om.MGlobal.displayInfo(LOG_PREFIX + message)


def warn(message):
    om.MGlobal.displayWarning(LOG_PREFIX + message)


# ---------------------------------------------------------------- 네임스페이스
def list_namespaces():
    found = cmds.namespaceInfo(":", listOnlyNamespaces=True, recurse=True) or []
    result = set()
    for ns in found:
        ns = ns.strip(":")
        if ns and ns.split(":")[0] not in _IGNORED_NAMESPACES:
            result.add(ns)
    return sorted(result)


def namespace_of_selection():
    """선택한 첫 대상의 네임스페이스. 선택이 없으면 None."""
    sel = cmds.ls(sl=True) or []
    if not sel:
        return None
    return naming.namespace_of(sel[0])


# ---------------------------------------------------------------- 대상 해석
class ResolveResult(object):
    __slots__ = ("found", "missing", "ambiguous")

    def __init__(self):
        self.found = []       # 존재하는 대상의 긴 이름 (순서 유지)
        self.missing = []     # 씬에 없는 대상 (네임스페이스 붙인 이름)
        self.ambiguous = []   # 짧은 이름이 여러 노드에 걸린 경우


def resolve(targets, namespace):
    """저장된 짧은 이름 목록을 현재 네임스페이스 기준 긴 이름으로 바꿉니다."""
    result = ResolveResult()
    for target in targets:
        name = naming.apply_namespace(target, namespace)
        if not cmds.objExists(name):
            result.missing.append(name)
            continue
        longs = cmds.ls(name, long=True) or []
        if len(longs) > 1:
            result.ambiguous.append(name)
        result.found.extend(longs)
    result.found = naming.unique(result.found)
    return result


def current_selection():
    return cmds.ls(sl=True, long=True) or []


def selection_from_scene():
    """버튼에 저장할 짧은 이름 목록 (네임스페이스 제거). 선택 순서 유지."""
    sel = cmds.ls(sl=True) or []
    return naming.unique([naming.strip_namespace(s) for s in sel]), sel


# ---------------------------------------------------------------- 스크립트 버튼


def run_script(lang, code, ns_prefix=""):
    """스크립트 버튼 실행. ns_prefix: 탭의 네임스페이스 접두어('c1:' 또는 '').
    Python은 ns·cmds·mel을, MEL은 $ns를 쓸 수 있습니다. 실행 전체를 되돌리기 한 번으로 묶습니다.
    → 오류가 없으면 None, 있으면 오류 내용(문자열)"""
    import traceback
    import maya.mel as mel
    cmds.undoInfo(openChunk=True, chunkName="RISO Picker script")
    try:
        if lang == "mel":
            # 중괄호 블록으로 감싸 $ns가 전역 변수로 남지 않게 합니다.
            prefix = ns_prefix.replace("\\", "\\\\").replace('"', '\\"')
            mel.eval('{\nstring $ns = "%s";\n%s\n}' % (prefix, code))
        else:
            env = {"__name__": "__riso_picker_script__", "cmds": cmds, "mel": mel, "ns": ns_prefix}
            exec(compile(code, "<RISO Picker script>", "exec"), env)
        return None
    except Exception:  # 스크립트 오류가 피커를 멈추지 않게
        return traceback.format_exc()
    finally:
        cmds.undoInfo(closeChunk=True)


# ---------------------------------------------------------------- 열어 둔 탭(샷 장면에 저장)
_SESSION_KEY = "riso_picker_tabs"


def load_session():
    """[{"ns", "name", "path"}] — 이 장면에서 열어 두었던 탭. 없으면 []."""
    import json
    try:
        from urllib.parse import unquote
    except ImportError:          # Python 2
        from urllib import unquote
    try:
        values = cmds.fileInfo(_SESSION_KEY, q=True) or []
        data = json.loads(unquote(values[0])) if values else []
    except (RuntimeError, ValueError, TypeError):
        return []
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def save_session(entries):
    """장면 fileInfo에 저장합니다. JSON을 URL 인코딩해서 따옴표·한글이 깨지지 않게 합니다."""
    import json
    try:
        from urllib.parse import quote
    except ImportError:
        from urllib import quote
    try:
        cmds.fileInfo(_SESSION_KEY, quote(json.dumps(entries, ensure_ascii=False).encode("utf-8")))
    except RuntimeError as exc:
        warn("tab session save failed: %s" % exc)


# ---------------------------------------------------------------- 컨트롤 색
def _override_color(node):
    """drawing override 색(#RRGGBB). 켜져 있지 않거나 색이 없으면 None."""
    try:
        if not cmds.getAttr(node + ".overrideEnabled"):
            return None
        rgb_mode = False
        try:
            rgb_mode = bool(cmds.getAttr(node + ".overrideRGBColors"))
        except (RuntimeError, ValueError):
            pass
        if rgb_mode:
            rgb = cmds.getAttr(node + ".overrideColorRGB")[0]
        else:
            index = cmds.getAttr(node + ".overrideColor")
            if not index:          # 0 = 기본(색 없음)
                return None
            rgb = cmds.colorIndex(index, q=True)
    except (RuntimeError, ValueError, TypeError, IndexError):
        return None
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(float(c) * 255)))) for c in rgb[:3])


def control_color(node):
    """컨트롤에 실제로 보이는 색. RISO처럼 셰이프에 넣은 색을 먼저, 없으면 트랜스폼 색."""
    try:
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    except RuntimeError:
        shapes = []
    for target in list(shapes) + [node]:
        color = _override_color(target)
        if color:
            return color
    return None


# ---------------------------------------------------------------- 선택 실행
def apply_plan(plan):
    """selection_rules.plan_selection 결과를 한 번의 언두 단위로 실행합니다."""
    if not plan:
        return
    cmds.undoInfo(openChunk=True, chunkName="riso_picker_select")
    try:
        for op, names in plan:
            if op == "replace":
                cmds.select(names, replace=True)
            elif op == "clear":
                cmds.select(clear=True)
            elif op == "add":
                cmds.select(names, add=True)
            elif op == "deselect":
                cmds.select(names, deselect=True)
    finally:
        cmds.undoInfo(closeChunk=True)


# ---------------------------------------------------------------- 콜백
class SceneWatcher(object):
    """선택 변경·씬/레퍼런스 변경 콜백을 등록하고, 반드시 stop()으로 정리합니다."""

    _SCENE_MESSAGES = (
        "kAfterOpen", "kAfterNew",
        "kAfterCreateReference", "kAfterLoadReference",
        "kAfterUnloadReference", "kAfterRemoveReference",
    )

    def __init__(self):
        self._ids = []

    def start(self, on_selection, on_scene, on_new_scene=None):
        """on_scene: 레퍼런스 추가·로드·언로드·삭제. on_new_scene: 장면 열기·새 장면(없으면 on_scene)."""
        self.stop()
        self._ids.append(om.MEventMessage.addEventCallback(
            "SelectionChanged", self._wrap(on_selection)))
        for msg_name in self._SCENE_MESSAGES:
            msg = getattr(om.MSceneMessage, msg_name, None)
            if msg is None:
                continue
            func = on_new_scene if (on_new_scene and msg_name in ("kAfterOpen", "kAfterNew")) else on_scene
            try:
                self._ids.append(om.MSceneMessage.addCallback(msg, self._wrap(func)))
            except RuntimeError:
                pass

    def stop(self):
        for cb_id in self._ids:
            try:
                om.MMessage.removeCallback(cb_id)
            except RuntimeError:
                pass
        self._ids = []

    @staticmethod
    def _wrap(func):
        def _callback(*_args):
            try:
                func()
            except Exception as exc:  # 콜백 예외가 Maya로 새지 않게 막습니다.
                warn("callback error: %s" % exc)
        return _callback
