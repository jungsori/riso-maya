# -*- coding: utf-8 -*-
"""rig_export.py — RISO 빌드 내역(rig_GRP의 riso_ 속성)과 장면을 읽어 언리얼 컨트롤릭 빌드 스크립트로 내보냅니다.
(리그 데이터 스키마 v0)

· export_control_rig_py(path)  → 언리얼 빌더(riso_unreal_build.py)에 리그 데이터를 넣은 .py 하나
                                 언리얼: SkeletalMesh 선택 → 툴 › Python 스크립트 실행 → 이 파일
· export_rig_json(path)        → 같은 데이터를 JSON으로(개발·확인용, UI에는 없음)
· default_folder() · default_file_name() : UI 기본값(바탕화면 · {씬 이름}_RISO_ControlRig.py)
빌드 코드는 건드리지 않고, 빌드가 남긴 속성과 장면만 읽습니다.
"""

import datetime
import json
import os
import re

RIG_GROUP = "rig_GRP"
PREFIX = "riso_"
SEP = " "
SCHEMA = "riso.unreal_rig"
SCHEMA_VERSION = 0
ATTR_TYPES = {"double": "float", "float": "float", "doubleLinear": "float", "doubleAngle": "float",
              "long": "int", "short": "int", "byte": "int", "bool": "bool", "enum": "enum"}
_BONE_SUFFIXES = ("_FK_CTRL", "_IK_CTRL", "_CTRL")   # 컨트롤 이름 → 스킨 뼈 이름(앞에서부터 시도)


# ── 순수 함수(Maya 없이 시험 가능) ─────────────────────────────────────
def _split(v):
    return [n for n in (v or "").split(SEP) if n]


def _ctrl_attr(v):
    """"ctrl.attr" → {"ctrl","attr"}."""
    if not v or "." not in v:
        return None
    c, a = v.rsplit(".", 1)
    return {"ctrl": c, "attr": a}


def parse_manifest(attrs):
    """riso_ 속성 사전 → (globals, global_attrs, parts, addbone, 참조된 컨트롤 이름들)."""
    get = lambda k: attrs.get(PREFIX + k)  # noqa: E731
    names = []

    def use(lst):
        for n in lst:
            if n not in names:
                names.append(n)
        return lst

    # 전역
    globals_, global_attrs = {}, {}
    for k, v in attrs.items():
        if not k.startswith(PREFIX + "global_"):
            continue
        role = k[len(PREFIX + "global_"):]
        ca = _ctrl_attr(v) if "." in (v or "") else None
        if ca:
            global_attrs[role] = ca
            use([ca["ctrl"]])
        else:
            globals_[role] = v
            use([v])

    # 부위
    parts = []
    for pid in _split(get("parts")):
        bits = pid.split("_")
        side = bits[-1] if bits[-1] in ("l", "r") and len(bits) > 1 else "c"
        part = {"id": pid, "kind": bits[0], "side": side, "roles": {}}
        fingers = _split(get(pid + "_fingers"))
        head = PREFIX + pid + "_"
        for k in sorted(attrs):
            if not k.startswith(head):
                continue
            rest = k[len(head):]
            if rest == "fingers":
                continue
            if rest == "switch":
                sw = _ctrl_attr(attrs[k])
                if sw:
                    sw.update({"fk": 0, "ik": 1})   # 빌드 내역 기본값(fk=0, ik=1)
                    part["switch"] = sw
                    use([sw["ctrl"]])
                continue
            if rest == "vis":
                part["vis"] = attrs[k]
                continue
            fkey = next((f for f in fingers if rest.startswith(f + "_")), None)
            if fkey:
                role = rest[len(fkey) + 1:]
                part.setdefault("fingers", {}).setdefault(fkey, {})[role] = use(_split(attrs[k]))
            else:
                part["roles"][rest] = use(_split(attrs[k]))
        parts.append(part)

    # 에드본
    addbone = []
    for g in _split(get("addbone_groups")):
        grp = {"group": g, "set": get("addbone_%s_set" % g), "chains": []}
        if grp["set"]:
            use([grp["set"]])
        for c in _split(get("addbone_%s_chains" % g)):
            sw = _ctrl_attr(get("addbone_%s_%s_switch" % (g, c)))
            grp["chains"].append({
                "name": c,
                "fk": use(_split(get("addbone_%s_%s_fk" % (g, c)))),
                "ik": use(_split(get("addbone_%s_%s_ik" % (g, c)))),
                "switch": sw["attr"] if sw else None,
            })
        addbone.append(grp)
    return globals_, global_attrs, parts, addbone, names


def bone_candidates(ctrl):
    """컨트롤 이름에서 뼈 이름 후보(접미를 하나 떼어 낸 것)."""
    return [ctrl[:-len(s)] for s in _BONE_SUFFIXES if ctrl.endswith(s) and len(ctrl) > len(s)]


# ── 언어(RISO 플러그인 언어 선택을 따름) ───────────────────────────────
LANGUAGE_OPTIONVAR = "RigBuilder_Language"    # RISO 플러그인 언어(ko·en·ja, 없으면 en)
_LANG = ["en"]
MSG = {
    'no_rig': {"ko": 'rig_GRP가 없습니다. RISO 빌드를 먼저 실행해 주십시오.',
        "en": 'rig_GRP does not exist. Please run the RISO build first.',
        "ja": 'rig_GRPがありません。先にRISOビルドを実行してください。'},
    'no_parts': {"ko": 'rig_GRP에 빌드 내역(riso_parts)이 없습니다. 최신 RISO로 다시 빌드해 주십시오.',
        "en": 'rig_GRP has no build record (riso_parts). Please rebuild with the latest RISO.',
        "ja": 'rig_GRPにビルド履歴（riso_parts）がありません。最新のRISOで再ビルドしてください。'},
    'no_scene': {"ko": '씬을 먼저 저장하거나 저장 경로를 직접 지정해 주십시오.',
        "en": 'Please save the scene first, or specify the save path.',
        "ja": '先にシーンを保存するか、保存先を指定してください。'},
    'saved': {"ko": '[RISO] 언리얼용 리그 데이터를 저장했습니다: %s (컨트롤 %d개, 뼈 %d개, 사용자 속성 %d개, 표시 조건 있는 컨트롤 %d개)',
        "en": '[RISO] Saved rig data for Unreal: %s (%d controls, %d bones, %d user attributes, %d controls with visibility conditions)',
        "ja": '[RISO] Unreal用リグデータを保存しました: %s（コントロール%d個、ボーン%d個、ユーザー属性%d個、表示条件のあるコントロール%d個）'},
    'finger_sdk': {"ko": '[RISO] 손가락 SDK(%s): 컨트롤 %d개 · SDK 노드 %d개%s',
        "en": '[RISO] Finger SDK(%s): %d controls · %d SDK nodes%s',
        "ja": '[RISO] 指SDK(%s): コントロール%d個・SDKノード%d個%s'},
    'addbone_sdk': {"ko": '[RISO] 에드본 SDK(%s): 컨트롤 %d개 · SDK 노드 %d개%s',
        "en": '[RISO] Addbone SDK(%s): %d controls · %d SDK nodes%s',
        "ja": '[RISO] アドボーンSDK(%s): コントロール%d個・SDKノード%d個%s'},
    'unresolved': {"ko": ' · 해석하지 못한 연결: ',
        "en": ' · unresolved connections: ',
        "ja": '・解析できない接続: '},
    'addbone_none': {"ko": '[RISO] 에드본 SDK: Set 채널이 회전시키는 오프셋을 찾지 못했습니다(에드본 사슬은 FK만 옮깁니다).',
        "en": '[RISO] Addbone SDK: no offsets rotated by Set channels were found (addbone chains carry FK only).',
        "ja": '[RISO] アドボーンSDK: Setチャンネルが回転させるオフセットが見つかりません（アドボーンのチェーンはFKのみ移します）。'},
    'rfoot': {"ko": '[RISO] 리버스풋(%s): 피벗 %d개 — %s',
        "en": '[RISO] Reverse foot(%s): %d pivots — %s',
        "ja": '[RISO] リバースフット(%s): ピボット%d個 — %s'},
    'twist': {"ko": '[RISO] FK Auto_Rotate 롤 비율(%s): %s',
        "en": '[RISO] FK Auto_Rotate roll ratios(%s): %s',
        "ja": '[RISO] FK Auto_Rotate ロール比率(%s): %s'},
    'vis_unknown': {"ko": '[RISO] 해석하지 못한 표시 연결 %d개(언리얼에서는 항상 보임): %s',
        "en": '[RISO] %d unresolved visibility connections (always visible in Unreal): %s',
        "ja": '[RISO] 解析できない表示接続%d個（Unrealでは常に表示）: %s'},
    'space': {"ko": '[RISO] 공간 부모(오프셋 구속) %d개: %s%s',
        "en": '[RISO] %d space parents (offset constraints): %s%s',
        "ja": '[RISO] 空間の親（オフセット拘束）%d個: %s%s'},
    'cv': {"ko": '[RISO] 모양 CV를 담은 컨트롤 %d개(언리얼 박스 크기를 마야 그대로 맞춤)',
        "en": '[RISO] %d controls with shape CVs (Unreal box sizes match Maya)',
        "ja": '[RISO] シェイプCVを含むコントロール%d個（Unrealのボックスサイズをそのまま合わせる）'},
    'ikfk_link': {"ko": '(IKFK 연동)',
        "en": '(linked to IKFK)',
        "ja": '（IKFK連動）'},
    'saved_py': {"ko": '[RISO] 언리얼에서 SkeletalMesh를 선택한 뒤 툴 › Python 스크립트 실행으로 이 파일을 여십시오.',
        "en": '[RISO] In Unreal, select the SkeletalMesh and open this file with Tools › Execute Python Script.',
        "ja": '[RISO] UnrealでSkeletalMeshを選択し、ツール › Pythonスクリプトを実行 でこのファイルを開いてください。'},
    'py_head': {"ko": 'RISO 언리얼 컨트롤릭 빌드 스크립트 — Maya 씬: %s',
        "en": 'RISO Unreal Control Rig build script — Maya scene: %s',
        "ja": 'RISO Unrealコントロールリグ ビルドスクリプト — Mayaシーン: %s'},
    'py_meta': {"ko": 'RISO %s · 내보낸 날짜 %s', "en": 'RISO %s · exported %s', "ja": 'RISO %s · 書き出し日時 %s'},
    'py_how': {"ko": '사용: 언리얼 콘텐츠 브라우저에서 SkeletalMesh 선택 → 툴 › Python 스크립트 실행 → 이 파일',
        "en": 'Usage: select the SkeletalMesh in the Unreal Content Browser → Tools › Execute Python Script → this file',
        "ja": '使い方: UnrealのコンテンツブラウザでSkeletalMeshを選択 → ツール › Pythonスクリプトを実行 → このファイル'},
    'no_template': {"ko": '언리얼 빌더 원본이 없습니다: %s — RISO를 다시 설치해 주십시오.',
        "en": 'The Unreal builder source is missing: %s — please reinstall RISO.',
        "ja": 'Unrealビルダーの元ファイルがありません: %s — RISOを再インストールしてください。'},
    'no_template_line': {"ko": '언리얼 빌더 원본에서 RIG_DATA 자리를 찾지 못했습니다. RISO를 다시 설치해 주십시오.',
        "en": 'Could not find the RIG_DATA line in the Unreal builder source. Please reinstall RISO.',
        "ja": 'UnrealビルダーのファイルにRIG_DATAの行が見つかりません。RISOを再インストールしてください。'},
    'no_folder': {"ko": '저장 폴더가 없습니다: %s', "en": 'The save folder does not exist: %s',
        "ja": '保存フォルダがありません: %s'},
    'lang': {"ko": '[RISO] 언어: %s (RISO 플러그인 언어 설정 — 언리얼 빌드 로그도 이 언어로 나옵니다)',
        "en": '[RISO] Language: %s (RISO plugin language setting — the Unreal build log uses it too)',
        "ja": '[RISO] 言語: %s（RISOプラグインの言語設定 — Unrealのビルドログもこの言語になります）'},
}


def _rig_language():
    """RISO 플러그인 언어 → "ko"·"en"·"ja". 패키지 안이면 공용 언어 설정, 아니면 optionVar(없으면 "en")."""
    try:
        from ...common.language import get_language
        v = get_language()
        if v in ("ko", "en", "ja"):
            return v
    except Exception:  # noqa: BLE001 — 패키지 밖에서 단독 실행
        pass
    import maya.cmds as cmds
    try:
        if cmds.optionVar(exists=LANGUAGE_OPTIONVAR):
            v = str(cmds.optionVar(q=LANGUAGE_OPTIONVAR))
            if v in ("ko", "en", "ja"):
                return v
    except Exception:  # noqa: BLE001
        pass
    return "en"


def _t(key):
    e = MSG.get(key)
    return (e.get(_LANG[0]) or e["ko"]) if e else key


# ── Maya 동작 ─────────────────────────────────────────────────────────
def _read_manifest():
    import maya.cmds as cmds
    if not cmds.objExists(RIG_GROUP):
        raise RuntimeError(_t("no_rig"))
    attrs = {}
    for a in cmds.listAttr(RIG_GROUP, userDefined=True) or []:
        if a.startswith(PREFIX):
            attrs[a] = cmds.getAttr("%s.%s" % (RIG_GROUP, a))
    if not attrs.get(PREFIX + "parts"):
        raise RuntimeError(_t("no_parts"))
    return attrs


def _find_bone(ctrl):
    import maya.cmds as cmds
    for b in bone_candidates(ctrl):
        hits = cmds.ls(b, type="joint") or []
        if hits:
            return hits[0].split("|")[-1]
    return None


def _parent_ctrl(ctrl, ctrl_set):
    import maya.cmds as cmds
    n = ctrl
    while True:
        n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
        if not n:
            return None
        s = n.split("|")[-1]
        if s in ctrl_set:
            return s


def _shape_color(ctrl):
    import maya.cmds as cmds
    shapes = cmds.listRelatives(ctrl, shapes=True, type="nurbsCurve", fullPath=True) or []
    for node in shapes + [ctrl]:
        if not cmds.getAttr(node + ".overrideEnabled"):
            continue
        if cmds.attributeQuery("overrideRGBColors", node=node, exists=True) and cmds.getAttr(node + ".overrideRGBColors"):
            return [round(c, 4) for c in cmds.getAttr(node + ".overrideColorRGB")[0]]
        idx = cmds.getAttr(node + ".overrideColor")
        if idx > 0:
            return [round(c, 4) for c in cmds.colorIndex(idx, q=True)]
    return [1.0, 1.0, 0.0]


def parse_enum(spec):
    """Maya enum 정의 문자열 → [[이름, 값], ...]. "Auto:On:Off:" 와 "A=2:B=5" 둘 다 처리합니다."""
    out, nxt = [], 0
    for part in (spec or "").split(":"):
        if not part:
            continue
        if "=" in part:
            name, val = part.rsplit("=", 1)
            try:
                nxt = int(val)
            except ValueError:
                name = part
        else:
            name = part
        out.append([name, nxt])
        nxt += 1
    return out


def is_divider_enum(items):
    """채널 박스 구분선용 enum(이름이 비었거나 ---- 뿐)인지."""
    return not items or all(not n.strip("-_ ") for n, _ in items)


def describe_attr(name, maya_type, keyable, channel_box, value, default, lo, hi, enum_spec=None):
    """속성 하나 → JSON 항목(순수 함수). 옮길 수 없는 속성이면 None."""
    kind = ATTR_TYPES.get(maya_type)
    if not kind or not (keyable or channel_box):
        return None
    item = {"name": name, "type": kind, "keyable": bool(keyable)}
    if kind == "enum":
        items = parse_enum(enum_spec)
        if is_divider_enum(items):
            return None
        item["enum"] = items
        lo = min(v for _, v in items)
        hi = max(v for _, v in items)
    cast = float if kind == "float" else int
    try:
        item["value"] = cast(value) if value is not None else None
        item["default"] = cast(default) if default is not None else item["value"]
    except (TypeError, ValueError):
        return None
    if kind == "bool":
        lo, hi = 0, 1
    item["min"] = cast(lo) if lo is not None else None
    item["max"] = cast(hi) if hi is not None else None
    return item


def _user_attrs(ctrl):
    """컨트롤의 사용자 속성(키를 넣거나 채널 박스에 보이는 것만) → 목록."""
    import maya.cmds as cmds
    out = []
    for a in cmds.listAttr(ctrl, userDefined=True) or []:
        if a.startswith(PREFIX):
            continue
        plug = "%s.%s" % (ctrl, a)
        try:
            t = cmds.getAttr(plug, type=True)
            keyable = cmds.getAttr(plug, keyable=True)
            cb = cmds.getAttr(plug, channelBox=True)
            value = cmds.getAttr(plug)
        except (RuntimeError, ValueError):
            continue
        q = lambda **kw: cmds.attributeQuery(a, node=ctrl, **kw)  # noqa: E731
        lo = q(minimum=True)[0] if q(minExists=True) else None
        hi = q(maximum=True)[0] if q(maxExists=True) else None
        try:
            default = q(listDefault=True)[0]
        except (RuntimeError, IndexError, TypeError):
            default = None
        spec = (q(listEnum=True) or [""])[0] if t == "enum" else None
        item = describe_attr(a, t, keyable, cb, value, default, lo, hi, spec)
        if item:
            out.append(item)
    return out


def classify_vis_source(plug, q):
    """visibility에 연결된 소스 plug → 표시 조건 하나(순수 함수, Maya 조회는 q로 받음).
    q.node_type(node), q.source(plug) → 소스 plug 또는 None, q.get(plug) → 값
      {"type": "attr", "plug": "ctrl.attr", "invert": bool}            값이 0이 아니면 보임(invert면 1-값)
      {"type": "ikfk", "mode": "ctrl.attr", "switch": "ctrl.attr", "invert": bool}
          Auto(0)/On(1)/Off(2) 3단 — Auto일 때 IK는 스위치 > 0, FK(invert)는 스위치 < 1 이면 보임
      {"type": "unknown", "plug": plug}"""
    node = plug.split(".", 1)[0]
    t = q.node_type(node)
    if t == "reverse":
        src = q.source(node + ".inputX")
        return {"type": "attr", "plug": src, "invert": True} if src else {"type": "unknown", "plug": plug}
    if t == "condition":
        try:
            mode = q.source(node + ".firstTerm")
            pm = q.source(node + ".colorIfFalseR")
            ok = (mode and pm and q.get(node + ".secondTerm") == 2 and q.get(node + ".operation") == 0
                  and q.node_type(pm.split(".", 1)[0]) == "plusMinusAverage")
            if ok:
                pmn = pm.split(".", 1)[0]
                sw = q.source(pmn + ".input1D[0]")
                if sw and q.node_type(sw.split(".", 1)[0]) == "reverse":
                    return {"type": "ikfk", "mode": mode,
                            "switch": q.source(sw.split(".", 1)[0] + ".inputX"), "invert": True}
                if sw:
                    return {"type": "ikfk", "mode": mode, "switch": sw, "invert": False}
        except Exception:  # noqa: BLE001
            pass
        return {"type": "unknown", "plug": plug}
    if t in ("transform", "joint"):
        return {"type": "attr", "plug": plug, "invert": False}
    return {"type": "unknown", "plug": plug}


def trace_follow(ctrl, attr, q):
    """enum 속성(Follow 등) → 그 값에 따라 켜지는 따라갈 대상 목록(순수 함수, Maya 조회는 q로 받음).
    Maya 구조 두 가지를 읽습니다.
      condition(firstTerm ← ctrl.attr, secondTerm = 번호) → blendMatrix.target[i].weight
          → target[i].targetMatrix ← 로케이터.worldMatrix → 로케이터를 잡은 parentConstraint 대상(없으면 World)
      condition → parentConstraint 가중치 → 그 가중치의 대상
    q: node_type, source, get, dests(plug) → 연결된 대상 plug 목록,
       constraint_target(con, plug) → 가중치 plug의 대상 노드, constraint_driver(node) → 노드를 잡은 대상 또는 None,
       drives(node) → 이 노드가 움직이는 노드, is_above(node, ctrl) → node가 ctrl 자신이거나 그 위 그룹인지
    → {"attr", "targets": [{"index", "driver"(None=World), "dynamic"}]} 또는 None"""
    plug = "%s.%s" % (ctrl, attr)
    targets, seen = [], set()
    for d in q.dests(plug):
        cnd = d.split(".", 1)[0]
        if not d.endswith(".firstTerm") or q.node_type(cnd) != "condition":
            continue
        try:
            if q.get(cnd + ".operation") != 0:          # '같음' 비교만 번호 선택으로 봄
                continue
            index = int(round(q.get(cnd + ".secondTerm")))
        except Exception:  # noqa: BLE001
            continue
        for ch in "RGB":
            true_src = q.source("%s.colorIfTrue%s" % (cnd, ch))
            if not true_src:
                try:
                    if abs(q.get("%s.colorIfTrue%s" % (cnd, ch))) < 1e-6:
                        continue                        # 참일 때 0 → 이 출력은 대상을 켜지 않음
                except Exception:  # noqa: BLE001
                    continue
            for w in q.dests("%s.outColor%s" % (cnd, ch)):
                node, _, wattr = w.partition(".")
                t = q.node_type(node)
                driver, ok = None, False
                if t == "blendMatrix" and wattr.endswith(".weight") and wattr.startswith("target["):
                    src = q.source(node + "." + wattr[:-len(".weight")] + ".targetMatrix")
                    if src:
                        driver, ok = q.constraint_driver(src.split(".", 1)[0]), True
                elif t == "parentConstraint":
                    driver = q.constraint_target(node, w)
                    ok = driver is not None
                if not ok:
                    continue
                moved = q.drives(node)
                if not moved or not q.is_above(moved, ctrl):
                    continue                            # 이 컨트롤을 움직이지 않는 연결
                key = (index, driver)
                if key in seen:
                    continue
                seen.add(key)
                targets.append({"index": index, "driver": driver, "dynamic": bool(true_src)})
    if not targets:
        return None
    targets.sort(key=lambda t: (t["index"], t["driver"] or ""))
    return {"attr": attr, "targets": targets}


def trace_space_driver(ctrl, q, is_ctrl):
    """컨트롤의 실제 공간 부모 — 컨트롤 위 그룹(offset_local 등)을 잡은 parentConstraint의 대상(순수 함수).
    예) thigh_l_IK_CTRL: thigh_l_IK_offset_local ← parentConstraint(pelvis_CTRL) → {"node": "pelvis_CTRL", ...}
    가까운 조상부터 올라가다 다른 컨트롤을 만나면 멈춥니다(그 위는 계층 부모).
    대상이 둘 이상인 구속은 Follow(공간 전환)라서 trace_follow가 맡고, 여기서는 None.
    → {"node", "via"(구속이 걸린 그룹), "control"(대상이 컨트롤인지)} 또는 None"""
    for node in q.ancestors(ctrl):
        if is_ctrl(node):
            return None
        tl = q.constraint_targets(node)
        if len(tl) == 1:
            return {"node": tl[0], "via": node, "control": bool(is_ctrl(tl[0]))}
        if len(tl) > 1:
            return None
    return None


class _MayaQuery(object):
    def __init__(self):
        import maya.cmds as cmds
        self.cmds = cmds

    def node_type(self, node):
        return self.cmds.nodeType(node)

    def source(self, plug):
        s = self.cmds.listConnections(plug, source=True, destination=False, plugs=True,
                                      skipConversionNodes=True) or []
        return s[0] if s else None

    def get(self, plug):
        return self.cmds.getAttr(plug)

    def dests(self, plug):
        try:
            return self.cmds.listConnections(plug, source=False, destination=True, plugs=True,
                                             skipConversionNodes=True) or []
        except (RuntimeError, ValueError):
            return []

    def constraint_target(self, con, plug):
        """parentConstraint 가중치 plug → 그 가중치의 대상 노드(짧은 이름)."""
        c = self.cmds
        attr = plug.split(".", 1)[1]
        try:
            aliases = c.parentConstraint(con, q=True, weightAliasList=True) or []
            tlist = c.parentConstraint(con, q=True, targetList=True) or []
        except RuntimeError:
            return None
        if attr in aliases and aliases.index(attr) < len(tlist):
            return tlist[aliases.index(attr)].split("|")[-1]
        if attr.startswith("target[") and "]" in attr:           # target[3].targetWeight
            try:
                i = int(attr[len("target["):attr.index("]")])
            except ValueError:
                return None
            src = self.source("%s.target[%d].targetParentMatrix" % (con, i))
            return src.split(".", 1)[0].split("|")[-1] if src else None
        return None

    def constraint_driver(self, node):
        """노드를 잡은 parentConstraint의 첫 대상(짧은 이름). 잡혀 있지 않으면 None(= World)."""
        c = self.cmds
        for con in c.listRelatives(node, type="parentConstraint", fullPath=True) or []:
            tl = c.parentConstraint(con, q=True, targetList=True) or []
            if tl:
                return tl[0].split("|")[-1]
        return None

    def ancestors(self, node):
        """가까운 조상부터(짧은 이름)."""
        out = []
        n = (self.cmds.ls(node, long=True) or [None])[0]
        while n:
            n = (self.cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
            if n:
                out.append(n.split("|")[-1])
        return out

    def constraint_targets(self, node):
        """노드를 잡은 parentConstraint의 대상들(짧은 이름). 없으면 []."""
        c = self.cmds
        out = []
        for con in c.listRelatives(node, type="parentConstraint", fullPath=True) or []:
            out += [t.split("|")[-1] for t in (c.parentConstraint(con, q=True, targetList=True) or [])]
        return out

    def drives(self, node):
        """blendMatrix·parentConstraint가 움직이는 노드(긴 이름)."""
        c = self.cmds
        t = c.nodeType(node)
        if t == "blendMatrix":
            out = c.listConnections(node + ".outputMatrix", source=False, destination=True) or []
        else:
            out = c.listConnections(node + ".constraintParentInverseMatrix", source=True, destination=False) or []
        hits = c.ls(out[0], long=True) if out else []
        return hits[0] if hits else None

    def is_above(self, node, ctrl):
        hits = self.cmds.ls(ctrl, long=True) or []
        if not hits or not node:
            return False
        return hits[0] == node or hits[0].startswith(node + "|")


def _vis_drivers(ctrl, q):
    """컨트롤과 그 위 그룹들의 visibility에 연결된 조건 목록(위쪽 그룹 → 컨트롤 순서)."""
    import maya.cmds as cmds
    chain, n = [], cmds.ls(ctrl, long=True)[0]
    while n:
        chain.append(n)
        if n.split("|")[-1] == RIG_GROUP:
            break
        n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
    out = []
    for node in reversed(chain):
        src = q.source(node + ".visibility")
        if src:
            d = classify_vis_source(src, q)
            if d not in out:
                out.append(d)
    return out


def shape_normal_from_extents(ext, ratio=0.25):
    """바운딩 박스 세 변 길이 → 납작한 모양이면 가장 얇은 축(월드 단위 벡터), 아니면 None."""
    big = max(ext)
    if big <= 1e-6:
        return None
    i = min(range(3), key=lambda k: ext[k])
    if ext[i] > big * ratio:
        return None                                   # 구·박스처럼 얇은 축이 없음
    out = [0.0, 0.0, 0.0]
    out[i] = 1.0
    return out


def plane_normal_from_loops(loops, ratio=0.25):
    """커브 CV 점 목록들 → 모두가 한 평면에 놓였으면 그 면의 수직축(단위 벡터), 아니면 None.
    월드 축과 나란하지 않은(비스듬한) 커브도 면을 찾습니다. 각 커브는 Newell 방식으로 법선을 구해 더합니다."""
    pts = [p for loop in loops for p in loop]
    if len(pts) < 3:
        return None
    c = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
    total = [0.0, 0.0, 0.0]
    for loop in loops:
        n = [0.0, 0.0, 0.0]
        for a, b in zip(loop, loop[1:] + loop[:1]):
            n[0] += (a[1] - b[1]) * (a[2] + b[2])
            n[1] += (a[2] - b[2]) * (a[0] + b[0])
            n[2] += (a[0] - b[0]) * (a[1] + b[1])
        if sum(x * y for x, y in zip(n, total)) < 0:       # 커브마다 감긴 방향이 달라도 서로 지우지 않게
            n = [-x for x in n]
        total = [x + y for x, y in zip(total, n)]
    ln = sum(x * x for x in total) ** 0.5
    if ln <= 1e-9:
        return None
    nrm = [x / ln for x in total]
    span = max(sum((p[i] - c[i]) ** 2 for i in range(3)) ** 0.5 for p in pts)
    off = max(abs(sum((p[i] - c[i]) * nrm[i] for i in range(3))) for p in pts)
    if span <= 1e-9 or off > span * ratio * 0.5:            # 두께가 크면(구·박스) 면이 없는 모양
        return None
    return [round(v, 6) for v in nrm]


def _curve_loops(shapes):
    import maya.cmds as cmds
    loops = []
    for sh in shapes:
        flat = cmds.xform(sh + ".cv[*]", q=True, ws=True, t=True) or []
        loops.append([tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)])
    return loops


def _shape_bbox(ctrl):
    """커브 셰이프들의 월드 바운딩 박스 → (크기=가장 긴 변의 절반, 중심[x,y,z], 면의 수직축, 변 길이[x,y,z])
    또는 (1.0, None, None, None)."""
    import maya.cmds as cmds
    shapes = cmds.listRelatives(ctrl, shapes=True, type="nurbsCurve", fullPath=True) or []
    shapes = [s for s in shapes if not cmds.getAttr(s + ".intermediateObject")]
    if not shapes:
        return 1.0, None, None, None
    x0, y0, z0, x1, y1, z1 = cmds.exactWorldBoundingBox(shapes)
    ext = (x1 - x0, y1 - y0, z1 - z0)
    size = round(max(ext) * 0.5, 4)
    center = [round((x0 + x1) * 0.5, 6), round((y0 + y1) * 0.5, 6), round((z0 + z1) * 0.5, 6)]
    try:
        normal = plane_normal_from_loops(_curve_loops(shapes))     # CV로 면 계산(비스듬한 커브도 됨)
    except Exception:  # noqa: BLE001
        normal = shape_normal_from_extents(ext)                     # 실패하면 예전 방식(월드 바운딩 박스)
    return size, center, normal, [round(v, 6) for v in ext]


def _shape_cvs(ctrl):
    """커브 셰이프의 CV 월드 위치 [[x,y,z], ...] — 언리얼에서 컨트롤 축 기준 상자 크기를 잴 때 씀. 없으면 None."""
    import maya.cmds as cmds
    shapes = cmds.listRelatives(ctrl, shapes=True, type="nurbsCurve", fullPath=True) or []
    shapes = [s for s in shapes if not cmds.getAttr(s + ".intermediateObject")]
    if not shapes:
        return None
    return [[round(v, 4) for v in p] for loop in _curve_loops(shapes) for p in loop] or None


def _skin_joints(bones):
    """참조된 뼈들의 최상위 조인트 아래 모든 조인트의 월드 위치(좌표 보정용)."""
    import maya.cmds as cmds
    roots = []
    for b in bones:
        n = (cmds.ls(b, type="joint", long=True) or [None])[0]
        while n:
            p = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
            if not p or cmds.nodeType(p) != "joint":
                break
            n = p
        if n and n not in roots:
            roots.append(n)
    out = {}
    for r in roots:
        for j in [r] + (cmds.listRelatives(r, allDescendents=True, type="joint", fullPath=True) or []):
            out[j.split("|")[-1]] = [round(v, 5) for v in cmds.xform(j, q=True, ws=True, t=True)]
    return out


FINGER_SDK_DEPTH = 16        # 손가락 FK 컨트롤에서 위로 올라가며 SDK를 찾는 최대 단계


def _expr_of(plug, depth=0):
    """회전 채널에 들어오는 값을 식 트리로(도 단위) — {"attr": [노드, 속성]} · {"const": v} ·
    {"op": "mul"|"div"|"add"|"sub", "a": …, "b": …} · {"unknown": 노드 종류}.
    multiplyDivide · unitConversion(도↔라디안은 건너뜀) · plusMinusAverage(1·2개 입력)만 풉니다."""
    import math
    import maya.cmds as cmds
    if depth > 12:
        return {"unknown": "depth"}
    src = cmds.listConnections(plug, s=True, d=False, plugs=True, skipConversionNodes=False) or []
    if not src:
        try:
            v = cmds.getAttr(plug)
        except Exception:  # noqa: BLE001
            return {"unknown": "value"}
        if isinstance(v, (list, tuple)):
            v = v[0][0] if v and isinstance(v[0], tuple) else v[0]
        return {"const": round(float(v), 9)}
    sp = src[0]
    node, attr = sp.split(".", 1)
    t = cmds.nodeType(node)
    if t == "unitConversion":
        f = float(cmds.getAttr(node + ".conversionFactor"))
        inner = _expr_of(node + ".input", depth + 1)
        if abs(f - math.pi / 180.0) < 1e-5 or abs(f - 1.0) < 1e-9:
            return inner
        return {"op": "mul", "a": inner, "b": {"const": f / (math.pi / 180.0)}}
    if t == "multiplyDivide":
        comp = attr[-1] if attr[-1] in "XYZ" else "X"
        op = int(cmds.getAttr(node + ".operation"))
        a = _expr_of("%s.input1%s" % (node, comp), depth + 1)
        if op == 0:
            return a
        b = _expr_of("%s.input2%s" % (node, comp), depth + 1)
        if op == 1:
            return {"op": "mul", "a": a, "b": b}
        if op == 2:
            return {"op": "div", "a": a, "b": b}
        return {"unknown": "multiplyDivide.pow"}
    if t == "plusMinusAverage":
        comp = attr[-1] if attr[-1] in "xyzXYZ" and attr.startswith("output3D") else ""
        op = int(cmds.getAttr(node + ".operation"))
        idx = cmds.getAttr(node + (".input3D" if comp else ".input1D"), multiIndices=True) or []
        if len(idx) == 0 or len(idx) > 2 or op not in (1, 2):
            return {"unknown": "plusMinusAverage"}
        ins = [_expr_of("%s.input3D[%d].input3D%s" % (node, i, comp.lower()) if comp else "%s.input1D[%d]" % (node, i),
                        depth + 1) for i in idx]
        if len(ins) == 1:
            return ins[0]
        return {"op": "add" if op == 1 else "sub", "a": ins[0], "b": ins[1]}
    if cmds.objectType(node, isAType="constraint"):
        return {"unknown": "constraint"}               # 따라가기(컨스트레인트) — 채널이 아님
    if cmds.objectType(node, isAType="transform"):
        return {"attr": [node, attr]}
    return {"unknown": t}


def _finger_sdk(parts):
    """손가락 SDK 회전 — {"finger_l": {ctrl: [{name, pivot, axes, order, channels: {"X": 식, …}}, …]}}."""
    out = {}
    for p in parts:
        if p.get("kind") != "finger":
            continue
        per = _sdk_chains([c for f in (p.get("fingers") or {}).values() for c in f.get("fk", [])])
        if per:
            out[p["id"]] = per
    return out


def _addbone_sdk(addbone):
    """에드본 SDK 회전 — {"dress": {ctrl: [SDK 항목, …]}} (손가락 SDK와 같은 형식, Set 컨트롤 채널 → 사슬 오프셋 회전)."""
    out = {}
    for g in addbone or []:
        per = _sdk_chains([c for ch in g.get("chains", []) for c in ch.get("fk", [])])
        if per:
            out[g["group"]] = per
    return out


def _sdk_chains(ctrls):
    """FK 컨트롤마다 위로 올라가며(다른 *_CTRL·컨스트레인트를 만나면 멈춤) 회전 입력이 있는 노드를 부모 먼저 기록합니다.
    axes = 처음 월드 행렬의 X·Y·Z 축(Maya 월드), order = rotateOrder(0 xyz … 5 zyx). → {ctrl: [항목, …]}"""
    import maya.cmds as cmds
    per = {}
    for ctrl in ctrls:
        if not cmds.objExists(ctrl):
            continue
        chain, n = [], (cmds.listRelatives(ctrl, parent=True) or [None])[0]
        for _ in range(FINGER_SDK_DEPTH):
            if not n or n.endswith("_CTRL"):
                break
            ch, constrained = {}, False
            for ax in "XYZ":
                srcs = cmds.listConnections("%s.rotate%s" % (n, ax), s=True, d=False,
                                            skipConversionNodes=False) or []
                if not srcs:
                    continue
                e = _expr_of("%s.rotate%s" % (n, ax))
                if e.get("unknown") == "constraint":
                    constrained = True             # 손 따라가기 오프셋(offset_local 등) — SDK 아님
                    continue
                ch[ax] = e
            if constrained:
                break                              # 그 위는 따라가기 영역 — 더 올라가지 않음
            if ch:
                wm = cmds.xform(n, q=True, ws=True, matrix=True)
                chain.insert(0, {"name": n,
                                 "pivot": [round(c, 6) for c in cmds.xform(n, q=True, ws=True, rotatePivot=True)],
                                 "axes": [[round(c, 6) for c in wm[i * 4:i * 4 + 3]] for i in range(3)],
                                 "order": int(cmds.getAttr(n + ".rotateOrder")),
                                 "rest": [round(c, 6) for c in cmds.getAttr(n + ".rotate")[0]],
                                 "channels": ch})
            n = (cmds.listRelatives(n, parent=True) or [None])[0]
        if chain:
            per[ctrl] = chain
    return per


def _expr_unknowns(channels):
    out = []

    def walk(e):
        if "unknown" in e:
            out.append(e["unknown"])
        for k in ("a", "b"):
            if k in e:
                walk(e[k])
    for e in channels.values():
        walk(e)
    return out


REVERSE_FOOT_ATTRS = ("Toe_Heel_Roll", "Ball_Roll", "Bank_Roll", "Toe_Swivel", "Ball_Swivel", "Heel_Swivel")
REVERSE_FOOT_PROBE = 20.0     # 채널을 잠깐 바꿔 볼 값(도)


def _rf_axis_angle(w0, w1):
    """Maya 월드 행렬 두 개(16개, 행 = 축) 사이 회전 → (단위 축, 각도 도). 회전이 없으면 (None, 0)."""
    import math
    a0 = [w0[0:3], w0[4:7], w0[8:11]]
    a1 = [w1[0:3], w1[4:7], w1[8:11]]
    nz = lambda r: [c / (math.sqrt(sum(x * x for x in r)) or 1.0) for c in r]   # noqa: E731
    a0 = [nz(r) for r in a0]
    a1 = [nz(r) for r in a1]
    # 열 벡터 회전 R = A1^T · A0
    R = [[sum(a1[k][i] * a0[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    tr = R[0][0] + R[1][1] + R[2][2]
    ang = math.acos(max(-1.0, min(1.0, (tr - 1.0) / 2.0)))
    if ang < 1e-6:
        return None, 0.0
    ax = [R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]]
    n = math.sqrt(sum(c * c for c in ax))
    if n < 1e-9:
        return None, 0.0
    return [c / n for c in ax], math.degrees(ang)


def _reverse_foot(parts):
    """리버스풋 피벗 사슬 — {"leg_l": {"ctrl", "chain": [{name, pivot, drivers: [{attr, when, gain, axis}]}],
    "ball_upto": n}}. 발 IK 컨트롤의 리버스풋 채널을 잠깐 ±값으로 바꿔 보고(끝나면 되돌림) 어느 피벗이
    어느 축으로 얼마나 도는지 기록합니다. 노드 이름에 기대지 않습니다.
      chain    : 컨트롤 → 다리 IK 핸들의 부모까지(부모 먼저), 채널이 돌리는 피벗만
      ball_upto: chain 앞에서 몇 개가 발볼(발가락 IK 핸들의 부모)의 조상·자신인지 — 발볼 뼈 방향은 여기까지만 따름"""
    import math
    import maya.cmds as cmds

    def pos(n):
        return cmds.xform(n, q=True, ws=True, rotatePivot=True)

    def dist(a, b):
        return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

    out = {}
    for p in parts:
        if p.get("kind") != "leg":
            continue
        r = p.get("roles", {})
        ctrl = (r.get("ik") or [None])[0]
        if not ctrl or not cmds.objExists(ctrl):
            continue
        attrs = [a for a in REVERSE_FOOT_ATTRS if cmds.attributeQuery(a, node=ctrl, exists=True)]
        handles = cmds.listRelatives(ctrl, allDescendents=True, type="ikHandle", fullPath=True) or []
        if not attrs or not handles:
            continue
        fk = [n for n in r.get("fk", []) if cmds.objExists(n)]
        end_bone = _find_bone(fk[-1]) if fk else None
        toe = [n for n in r.get("toe", []) if cmds.objExists(n)]
        ball_bone = _find_bone(toe[0]) if toe else None
        if not end_bone or not cmds.objExists(end_bone):
            continue
        ankle = pos(end_bone)
        eff_h = min(handles, key=lambda h: dist(pos(h), ankle))                 # 다리 IK 핸들 = 발목 자리
        ball_h = None
        if ball_bone and cmds.objExists(ball_bone):
            bp = pos(ball_bone)
            cands = []
            for h in handles:
                try:
                    sj = cmds.ikHandle(h, q=True, startJoint=True)
                    cands.append((dist(pos(sj), bp), h))
                except Exception:  # noqa: BLE001
                    pass
            if cands:
                d0, ball_h = min(cands)
                if d0 > 0.5:
                    ball_h = None
        path, n = [], cmds.listRelatives(eff_h, parent=True, fullPath=True)[0]
        ctrl_full = cmds.ls(ctrl, long=True)[0]
        while n and n != ctrl_full:
            path.insert(0, n)
            n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
        if n != ctrl_full:
            continue
        ball_par = cmds.listRelatives(ball_h, parent=True, fullPath=True)[0] if ball_h else None
        rest = {a: cmds.getAttr("%s.%s" % (ctrl, a)) for a in attrs}
        rot0 = {x: cmds.getAttr(x + ".rotate")[0] for x in path}
        wm0 = {x: cmds.xform(x, q=True, ws=True, matrix=True) for x in path}
        drivers = {x: [] for x in path}
        try:
            for a in attrs:
                plug = "%s.%s" % (ctrl, a)
                lo = cmds.attributeQuery(a, node=ctrl, minimum=True)[0] if cmds.attributeQuery(a, node=ctrl, minExists=True) else None
                hi = cmds.attributeQuery(a, node=ctrl, maximum=True)[0] if cmds.attributeQuery(a, node=ctrl, maxExists=True) else None
                for sign, when in ((1.0, "pos"), (-1.0, "neg")):
                    v = sign * REVERSE_FOOT_PROBE
                    if (lo is not None and v < lo) or (hi is not None and v > hi):
                        continue
                    cmds.setAttr(plug, v)
                    moved = []
                    for x in path:
                        r1 = cmds.getAttr(x + ".rotate")[0]
                        if any(abs(c1 - c0) > 1e-4 for c1, c0 in zip(r1, rot0[x])):
                            ax, ang = _rf_axis_angle(wm0[x], cmds.xform(x, q=True, ws=True, matrix=True))
                            if ax:
                                g = ang / v                    # 축·비율 부호 정규화: 비율이 양수가 되게(같은 회전)
                                if g < 0:
                                    ax, g = [-c for c in ax], -g
                                moved.append((x, ax, g))
                    cmds.setAttr(plug, rest[a])
                    # 부모가 돌면 자식 월드도 돌므로, 로컬 회전이 바뀐 노드만(위에서 이미 걸러냄) — 그중 가장 위
                    for x, ax, g in moved:
                        drivers[x].append({"attr": a, "when": when, "gain": round(g, 6),
                                           "axis": [round(c, 6) for c in ax]})
        finally:
            for a, v in rest.items():
                cmds.setAttr("%s.%s" % (ctrl, a), v)
        # 같은 채널이 +·− 모두 같은 축·비율이면 "all"로 합침
        for x, ds in drivers.items():
            merged = []
            for d in ds:
                twin = next((m for m in merged if m["attr"] == d["attr"] and m["when"] != d["when"] and m["when"] != "all"
                             and abs(m["gain"] - d["gain"]) < 1e-3 and sum(a * b for a, b in zip(m["axis"], d["axis"])) > 0.999), None)
                if twin:
                    twin["when"] = "all"
                else:
                    merged.append(d)
            drivers[x] = merged
        chain = [{"name": x.split("|")[-1], "pivot": [round(c, 6) for c in pos(x)], "drivers": drivers[x]}
                 for x in path if drivers[x]]
        upto = 0
        if ball_par and ball_par in path:
            anc = path[:path.index(ball_par) + 1]
            upto = sum(1 for x in anc if drivers[x])
        out[p["id"]] = {"ctrl": ctrl, "chain": chain, "ball_upto": upto if ball_par else None,
                        "effector_parent": path[-1].split("|")[-1],
                        "ball_parent": ball_par.split("|")[-1] if ball_par else None}
    return out


TWIST_RATIO_NODES = {"leg": "Leg_forLockKnee_loc_ratio"}


def _twist_ratios():
    """FK Auto_Rotate 롤을 비틀림 뼈(와 종아리)에 나눠 주는 비율 — {"leg": {"thigh_twist_01_l": 0.5, ...}}.
    Maya 리그 노드의 twist_ratio_{뼈} 속성 실제 값(사용자가 바꿨으면 그 값)."""
    import maya.cmds as cmds
    out = {}
    for kind, node in TWIST_RATIO_NODES.items():
        if not cmds.objExists(node):
            continue
        vals = {}
        for a in cmds.listAttr(node, userDefined=True) or []:
            if a.startswith("twist_ratio_"):
                try:
                    vals[a[len("twist_ratio_"):]] = round(float(cmds.getAttr("%s.%s" % (node, a))), 6)
                except Exception:  # noqa: BLE001
                    pass
        if vals:
            out[kind] = vals
    return out


def collect_rig_data():
    """씬의 RISO 리그 → 언리얼 빌더가 읽는 리그 데이터(dict)."""
    import maya.cmds as cmds
    _LANG[0] = _rig_language()
    attrs = _read_manifest()
    globals_, global_attrs, parts, addbone, names = parse_manifest(attrs)
    names = [n for n in names if cmds.objExists(n)]
    ctrl_set = set(names)
    for p in parts:                       # 스위치의 현재 값(언리얼 초기값으로 씀)
        sw = p.get("switch")
        if sw and cmds.objExists("%s.%s" % (sw["ctrl"], sw["attr"])):
            sw["value"] = float(cmds.getAttr("%s.%s" % (sw["ctrl"], sw["attr"])))

    controls, bones = {}, []
    q = _MayaQuery()
    for n in names:
        bone = _find_bone(n)
        if bone and bone not in bones:
            bones.append(bone)
        size, center, normal, extent = _shape_bbox(n)
        controls[n] = {
            "bone": bone,
            "parent": _parent_ctrl(n, ctrl_set),
            "maya_matrix": [round(v, 6) for v in cmds.xform(n, q=True, ws=True, m=True)],
            # 위치를 CV에 얼려 넣은 컨트롤은 행렬이 원점이라, 모양의 월드 중심과 피벗도 함께 남깁니다.
            "maya_center": center,
            "maya_pivot": [round(v, 6) for v in cmds.xform(n, q=True, ws=True, rotatePivot=True)],
            # 납작한 커브(원·사각형·별)가 놓인 면의 수직축(Maya 월드). 얇은 축이 없으면 null
            "maya_shape_normal": normal,
            # 모양의 월드 바운딩 박스 변 길이(Maya 월드 X·Y·Z) — 박스 모양을 Maya처럼 놓을 때 씀
            "maya_extent": extent,
            # 커브 CV 월드 위치 — 언리얼에서 박스 모양을 컨트롤 축 기준으로 마야 크기 그대로 잼
            "maya_cvs": _shape_cvs(n),
            "size": size,
            "color": _shape_color(n),
            # 사용자 속성(Stretch, Follow, Leg_FK_visibility 등) — 언리얼에서 이 컨트롤의 채널로 만듭니다
            "user_attrs": _user_attrs(n),
            # 이 컨트롤(과 위 그룹)의 표시 조건 — 언리얼에서 SetControlVisibility로 옮깁니다. 모두 참이어야 보임
            "vis_drivers": _vis_drivers(n, q),
        }
        sd = trace_space_driver(n, q, lambda x: x in ctrl_set)   # 오프셋 그룹을 잡은 공간 부모(예: thigh IK → pelvis)
        if sd:
            controls[n]["space_driver"] = sd
        for a in controls[n]["user_attrs"]:          # enum 속성마다 Follow(공간 전환) 연결을 찾음
            if a["type"] != "enum":
                continue
            fl = trace_follow(n, a["name"], q)
            if fl:
                controls[n].setdefault("follow", []).append(fl)

    data = {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "riso_version": attrs.get(PREFIX + "version", ""),
        "skeleton_source": attrs.get(PREFIX + "skeleton_source", ""),
        "hierarchy": attrs.get(PREFIX + "hierarchy", ""),
        "maya": {
            "up_axis": cmds.upAxis(q=True, axis=True).upper(),
            "unit": cmds.currentUnit(q=True, linear=True),
            "rig_up_axis": attrs.get(PREFIX + "up_axis", ""),
        },
        "lang": _LANG[0],                 # 언리얼 빌더 로그·표시 문구 언어(RISO 플러그인 언어)
        "globals": globals_,
        "global_attrs": global_attrs,
        "parts": parts,
        "addbone": addbone,
        # FK Auto_Rotate 롤 분배 비율(비틀림 뼈·종아리) — 언리얼에서 발 롤을 같은 비율로 나눔
        "twist_ratios": _twist_ratios(),
        # 리버스풋 피벗 사슬(발 IK 채널 → 피벗 회전) — 언리얼 IK 목표를 같은 순서로 돌림
        "reverse_foot": _reverse_foot(parts),
        # 손가락 SDK(Finger 컨트롤 채널 → 마디 위 SDK 회전 식) — 언리얼에서 손가락 FK 오프셋에 같은 회전을 넣음
        "finger_sdk": _finger_sdk(parts),
        # 에드본 SDK(dress·hair 등 Set 컨트롤 채널 → 사슬 위 SDK 회전 식) — 손가락 SDK와 같은 방식
        "addbone_sdk": _addbone_sdk(addbone),
        "controls": controls,
        "joints": _skin_joints(bones),
    }
    return data


def _report(data, path):
    """내보낸 결과를 스크립트 에디터에 남깁니다."""
    controls, addbone = data["controls"], data["addbone"]
    n_attrs = sum(len(c["user_attrs"]) for c in controls.values())
    n_vis = sum(1 for c in controls.values() if c["vis_drivers"])
    unknown = sorted({d["plug"] for c in controls.values() for d in c["vis_drivers"] if d["type"] == "unknown"})
    print(_t("saved") % (path, len(controls), len(data["joints"]), n_attrs, n_vis))
    for pid, fs in data["finger_sdk"].items():
        unk = sorted({str(e) for c in fs.values() for sd in c for e in _expr_unknowns(sd["channels"])})
        print(_t("finger_sdk") % (pid, len(fs), sum(len(c) for c in fs.values()),
              _t("unresolved") + ", ".join(unk) if unk else ""))
    for grp, fs in data["addbone_sdk"].items():
        unk = sorted({str(e) for c in fs.values() for sd in c for e in _expr_unknowns(sd["channels"])})
        print(_t("addbone_sdk") % (grp, len(fs), sum(len(c) for c in fs.values()),
              _t("unresolved") + ", ".join(unk) if unk else ""))
    if not data["addbone_sdk"] and addbone:
        print(_t("addbone_none"))
    for pid, rf in data["reverse_foot"].items():
        print(_t("rfoot") % (pid, len(rf["chain"]), ", ".join(
            "%s(%s)" % (c["name"], "·".join("%s%s" % (d["attr"], {"pos": "+", "neg": "−", "all": ""}[d["when"]])
                                         for d in c["drivers"])) for c in rf["chain"])))
    for kind, vals in data["twist_ratios"].items():
        print(_t("twist") % (kind, ", ".join("%s %.3g" % kv for kv in sorted(vals.items()))))
    if unknown:
        print(_t("vis_unknown") % (len(unknown), ", ".join(unknown[:8])))
    sds = ["%s ← %s" % (n, c["space_driver"]["node"]) for n, c in controls.items()
           if c.get("space_driver", {}).get("control")]
    if sds:
        print(_t("space") % (len(sds), ", ".join(sds[:12]), " …" if len(sds) > 12 else ""))
    n_cv = sum(1 for c in controls.values() if c.get("maya_cvs"))
    print(_t("cv") % n_cv)
    print(_t("lang") % data["lang"])
    for n, c in controls.items():
        for fl in c.get("follow", []):
            print("[RISO] Follow: %s.%s → %s" % (n, fl["attr"], ", ".join(
                "%d %s%s" % (t["index"], t["driver"] or "World", _t("ikfk_link") if t["dynamic"] else "")
                for t in fl["targets"])))


# ── 저장 ──────────────────────────────────────────────────────────────
PY_SUFFIX = "_RISO_ControlRig.py"
TEMPLATE = "riso_unreal_build.py"          # 이 파일 옆의 언리얼 빌더 원본
_RIG_DATA_LINE = re.compile(r"^RIG_DATA = None\b.*$", re.M)


def desktop_folder():
    """바탕화면 폴더. Windows는 시스템이 알려 주는 실제 바탕화면(OneDrive로 옮겨진 경우 포함)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and os.path.isdir(buf.value):
                return buf.value                     # 0x10 = CSIDL_DESKTOPDIRECTORY
        except Exception:  # noqa: BLE001
            pass
    home = os.path.expanduser("~")
    roots = [os.environ[k] for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(k)]
    for r in roots + [os.path.join(home, "OneDrive"), home]:
        for d in ("Desktop", "바탕 화면", "바탕화면"):
            p = os.path.join(r, d)
            if os.path.isdir(p):
                return p
    return home


def default_folder():
    return desktop_folder()


def scene_stem():
    """Maya 씬 파일 이름(확장자 없이). 저장하지 않은 씬이면 "untitled"."""
    try:
        import maya.cmds as cmds
        scene = cmds.file(q=True, sceneName=True)
    except Exception:  # noqa: BLE001
        scene = ""
    return os.path.splitext(os.path.basename(scene))[0] if scene else "untitled"


def default_file_name():
    return scene_stem() + PY_SUFFIX


def has_rig():
    """씬에 빌드한 RISO 리그(rig_GRP + 빌드 내역)가 있는지."""
    import maya.cmds as cmds
    return cmds.objExists(RIG_GROUP) and cmds.attributeQuery(PREFIX + "parts", node=RIG_GROUP, exists=True)


def build_script_text(data, template_text, scene="", riso_version=""):
    """빌더 원본의 'RIG_DATA = None' 한 줄을 리그 데이터로 바꾼 스크립트 글. 데이터는 JSON 글을 파이썬
    문자열로 담아 json.loads로 읽습니다(어떤 이름·숫자도 안전하게 그대로)."""
    if len(_RIG_DATA_LINE.findall(template_text)) != 1:
        raise RuntimeError(_t("no_template_line"))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    line = "RIG_DATA = json.loads(%r)  # Maya RISO 리그 데이터" % payload
    body = _RIG_DATA_LINE.sub(lambda m: line, template_text, count=1)
    head = "\n".join("# " + x for x in (
        _t("py_head") % (scene or "untitled"),
        _t("py_meta") % (riso_version or "-", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        _t("py_how")))
    lines = body.split("\n", 1)
    if lines[0].startswith("#") and "coding" in lines[0]:
        return lines[0] + "\n" + head + "\n" + (lines[1] if len(lines) > 1 else "")
    return "# -*- coding: utf-8 -*-\n" + head + "\n" + body


def _template_text():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), TEMPLATE)
    if not os.path.isfile(path):
        raise RuntimeError(_t("no_template") % path)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def export_control_rig_py(path=None):
    """언리얼 컨트롤릭 빌드 스크립트(.py) 하나로 저장 → 경로. path가 없으면 바탕화면/{씬 이름}_RISO_ControlRig.py"""
    if not path:
        path = os.path.join(default_folder(), default_file_name())
    if not path.lower().endswith(".py"):
        path += ".py"
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        raise RuntimeError(_t("no_folder") % folder)
    template = _template_text()                     # 데이터를 모으기 전에 원본부터 확인
    data = collect_rig_data()
    text = build_script_text(data, template, scene_stem(), data.get("riso_version", ""))
    compile(text, path, "exec")                     # 저장 전에 문법 확인
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    _report(data, path)
    print(_t("saved_py"))
    return path


def export_rig_json(path=None):
    """같은 리그 데이터를 JSON으로(개발·확인용) → 경로. path가 없으면 씬 파일 옆 {씬 이름}_RISO_rig.json"""
    import maya.cmds as cmds
    if not path:
        scene = cmds.file(q=True, sceneName=True)
        if not scene:
            raise RuntimeError(_t("no_scene"))
        path = os.path.splitext(scene)[0] + "_RISO_rig.json"
    data = collect_rig_data()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    _report(data, path)
    return path


if __name__ == "__main__":
    export_control_rig_py()
