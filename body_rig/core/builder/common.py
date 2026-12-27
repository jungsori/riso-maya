# -*- coding: utf-8 -*-
"""
core/builder/common.py — CtrlBuilder와 부위별 믹스인이 함께 쓰는 가져오기·도우미·상수.
(원래 ctrl_builder.py 맨 위에 있던 내용을 그대로 옮겼다.)
"""
from __future__ import annotations
from typing import List, Dict, Optional

import copy
import math
import re
import maya.cmds as cmds


def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(지연). core가 불러오는 순간 utils를 건드리지 않아
    순환 가져오기가 생기지 않고, 실패해도 한국어로 동작한다."""
    try:
        from ...utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text


from ...utils.rig_utils import ControlCurveFactory, NamingConvention


_SIDE_COLORS = {"L": 6, "R": 13, "C": 17}


# ── Addbone 그룹 이름 규칙(한 곳 — UI와 빌더가 같이 쓴다) ─────────────
# 예전엔 rig_builder_ui와 ctrl_builder에 같은 로직의 복사본이 따로 있었다.
# 한쪽만 고치면 화면 묶음과 빌드 묶음이 어긋날 수 있어서 여기로 모았다.
_ADDBONE_SIDE_SUFFIX_RE = re.compile(r"(?i)(?:[_.](l|r|m|c)|(left|right|middle|center))$")


_ADDBONE_SIDE_TAIL_RE = re.compile(
    r"[_.](?:l|r|L|R|left|right|Left|Right|mid|Mid|MID|M|m|C|c)$")


def addbone_effective_joints(joints) -> list:
    """애드본 체인에서 끝쪽의 웨이트 없는 뼈(end 등 — 자기 아래로 웨이트 있는 뼈가
    하나도 없는 뼈)를 뺀 목록(end까지 세면 가중치 칸이 한 칸씩
    밀려 tip이 허공에 걸렸다). 중간의 웨이트 없는 뼈는 사슬이 끊기지 않게 남긴다.
    UI와 빌더가 같은 기준을 쓴다."""
    js = list(joints or [])
    weighted = [j for j in js if joint_has_skin_weights(j)]
    if not weighted:
        return []
    if all(str(j).startswith("|") for j in js):
        return [j for j in js if j in weighted
                or any(w.startswith(j + "|") for w in weighted)]
    last = max(js.index(w) for w in weighted)
    return js[:last + 1]


def addbone_has_effect(joints) -> bool:
    """이 애드본 체인을 움직이면 메쉬가 따라오는지 — 체인의 뼈나 그 아래 어떤 뼈에든 웨이트가 있으면 True.
    펫 · 무기 묶음의 중심 뼈는 자기 웨이트가 없어도 아래 전체를 옮기는 컨트롤이 필요하다."""
    js = list(joints or [])
    if any(joint_has_skin_weights(j) for j in js):
        return True
    for j in js[:1]:                              # 체인은 위에서 아래로 이어지므로 첫 뼈의 자손이면 충분
        if not cmds.objExists(j):
            continue
        for d in cmds.listRelatives(j, allDescendents=True, type="joint", fullPath=True) or []:
            if joint_has_skin_weights(d):
                return True
    return False


ADDBONE_SOLO_SET = "Addbone_Set"    # 단독 체인 묶음의 'Set_CTRL 생성' 상태 키(UI와 빌더 공용)


def addbone_sub_key(name: str) -> str:
    """애드본 체인 이름 → 세부 키(번호 · 좌우 · 한 글자 순번을 뗀 것).
    hair_twintails_bangs_01_l → hair_twintails_bangs, hair_back_01_mid → hair_back,
    Hair_011_L → Hair, Chest001_L → Chest, HairL_a_00 · HairL_b_00 → HairL.
    UI와 빌더가 같은 규칙을 쓴다(Blender판과 같음)."""
    n = name
    for _ in range(5):
        m = _ADDBONE_SIDE_TAIL_RE.sub("", n)
        m = re.sub(r"_?\d+$", "", m)
        m = re.sub(r"_[a-z]$", "", m)
        if m == n:
            break
        n = m
    return n or name


def addbone_spatial_class(root_pos, head_pos) -> str:
    """번호뿐인 애드본(chisa Hair_001~)의 세부 그룹 — 체인 시작점이 머리에서
    옆으로 더 벗어나면 side, 아니면 앞(+Z)이면 front, 뒤면 back."""
    dx = root_pos[0] - head_pos[0]
    dz = root_pos[2] - head_pos[2]
    if abs(dx) > abs(dz):
        return "side"
    return "front" if dz > 0 else "back"


# 스킨별 "웨이트 있는 영향" 캐시(chisa 빌드가 10초 → 2분). 이
# 질의는 메쉬의 모든 정점 웨이트를 훑어서 무거운데, 유효 뼈 판정이 애드본 뼈마다
# 불러 수천 번 반복됐다. 스킨마다 한 번만 묻고, 빌드 시작·UI 다시 그리기 때 비운다.
_SKIN_WI_CACHE: dict = {}


def clear_skin_weight_cache() -> None:
    _SKIN_WI_CACHE.clear()


def joint_has_skin_weights(joint: str) -> bool:
    """이 뼈가 어떤 스킨이든 0이 아닌 웨이트를 가진 영향인지(아래팔 롤처럼 웨이트가 있을 때만 의미 있는 구조를 만들 때 판정용)."""
    if not cmds.objExists(joint):
        return False
    short = joint.split("|")[-1]
    for p in cmds.listConnections(f"{joint}.worldMatrix[0]", source=False,
                                  destination=True, plugs=True) or []:
        sc = p.split(".")[0]
        if ".matrix[" not in p or cmds.nodeType(sc) != "skinCluster":
            continue
        if sc not in _SKIN_WI_CACHE:
            _SKIN_WI_CACHE[sc] = {w.split("|")[-1] for w in
                                  (cmds.skinCluster(sc, q=True, weightedInfluence=True) or [])}
        if short in _SKIN_WI_CACHE[sc]:
            return True
    return False


def addbone_raw_group_base(comp_name: str) -> str:
    """Addbone 컴포넌트 이름에서 그룹 기준 이름을 뽑는다(사이드 접미사를 먼저
    떼고 끝 숫자를 뗀다). "hair_01_l" → "hair", "skirt_front_01_l" →
    "skirt_front". 숫자가 없으면 원본 그대로(단독)."""
    _no_side = _ADDBONE_SIDE_SUFFIX_RE.sub("", comp_name)
    _base = re.sub(r"_?\d+$", "", _no_side)
    return _base if _base else comp_name


_ADDBONE_POS_CODE_TAIL_RE = re.compile(r"^(.*[a-z])[FBUDMLRC]{1,2}$")


def addbone_merge_word(first: str) -> str:
    """'그룹 묶기'가 비교하는 첫 단어 — 끝에 붙은 숫자를 뗀다(Skirt0 → Skirt). 숫자뿐이면 그대로.
    그룹 이름(addbone_raw_group_base)은 끝 _숫자 하나만 떼서 Skirt0_1 → Skirt0이 되고, 첫 단어가
    Skirt0~Skirt3으로 갈려 묶기 후보가 되지 못했다(1개짜리 그룹 4개).
    소문자 뒤에 대문자로 붙은 위치 · 순번 코드 1~2글자도 뗀다(HairL · HairFM · SkirtBL · HairB → Hair/Skirt —
    게임 에셋). 묶기를 끄면 원래 이름대로 나뉜다. Blender판과 같은 규칙."""
    w = re.sub(r"\d+$", "", first or "")
    w = w if w else (first or "")
    m = _ADDBONE_POS_CODE_TAIL_RE.match(w)
    return m.group(1) if m else w


def addbone_group_key(comp_name: str, merge_prefixes=()) -> str:
    """최종 그룹 이름. UI의 "그룹 묶기"로 켠 첫 단어(merge_prefixes)에 해당하면
    그 첫 단어로 묶는다 — skirt_back/front/side → skirt, Skirt0~3 → Skirt."""
    base = addbone_raw_group_base(comp_name)
    if merge_prefixes:
        first = addbone_merge_word(base.split("_")[0])
        if first and first in merge_prefixes:
            return first
    return base


def addbone_merge_candidates(comp_names) -> Dict[str, List[str]]:
    """묶을 수 있는 첫 단어 → 그 밑의 기존 그룹 이름들. 첫 단어가 같은 그룹이
    2개 이상일 때만 후보가 된다(breast처럼 하위 그룹이 없으면 제외)."""
    by_first: Dict[str, set] = {}
    for n in comp_names:
        b = addbone_raw_group_base(n)
        by_first.setdefault(addbone_merge_word(b.split("_")[0]), set()).add(b)
    return {k: sorted(v) for k, v in sorted(by_first.items()) if len(v) >= 2}


def _ang_near(v: float, target: float, tol: float = 15.0) -> bool:
    """각도 v가 target에 tol(도) 이내로 가까운지 판정한다.
    -180/180 경계를 넘나드는 wraparound까지 정확히 처리한다
    (예: v=179, target=-180 -> 실제 거리 1도로 정확히 '가깝다'고 판정).
    뼈 방향 배치 + 사용자 지정 회전 오프셋 테이블(_BONE_DIR_CUSTOM_
    ROT_TABLE)의 조건 판정에 쓰인다."""
    d = abs((v - target + 180.0) % 360.0 - 180.0)
    return d <= tol


# 믹스인 파일들이 'from .common import *'로 밑줄(_) 이름까지 그대로 쓰도록 전부 내보낸다
__all__ = [_n for _n in dir() if not _n.startswith('__')]


# ---------------------------------------------------------------- 경첩 오프셋(팔꿈치·무릎 FK)
HINGE_MIN_BEND = 3.0      # 바인드 때 이 각도(도) 이상 굽은 팔다리만
HINGE_MAX_OFFSET = 45.0   # 오프셋이 이보다 크면(모델링 잡음·축 판정 실패) 적용하지 않음


def _hv(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _hdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _hcross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _hunit(a):
    n = math.sqrt(_hdot(a, a))
    return [x / n for x in a] if n > 1e-12 else None


def hinge_offset_deg(p0, p1, p2, hinge, min_bend=HINGE_MIN_BEND, max_offset=HINGE_MAX_OFFSET):
    """바인드 자세의 위·가운데·끝 위치와 가운데 뼈의 경첩 축(월드) → 경첩을 실제 굽는 면 법선에 맞추려면
    가운데 뼈 축(가운데→끝) 둘레로 돌릴 각도(도, 오른손 방향). 굽힘이 작거나 오프셋이 너무 크면 None.

    A포즈에 아래팔이 굽은 채 바인드된 모델(CosmoBunny)은 오리엔트 규칙의 경첩(Y)이 굽는 면에서
    15.5° 기울어, FK 팔꿈치가 IK(PV 평면)와 다른 면으로 굽었다. 조인트는 그대로 두고 FK 가운데
    컨트롤의 오프셋 그룹만 이 각도만큼 돌려, 열린 경첩 채널이 굽는 면 법선이 되게 한다."""
    u, f = _hv(p1, p0), _hv(p2, p1)
    fu, uu = _hunit(f), _hunit(u)
    h = _hunit(hinge)
    if fu is None or uu is None or h is None:
        return None
    n = _hcross(u, f)
    sn = math.sqrt(_hdot(n, n))
    bend = math.degrees(math.atan2(sn, _hdot(u, f)))
    if bend < min_bend or sn < 1e-12:
        return None
    n = [x / sn for x in n]
    # 경첩·법선을 가운데 뼈 축에 수직인 면으로 내려 그 둘레 각도를 잰다
    hp = _hunit(_hv(h, [fu[i] * _hdot(h, fu) for i in range(3)]))
    np_ = _hunit(_hv(n, [fu[i] * _hdot(n, fu) for i in range(3)]))
    if hp is None or np_ is None:
        return None
    if _hdot(hp, np_) < 0:                     # 경첩 부호와 같은 쪽 법선
        np_ = [-x for x in np_]
    ang = math.degrees(math.atan2(_hdot(_hcross(hp, np_), fu), _hdot(hp, np_)))
    if abs(ang) > max_offset:
        return None
    return ang


def rot_about_axis(w, deg):
    """월드 축 w(단위) 둘레 deg도 회전(행 벡터 3×3, v' = v · R)."""
    x, y, z = w
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    t = 1.0 - c
    col = [[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
           [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
           [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]
    return [[col[j][i] for j in range(3)] for i in range(3)]

