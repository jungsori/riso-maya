# -*- coding: utf-8 -*-
"""body_rig/core/biped.py — 3ds Max Biped 스켈레톤(Bip001…) 지원.

흐름(소리 결정):
  ① 계층 검사 — Bip001 계열이 보이면 Platform = 3ds Max Biped
  ② 분석   — 이름은 그대로 두고, 분석기에는 RISO 이름으로 바꿔 보이는 읽기 창(AliasReader)으로 읽힘.
             접미 없는 Biped 뿌리(Bip001)는 "통과형 제외" — 그 뼈만 건너뛰고 자식은 계속 봄
             (언리얼 IK 뼈는 가지 끝이라 하위째 빼지만, Bip001은 root와 Pelvis 사이라 하위를 빼면 몸 전체가 빠짐)
  ③ 일반화 — 실제 이름을 RISO 이름(Mixamo 정규화 관례)으로 바꾸고(Bone_ 접두도 뗌) → 단독 뿌리(Bip001) 삭제 →
             끝마디(_end) 삭제 →
             ②를 내부에서 다시 실행 → Custom 오리엔트 규칙
RISO 이름이 되면 빌드 · Retarget · Picker가 Mixamo 정규화 리그와 같은 규칙으로 동작한다.
"""
import re

PLATFORM = "biped"
MARK_RENAMED = "riso_biped_renamed"              # ③에서 이름을 바꿨는지(아마추어 오브젝트 표식)

# Biped 이름: Bip001Pelvis · Bip001LUpperArm · "Bip001 L UpperArm"(띄어쓰기) · Bip001_L_Elbow_F(보조)
_PREFIX_RE = re.compile(r"^Bip\d+")
ROOT_RE = re.compile(r"^Bip\d+$")                 # 접미 없는 Biped 뿌리 — 통과형 제외
_CORE_RE = re.compile(r"^[ _]?(?:(L|R)[ _]?)?([A-Z][A-Za-z]*?)(\d*)(Nub)?$")
_FINGERS = ("thumb", "index", "middle", "ring", "pinky")
_SIMPLE = {"Clavicle": "clavicle", "UpperArm": "upperArm", "Forearm": "foreArm", "Hand": "hand",
           "Thigh": "thigh", "Calf": "calf", "Foot": "foot"}
_AUX = {"clavicle": "collar", "upperArm": "brachium", "foreArm": "antebrachium", "hand": "palm",
        "thigh": "femur", "calf": "shank", "foot": "pes"}      # 부위와 같은 이름의 보조 뼈 → 부위 단어 없는 이름
_TWIST = {"UpArmTwist": "upperArm", "ForeTwist": "foreArm", "ThighTwist": "thigh", "CalfTwist": "calf"}


def is_biped_name(name: str) -> bool:
    return bool(_PREFIX_RE.match(name))


def is_biped_root(name: str) -> bool:
    """접미 없는 Biped 뿌리(Bip001) — 웨이트 없는 오프셋 뼈라 분석·빌드에서 통과형으로 뺀다."""
    return bool(ROOT_RE.match(name))


def detect(names) -> bool:
    """Biped 스켈레톤인지 — Bip001Pelvis(띄어쓰기·밑줄 변형 포함)가 있으면."""
    return any(re.match(r"^Bip\d+[ _]?Pelvis$", n) for n in names)


def _helper(rest: str):
    """밑줄식 보조 뼈: _L_Elbow_F → Elbow_F_l, _Leg_L_M → Leg_M_l, _L_Calf → calf_aux_l."""
    toks = [t for t in re.split(r"[ _]+", rest) if t]
    side = next((t for t in toks if t in ("L", "R")), None)
    body = [t for t in toks if t not in ("L", "R")]
    if not body:
        return None
    base = "_".join(body)
    low = base[0].lower() + base[1:]
    if low in _SIMPLE.values():                      # 핵심 부위와 같은 이름(예: _L_Calf) → 보조 뼈.
        # 트위스트 사슬의 시작이면 rename_map이 {부위}_twist_NN으로 번호를 매기고, 아니면 부위 단어 없는 이름
        # (부위 단어 calf·thigh…가 남으면 분석기가 팔다리로 잡음)
        base = _AUX.get(low, "aux_" + str(len(low))) + "_aux"
    for k, part in _TWIST.items():                   # _L_CalfTwist → calf_twist_01_l
        m = re.fullmatch(k + r"(\d*)", base)
        if m:
            base = "{}_twist_{:02d}".format(part, int(m.group(1) or 0) + 1)
    return base + ("_" + side.lower() if side else "")


_BONE_PREFIX_RE = re.compile(r"^Bone_(?=.)")       # 추가 뼈 접두(Bone_Hair001_L → Hair001_L)


def riso_name(name: str):
    """Biped 이름 → RISO 이름(Mixamo 정규화 관례). Bone_ 접두는 떼기만. 해당 없거나 뿌리(Bip001)면 None(그대로)."""
    if _BONE_PREFIX_RE.match(name):
        return _BONE_PREFIX_RE.sub("", name)
    if not is_biped_name(name) or is_biped_root(name):
        return None
    end = ""
    if name.endswith("_end"):                        # FBX 끝마디
        name, end = name[:-4], "_end"
    rest = _PREFIX_RE.sub("", name)
    if rest.startswith("_"):
        out = _helper(rest)
        return (out + end) if out else None
    m = _CORE_RE.match(rest)
    if not m:
        return None
    side, part, num, nub = m.group(1), m.group(2), m.group(3), m.group(4)
    s = ("_" + side.lower()) if side else ""
    tail = "_end" if nub else ""
    if part == "Pelvis":
        return "Pelvis" + end
    if part == "Spine":
        return "spine_{:02d}".format(int(num or 0) + 1) + tail + end
    if part == "Neck":
        return ("neck" if not num else "neck_{:02d}".format(int(num) + 1)) + tail + end
    if part == "Head":
        return "head" + ("_end" if nub else "") + end
    if part in _SIMPLE:
        return _SIMPLE[part] + s + tail + end
    if part in ("Finger", "Toe") and num:
        d, seg = int(num[0]), (int(num[1:]) + 1 if len(num) > 1 else 1)
        if part == "Finger" and d < len(_FINGERS):
            return "{}{}_{:02d}".format(_FINGERS[d], s, seg) + tail + end
        if part == "Toe":
            base = "toe" if d == 0 else "toe{}".format(d)
            return base + s + ("" if seg == 1 else "_{:02d}".format(seg)) + tail + end
    if part in _TWIST:
        return "{}_twist_{:02d}{}".format(_TWIST[part], int(num or 0) + 1, s) + tail + end
    return None


_LIMB_RE = re.compile(r"^(upperArm|foreArm|thigh|calf)_(l|r)$")
_AUX_PART = {v + "_aux": k for k, v in _AUX.items()}      # shank_aux → calf


def _twist_like(orig, tent):
    """트위스트 사슬에 들 수 있는 뼈 — 이름에 twist가 있거나, 부위와 같은 이름의 보조 뼈. 끝마디(_end)는 제외."""
    if orig.lower().endswith("_end"):
        return False
    base = tent[:-2] if tent[-2:] in ("_l", "_r") else tent
    return "twist" in orig.lower() or base in _AUX_PART


def rename_map(names, parents=None):
    """{원래 이름: RISO 이름} — 바뀌는 것만. 겹치는 새 이름은 뒤에 _dup 번호로 피함.
    parents({이름: 부모 이름})를 주면 팔다리 뼈 아래로 이어진 트위스트 사슬(보조 뼈 · Bone_HandTwist 포함)을
    계층 순서대로 {부위}_twist_01, 02 …로 다시 번호 매긴다(예: ForeTwist → ForeTwist1 → Bone_HandTwist = 01·02·03)."""
    tent = {n: (riso_name(n) or n) for n in names}
    if parents:
        kids = {}
        for n in names:
            kids.setdefault(parents.get(n), []).append(n)
        for limb in names:
            m = _LIMB_RE.match(tent[limb])
            if not m:
                continue
            part, side = m.group(1), m.group(2)
            chain, cur = [], [c for c in kids.get(limb, []) if _twist_like(c, tent[c])]
            while len(cur) == 1:                        # 한 줄로 이어진 사슬만(갈래가 생기면 거기서 멈춤)
                chain.append(cur[0])
                cur = [c for c in kids.get(cur[0], []) if _twist_like(c, tent[c])]
            for i, n in enumerate(chain, 1):
                tent[n] = "{}_twist_{:02d}_{}".format(part, i, side)
                for c in kids.get(n, []):               # 사슬 뼈의 끝마디는 그 이름 + _end
                    if c.lower().endswith("_end"):
                        tent[c] = tent[n] + "_end"
    out, used = {}, set(names)
    for n in names:
        new = tent[n]
        if not new or new == n:
            continue
        cand, k = new, 2
        while cand in used:
            cand, k = "{}_dup{}".format(new, k), k + 1
        used.add(cand)
        out[n] = cand
    return out


