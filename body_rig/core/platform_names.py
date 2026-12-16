# -*- coding: utf-8 -*-
"""core/platform_names.py — 오토 리깅 플랫폼(Tripo 등)이 내보내는 스켈레톤 이름을 RISO 이름으로.

① 계층 검사 직전에 쓴다. 이름 규칙을 알아보면 조인트 이름을 RISO가 읽는 이름으로 바꿔 ②가 바로 몸 부위를
찾게 한다. Maya는 조인트 이름만 바꾸면 스킨(skinCluster)이 그대로 따라오므로 웨이트는 건드리지 않는다.
Blender판 core/platform_names.py와 같은 규칙(2026-11, Tripo 오토 리깅 결과로 확인):

  · ActorCore(Reallusion CC) — BoneRoot · Hip · Pelvis · Waist · Spine01 · NeckTwist01 · L_Upperarm · L_Forearm …
      Hip은 상체·하체를 모두 거느려 COG, Pelvis는 다리만 거느려 골반. ShareBone(보정)·FacialBone·Eye는 그대로 —
      원래 이름일 때 ②가 보정 뼈·눈 묶음으로 바로 잡는다. CC_Base_ 접두가 붙은 이름도 같은 규칙.
  · VRM(VRoid) — Root · J_Bip_C_Hips · J_Bip_C_Spine/Chest/UpperChest · J_Bip_L_UpperArm … · J_Adj_L_FaceEye
      J_Sec_*(머리카락·치마 등 흔들림 뼈)는 그대로 — ②가 에드본으로 잡는다.
  · Unity Humanoid — Hips · Spine · Chest · UpperChest · Neck · Head · Left_UpperArm · Left_IndexProximal …
      root가 없어 ①이 기존처럼 root를 만든다. Neck_Twist_A 같은 보조 뼈는 그대로(②가 Twist_Helper로 제외).

  · Mixamo (Tripo) — Armature 널 밑의 mixamorig:Hips … (Tripo가 내보낸 Mixamo 이름). Mixamo에서 받은 FBX처럼
      Armature가 없으면 기존 Mixamo ③ 경로 그대로 — 그때는 여기서 감지하지 않는다.
      Hips→pelvis, Spine·Spine1·Spine2→spine_01~03, LeftArm→upperarm_l, LeftHandIndex4→index_end_l, Toe_End→ball_end_l.

Tripo 기본(언리얼식 이름)은 원래 Tripo ③이 처리하므로 여기서 다루지 않는다.
①은 이름만 바꾼다(조인트 이름을 바꿔도 스킨은 그대로). 뼈대 구조 정리 — Armature 분리, root가 없으면 만들기,
골반 높이의 root를 원점으로 — 는 Maya판 Tripo ③이 복제해 월드로 뺀 새 뼈대에서 한다(prepare_new_skeleton).
Tripo FBX(Armature 널 밑 뼈대)는 네 규칙 모두 ③에서 Tripo 프로파일로 묶인다.
"""

import re
from typing import Callable, Dict, List, Optional, Tuple


def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(skeleton_analyzer와 같은 방식). 실패해도 한국어로 동작."""
    try:
        from ..utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text


LogFn = Callable[[str], None]

MARK_PLATFORM_NAMES = "riso_platform_names"     # 최상위 조인트에 남기는 표시(어떤 규칙으로 바꿨는지)
ROOT_TO_ORIGIN = ("ActorCore", "VRM")           # root 조인트가 원래 있는 규칙 — 원점(바닥)으로 옮긴다

# 손가락 — 플랫폼 이름 → RISO 이름
_FINGER = {"thumb": "thumb", "index": "index", "mid": "middle", "middle": "middle", "ring": "ring",
           "pinky": "pinky", "little": "pinky"}


# ── ActorCore ────────────────────────────────────────────────
_AC_CENTER = {"BoneRoot": "root", "Hip": "COG", "Pelvis": "pelvis", "Waist": "spine_01", "Spine01": "spine_02",
              "Spine02": "spine_03", "NeckTwist01": "neck_01", "NeckTwist02": "neck_02", "Head": "head"}
_AC_SIDE = {"Clavicle": "clavicle", "Upperarm": "upperarm", "Forearm": "lowerarm", "Hand": "hand",
            "Thigh": "thigh", "Calf": "calf", "Foot": "foot", "ToeBase": "ball"}
_AC_TWIST = {"Upperarm": "upperarm", "Forearm": "lowerarm", "Thigh": "thigh", "Calf": "calf"}


def _ac_base(n):
    return n[len("CC_Base_"):] if n.startswith("CC_Base_") else n


def _ac_detect(names):
    base = {_ac_base(n) for n in names}
    return {"BoneRoot", "Hip", "Waist", "L_Upperarm", "L_Forearm"} <= base


def _ac_rename(n):
    b = _ac_base(n)
    if b in _AC_CENTER:
        return _AC_CENTER[b]
    m = re.match(r"^([LR])_(.+)$", b)
    if not m:
        return None
    s, rest = m.group(1).lower(), m.group(2)
    if rest in _AC_SIDE:
        return "{}_{}".format(_AC_SIDE[rest], s)
    t = re.match(r"^(Upperarm|Forearm|Thigh|Calf)Twist(\d+)$", rest)
    if t:
        return "{}_twist_{:02d}_{}".format(_AC_TWIST[t.group(1)], int(t.group(2)), s)
    f = re.match(r"^(Thumb|Index|Mid|Ring|Pinky)(\d)$", rest)
    if f:
        return "{}_{:02d}_{}".format(_FINGER[f.group(1).lower()], int(f.group(2)), s)
    return None                                   # ShareBone·Eye 등은 그대로


# ── VRM ──────────────────────────────────────────────────────
_VRM_CENTER = {"Hips": "pelvis", "Spine": "spine_01", "Chest": "spine_02", "UpperChest": "spine_03",
               "Neck": "neck_01", "Head": "head"}
_VRM_SIDE = {"Shoulder": "clavicle", "UpperArm": "upperarm", "LowerArm": "lowerarm", "Hand": "hand",
             "UpperLeg": "thigh", "LowerLeg": "calf", "Foot": "foot", "ToeBase": "ball", "FaceEye": "eye"}


def _vrm_detect(names):
    return "J_Bip_C_Hips" in names and any(n.startswith("J_Bip_L_") for n in names)


def _vrm_rename(n):
    if n == "Root":
        return "root"
    m = re.match(r"^J_(?:Bip|Adj)_([LRC])_(.+)$", n)
    if not m:
        return None
    s, rest = m.group(1).lower(), m.group(2)
    if s == "c":
        return _VRM_CENTER.get(rest)
    if rest in _VRM_SIDE:
        return "{}_{}".format(_VRM_SIDE[rest], s)
    f = re.match(r"^(Thumb|Index|Middle|Ring|Little)(\d)$", rest)
    if f:
        return "{}_{:02d}_{}".format(_FINGER[f.group(1).lower()], int(f.group(2)), s)
    return None


# ── Unity Humanoid ───────────────────────────────────────────
_UN_CENTER = {"Hips": "pelvis", "Spine": "spine_01", "Chest": "spine_02", "UpperChest": "spine_03",
              "Neck": "neck_01", "Head": "head"}
_UN_SIDE = {"Shoulder": "clavicle", "UpperArm": "upperarm", "LowerArm": "lowerarm", "Hand": "hand",
            "UpperLeg": "thigh", "LowerLeg": "calf", "Foot": "foot", "Toes": "ball", "ToesEnd": "ball_end",
            "Eye": "eye"}
_UN_SEG = {"Proximal": "01", "Intermediate": "02", "Distal": "03"}


def _un_detect(names):
    return {"Hips", "Left_UpperArm", "Left_LowerArm", "Right_UpperLeg"} <= set(names)


def _un_rename(n):
    if n in _UN_CENTER:
        return _UN_CENTER[n]
    m = re.match(r"^(Left|Right)_(.+)$", n)
    if not m:
        return None
    s, rest = m.group(1)[0].lower(), m.group(2)
    if rest in _UN_SIDE:
        return "{}_{}".format(_UN_SIDE[rest], s)
    f = re.match(r"^(Thumb|Index|Middle|Ring|Little|Pinky)(Proximal|Intermediate|Distal|DistalEnd)$", rest)
    if f:
        fn = _FINGER[f.group(1).lower()]
        return "{}_end_{}".format(fn, s) if f.group(2) == "DistalEnd" else "{}_{}_{}".format(fn, _UN_SEG[f.group(2)], s)
    return None


# ── Tripo의 Mixamo 내보내기(Armature 널 밑 mixamorig:) ─────────────────
# Mixamo에서 받은 FBX(Armature 없음)는 기존 Mixamo ③ 경로 그대로. Armature 밑에 있으면 Tripo가 내보낸
# Mixamo 이름 리그라 Tripo로 묶는다 — 이름을 Tripo 기본 이름으로 바꾸고 ③ Tripo가 Armature에서 떼어 낸다.
_MX_PREFIX = re.compile(r"(?i)^mixamorig\d*[_:]?")
_MX_CENTER = {"Hips": "pelvis", "Spine": "spine_01", "Spine1": "spine_02", "Spine2": "spine_03",
              "Neck": "neck_01", "Head": "head", "HeadTop_End": "head_end"}
_MX_SIDE = {"Shoulder": "clavicle", "Arm": "upperarm", "ForeArm": "lowerarm", "Hand": "hand",
            "UpLeg": "thigh", "Leg": "calf", "Foot": "foot", "ToeBase": "ball", "Toe_End": "ball_end",
            "Eye": "eye"}


def _mx_detect(names):
    base = {_MX_PREFIX.sub("", n) for n in names}
    return {"Hips", "LeftArm", "LeftForeArm", "LeftUpLeg", "RightUpLeg"} <= base


def _mx_rename(n):
    b = _MX_PREFIX.sub("", n)
    if b in _MX_CENTER:
        return _MX_CENTER[b]
    m = re.match(r"^(Left|Right)(.+)$", b)
    if not m:
        return None
    s, rest = m.group(1)[0].lower(), m.group(2)
    if rest in _MX_SIDE:
        return "{}_{}".format(_MX_SIDE[rest], s)
    f = re.match(r"^Hand(Thumb|Index|Middle|Ring|Pinky)([1-4])$", rest)
    if f:
        fn = _FINGER[f.group(1).lower()]
        return "{}_end_{}".format(fn, s) if f.group(2) == "4" else "{}_{:02d}_{}".format(fn, int(f.group(2)), s)
    return None


# (id, 표시 이름, 감지, 이름 변환, Armature 밑일 때만) — 앞에서부터 처음 맞는 것 하나
PROFILES: List[Tuple[str, str, Callable, Callable, bool]] = [
    ("actorcore", "ActorCore", _ac_detect, _ac_rename, False),
    ("vrm", "VRM", _vrm_detect, _vrm_rename, False),
    ("unity", "Unity Humanoid", _un_detect, _un_rename, False),
    ("tripo_mixamo", "Mixamo (Tripo)", _mx_detect, _mx_rename, True),
]


def detect(names, under_null=False) -> Optional[Tuple[str, str, Callable, Callable, bool]]:
    """under_null: 스켈레톤 맨 위 조인트의 부모가 Armature 같은 플랫폼 널인지(Mixamo 이름은 이때만 Tripo)."""
    names = set(names)
    return next((p for p in PROFILES if (under_null or not p[4]) and p[2](names)), None)


def rename_plan_for(names, under_null=False) -> Tuple[Optional[str], List[Tuple[str, str]]]:
    """(감지한 규칙 표시 이름, [(옛 이름, 새 이름)]) — 규칙을 못 알아보면 (None, []). 순수 함수."""
    names = list(names)
    prof = detect(names, under_null)
    if prof is None:
        return None, []
    plan = []
    for n in names:
        new = prof[3](n)
        if new and new != n:
            plan.append((n, new))
    return prof[1], plan


# ── Maya 적용 ────────────────────────────────────────────────
def _short(p):
    return p.split("|")[-1].split(":")[-1]


def _under_platform_null(top):
    """맨 위 조인트의 부모가 조인트가 아니고 셰이프(locator)가 달린 노드(Armature)인지."""
    import maya.cmds as cmds
    par = cmds.listRelatives(top, parent=True, fullPath=True) or []
    return bool(par) and cmds.nodeType(par[0]) != "joint" and bool(
        cmds.listRelatives(par[0], shapes=True, fullPath=True) or [])


def skeleton_top(node):
    """입력 노드 → 스켈레톤 맨 위 조인트(long). 조인트면 조인트 조상을 끝까지 올라가고,
    조인트가 아니면(Armature 널 등) 바로 아래 조인트 중 첫 번째."""
    import maya.cmds as cmds
    longs = cmds.ls(node, long=True) or []
    if not longs:
        return None
    cur = longs[0]
    if cmds.nodeType(cur) != "joint":
        ch = cmds.listRelatives(cur, children=True, type="joint", fullPath=True) or []
        return ch[0] if ch else None
    while True:
        par = cmds.listRelatives(cur, parent=True, fullPath=True) or []
        if not par or cmds.nodeType(par[0]) != "joint":
            return cur
        cur = par[0]


def apply_platform_names(node, log: LogFn = lambda m: None) -> Dict[str, str]:
    """이름 규칙을 알아보면 조인트 이름을 RISO 이름으로 바꾸고 최상위 조인트에 표시를 남긴다. {옛 이름: 새 이름}.
    구조(부모·위치)는 바꾸지 않는다. 이미 바꾼 리그(표시가 있음)나 규칙을 못 알아본 리그는 아무것도 하지 않는다.
    이름을 바꾸면 전체 경로가 달라지므로 노드는 경로가 아니라 uuid로 따라간다."""
    import maya.cmds as cmds
    top = skeleton_top(node)
    if not top:
        return {}
    if cmds.attributeQuery(MARK_PLATFORM_NAMES, node=top, exists=True):
        return {}
    top_uuid = (cmds.ls(top, uuid=True) or [None])[0]
    joints = [top] + (cmds.listRelatives(top, allDescendents=True, type="joint", fullPath=True) or [])
    by_short = {}
    for j in joints:
        by_short.setdefault(_short(j), j)
    label, plan = rename_plan_for(by_short.keys(), _under_platform_null(top))
    if not plan:
        return {}
    taken = set(by_short)
    taken |= {_short(n) for n in (cmds.ls(type="transform") or [])}      # 장면의 같은 이름(다른 오브젝트)도 피한다
    uuids = {old: (cmds.ls(by_short[old], uuid=True) or [None])[0] for old, _new in plan}
    done: Dict[str, str] = {}
    for old, new in plan:
        if new in taken:
            log(tr("플랫폼 이름 정리: {p0}이 이미 있어 {p1}은 그대로 둡니다", p0=new, p1=old))
            continue
        cur = (cmds.ls(uuids[old], long=True) or [None])[0] if uuids[old] else None
        if not cur:
            continue
        leaf = cur.split("|")[-1]
        cmds.rename(cur, (":" + new) if ":" in leaf else new)    # mixamorig: 네임스페이스에서 빼 루트로
        taken.discard(old)
        taken.add(new)
        done[old] = new
    log(tr("{p0} 스켈레톤으로 감지 — {p1}개 본 이름을 RISO 이름으로 정리했습니다", p0=label, p1=len(done)))
    top_now = (cmds.ls(top_uuid, long=True) or [None])[0] if top_uuid else None
    if top_now:
        cmds.addAttr(top_now, longName=MARK_PLATFORM_NAMES, dataType="string")
        cmds.setAttr("{}.{}".format(top_now, MARK_PLATFORM_NAMES), label, type="string")
    return done


def platform_label(node):
    """이 스켈레톤을 어떤 규칙으로 바꿨는지(표시 값). 없으면 ""."""
    import maya.cmds as cmds
    top = skeleton_top(node)
    if top and cmds.attributeQuery(MARK_PLATFORM_NAMES, node=top, exists=True):
        return cmds.getAttr("{}.{}".format(top, MARK_PLATFORM_NAMES)) or ""
    return ""


def _has_weights(jnt):
    """이 조인트가 어느 스킨에서든 0보다 큰 웨이트를 갖는지."""
    import maya.cmds as cmds
    for sc in set(cmds.listConnections(jnt, type="skinCluster") or []):
        if _short(jnt) in [_short(x) for x in (cmds.skinCluster(sc, q=True, weightedInfluence=True) or [])]:
            return True
    return False


# ── ③ Tripo 일반화에서 쓰는 준비(복제해 월드로 뺀 새 뼈대에) ─────────────
def prepare_new_skeleton(new_root, old_root, log: LogFn = lambda m: None):
    """Tripo ③ 2단계(복제·월드 분리) 직후, 오리엔트 전에 부른다. 새 맨 위 조인트(long)를 돌려준다.
    Armature 밑 원본에서 하면 Armature의 회전·스케일 때문에 Maya가 중간 트랜스폼을 끼워 넣으므로
    (2026-11-17 transform1), 이미 월드로 빠진 복제 뼈대에서 한다. 플랫폼 표시가 없으면(Tripo 기본) 아무것도 안 함.
      · 맨 위가 root가 아니면(Unity — Hips가 맨 위) 원점에 웨이트 없는 root 조인트를 만들고 그 아래로 넣는다.
        새 조인트라 원본 스킨 영향이 아니고, 4단계 재바인딩은 이름 기준이라 영향이 없다.
      · ActorCore처럼 root가 골반 높이에 떠 있으면 자식은 제자리에 두고 root만 원점으로 —
        그대로 두면 6단계(root 이동값 → 0)가 스킨 메시까지 끌어내린다. 원본 root에 웨이트가 있으면 옮기지 않는다."""
    import maya.cmds as cmds
    label = ""
    if cmds.attributeQuery(MARK_PLATFORM_NAMES, node=new_root, exists=True):
        label = cmds.getAttr("{}.{}".format(new_root, MARK_PLATFORM_NAMES)) or ""
    if not label:
        return new_root
    if _short(new_root) != "root":
        if cmds.ls("root"):
            log(tr("root 본 추가: 장면에 root가 이미 있어 만들지 않았습니다"))
            return new_root
        cmds.select(clear=True)
        r = cmds.joint(name="root", position=(0.0, 0.0, 0.0))
        cmds.select(clear=True)
        r_long = (cmds.ls(r, long=True) or [r])[0]
        moved = cmds.parent(new_root, r_long)[0]
        log(tr("root 본 추가: 골반이 최상위 본이라 원점에 웨이트 없는 '{p0}' 본을 만들고 {p1}개 본을 그 아래로 옮겼습니다",
               p0="root", p1=1))
        return (cmds.ls(r_long, long=True) or [r_long])[0]
    old = cmds.xform(new_root, q=True, ws=True, t=True)
    if label in ROOT_TO_ORIGIN and sum(v * v for v in old) > 1e-6:
        if old_root and cmds.objExists(old_root) and _has_weights(old_root):
            log(tr("{p0}에 웨이트가 있어 root 본을 원점으로 옮기지 않았습니다", p0=_short(new_root)))
            return new_root
        uuid = (cmds.ls(new_root, uuid=True) or [None])[0]
        kids = cmds.listRelatives(new_root, children=True, fullPath=True) or []
        kid_ids = [(cmds.ls(k, uuid=True) or [None])[0] for k in kids]
        for k in kids:
            cmds.parent(k, world=True)                       # 월드 자세 그대로 잠깐 밖으로
        root_now = (cmds.ls(uuid, long=True) or [new_root])[0]
        cmds.xform(root_now, ws=True, t=(0.0, 0.0, 0.0))
        for u in kid_ids:
            k = (cmds.ls(u, long=True) or [None])[0] if u else None
            if k:
                cmds.parent(k, root_now)                     # 다시 붙임(월드 자세 유지)
        log(tr("root 본을 원점(바닥)으로 옮겼습니다 (원래 위치 {p1})", p1="(%.3f, %.3f, %.3f)" % tuple(old)))
        return (cmds.ls(uuid, long=True) or [new_root])[0]
    return new_root
