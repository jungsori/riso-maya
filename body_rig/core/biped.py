# -*- coding: utf-8 -*-
"""core/biped.py — 3ds Max Biped 스켈레톤(Bip001…)을 RISO 이름으로 정리(러프판).

Blender판(0.14.5)의 규칙을 따른다. 다만 Maya판은 ② 읽기 창(AliasReader) 대신
③이 이름을 먼저 바꾸고 ①②를 다시 돌린 뒤 Custom과 같은 엔진으로 일반화한다.

· biped_rename_plan(entries) — 순수 함수. entries = [(짧은 이름, 부모 짧은 이름 또는 None)]
  (계층 위에서 아래 순서) → {옛 이름: 새 이름}. Maya는 FBX를 불러올 때 이름의 띄어쓰기를
  밑줄로 바꾸므로 `Bip001_L_UpperArm`·`Bip001LUpperArm`을 같이 받는다.
· is_biped_name / is_passthrough_root / is_end_leaf — 판정(순수).
· cleanup_in_scene(root_long, log) — 장면에서 이름 바꾸기 → 뿌리·끝마디 삭제(웨이트 없는 것).
"""

import re

PREFIX_RE = re.compile(r"^Bip\d+_?", re.IGNORECASE)
PELVIS_RE = re.compile(r"^Bip\d+_?Pelvis$", re.IGNORECASE)
ROOT_RE = re.compile(r"^Bip\d+$", re.IGNORECASE)
END_RE = re.compile(r"(Nub|_end|Footsteps)$", re.IGNORECASE)
RENAMED_ATTR = "rigBipedRenamed"           # 이름 정리를 마친 최상위 뼈의 표식

_FINGERS = ("thumb", "index", "middle", "ring", "pinky")
# 붙여 쓴 부위 이름(소문자, 밑줄 없음) → RISO 이름
_LIMB = {"clavicle": "clavicle", "upperarm": "upperArm", "forearm": "foreArm", "hand": "hand",
         "thigh": "thigh", "calf": "calf", "foot": "foot"}
# 트위스트 이름의 부위 단어 → RISO 부위
_TWIST_PART = (("uparm", "upperArm"), ("upperarm", "upperArm"), ("fore", "foreArm"), ("hand", "foreArm"),
               ("thigh", "thigh"), ("calf", "calf"))
# 사슬이 아닌 보조 뼈 — 부위 단어가 남으면 분석기가 두 번째 팔다리로 잡으므로 다른 말로
_AUX = {"upperArm": "brachium_aux", "foreArm": "antebrachium_aux", "thigh": "femur_aux", "calf": "shank_aux"}


def is_biped_name(name):
    """Biped 골반 이름인지(Bip001Pelvis, Bip001_Pelvis …)."""
    return bool(PELVIS_RE.match(name or ""))


def is_passthrough_root(name):
    """접미 없는 Biped 뿌리(Bip001)."""
    return bool(ROOT_RE.match(name or ""))


def is_end_leaf(name):
    """FBX 끝마디·발자국 더미(…Nub, …_end, …Footsteps)."""
    return bool(END_RE.search(name or ""))


def _split_side(rest):
    """'L_UpperArm'·'LUpperArm'·'Leg_L_M' → ('l', 'UpperArm' / 'Leg_M'). 좌우가 없으면 ('', rest)."""
    toks = [t for t in rest.split("_") if t]
    for i, t in enumerate(toks):
        if t in ("L", "R"):
            return t.lower(), "_".join(toks[:i] + toks[i + 1:])
    m = re.match(r"^([LR])(?=[A-Z])(.*)$", rest)
    if m:
        return m.group(1).lower(), m.group(2)
    return "", rest


def _std_name(body, side, counts):
    """좌우를 뗀 Biped 부위 이름 → RISO 이름(트위스트·보조 뼈 제외). 모르면 None."""
    key = body.replace("_", "").lower()
    s = "_" + side if side else ""
    if key == "pelvis":
        return "Pelvis"
    m = re.match(r"^spine(\d*)$", key)
    if m:
        return "spine_%02d" % ((int(m.group(1)) if m.group(1) else 0) + 1)
    m = re.match(r"^neck(\d*)$", key)
    if m:
        n = int(m.group(1)) if m.group(1) else 0
        return "neck" if counts.get("neck", 0) <= 1 else "neck_%02d" % (n + 1)
    if key == "head":
        return "head"
    if key in _LIMB:
        return _LIMB[key] + s
    # Maya가 같은 부모 아래 같은 이름에 붙이는 중복 번호(Bip001_L_Calf1) — 팔다리 부위만
    m = re.match(r"^(%s)\d+$" % "|".join(_LIMB), key)
    if m:
        return _LIMB[m.group(1)] + s
    m = re.match(r"^finger(\d)(\d?)$", key)
    if m and int(m.group(1)) < len(_FINGERS):
        seg = int(m.group(2)) if m.group(2) else 0
        return "%s%s_%02d" % (_FINGERS[int(m.group(1))], s, seg + 1)
    m = re.match(r"^toe(\d)(\d?)$", key)
    if m:
        t, seg = int(m.group(1)), (int(m.group(2)) if m.group(2) else 0)
        return ("toe" + s) if (t == 0 and seg == 0) else "toe%s_%d%d" % (s, t, seg)
    return None


def _twist_part(body):
    key = body.replace("_", "").lower()
    if "twist" not in key:
        return None
    for word, part in _TWIST_PART:
        if word in key:
            return part
    return None


def biped_rename_plan(entries):
    """entries = [(이름, 부모 이름 또는 None)] 계층 위→아래 순서 → {옛: 새}(바뀌는 것만).
    겹치면 뒤에 _dup2 … 를 붙인다."""
    parent = dict(entries)
    order = [n for n, _p in entries]
    info = {}                                     # 이름 → (side, body) (Biped 이름만)
    for n in order:
        if PREFIX_RE.match(n) and not is_passthrough_root(n) and not is_end_leaf(n):   # 끝마디는 지울 것이라 제외
            info[n] = _split_side(PREFIX_RE.sub("", n, count=1))
    counts = {"neck": sum(1 for side, body in info.values() if re.match(r"^neck\d*$", body.replace("_", "").lower()))}

    plan = {}
    # ① 표준 부위(트위스트가 아닌 것). 같은 이름 후보가 여럿이면(Maya는 FBX의 띄어쓰기를 밑줄로
    #    바꿔서 표준 `Bip001 L Calf`와 보조 `Bip001_L_Calf`가 같은 꼴이 된다) 다음 부위를 자식으로
    #    가진 뼈(종아리 → 발)가 표준, 나머지는 보조 뼈로(③에서 처리)
    cand = {}
    for n in order:
        if n not in info:
            continue
        side, body = info[n]
        if _twist_part(body):
            continue
        new = _std_name(body, side, counts)
        if new is not None:
            cand.setdefault(new, []).append(n)
    std_of = dict((n, new) for new, ns in cand.items() for n in ns)
    nxt = {"clavicle": "upperArm", "upperArm": "foreArm", "foreArm": "hand", "thigh": "calf", "calf": "foot"}
    for new, ns in cand.items():
        pick = ns[0]
        if len(ns) > 1:
            base, _sep, side = new.rpartition("_") if new.endswith(("_l", "_r")) else (new, "", "")
            want = nxt.get(base)
            if want:
                want = want + ("_" + side if side else "")
                for n in ns:
                    if any(parent.get(c) == n and std_of.get(c) == want for c in order):
                        pick = n
                        break
        plan[pick] = new

    # ② 트위스트 사슬 — (부위, 좌우)마다 계층 순서로 번호. 트위스트의 부모가 같은 부위의
    #    보조 뼈(예: Bip001_L_Calf 아래 Bip001_L_CalfTwist)면 그 보조 뼈가 사슬 첫 마디
    chains = {}
    for n in order:
        if n not in info:
            continue
        side, body = info[n]
        part = _twist_part(body)
        if part is None and n.startswith("Bone_"):
            continue
        if part is None:
            continue
        p = parent.get(n)
        if p in info and p not in plan and _std_name(info[p][1], info[p][0], counts) == \
                "%s%s" % (part, "_" + side if side else ""):
            chains.setdefault((part, side), [])
            if p not in chains[(part, side)]:
                chains[(part, side)].append(p)
        chains.setdefault((part, side), []).append(n)
    # Bone_…Twist… 도 같은 부위 사슬에(가장 가까운 사슬 조상의 부위)
    for n in order:
        if not n.startswith("Bone_") or "twist" not in n.lower():
            continue
        side_tok = re.search(r"_([LR])$", n)
        side = side_tok.group(1).lower() if side_tok else ""
        p = parent.get(n)
        while p is not None:
            hit = [k for k, v in chains.items() if p in v]
            if hit:
                chains[hit[0]].append(n)
                break
            p = parent.get(p)
    for (part, side), members in chains.items():
        s = "_" + side if side else ""
        for i, n in enumerate(members, start=1):
            plan[n] = "%s_twist_%02d%s" % (part, i, s)

    # ③ 남은 Biped 이름: 같은 부위의 보조 뼈 → 부위 단어 없는 이름, 그 밖(보정용 등) → 몸통_좌우
    for n in order:
        if n not in info or n in plan:
            continue
        side, body = info[n]
        s = "_" + side if side else ""
        std = _std_name(body, side, counts)
        if std is not None:
            base = std[:-len(s)] if s and std.endswith(s) else std
            plan[n] = _AUX.get(base, base + "_aux") + s
        else:
            plan[n] = body + s

    # ④ Bone_ 접두 삭제(사슬에 안 든 것)
    for n in order:
        if n.startswith("Bone_") and n not in plan:      # 끝 이름이어도 — 웨이트가 있으면 남는 뼈라
            plan[n] = n[len("Bone_"):]

    # 겹침 처리 — 바뀌지 않는 이름과도 겹치지 않게
    used = set(n for n in order if n not in plan)
    out = {}
    for n in order:
        if n not in plan:
            continue
        new, k = plan[n], 2
        while new in used:
            new = "%s_dup%d" % (plan[n], k)
            k += 1
        used.add(new)
        if new != n:
            out[n] = new
    return out


# ── Maya 동작 ─────────────────────────────────────────────────────────
def _joint_entries(root_long):
    import maya.cmds as cmds
    joints = [root_long] + (cmds.listRelatives(root_long, allDescendents=True, type="joint", fullPath=True) or [])
    joints = sorted(set(joints), key=lambda j: j.count("|"))
    out = []
    for j in joints:
        p = (cmds.listRelatives(j, parent=True, fullPath=True) or [None])[0]
        out.append((j.split("|")[-1], p.split("|")[-1] if p else None, j))
    return out


def cleanup_in_scene(root_long, log):
    """이름 정리 → 뿌리(Bip001)·끝마디 삭제(웨이트 없는 것만). → (새 최상위 긴 이름, 바꾼 수, 지운 수)."""
    import maya.cmds as cmds
    from .builder.common import joint_has_skin_weights
    ents = _joint_entries(root_long)
    uuid = {e[0]: cmds.ls(e[2], uuid=True)[0] for e in ents}
    plan = biped_rename_plan([(e[0], e[1]) for e in ents])
    for old, new in plan.items():
        node = (cmds.ls(uuid[old], long=True) or [None])[0]
        if node:
            cmds.rename(node, new)
    removed = 0
    top_uuid = uuid[ents[0][0]]
    # 끝마디(자식 없음·웨이트 없음)
    for e in reversed(ents):
        node = (cmds.ls(uuid[e[0]], long=True) or [None])[0]
        if not node or not is_end_leaf(e[0]):
            continue
        if cmds.listRelatives(node, children=True, type="joint"):
            continue
        if joint_has_skin_weights(node.split("|")[-1]):
            continue
        cmds.delete(node)
        removed += 1
    # 접미 없는 뿌리(Bip001) — 자식은 그 부모 아래로(위치·방향 그대로)
    for e in ents:
        if not is_passthrough_root(e[0]):
            continue
        node = (cmds.ls(uuid[e[0]], long=True) or [None])[0]
        if not node or joint_has_skin_weights(node.split("|")[-1]):
            continue
        par = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
        kid_uuids = [cmds.ls(k, uuid=True)[0] for k in (cmds.listRelatives(node, children=True, fullPath=True) or [])]
        for ku in kid_uuids:
            k = cmds.ls(ku, long=True)[0]
            if par:
                cmds.parent(k, par)
            else:
                cmds.parent(k, world=True)
        if uuid[e[0]] == top_uuid:
            # 최상위였다면 옮겨진 첫 자식 뼈가 새 최상위
            for ku in kid_uuids:
                k = (cmds.ls(ku, long=True) or [None])[0]
                if k and cmds.nodeType(k) == "joint":
                    top_uuid = ku
                    break
        cmds.delete(node)
        removed += 1
    top = cmds.ls(top_uuid, long=True)[0]
    return top, len(plan), removed
