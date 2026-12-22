# -*- coding: utf-8 -*-
"""body_rig/core/game_assets/genshin.py — Genshin 캐릭터 스켈레톤.

전체 128명 FBX로 확인한 구조(2026-12-18):
  Avatar_<체형>_<무기>_<이름>            ← 감싸는 뼈(웨이트 없음, NPC는 NPC_Avatar_…)
    Avatar_….001 / …_HeroEntity_Edit    ← 감싸는 뼈 2단
      Bip001 …                           ← 몸 = 3ds Max Biped
      Root                               ← Bip001과 형제. CatalystL/R가 아래에
  · 웨이트 없는 게임 시스템 뼈가 팔다리·스파인 사이에 형제로 끼어 체인을 끊는다
    (AO_ · HitObject · PRIVATE_ · CameraLook · MoveHead · Bip001 Footsteps …).
  · Male 체형은 엄지가 Bip001 Finger0이 아니라 'DMZ L/R 01~03'.
  · 보조 뼈 이름이 두 세대: '+HairS L A01'(구형) · 'Bone_HairA01_L'(신형).
    보조 뼈 이름에 몸 부위 단어(Spine · Thigh · Calf · Forearm · Clavicle …)가 들어 있으면
    분석기가 팔다리로 잡으므로, 그 단어를 부위 단어가 아닌 말로 바꿔 보인다(③에서는 실제 이름도).
  · 트위스트(위팔·아래팔·허벅지·종아리 아래 Twist 이름)는 가지가 갈라져도 모두 트위스트로 묶는다.
  · 무기 뼈(WeaponL/R · PRIVATE_Weapon… · CatalystL/R)는 웨이트가 없어도 지우지 않는다(Prop Follow 기준점).
  · 불러올 때 얹혀 있는 포즈는 ①의 포즈 초기화로 바인드 자세로 돌아간다(바인드는 바꾸지 않음).
"""
import re

from . import _biped_names as biped

GAME = "genshin"
ROOT = "root"
MARK_CLEANED = "riso_game_cleaned"            # ① 정리를 마쳤는지(아마추어 표식)

_WRAP_RE = re.compile(r"^(?:NPC_)?Avatar_")                    # 감싸는 뼈
_PROP_RE = re.compile(r"^(?:Weapon[LR]$|Catalyst[LR]$|PRIVATE_Weapon)")
_DMZ_RE = re.compile(r"^DMZ ([LR]) 0([1-3])$")                 # Male 체형의 엄지
_LIMB_RE = re.compile(r"^Bip\d+ ([LR]) (UpperArm|Forearm|Thigh|Calf)$")
_LIMB_PART = {"UpperArm": "upperArm", "Forearm": "foreArm", "Thigh": "thigh", "Calf": "calf"}

# 보조 뼈 이름 속 몸 부위 단어 → 부위가 아닌 말(Biped 보조 뼈 규칙 _AUX와 같은 말)
_NEUTRAL = (
    (re.compile(r"(?i)spine"), "Back"),
    (re.compile(r"(?i)clavicle"), "Collar"),
    (re.compile(r"(?i)upper_?arm"), "Brachium"),
    (re.compile(r"(?i)(?:fore|lower_?)arm"), "Antebrachium"),
    (re.compile(r"(?i)upper_?leg|upleg|thigh"), "Femur"),
    (re.compile(r"(?i)lower_?leg|calf|shin"), "Shank"),
    (re.compile(r"(?i)neck"), "Nape"),                          # Bone_Neck01_M → 목으로 잡히지 않게
    (re.compile(r"(?i)thumb"), "Pollex"),                       # 장갑 보조 뼈(+ThumbS) → 손가락으로 잡히지 않게
    (re.compile(r"(?i)index"), "Indicis"),
    (re.compile(r"(?i)middle"), "Medius"),
    (re.compile(r"(?i)pinky"), "Minimus"),
    (re.compile(r"(?i)(?<![a-z])ring(?![a-z])"), "Anulus"),
    (re.compile(r"(?i)(?<![a-z])twist(?![a-z])"), "Twst"),     # 팔다리 밖 트위스트 토큰(_Twist_) — 애드본으로
)


def detect(names) -> bool:
    """Genshin 스켈레톤인지 — Biped 몸 + 감싸는 Avatar_ 뼈, 또는 Genshin 시스템 뼈."""
    names = list(names)
    if not biped.detect(names):
        return False
    s = set(names)
    # 감싸는 뼈 · 시스템 뼈가 이미 빠진 파일(Pingmo · Qingping)도 — 보조 뼈 '+' 접두는 Genshin 관례
    return (any(_WRAP_RE.match(n) for n in names) or "+FlycloakRootB" in s
            or any(n.startswith("AO_Bip") for n in names) or any(n.startswith("+") for n in names))


def is_prop(name: str) -> bool:
    """무기(프랍) 뼈 — WeaponL/R · CatalystL/R · PRIVATE_Weapon…"""
    return bool(_PROP_RE.match(name))


def is_wrapper(name: str) -> bool:
    return bool(_WRAP_RE.match(name))


def is_core(name: str) -> bool:
    """Biped 몸 뼈(끝마디 Nub 포함)와 Bip001 뿌리. Footsteps · Head_Eff 같은 Biped 이름의 보조 뼈는 아님."""
    if not biped.is_biped_name(name):
        return False
    return biped.is_biped_root(name) or biped.riso_name(name) is not None


def _keep(name: str) -> bool:
    return is_core(name) or is_prop(name) or name == ROOT or bool(_DMZ_RE.match(name))


def plan_cleanup(names, parents, weighted):
    """① 정리 계획(읽기 전용) → (지울 뼈 목록, 감싸는 뼈 목록).
    지울 뼈 = 웨이트가 없고, 아래에도 웨이트 있는 뼈나 남길 뼈(몸·무기·Root)가 없는 뼈."""
    kids = {}
    for n in names:
        kids.setdefault(parents.get(n), []).append(n)
    need = {}

    def needed(n):
        if n in need:
            return need[n]
        v = n in weighted or _keep(n)
        for c in kids.get(n, []):
            v = needed(c) or v
        need[n] = v
        return v

    for n in names:
        needed(n)
    wraps = [n for n in names if is_wrapper(n)]
    dels = [n for n in names if not need[n] and n not in wraps]
    return dels, wraps


def _clean(name: str) -> str:
    """보조 뼈 이름 정리: '+' · 'Bone_' 떼기, 띄어쓰기 → '_', 몸 부위 단어 → 부위가 아닌 말."""
    s = name[1:] if name.startswith("+") else name
    s = re.sub(r"^Bone_(?=.)", "", s)
    s = re.sub(r"\s+", "_", s.strip())
    for pat, rep in _NEUTRAL:
        s = pat.sub(rep, s)
    return s or name


def _is_twist(name: str) -> bool:
    return "twist" in name.lower() and not is_core(name) and not is_prop(name)


def rename_map(names, parents=None):
    """{원래 이름: RISO 이름} — 바뀌는 것만. ②의 읽기 창과 ③의 실제 이름 변경이 같은 표를 쓴다.
    · 몸(Bip001 …): Biped 규칙(biped.riso_name)
    · DMZ L/R 01~03: thumb_l_01~03
    · 팔다리 트위스트: 위팔·아래팔·허벅지·종아리 아래로 Twist 이름이 이어진 뼈 전부(가지 포함) → {부위}_twist_NN_{l/r}
    · 무기 뼈 · Root: 그대로
    · 나머지 보조 뼈: _clean
    겹치는 새 이름은 뒤에 _dup 번호로 피한다."""
    names = list(names)
    parents = parents or {}
    kids = {}
    for n in names:
        kids.setdefault(parents.get(n), []).append(n)
    tent = {}
    for n in names:
        m = _DMZ_RE.match(n)
        if m:
            tent[n] = "thumb_{}_{:02d}".format(m.group(1).lower(), int(m.group(2)))
        elif is_core(n):
            tent[n] = biped.riso_name(n) or n
        elif is_prop(n) or n == ROOT or is_wrapper(n):
            tent[n] = n
        else:
            tent[n] = _clean(n)
    for limb in names:                                     # 팔다리 트위스트 — 넓이 우선(부모가 먼저 번호)
        m = _LIMB_RE.match(limb)
        if not m:
            continue
        side, part = m.group(1).lower(), _LIMB_PART[m.group(2)]
        order, queue = [], [c for c in kids.get(limb, []) if _is_twist(c)]
        while queue:
            c = queue.pop(0)
            order.append(c)
            queue.extend(x for x in kids.get(c, []) if _is_twist(x))
        for i, c in enumerate(order, 1):
            tent[c] = "{}_twist_{:02d}_{}".format(part, i, side)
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


