# -*- coding: utf-8 -*-
"""body_rig/core/game_assets/starrail.py — Honkai: Star Rail 캐릭터 스켈레톤(콜라보 캐릭터 포함).

전체 93명 FBX로 확인한 구조(2026-12-18):
  Art_<이름>_00                    ← 감싸는 뼈(웨이트 없음) → 삭제
    Main                           ← 원점의 진짜 루트(웨이트 없음) → 이름을 Root로
      Root_M                       ← 골반(엉덩이 높이, 웨이트 있음)
        Spine1_M → Spine2_M → Chest_M → Neck_M → Head_M
          Scapula → Shoulder → Elbow → Wrist   (쇄골 · 위팔 · 아래팔 · 손, 접미 _L/_R)
        Hip → Knee → Ankle → Toes              (허벅지 · 종아리 · 발 · 발가락)
  · 손가락: ThumbFinger1~3 · Index/Middle/Ring/PinkyFinger1~3
  · 팔다리 트위스트: ShoulderPart1 · ElbowPart1 · HipPart1 · KneePart1 — 모두 구간의 정확히 절반 지점
  · 몸 뼈에 웨이트가 없는 캐릭터가 있다(Part 뼈가 대신 가짐) — 몸 뼈는 절대 지우지 않는다.
  · 얼굴: Head_M 아래 joint_skin_GRP(→ joint_face) 70~75개 — 컨트롤 미지원(소리 결정). 뼈는 그대로 두고
    분석 목록 끝 '제외됨'으로만 보인다. 정리(삭제) · 이름 변경도 하지 않는다(나중 페이셜 설계용).
  · 무기는 웨이트 있는 실제 메쉬 뼈 — 무기 루트 아래 전체를 프랍 하나로(분석기의 프랍 규칙).
  · 보조 뼈는 '_JNT' 접미가 대부분. 이름 속 몸 부위 단어는 부위가 아닌 말로 바꿔 보인다(③에서는 실제 이름도).
    끝의 '_JNT'는 떼어 낸다(보조 뼈 · 프랍, 얼굴 묶음은 제외) — 93명 전체에서 뗀 뒤 겹치는 이름 0건.
  · FBX는 Trident 툴로 만든 것이라 끝 노드(Takes)의 종료 표시가 빠져 있어, Blender의 새 FBX 임포터로는
    열리지 않는다(예전 임포터는 열림). RISO 밖의 파일 문제 — 고치지 않고 알고만 있는다.
  · 불러오면 바로 바인드 A-포즈(얹힌 포즈 없음). 같이 오는 뼈 길이 맞춤 스크립트(.py)는 필요 없다.
"""
import re

from .genshin import _NEUTRAL as _NEUTRAL_BASE

GAME = "starrail"
ROOT = "root"
MAIN = "Main"
FACE_ROOT = "joint_skin_GRP"
MARK_CLEANED = "riso_game_cleaned"

_WRAP_RE = re.compile(r"^Art_")
_SIDE = {"L": "l", "R": "r"}
_CORE_C = {"Root_M": "Pelvis", "Spine1_M": "spine_01", "Spine2_M": "spine_02", "Chest_M": "spine_03",
           "Neck_M": "neck", "Head_M": "head"}
_CORE_S = {"Scapula": "clavicle", "Shoulder": "upperArm", "Elbow": "foreArm", "Wrist": "hand",
           "Hip": "thigh", "Knee": "calf", "Ankle": "foot", "Toes": "toe"}
_LIMB_RE = re.compile(r"^(Scapula|Shoulder|Elbow|Wrist|Hip|Knee|Ankle|Toes)_([LR])$")
_FINGER_RE = re.compile(r"^(Thumb|Index|Middle|Ring|Pinky)Finger([1-3])_([LR])$")
_TWIST_RE = re.compile(r"^(Shoulder|Elbow|Hip|Knee)Part1_([LR])$")
_TWIST_PART = {"Shoulder": "upperArm", "Elbow": "foreArm", "Hip": "thigh", "Knee": "calf"}

# 보조 뼈 이름 속 몸 부위 단어 → 부위가 아닌 말(Genshin 규칙 + 스타레일 관절 이름)
_NEUTRAL = _NEUTRAL_BASE + (
    (re.compile(r"(?i)scapula"), "Omo"),
    (re.compile(r"(?i)shoulder"), "Humerus"),
    (re.compile(r"(?i)elbow"), "Cubitus"),
    (re.compile(r"(?i)wrist"), "Carpus"),
    (re.compile(r"(?i)ankle"), "Tarsus"),
    (re.compile(r"(?i)knee"), "Genu"),
    (re.compile(r"(?i)(?<![a-z])hips?(?![a-z])"), "Coxa"),
    (re.compile(r"(?i)chest"), "Pectus"),
    (re.compile(r"(?i)pelvis"), "Coxa"),
    (re.compile(r"(?i)(?<![a-z])head(?![a-z])"), "Caput"),
    (re.compile(r"(?i)(?<![a-z])toes?(?![a-z])"), "Digit"),
    (re.compile(r"(?i)(?<![a-z])root(?![a-z])"), "Base"),
)


def detect(names) -> bool:
    s = set(names)
    return {"Root_M", "Spine1_M", "Chest_M", "Scapula_L", "Wrist_L", "Ankle_L"} <= s and \
        (MAIN in s or FACE_ROOT in s or any(_WRAP_RE.match(n) for n in s))


def is_core(name: str) -> bool:
    return name in _CORE_C or bool(_LIMB_RE.match(name)) or bool(_FINGER_RE.match(name))


def is_prop(name: str) -> bool:
    from ..skeleton_analyzer import is_prop_bone
    return is_prop_bone(name)


def _face_set(names, parents):
    kids = {}
    for n in names:
        kids.setdefault(parents.get(n), []).append(n)
    out, st = set(), [FACE_ROOT] if FACE_ROOT in set(names) else []
    while st:
        x = st.pop()
        out.add(x)
        st.extend(kids.get(x, []))
    return out


def _wrappers(names, parents):
    """Main 위로 올라가는 조상(Art_…) — 감싸는 뼈."""
    out, p = [], parents.get(MAIN)
    while p is not None:
        out.append(p)
        p = parents.get(p)
    return [w for w in out if _WRAP_RE.match(w)]


def plan_cleanup(names, parents, weighted):
    """① 정리 계획 → (지울 뼈, 감싸는 뼈). 지울 뼈 = 웨이트가 없고 아래에도 없는 뼈.
    남김: 몸 뼈(웨이트가 없어도) · Root/Main · 얼굴 묶음 전체 · 프랍 이름 뼈 · 트위스트(Part1)."""
    names = list(names)
    kids = {}
    for n in names:
        kids.setdefault(parents.get(n), []).append(n)
    face = _face_set(names, parents)
    wraps = _wrappers(names, parents)
    need = {}

    def keep(n):
        return (is_core(n) or n in (MAIN, ROOT) or n in face or is_prop(n) or bool(_TWIST_RE.match(n)))

    def needed(n):
        if n in need:
            return need[n]
        v = n in weighted or keep(n)
        for c in kids.get(n, []):
            v = needed(c) or v
        need[n] = v
        return v

    for n in names:
        needed(n)
    dels = [n for n in names if not need[n] and n not in wraps]
    return dels, wraps


_JNT_RE = re.compile(r"_JNT$")


def _strip_jnt(name: str) -> str:
    """끝의 '_JNT' 접미를 뗀다(뗀 뒤 비면 그대로)."""
    return _JNT_RE.sub("", name) or name


def _clean(name: str) -> str:
    s = name
    for pat, rep in _NEUTRAL:
        s = pat.sub(rep, s)
    return _strip_jnt(s or name)


def rename_map(names, parents=None):
    """{원래 이름: RISO 이름} — 바뀌는 것만. ②의 읽기 창과 ③의 실제 이름 변경이 같은 표를 쓴다.
    몸 · 손가락 · 팔다리 트위스트(Part1)는 RISO 이름, 얼굴 묶음 · Root는 그대로, 프랍은 '_JNT'만 떼고,
    나머지 보조 뼈는 _clean(부위 단어 바꿈 + '_JNT' 뗌)."""
    names = list(names)
    parents = parents or {}
    face = _face_set(names, parents)
    tent = {}
    for n in names:
        if n in _CORE_C:
            tent[n] = _CORE_C[n]
        elif n == MAIN:
            tent[n] = ROOT
        elif _LIMB_RE.match(n):
            m = _LIMB_RE.match(n)
            tent[n] = "{}_{}".format(_CORE_S[m.group(1)], _SIDE[m.group(2)])
        elif _FINGER_RE.match(n):
            m = _FINGER_RE.match(n)
            tent[n] = "{}_{}_{:02d}".format(m.group(1).lower(), _SIDE[m.group(3)], int(m.group(2)))
        elif _TWIST_RE.match(n):
            m = _TWIST_RE.match(n)
            tent[n] = "{}_twist_01_{}".format(_TWIST_PART[m.group(1)], _SIDE[m.group(2)])
        elif n in face or n == ROOT or _WRAP_RE.match(n):
            tent[n] = n
        elif is_prop(n):
            tent[n] = _strip_jnt(n)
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


