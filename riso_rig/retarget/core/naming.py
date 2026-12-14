# -*- coding: utf-8 -*-
"""core/naming.py — 이름 규칙(순수 함수, Maya 없이 시험 가능).
· Mixamo 소스 이름 → RISO 관례 뼈 이름, 뼈 이름 대체 표(언리얼·Tripo), 컨트롤 후보, 계층 컨트롤, 스파인 분배.
"""

import math
import re


# Mixamo 원본 이름(사이드·네임스페이스 뗀 이름) → RISO Rig(Mixamo 정규화) 뼈 이름.
# riso_rig/core/rig_normalizers.py 의 MIXAMO_BASE_RENAME_MAP 과 같은 표(독립형이라 복사).
# 확장 대비: Kimodo · ActionForge 등 다른 소스를 붙일 때는 이 표 옆에 소스별 이름표와 키 함수를 둔다.
_MX_BASE = {
    "Spine": "spine_01",
    "Spine1": "spine_02",
    "Spine2": "spine_03",
    "Neck": "neck",
    "Head": "head",
    "Shoulder": "clavicle",
    "Arm": "upperArm",
    "ForeArm": "foreArm",
    "Hand": "hand",
    "UpLeg": "thigh",
    "Leg": "calf",
    "Foot": "foot",
    "ToeBase": "toe",
}


_MX_FINGER_RE = re.compile(r"^Hand(Thumb|Index|Middle|Ring|Pinky)([1-3])$")


_MX_PREFIX_RE = re.compile(r"(?i)^mixamorig\d*[_:]?")


# ── 이름 도우미(순수 함수 — Maya 없이 시험 가능) ───────────────────────
def mixamo_key(node):
    """'|RISO_SRC:mixamorig:LeftArm' / 'mixamorig1:LeftArm' / 'mixamorig_LeftArm' → 'LeftArm'."""
    short = node.split("|")[-1].split(":")[-1]
    return _MX_PREFIX_RE.sub("", short)


def target_bone_for(mx):
    """Mixamo 키 → RISO Rig 뼈 이름. 매핑하지 않는 뼈(끝단 등)는 None."""
    side, base = "", mx
    m = re.match(r"^(Left|Right)(.+)$", mx)
    if m:
        side = "_l" if m.group(1) == "Left" else "_r"
        base = m.group(2)
    if base == "Hips" and not side:
        return "Hips"
    fm = _MX_FINGER_RE.match(base)
    if fm:
        return "{}{}_{:02d}".format(fm.group(1).lower(), side, int(fm.group(2)))
    if base in _MX_BASE:
        b = _MX_BASE[base]
        return b if base.startswith(("Spine", "Neck", "Head")) else b + side
    return None


def ctrl_candidates(bone, ns=""):
    """뼈 → 컨트롤 후보(앞쪽 우선). 팔다리·스파인은 _FK_CTRL, 나머지는 _CTRL."""
    return [ns + bone + "_FK_CTRL", ns + bone + "_CTRL"]


def _pick(exists, ns, name, index=None):
    """이름 하나 찾기 — 정확히 일치하면 그대로, 아니면 index({소문자 짧은 이름: 장면 이름})로 대소문자 무시.
    index가 없으면 예전처럼 정확히 일치만 본다(호출부 호환)."""
    if exists(ns + name):
        return ns + name
    return index.get(name.lower()) if index else None


def target_hips(exists, ns="", index=None):
    """타깃 엉덩이 뼈 — 플러그인 ①이 Mixamo Hips를 Pelvis로 개명하므로 Pelvis 우선. 언리얼 관례 pelvis, Hips도.
    index(조인트 {소문자: 장면 이름})를 주면 PELVIS·HIPS·Hip 등 대소문자가 달라도 찾는다."""
    for n in HIPS_NAMES:
        hit = _pick(exists, ns, n, index)
        if hit:
            return hit
    return None


HIPS_NAMES = ("Pelvis", "Hips", "Hip")   # 우선순위만 — 대소문자 변형은 index가 맡는다(index 없으면 정확히 일치)


# 타깃 뼈 이름 대체 표 — (Mixamo 정규화 관례, 다른 관례). foreArm_l이 없으면 lowerArm_l(언리얼) 등
# 설명서 '지원하는 스켈레톤'의 세 네이밍(추천·관절·세그먼트)과 Body Rig 분석기 규칙에 맞춘다:
#   위팔 upperArm·upperarm·arm·upper_arm  아래팔 foreArm·lowerArm·forearm·lower_arm  손 hand·wrist
#   허벅지 thigh·upperLeg·upper_leg·upleg  종아리 calf·lowerLeg·lower_leg·shin  발 foot·ankle
# 대소문자(PascalCase·UPPER_CASE 등)는 resolve_bone_ci가 맡는다.
_BONE_ALIASES = (("foreArm", "lowerArm"), ("foreArm", "lowerarm"), ("upperArm", "upperarm"),
                 ("thigh", "upperLeg"), ("calf", "lowerLeg"), ("toe", "ball"),
                 ("foot", "ankle"),     # 발 뼈 이름이 ankle인 리그(Body Rig 분석기도 foot·ankle을 발로 봄)
                 ("upperArm", "arm"), ("upperArm", "upper_arm"), ("foreArm", "forearm"),
                 ("foreArm", "lower_arm"), ("hand", "wrist"), ("thigh", "upper_leg"), ("thigh", "upleg"),
                 ("calf", "lower_leg"), ("calf", "shin"))


def limb_prefix(node, ns=""):
    """끝 뼈(hand_l·foot_l·ankle_l …) → 컨트롤 이름 접두(hand·foot·ankle).
    Body Rig _get_limb_guide_prefix와 같은 규칙: 사이드 접미사를 떼고 끝 밑줄을 정리한다.
    IK·PV·Set 컨트롤 이름은 이 접두로 만들어진다(ankle_l_IK_CTRL, ankle_PV_l_IK_CTRL, ankle_l_Set_CTRL)."""
    short = node.split("|")[-1]
    if ns and short.startswith(ns):
        short = short[len(ns):]
    short = short.split(":")[-1]
    short = re.sub(r"(?:[_.]?(?:Left|left|LEFT|Right|right|RIGHT)|[_.](?:L|l|R|r))$", "", short)
    return short.rstrip("_")


# 손가락: 우리·Mixamo 정규화 관례 index_l_01 ↔ 언리얼·Tripo 관례 index_01_l (빌더 _finger_base와 같은 규칙)
_FINGER_OURS_RE = re.compile(r"^(thumb|index|middle|ring|pinky)_([lr])_(\d+|end)$")


def resolve_bone(exists, ns, name):
    """타깃 뼈 이름 → 실제 장면 이름(네임스페이스 포함). 없으면 대체 표로 다시 찾고, 그래도 없으면 None."""
    if not name:
        return None
    if exists(ns + name):
        return ns + name
    for base, alt in _BONE_ALIASES:
        if name.startswith(base):
            cand = ns + alt + name[len(base):]
            if exists(cand):
                return cand
    m = _FINGER_OURS_RE.match(name)
    if m:
        cand = "{}{}_{}_{}".format(ns, m.group(1), m.group(3), m.group(2))
        if exists(cand):
            return cand
    return None


def bone_candidates(name):
    """resolve_bone이 보는 순서대로의 후보 이름들(네임스페이스 없이): 원래 이름 → 대체 표 → 손가락 번호 위치."""
    out = [name]
    for base, alt in _BONE_ALIASES:
        if name.startswith(base):
            out.append(alt + name[len(base):])
    m = _FINGER_OURS_RE.match(name)
    if m:
        out.append("{}_{}_{}".format(m.group(1), m.group(3), m.group(2)))
    return out


def resolve_bone_ci(index, name):
    """대소문자를 무시하고 찾기(UpperArm_L, UPPERARM_L, Thumb_L_01 …).
    index = {소문자 이름(네임스페이스 없이): 장면 이름} — 장면의 조인트 목록에서 만든다. 없으면 None."""
    if not name:
        return None
    for c in bone_candidates(name):
        hit = index.get(c.lower())
        if hit:
            return hit
    return None


_SPINE_SRC = ("Hips", "Spine", "Spine1", "Spine2")


def spine_specs(n):
    """타깃 스파인 n개가 받을 소스 방향. 소스 4점(Hips·Spine·Spine1·Spine2)을 고르게 나눈다.
    각 항목은 키(그대로) 또는 (A, B, B 비율). n=3이면 Spine·Spine1·Spine2 1:1."""
    out = []
    for k in range(1, n + 1):
        u = 3.0 * k / n
        i = int(math.floor(u + 1e-9))
        f = u - i
        out.append(_SPINE_SRC[i] if f < 1e-6 else (_SPINE_SRC[i], _SPINE_SRC[i + 1], f))
    return out


TIER1_NAMES = ("Master_CTRL", "root_CTRL")
TIER2_NAMES = ("COG_CTRL", "Pelvis_CTRL", "Hips_CTRL", "Hip_CTRL")   # Pelvis 컨트롤은 실제 뼈 이름을 따름(pelvis_CTRL·Hips_CTRL …)


def tier_ctrls(exists, ns="", index=None):
    """(tier1, tier2) — 계층 네이밍 3방식(root_cog / root_pelvis / master_root) 대응.
    index(컨트롤 {소문자: 장면 이름})를 주면 master_CTRL·Root_CTRL·cog_CTRL·pelvis_CTRL 등 대소문자가 달라도 찾는다."""
    master = _pick(exists, ns, "Master_CTRL", index)
    root = _pick(exists, ns, "root_CTRL", index)
    if master:
        return master, root
    for c in TIER2_NAMES:
        hit = _pick(exists, ns, c, index)
        if hit:
            return root, hit
    return root, None


def tier1_sub(exists, t1):
    """tier1의 Sub 컨트롤({tier1 이름}_sub_CTRL — RISO의 Master_sub_CTRL·root_sub_CTRL). 없으면 None."""
    if not t1 or not t1.endswith("_CTRL"):
        return None
    sub = t1[:-len("_CTRL")] + "_sub_CTRL"
    return sub if exists(sub) else None


# 매핑 표 순서 — Mixamo 스켈레톤 트리(깊이 우선): 엉덩이 → 몸통 → 목·머리 → 왼팔·손가락 → 오른팔 → 왼다리 → 오른다리
_FINGER_ORDER = ("Thumb", "Index", "Middle", "Ring", "Pinky")
MIXAMO_ORDER = (["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"]
                + [s + k for s in ("Left", "Right")
                   for k in ["Shoulder", "Arm", "ForeArm", "Hand"]
                   + ["Hand{}{}".format(f, i) for f in _FINGER_ORDER for i in (1, 2, 3)]]
                + [s + k for s in ("Left", "Right") for k in ("UpLeg", "Leg", "Foot", "ToeBase")])
_ORDER_INDEX = dict((k, i) for i, k in enumerate(MIXAMO_ORDER))


def mapping_order_key(label):
    """매핑 표 정렬 키. "Spine(2/5)"·"Neck(1/2)"처럼 나눠 담은 줄은 같은 뼈 자리에서 번호순."""
    m = re.match(r"^(.*?)\((\d+)/\d+\)$", label)
    base, sub = (m.group(1), int(m.group(2))) if m else (label, 0)
    return (_ORDER_INDEX.get(base, len(MIXAMO_ORDER)), sub, label)


# ── RISO 빌드 내역(rig_GRP의 riso_ 속성)으로 컨트롤 찾기 ─────────────────────
# Body Rig는 빌드 끝에 rig_GRP에 부위·역할별 컨트롤 이름을 남긴다(riso_arm_l_fk = "upperArm_l_FK_CTRL …").
# 그 속성이 있으면 컨트롤은 이름 규칙으로 짐작하지 않고 거기서 가져온다 — 발 뼈가 ankle이든,
# 팔이 lowerarm이든, 계층 방식이 무엇이든 RISO가 실제로 만든 이름이다. 없으면(예전 빌드) 이름 규칙.
_SLOT_LIMB = {"Shoulder": ("arm", "clavicle", 0), "Arm": ("arm", "fk", 0), "ForeArm": ("arm", "fk", 1),
              "Hand": ("arm", "fk", 2), "UpLeg": ("leg", "fk", 0), "Leg": ("leg", "fk", 1),
              "Foot": ("leg", "fk", 2), "ToeBase": ("leg", "toe", 0)}


def slot_for(mx):
    """Mixamo 키 → (속성 이름(riso_ 뒤), 목록 번호) 또는 None. 스파인·목은 사슬 단위라 여기서 다루지 않는다."""
    m = re.match(r"^(Left|Right)(.+)$", mx)
    if not m:
        return ("head_head", 0) if mx == "Head" else None
    lr = "l" if m.group(1) == "Left" else "r"
    base = m.group(2)
    fm = _MX_FINGER_RE.match(base)
    if fm:
        return ("finger_%s_%s_fk" % (lr, fm.group(1).lower()), int(fm.group(2)) - 1)
    if base in _SLOT_LIMB:
        part, role, i = _SLOT_LIMB[base]
        return ("%s_%s_%s" % (part, lr, role), i)
    return None


def attr_names(attrs, key):
    """riso_ 속성 값(띄어쓰기 구분 이름 목록). 없으면 []."""
    return (attrs.get("riso_" + key) or "").split()

