# -*- coding: utf-8 -*-
"""
core/standard_skeleton.py — 설명서 '지원하는 스켈레톤' 트리의 원본 표(Blender판 전용).

장면에 뼈를 만들지 않는다. 설명서가 이 표를 두 이름 형식으로 그려 보여 줄 뿐이다.
  JOINT   — 관절 이름: Mixamo · 3ds Max Biped를 ③에서 정리한 이름(Maya 관례 — upperArm · foreArm · toe)
  SEGMENT — 구간 이름: 언리얼 매니킨(Custom) 이름 그대로(upperarm · lowerarm · ball)
분석기는 두 형식을 모두 알아본다(skeleton_analyzer의 부위 정규식). 왼쪽(_l)만 싣고 오른쪽(_r)은 같다.
표와 실제 분석·빌드가 어긋나지 않는지는 시험(standard_skeleton 시험)이 확인한다.
"""

RECOMMENDED, JOINT, SEGMENT = "RECOMMENDED", "JOINT", "SEGMENT"
STYLES = (RECOMMENDED, JOINT, SEGMENT)
_SEG = object()          # 추천 네이밍 기본값 = 세그먼트 이름과 같음

# 오른쪽 표시 종류 — 설명서에서 아이콘으로: OK = 컨트롤 생성, LIMIT = 조건부(일부만), SKIP = 분석 제외·특수 처리
OK, LIMIT, SKIP = "OK", "LIMIT", "SKIP"

FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def _e(key, parent, joint, segment, note="", kind=OK, joint_note=None, segment_note=None,
       joint_kind=None, segment_kind=None, group="", rec=_SEG, rec_note=None):
    """표 한 줄. 이름이 None이면 그 형식에는 없는 뼈. 표시는 형식별로 달리 줄 수 있다.
    rec = 추천 네이밍 이름(기본: 세그먼트 이름과 같음) · rec_note = 추천 네이밍 표시(기본: 세그먼트 표시)."""
    seg_note = note if segment_note is None else segment_note
    return dict(key=key, parent=parent,
                names={RECOMMENDED: segment if rec is _SEG else rec, JOINT: joint, SEGMENT: segment},
                notes={RECOMMENDED: seg_note if rec_note is None else rec_note,
                       JOINT: note if joint_note is None else joint_note, SEGMENT: seg_note},
                kinds={RECOMMENDED: segment_kind or kind, JOINT: joint_kind or kind, SEGMENT: segment_kind or kind},
                group=group)


def _table():
    t = [
        # 최상위 — 관절 이름(Mixamo·Biped 정리 결과)엔 root 본이 없고 아마추어 오브젝트가 root 역할
        _e("root", None, "(Armature)", "root", joint_note="Root (아마추어 오브젝트)", segment_note="Root"),
        _e("pelvis", "root", "hip", "pelvis", "COG · Pelvis"),
        _e("spine_01", "pelvis", "spine_01", "spine_01"),        # 표시는 척추 개수로 정함(entries)
        _e("spine_02", "spine_01", "spine_02", "spine_02"),
        _e("spine_03", "spine_02", "spine_03", "spine_03"),
        _e("spine_04", "spine_03", "spine_04", "spine_04"),       # 척추 5개 옵션에서만
        _e("spine_05", "spine_04", "spine_05", "spine_05"),
        _e("neck", "spine_05", "neck", "neck_01", "Neck", rec="neck"),
        _e("head", "neck", "head", "head", "Head"),
        _e("head_end", "head", "head_end", None, "끝 본 — 분석 제외", kind=SKIP),
        _e("clavicle", "spine_05", "clavicle_l", "clavicle_l", "Clavicle"),
        _e("upperarm", "clavicle", "arm_l", "upperarm_l", "팔 FK · IK", rec="upperArm_l"),
        _e("upperarm_twist", "upperarm", "arm_twist_01_l", "upperarm_twist_01_l", "Twist", rec="upperArm_twist_01_l"),
        _e("lowerarm", "upperarm", "forearm_l", "lowerarm_l", rec="lowerArm_l"),
        _e("lowerarm_twist", "lowerarm", "forearm_twist_01_l", "lowerarm_twist_01_l", "Twist", rec="lowerArm_twist_01_l"),
        _e("hand", "lowerarm", "wrist_l", "hand_l", "Hand Set"),
    ]
    for f in FINGERS:                                   # 관절: thumb_l_01(좌우가 번호 앞) / 구간: thumb_01_l
        for n in (1, 2, 3):
            t.append(_e("%s_%d" % (f, n), "hand" if n == 1 else "%s_%d" % (f, n - 1),
                        "%s_l_%02d" % (f, n), "%s_%02d_l" % (f, n),
                        "Finger" if n == 1 else "", group="finger"))
    t += [
        _e("thigh", "pelvis", "thigh_l", "upperleg_l", "다리 FK · IK", rec="thigh_l"),
        _e("thigh_twist", "thigh", "thigh_twist_01_l", "upperleg_twist_01_l", "Twist", rec="thigh_twist_01_l"),
        _e("calf", "thigh", "calf_l", "lowerleg_l", rec="calf_l"),
        _e("calf_twist", "calf", "calf_twist_01_l", "lowerleg_twist_01_l", "Twist", rec="calf_twist_01_l"),
        _e("foot", "calf", "ankle_l", "foot_l", "Foot Set"),        # 관절 네이밍은 ankle(분석기 _FOOT_PAT: foot|ankle)
        # ball은 있어도 되고 없어도 되는 뼈(두 네이밍 모두) — 있으면 foot → ball → toe
        # (시험: ball 없으면 다리 사슬이 toe로 끝나 toe_l_CTRL이 Ball 역할, 있으면 ball_l_CTRL + 발끝 toe_l_CTRL)
        _e("ball", "foot", "(ball_l)", "(ball_l)", "Ball — 없어도 됨", kind=LIMIT),
        # (시험: toe·ball이 둘 다 없어도 빌드는 되지만 Ball 컨트롤이 생기지 않음 → 발 리그에 필수)
        _e("toe", "ball", "toe_l", "toe_l", "Toe — 필수 · ball이 없으면 Ball"),
        _e("toe_end", "toe", "toe_end_l", None, "끝 본 — 분석 제외", kind=SKIP),
        # 언리얼 IK 본 — 매니킨에 딸려 오는 참조 본(③에서 root 자리·방향으로 정리, 컨트롤은 만들지 않음)
        _e("ik_foot_root", "root", None, "ik_foot_root", "root 자리·방향으로 정렬", kind=SKIP, rec=None),
        _e("ik_foot", "ik_foot_root", None, "ik_foot_l", "언리얼 IK 본 — 분석 제외", kind=SKIP, rec=None),
        _e("ik_foot_r", "ik_foot_root", None, "ik_foot_r", "언리얼 IK 본 — 분석 제외", kind=SKIP, rec=None),   # IK 본은 좌우 한 벌
        _e("ik_hand_root", "root", None, "ik_hand_root", "root 자리·방향으로 정렬", kind=SKIP, rec=None),
        _e("ik_hand_gun", "ik_hand_root", None, "ik_hand_gun", "언리얼 IK 본 — 분석 제외", kind=SKIP, rec=None),
        _e("ik_hand", "ik_hand_gun", None, "ik_hand_l", "언리얼 IK 본 — 분석 제외", kind=SKIP, rec=None),
        _e("ik_hand_r", "ik_hand_gun", None, "ik_hand_r", "언리얼 IK 본 — 분석 제외", kind=SKIP, rec=None),
    ]
    return t


TABLE = _table()
_BY_KEY = {e["key"]: e for e in TABLE}


SPINE_OPTIONS = (3, 5)          # 설명서 옵션: 기본 3개(Mixamo·UE4 등), 5개(UE5 매니킨 등 — Spine IK·Set이 생김)
_EXTRA_SPINES = {3: ("spine_04", "spine_05"), 5: ()}


def entries(style, spines=3):
    """그 형식·척추 개수에 있는 뼈만. 부모가 없으면 있는 조상까지 올라간다(척추 3개면 neck → spine_03).
    척추 첫 마디 표시는 개수로: 5개 미만 FK만(Spine IK·Set 없음), 5개 이상 Spine FK · IK · Set."""
    skip = set(_EXTRA_SPINES.get(spines, ()))
    gone = lambda k: _BY_KEY[k]["names"][style] is None or k in skip
    out = []
    for e in TABLE:
        if gone(e["key"]):
            continue
        p = e["parent"]
        while p is not None and gone(p):
            p = _BY_KEY[p]["parent"]
        e = dict(e, parent=p)
        if e["key"] == "spine_01":
            full = spines >= 5
            e["notes"] = dict(e["notes"], **{style: "Spine FK · IK · Set" if full else "FK만 (spine 5개 미만)"})
            e["kinds"] = dict(e["kinds"], **{style: OK if full else LIMIT})
        out.append(e)
    return out


# 트리 줄(표 키) → 그림의 관절 점(목록). 트위스트·끝 본은 그 부모 관절, 손가락 마디는 그 마디,
# 손가락 줄("fingers")은 손가락 마디 전체, root(아마추어)와 IK root는 바닥 가운데 root 점,
# 언리얼 IK 본은 따라가는 손·발(오른쪽은 '@r' — 그림의 회색 점)
_DOT = {"ik_foot_root": "root", "ik_hand_root": "root", "ik_foot": "foot", "ik_foot_r": "foot@r",
        "ik_hand_gun": "hand@r", "ik_hand": "hand", "ik_hand_r": "hand@r",
        "ball": "toe", "upperarm_twist": "upperarm", "lowerarm_twist": "lowerarm", "thigh_twist": "thigh", "calf_twist": "calf",
        "head_end": "head", "toe_end": "toe"}
_NO_DOT = ()


FINGERS_ROW = "fingers"


def dots_of(key):
    """표 키 → 그림 관절 점 키 목록(없으면 빈 목록)."""
    if not key or key in _NO_DOT:
        return []
    if key == FINGERS_ROW:
        return ["%s_%d" % (f, n) for f in FINGERS for n in (1, 2, 3)]
    return [_DOT.get(key, key)]


def rows(style, fingers_open=False, spines=3):
    """트리 줄 목록: (깊이, 이름, 표시, 표시 종류, 손가락 접기 줄인지, 표 키). 손가락은 접으면 요약 한 줄."""
    es = entries(style, spines)
    kids = {}
    for e in es:
        kids.setdefault(e["parent"], []).append(e)
    out = []

    def walk(key, depth):
        finger_done = False
        for e in kids.get(key, []):
            if e["group"] == "finger" and not fingers_open:
                if not finger_done:
                    out.append((depth, "", "Finger", OK, True, FINGERS_ROW))
                    finger_done = True
                continue
            if e["group"] == "finger" and e["parent"] == "hand" and not finger_done:
                out.append((depth, "", "", OK, True, FINGERS_ROW))      # 펼쳤을 때도 접기 줄을 위에 둠
                finger_done = True
            out.append((depth, e["names"][style], e["notes"][style], e["kinds"][style], False, e["key"]))
            walk(e["key"], depth + 1)

    walk(None, 0)
    return out


def finger_summary(style):
    """손가락 접기 줄 글자 — 첫 마디 이름 예."""
    return "  ·  ".join(_BY_KEY["%s_1" % f]["names"][style] for f in ("thumb", "index"))+"  …"


# ── 표기 형식(설명서 드롭다운) — 표 원본 이름을 보여 줄 때만 바꿈 ─────────────
# 분석기가 그대로 알아보는 형식만(좌우는 끝 토큰 _l/_L). 시험: 표준 스켈레톤을 각 형식으로 바꿔 분석 결과가 같음
CASES = ("CAMEL", "PASCAL", "SNAKE", "UPPER")
_COMPOUND = {"upperarm": ("upper", "arm"), "lowerarm": ("lower", "arm"),
             "upperleg": ("upper", "leg"), "lowerleg": ("lower", "leg")}    # forearm은 한 단어(관절 네이밍 이름)
_KEEP_UPPER = {"ik": "IK"}


def case_name(name, case):
    """'upperArm_twist_01_l' 같은 이름을 표기 형식으로. 밑줄 토큰은 유지, 합성어·대소문자·좌우만 바꿈."""
    if case not in CASES or not name:
        return name
    if name.startswith("(") and name.endswith(")"):                # 선택 뼈 표시 '(ball_l)' — 괄호 안만 바꿈
        inner = name[1:-1]
        return name if inner.startswith("A") and inner == "Armature" else "(" + case_name(inner, case) + ")"
    if name.startswith("("):
        return name
    out = []
    for t in name.split("_"):
        low = t.lower()
        if low in ("l", "r"):                                      # 좌우
            out.append(low.upper() if case in ("PASCAL", "UPPER") else low)
            continue
        parts = _COMPOUND.get(low, (low,))
        if case == "CAMEL":
            out.append(parts[0] + "".join(w.capitalize() for w in parts[1:]))
        elif case == "PASCAL":
            out.append(_KEEP_UPPER.get(low) or "".join(w.capitalize() for w in parts))
        elif case == "SNAKE":
            out.append("_".join(parts))
        else:                                                      # UPPER
            out.append(low.upper())
    return "_".join(out)

