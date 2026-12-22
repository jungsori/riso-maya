# -*- coding: utf-8 -*-
"""body_rig/core/game_assets/honkai3.py — Honkai Impact 3rd 캐릭터 스켈레톤.

고유 111벌(의상 151개, 중복 40) FBX로 확인한 구조(2026-12-21):
  Bip001 …                         ← 몸 = 3ds Max Biped(스파인 3개). 맨 위, 또는 Kallen_Main_Ctrl 아래(감싸는 뼈)
  Root · ROOT · HeadTran · Hands …  ← 웨이트 없는 게임 시스템 뼈(맨 위) → 삭제
  Root_02 · Root02 · Avatar_…lamp  ← Bip001 밖 맨 위의 웨이트 있는 묶음(동반 생물 · 무기) → 남겨 Root 아래로
  · UI 모델은 로비 자세 애니메이션(액션)이 붙어 있다 → ①에서 연결을 끊고 바인드로(액션 데이터는 지우지 않음).
  · 엄지: Finger0, 또는 Finger0이 없고 Finger5 · Finger6이 엄지(손목에서 가장 가까운 손가락).
    Finger0과 Finger5가 함께 있으면 Finger0이 엄지(Finger5는 웨이트가 없으면 삭제).
  · Asuka(Blazing Hope) 왼손만 'Bone_C1_04_01_L_Finger_N0~N2' — N=1~4 검지~소지, 5 엄지(예외, 소리 결정).
  · 무기: Bip001 Prop1/2/3(부모 Bip001 — 원래 부모를 따름), 그리고 웨이트 없이 메쉬가 직접 붙은 뼈(몸 뼈 제외)는
    모두 프랍(소리 결정 (나)). 붙은 뼈 아래 전체가 무기 하나(Vita Root_02 = 쌍석궁 + 구동부).
  · 두 번째 Biped(Bip002 · Bip003): Bronya 메카 등은 에드본('Partner_' 이름), 웨이트 없으면 정리로 삭제.
    Griseo Starry Impression만 Bip002가 사람형 쌍둥이 → 'Twin_' 이름의 에드본 그룹 하나(소리 결정 B).
    판단: Bip002 Pelvis에 웨이트가 있으면 쌍둥이(메카는 모두 Pelvis 웨이트 없음).
  · Bip001(Max의 COM, 16벌은 웨이트 1.0 버텍스가 수백~수천 개)은 지우지 않고 COG로 — Root → COG → Pelvis.
    Bip001 Prop(무기 자리)은 원래 부모 그대로 COG를 따른다.
  · 67/151은 Biped 'Triangle Pelvis' 꺼짐 형식(허벅지가 Spine 아래), 5개는 UpArmTwist가 쇄골 아래
    → ①에서 부모만 Pelvis · UpperArm으로(위치 · 바인드 · 웨이트 그대로).
  · 감지: Biped 몸 + Honkai 3rd 표시 뼈(Stigmata · Bip001 Prop# · Root_02 · HeadTran · Bone_C# · MC_Bone# …).
    Genshin(감싸는 뼈 Avatar_Girl/Lady/Boy/Male/Loli_ · '+' 보조 뼈)과 겹치지 않는다.
"""
import re

from . import _biped_names as biped
from .starrail import _NEUTRAL as _NEUTRAL_HSR

GAME = "honkai3"
ROOT = "root"
BODY = "Bip001"
MARK_CLEANED = "riso_game_cleaned"
MARK_MESH_PROPS = "riso_mesh_props"            # 메쉬가 직접 붙은(몸 뼈가 아닌) 뼈 — 프랍. ③에서 새 이름으로 갱신
TWIN = "Twin"
PARTNER = "Partner"
COG = "COG"                                    # 분석기의 COG 이름(Root → COG → Pelvis)

_SIG_RE = re.compile(
    r"^(?:Stigmata|Bip001 Prop\d|Root_?02$|(?:Head|Waist|Knee|Foot)Tran\s*$|Bone_C\d|"
    r"Avatar_(?!(?:Girl|Lady|Boy|Male|Loli)_)|Point_Hips|MC_Bone\d|gal_(?:head|chest|face|stomach)$|HitArrow)")
_BIP_RE = re.compile(r"^(Bip\d+)(?: (.*))?$")
_THUMB_ALT_RE = re.compile(r"^(Bip\d+) ([LR]) Finger([56])(\d?)(Nub)?$")
_ALT_FINGER_RE = re.compile(r"^Bone_C\d+_\d+_\d+_([LR])_Finger_([1-5])([0-2])$")      # Asuka 왼손
_ALT_FINGER = {1: "index", 2: "middle", 3: "ring", 4: "pinky", 5: "thumb"}

# 보조 뼈 이름 속 몸 부위 단어 → 부위가 아닌 말(Honkai: Star Rail 규칙 + 손가락 · 손 · 발)
_NEUTRAL = _NEUTRAL_HSR + (
    (re.compile(r"(?i)finger"), "Digitus"),
    (re.compile(r"(?i)(?<![a-z])hand(?![a-z])"), "Manus"),
    (re.compile(r"(?i)(?<![a-z])foot(?![a-z])"), "Pes"),
)

# 쌍둥이 몸(Bip002) — RISO 몸 이름 → 부위가 아닌 말(분석기가 두 번째 몸을 팔다리로 잡지 않게, 에드본 그룹 Twin)
_TWIN_PART = {"Pelvis": "Coxa", "spine": "Back", "neck": "Nape", "head": "Caput", "clavicle": "Collar",
              "upperArm": "Brachium", "foreArm": "Antebrachium", "hand": "Carpus", "thigh": "Femur",
              "calf": "Shank", "foot": "Tarsus", "toe": "Digit", "thumb": "Pollex", "index": "Indicis",
              "middle": "Medius", "ring": "Anulus", "pinky": "Minimus"}


def detect(names) -> bool:
    names = list(names)
    return biped.detect(names) and any(_SIG_RE.match(n) for n in names)


def is_prop(name: str) -> bool:
    from ..skeleton_analyzer import is_prop_bone
    return is_prop_bone(name)


def _twin_root(names, parents, weighted):
    """쌍둥이 몸의 뿌리(Bip00N, N≥2) — 그 Pelvis에 웨이트가 있으면. 없으면 None."""
    for n in names:
        m = _BIP_RE.match(n)
        if m and m.group(2) is None and m.group(1) != BODY and "{} Pelvis".format(n) in weighted:
            return n
    return None


def _finger_name(_bip, side, digit, seg, nub, _s):
    """엄지 · 손가락 이름(RISO 관례): thumb_l_01 · 끝마디는 _01_end(Biped Nub 규칙과 같게)."""
    return "{}_{}_{:02d}".format(digit, side.lower(), seg) + ("_end" if nub else "")


def _core_map(names):
    """몸(Bip001) 뼈 → RISO 이름. 엄지 Finger5/6 · Asuka 왼손가락 포함. 뿌리 Bip001은 None(통과형)."""
    s = set(names)
    out = {}
    for n in names:
        m = _BIP_RE.match(n)
        if m and m.group(1) == BODY:
            if m.group(2) is None:
                out[n] = None
                continue
            t = _THUMB_ALT_RE.match(n)
            if t:
                side = t.group(2)
                if "{} {} Finger0".format(BODY, side) not in s:
                    seg = int(t.group(4)) + 1 if t.group(4) else 1
                    out[n] = _finger_name(BODY, side, "thumb", seg, t.group(5), s)
                continue
            r = biped.riso_name(n)
            if r:
                out[n] = r
            continue
        a = _ALT_FINGER_RE.match(n)
        if a and not any(x.startswith("{} {} Finger".format(BODY, a.group(1))) for x in s):
            out[n] = _finger_name(BODY, a.group(1), _ALT_FINGER[int(a.group(2))], int(a.group(3)) + 1, False, s)
    return out


def is_core(name: str, names=None) -> bool:
    if names is None:
        m = _BIP_RE.match(name)
        return bool(m and m.group(1) == BODY and (m.group(2) is None or biped.riso_name(name)))
    return name in _core_map(names)


def _twin_name(n, twin):
    """쌍둥이 Bip002 뼈 → Twin_ 이름. 몸 부위는 부위가 아닌 말, 그 밖은 Twin_ + 정리한 이름."""
    if n == twin:
        return TWIN
    rest = n[len(twin) + 1:]
    t = _THUMB_ALT_RE.match(n)
    if t:
        rn = _finger_name(twin, t.group(2), "thumb", int(t.group(4)) + 1 if t.group(4) else 1, t.group(5), ())
    else:
        rn = biped.riso_name(n)
    if rn:
        end = rn.endswith("_end")
        base = rn[:-4] if end else rn
        m = re.match(r"^([A-Za-z]+)(?:_(l|r))?(?:_(\d+))?$", base)
        if m and m.group(1) in _TWIN_PART:
            nm = "{}_{}".format(TWIN, _TWIN_PART[m.group(1)])
            if m.group(2):
                nm += "_" + m.group(2).upper()
            if m.group(3):
                nm += "_" + m.group(3)
            return nm + ("_end" if end else "")
        tw = re.match(r"^(upperArm|foreArm|thigh|calf)_twist_(\d+)_(l|r)$", base)
        if tw:
            return "{}_{}Twst_{}_{}".format(TWIN, _TWIN_PART[tw.group(1)], tw.group(3).upper(), tw.group(2))
    return "{}_{}".format(TWIN, _clean(rest))


def _clean(name: str) -> str:
    """보조 뼈 이름 정리: '+' · 'Bone_' · 'Bip001 ' 떼기, 띄어쓰기 → '_', 몸 부위 단어 → 부위가 아닌 말."""
    s = name[1:] if name.startswith("+") else name
    s = re.sub(r"^Bone_(?=.)", "", s)
    s = re.sub(r"^Bip001 (?=.)", "", s)
    s = re.sub(r"\s+", "_", s.strip())
    s = re.sub(r"[()]", "", s)
    for pat, rep in _NEUTRAL:
        s = pat.sub(rep, s)
    return s or name


def _keep_set(names, parents, weighted, mesh_bones=()):
    core = _core_map(names)
    twin = _twin_root(names, parents, weighted)
    keep = set(core) | {n for n in names if is_prop(n)} | set(mesh_bones)
    return core, twin, keep


def plan_cleanup(names, parents, weighted, mesh_bones=()):
    """① 정리 계획 → (지울 뼈, 감싸는 뼈). 지울 뼈 = 웨이트가 없고, 아래에도 웨이트 · 몸 · 프랍 · 메쉬 붙은 뼈가 없는 뼈.
    감싸는 뼈 = Bip001 위로 올라가는 조상(Kallen_Main_Ctrl)."""
    names = list(names)
    kids = {}
    for n in names:
        kids.setdefault(parents.get(n), []).append(n)
    _core, _twin, keep = _keep_set(names, parents, weighted, mesh_bones)
    need = {}                                            # 기존 Root(웨이트 없는 맨 위 점)도 남길 게 없으면 삭제 — ①에서 새로 만듦

    def needed(n):
        if n in need:
            return need[n]
        v = n in weighted or n in keep
        for c in kids.get(n, []):
            v = needed(c) or v
        need[n] = v
        return v

    for n in names:
        needed(n)
    wraps, p = [], parents.get(BODY)
    while p is not None:
        wraps.append(p)
        p = parents.get(p)
    dels = [n for n in names if not need[n] and n not in wraps]
    return dels, wraps


def rename_map(names, parents=None, weighted=None):
    """{원래 이름: RISO 이름} — 바뀌는 것만. ②의 읽기 창과 ③의 실제 이름 변경이 같은 표를 쓴다.
    · 몸(Bip001): Biped 규칙 + 엄지 Finger5/6 · Asuka 왼손가락
    · 쌍둥이(Bip002, Pelvis 웨이트): Twin_ 이름(부위가 아닌 말) · 그 밖의 Bip00N: Partner_ 이름(뿌리는 그대로 — ③에서 삭제)
    · Root: 그대로 · 나머지 보조 뼈(프랍 포함): _clean"""
    names = list(names)
    parents = parents or {}
    core = _core_map(names)
    twin = _twin_root(names, parents, weighted) if weighted is not None else None
    tent = {}
    for n in names:
        m = _BIP_RE.match(n)
        if n == BODY:
            tent[n] = COG                                # Bip001(Max의 COM · Bip001 Prop의 부모) — 지우지 않고 COG로
        elif n in core:
            tent[n] = core[n] or n
        elif twin and (n == twin or n.startswith(twin + " ")):
            tent[n] = _twin_name(n, twin)
        elif m and m.group(1) != BODY:
            tent[n] = n if m.group(2) is None else "{}_{}".format(PARTNER, _clean(m.group(2)))
        elif n == ROOT:
            tent[n] = n
        else:
            tent[n] = _clean(n)
    out, used = {}, set(names)
    for n in names:
        new = tent[n]
        if new and new.lower() == ROOT:            # 보조 뼈 'Bone_Root' 등 — 루트와 대소문자만 다른 이름을 만들지 않는다
            new = ROOT
        if not new or new == n:
            continue
        cand, k = new, 2
        while cand in used:
            cand, k = "{}_dup{}".format(new, k), k + 1
        used.add(cand)
        out[n] = cand
    return out


# ── 아래는 Blender에서만(씬을 바꿈) ──────────────────────────────────────


