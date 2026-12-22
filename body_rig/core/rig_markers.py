# -*- coding: utf-8 -*-
"""core/rig_markers.py — 일반화 표시(마커)를 최상위 널과 그 바로 밑 조인트에 함께 둔다.

· 표시: rigSource(일반화 프로파일), mixamoRig, rbUpAxis(업벡터), 그리고 축 고정값
  rbSpinePrimaryAxis / rbSpineSecondaryAxis, rbArmL…/rbArmR…/rbLegL…/rbLegR… (값 "+Y" 등).
· 저장 위치: ①이 만든 최상위 널(root·GlobalScale_bone — rbUpAxis 표시)과 그 밑 맨 위 조인트(Pelvis·root).
  한쪽을 지워도(널을 지우고 FBX로 내보냈다 받기 등) 다른 쪽이 남아, 다음 ①이 양쪽을 다시 맞춘다.
· 축 고정값은 정규화(③)가 같은 규칙으로 뼈를 만드는 플랫폼의 기준값(NORMALIZED_AXIS_KEYS)이다.
  거의 수직인 스파인·허벅지는 자동 감지의 보조축이 기울기에 따라 뒤집히므로 저장해 둔 값을 쓴다.
"""

import maya.cmds as cmds

RIG_SOURCE_ATTR = "rigSource"
MIXAMO_ATTR = "mixamoRig"
UP_AXIS_ATTR = "rbUpAxis"

# 정규화 리그의 축 조합(Custom은 chisa, 트위스트 컨트롤 정렬 포함 기준) — 빌드 로그 기준
NORMALIZED_AXIS_KEYS = {
    "custom": {
        ("spine", None): ("+Y", "-Z"),
        ("arm", "L"): ("+X", "+Y"), ("arm", "R"): ("+X", "-Y"),
        ("leg", "L"): ("+X", "-Y"), ("leg", "R"): ("+X", "-Y"),
    },
    "tripo": {
        ("spine", None): ("+Y", "-Z"),
        ("arm", "L"): ("+X", "+Y"), ("arm", "R"): ("+X", "-Y"),
        ("leg", "L"): ("+X", "+Y"), ("leg", "R"): ("+X", "-Y"),
    },
    # 게임 에셋 — ③이 Custom과 같은 오리엔트 규칙
    "game": {
        ("spine", None): ("+Y", "-Z"),
        ("arm", "L"): ("+X", "+Y"), ("arm", "R"): ("+X", "-Y"),
        ("leg", "L"): ("+X", "-Y"), ("leg", "R"): ("+X", "-Y"),
    },
    # Mixamo 스파인 (+Y, +Z)는 Mixamo 전용 스파인 회전 테이블이 이어서 적용된다.
    "mixamo": {
        ("spine", None): ("+Y", "+Z"),
        ("arm", "L"): ("+X", "+Y"), ("arm", "R"): ("+X", "-Y"),
        ("leg", "L"): ("+X", "+Y"), ("leg", "R"): ("+X", "-Y"),
    },
}

# (부위, 사이드) → (primary 속성, secondary 속성). Attribute Editor에는 "Rb Spine Primary Axis"처럼 보인다.
AXIS_ATTRS = {
    ("spine", None): ("rbSpinePrimaryAxis", "rbSpineSecondaryAxis"),
    ("arm", "L"): ("rbArmLPrimaryAxis", "rbArmLSecondaryAxis"),
    ("arm", "R"): ("rbArmRPrimaryAxis", "rbArmRSecondaryAxis"),
    ("leg", "L"): ("rbLegLPrimaryAxis", "rbLegLSecondaryAxis"),
    ("leg", "R"): ("rbLegRPrimaryAxis", "rbLegRSecondaryAxis"),
}

_STRING_ATTRS = [RIG_SOURCE_ATTR] + [a for pair in AXIS_ATTRS.values() for a in pair]
_VALID_AXES = {s + a for s in "+-" for a in "XYZ"}


# ── 순수 도우미(시험용) ────────────────────────────────────────────
def axis_values(profile_id):
    """프로파일 → {속성 이름: 값}. 표에 없는 프로파일이면 빈 dict."""
    out = {}
    for key, (pa, sa) in AXIS_ATTRS.items():
        v = NORMALIZED_AXIS_KEYS.get(profile_id or "", {}).get(key)
        if v:
            out[pa], out[sa] = v
    return out


def axis_key_from_values(values, part, side=None):
    """저장된 값 dict → (primary, secondary). 둘 다 올바른 값일 때만, 아니면 None."""
    pa, sa = AXIS_ATTRS.get((part, side.upper() if side else None), (None, None))
    if not pa:
        return None
    p, s = values.get(pa), values.get(sa)
    if p in _VALID_AXES and s in _VALID_AXES and p[1] != s[1]:
        return (p, s)
    return None


# ── 장면 ────────────────────────────────────────────────────────────
def _short(n):
    return n.split("|")[-1]


def _has(node, attr):
    try:
        return bool(cmds.attributeQuery(attr, node=node, exists=True))
    except Exception:  # noqa: BLE001
        return False


def _get(node, attr):
    try:
        return cmds.getAttr("{}.{}".format(node, attr)) if _has(node, attr) else None
    except Exception:  # noqa: BLE001
        return None


def _set_str(node, attr, value):
    if not _has(node, attr):
        cmds.addAttr(node, longName=attr, dataType="string")
    cmds.setAttr("{}.{}".format(node, attr), value or "", type="string")


def _set_bool(node, attr, value):
    if not _has(node, attr):
        cmds.addAttr(node, longName=attr, attributeType="bool")
    cmds.setAttr("{}.{}".format(node, attr), bool(value))


def is_plugin_top_null(node):
    """①이 만든 최상위 널 — 조인트가 아니고 rbUpAxis 표시가 있다."""
    try:
        return cmds.nodeType(node) != "joint" and _has(node, UP_AXIS_ATTR)
    except Exception:  # noqa: BLE001
        return False


def pair_of(node):
    """node → (최상위 널 또는 None, 그 밑 맨 위 조인트 또는 None).
    널이면 자식 조인트가 하나일 때 그것, 조인트면 부모가 플러그인 널일 때 그 부모."""
    if not node or not cmds.objExists(node):
        return None, None
    longs = cmds.ls(node, long=True) or [node]
    node = longs[0]
    if is_plugin_top_null(node):
        kids = cmds.listRelatives(node, children=True, type="joint", fullPath=True) or []
        return node, (kids[0] if len(kids) == 1 else None)
    if cmds.nodeType(node) == "joint":
        par = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
        return (par if par and is_plugin_top_null(par) else None), node
    return None, None


def read(node):
    """널·조인트 양쪽에서 표시를 모은다(널 값이 먼저). → {속성: 값}"""
    null, joint = pair_of(node)
    out = {}
    for n in (joint, null):            # 널이 나중 → 덮어써서 우선
        if not n:
            continue
        for a in _STRING_ATTRS + [MIXAMO_ATTR, UP_AXIS_ATTR]:
            v = _get(n, a)
            if v not in (None, ""):
                out[a] = v
    return out


def write(node, profile_id=None, mixamo=None, log=None):
    """node(널 또는 조인트)와 그 짝에 rigSource·축 고정값(·mixamoRig)을 쓴다. 쓴 노드 목록."""
    null, joint = pair_of(node)
    targets = [n for n in (null, joint) if n]
    vals = axis_values(profile_id) if profile_id else {}
    for n in targets:
        try:
            if profile_id:
                _set_str(n, RIG_SOURCE_ATTR, profile_id)
            for a, v in vals.items():
                _set_str(n, a, v)
            if mixamo:
                _set_bool(n, MIXAMO_ATTR, True)
        except Exception as e:  # noqa: BLE001
            if log:
                log("{}: {}".format(_short(n), e))
    return targets


def sync(node, log=None):
    """① 뒤 — 널과 조인트의 표시를 서로 맞춘다. 한쪽에만 있는 rigSource·축 값·mixamoRig는 다른 쪽으로,
    축 값이 아예 없으면 rigSource 표에서, rbUpAxis는 널(지금 ①의 선택) → 조인트로. 바뀐 속성 이름 목록."""
    null, joint = pair_of(node)
    if not (null and joint):
        return []
    changed = []
    for a in _STRING_ATTRS:
        vn, vj = _get(null, a), _get(joint, a)
        try:
            if vn and not vj:
                _set_str(joint, a, vn); changed.append(a)
            elif vj and not vn:
                _set_str(null, a, vj); changed.append(a)
        except Exception as e:  # noqa: BLE001
            if log:
                log("{}: {}".format(a, e))
    # 이 표시가 생기기 전에 일반화한 리그 — rigSource만 있으면 축 고정값을 표에서 채운다
    src = _get(null, RIG_SOURCE_ATTR) or _get(joint, RIG_SOURCE_ATTR)
    for a, v in axis_values(src).items():
        for n in (null, joint):
            if not _get(n, a):
                try:
                    _set_str(n, a, v); changed.append(a)
                except Exception:  # noqa: BLE001
                    pass
    if _get(null, MIXAMO_ATTR) or _get(joint, MIXAMO_ATTR):
        for n in (null, joint):
            if not _get(n, MIXAMO_ATTR):
                try:
                    _set_bool(n, MIXAMO_ATTR, True); changed.append(MIXAMO_ATTR)
                except Exception:  # noqa: BLE001
                    pass
    up = _get(null, UP_AXIS_ATTR)
    if up and _get(joint, UP_AXIS_ATTR) != up:
        try:
            _set_str(joint, UP_AXIS_ATTR, up); changed.append(UP_AXIS_ATTR)
        except Exception:  # noqa: BLE001
            pass
    return changed


def stored_axis_key(part, side=None):
    """장면에 저장된 축 고정값 → (primary, secondary) 또는 None. 여러 리그가 있으면 첫 값."""
    pa, sa = AXIS_ATTRS.get((part, side.upper() if side else None), (None, None))
    if not pa:
        return None
    for plug in cmds.ls("*." + pa, recursive=True) or []:
        node = plug.rsplit(".", 1)[0]
        k = axis_key_from_values({pa: _get(node, pa), sa: _get(node, sa)}, part, side)
        if k:
            return k
    return None
