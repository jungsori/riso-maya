# -*- coding: utf-8 -*-
"""RisoRig → PickerDocument (순수 Python).

배치 기본값: 캐릭터가 이쪽을 보는 정면 기준. 캐릭터 왼쪽(_l)이 화면 오른쪽(+x).
- Body  페이지: A-pose. 어깨·골반 점과 팔(45°)·다리 방향으로 뼈대 점을 먼저 정하고,
               버튼과 뒤의 마네킹 실루엣을 같은 점에서 만듭니다(리그마다 어긋나지 않게).
               손가락은 손바닥 원을 중심으로 riso_finger_{lr}_fingers 순서대로 부채꼴.
               왼쪽 위에 묶음 버튼(All·Body·Arms·Hands·Legs), 오른쪽 위에 Set 컨트롤.
- Addbone: 항상 별도 'Addbone' 페이지. 버튼마다 extra["riso_group"]="addbone" 표시를 달아
  피커가 숨길 수 있게 합니다.
- Extra 페이지: Deform(Head Lattice 등), 배치 규칙 밖 컨트롤(riso_other 포함).
대상 이름은 네임스페이스 없이 저장합니다(피커가 실행 시 붙임).
"""
from __future__ import absolute_import

import math
import re

from ..core.model import PickerDocument, PickerItem, PickerPage

BODY_PAGE = "Body"
EXTRA_PAGE = "Extra"
ADDBONE_PAGE = "Addbone"
TAG_KEY = "riso_group"          # item.extra 키: 어느 묶음의 버튼인지
TAG_ADDBONE = "addbone"
ROLE_KEY = "riso_role"          # item.extra 키: 특별한 역할의 버튼
ROLE_ALL = "all"                # All 버튼 — Addbone을 숨기면 Addbone 컨트롤을 빼고 선택
ROLE_IKFK = "ikfk"              # IK/FK 전환 스크립트 버튼(피커가 만든 것)
ROLE_MATCH = "match"            # IK/FK 맞추기 스크립트 버튼(피커가 만든 것, Blender판과 같은 JSON)
# 바닥 양쪽 구석, 부위마다 한 열(안 B): (부위, 전환 라벨, 방향). 전환 속성이 없는 부위는 열 전체를 비움.
IKFK_BUTTONS = (("arm_r", "IKFK_Arm_R", "r"), ("arm_l", "IKFK_Arm_L", "l"),
                ("leg_r", "IKFK_Leg_R", "r"), ("leg_l", "IKFK_Leg_L", "l"))
MATCH_BUTTONS = (("ik_to_fk", "Match IK to FK"), ("fk_to_ik", "Match FK to IK"))
SCRIPT_COL_W = 82.0                                   # 열 폭 = 가장 긴 라벨 "Match IK to FK"의 label_width
SCRIPT_COLUMNS = {"arm_r": -326.0, "leg_r": -234.0, "leg_l": 152.0, "arm_l": 244.0}   # 열 왼쪽 x(기준 × k)
SCRIPT_TOP = 558.0                                    # 첫 행 중심 y(기준 × k)
SCRIPT_ROW = 24.0                                     # 행 간격(배율과 상관없이)
SCRIPT_H = 20.0
SCRIPT_CLEAR = 4.0                                    # 발가락 줄 등 위 버튼과 띄울 간격
_SAFE_ATTR = re.compile(r"^[A-Za-z0-9_|]+\.[A-Za-z0-9_]+$")


def ikfk_code(attr):
    """전환 속성("컨트롤.속성")을 0 ↔ 1로 바꾸는 MEL. 0.5 이상이면 0, 아니면 1. 속성 이름이 이상하면 None."""
    if not attr or not _SAFE_ATTR.match(attr):
        return None
    return ('string $a = $ns + "%s";\n'
            'setAttr $a (`getAttr $a` >= 0.5 ? 0 : 1);' % attr)

def match_code(pid, mode):
    """맞추기 버튼 코드 — Blender판과 글자 하나까지 같아야 같은 JSON에서 생성 버튼으로 인식한다.
    부위·방향이 허용 값이 아니면 None."""
    if pid not in ("arm_l", "arm_r", "leg_l", "leg_r") or mode not in ("ik_to_fk", "fk_to_ik"):
        return None
    return ("# RISO Picker: IK/FK match (generated)\n"
            "from riso_picker import match\n"
            "match.run(ns, '%s', '%s')" % (pid, mode))


COLORS = {
    "l": "#4E86D9", "l_ik": "#3A63A8",
    "r": "#D9574E", "r_ik": "#A83E38",
    "c": "#D9B44E", "c_ik": "#B08C2E",
    "set": "#6FA86A", "global": "#9A7BC9",
    "addbone": "#4FA89C", "deform": "#C77DB0", "other": "#7D7D7D",
}

_KNOWN_KINDS = ("arm", "leg", "finger", "spine", "head", "eye")
LAYOUT = "apose-6"   # apose-6: apose-5 + Addbone 표시(묶음 표시)·별도 페이지 옵션
ALL_EXCLUDED_GLOBALS = ("master_set", "set_parent", "tier1", "tier1_sub")

# A-pose 치수(장면 단위). 화면 오른쪽 = 캐릭터 왼쪽.
ARM_ANGLE = 45.0            # 어깨에서 아래로 내려가는 각도(도)
ARM_FK_START, ARM_FK_END = 26.0, 168.0
FINGER_R = 3.5
# 손가락 축(뿌리 → 끝). 기본 배경 그림(resources/body_default.svg)의 캐릭터 왼손에서 잰 값,
# 오른손은 x를 뒤집습니다. 마디 버튼은 이 축 위에, IK·PV는 손끝 너머에 놓습니다.
FINGER_AXES = (
    ("thumb", (171.0, 316.0), (168.0, 349.25)),
    ("index", (197.4, 315.5), (236.75, 358.6)),
    ("middle", (209.9, 306.1), (251.75, 351.1)),
    ("ring", (218.0, 294.9), (258.6, 334.9)),
    ("pinky", (223.6, 283.0), (251.75, 308.6)),
)
FINGER_FRAC = (0.22, 0.85)      # 마디를 나눠 넣는 축 구간(뿌리 0 ~ 끝 1)
PALM_C = (190.0, 287.0)         # 손바닥 중심(캐릭터 왼손)
DEFAULT_BACKGROUND = "body_default.svg"
BACKGROUND_RECT = [-324.0, 6.0, 648.0, 611.0]   # 기준 SVG viewBox와 같음
BACKGROUND_OPACITY = 0.5
# ---- 고정 기준점 (모든 RISO 리그에서 같은 자리. 기본 배경 SVG도 이 좌표에 맞춰 그림) ----
HEAD_C, HEAD_R = (0.0, 76.0), 30.0
NECK_SPAN = (103.0, 131.0)      # 목 버튼을 개수만큼 나눠 넣는 구간
SPINE_SPAN = (136.0, 202.0)     # 스파인 FK·IK를 개수만큼 나눠 넣는 구간(아래→위)
CLAV_Y, ARM_SET_Y = 118.0, 100.0
SHOULDER_X, SHOULDER_Y = 44.0, 134.0   # 스파인 IK 원(x=-34)과 팔 FK1이 겹치지 않는 어깨 위치
COG_Y, COG_SUB_Y = 220.0, 242.0
PELVIS_Y, PELVIS_SUB_Y = 266.0, 286.0
TORSO_TOP, TORSO_BOTTOM = 116.0, 300.0
HIP_X, HIP_Y = 28.0, 308.0
ROOT_Y, ROOT_SUB_Y = 570.0, 598.0
# 팔·다리 버튼 자리(캐릭터 오른쪽 = 화면 왼쪽 기준, 왼쪽은 x를 뒤집음).
# 소리가 Maya에서 직접 맞춘 배치(picker.json)를 그대로 옮긴 값 — 관절 높이마다 가로 한 줄,
# FK는 몸 쪽·IK 계열은 바깥쪽, 같은 줄 버튼 사이는 바짝(약 3~5).
ARM_SLOTS = {
    "clavicle": (-44.0, 118.0),
    "fk": ((-58.0, 144.0), (-108.0, 195.0), (-162.0, 253.0)),   # 어깨 · 팔꿈치 · 손목 줄의 FK
    "finger_anim": (-262.0, 388.0),
}
LEG_SLOTS = {
    "fk": ((-28.0, 308.0), (-41.0, 395.0), (-54.0, 501.0)),     # 엉덩이 · 무릎 · 발목 줄의 FK
    "ball": (-54.0, 525.0),          # 앞발(ball)
    "toe": (-54.0, 549.0),           # 발가락 하나짜리 toe
    "toe_digits": (-54.0, 573.0),    # 발가락 다섯 개 줄 — 엄지가 FK 열, 나머지는 바깥쪽으로
}
# 발가락 다섯 개(소리 배치 기준 이름). 컨트롤 이름에 이 단어가 있으면 그 자리로.
TOE_DIGITS = (("thumb", "Toe_b"), ("index", "Toe_i"), ("middle", "Toe_m"), ("ring", "Toe_r"), ("pinky", "Toe_p"))
TOE_GAP = 2.0
# 스파인·목이 많을 때 전체 배치를 같은 비율로 넓힘(A 방식). 글자가 보이는 최소 버튼 높이·사이.
ROW_MIN_H, ROW_MIN_GAP = 14.0, 2.0
MAX_LAYOUT_SCALE = 2.0
TOE_COL_STEP, TOE_ROW_STEP = 12.0, 11.0   # 여러 마디 발가락: 발가락 줄 간격(가로) · 마디 간격(세로)
# 관절 줄마다 FK 바깥쪽으로 붙여 놓을 순서(역할, 라벨). IK 계열은 모두 "IK"로 표기.
# 없는 역할은 건너뛰고 다음 버튼이 FK 쪽으로 당겨집니다.
LIMB_ROWS = (
    (("ik_root", "IK"),),
    (("ik_mid", "IK"), ("pv", "PV")),
    (("ik", "IK"), ("set", "Set")),
)
ROW_GAP = 4.0   # 같은 줄 버튼 사이(소리 배치 기준 3.5~5.5)
# 글자 길이로 버튼 폭(UI는 실제 글꼴로 다시 맞춤). 글자당 5.0은 Maya 실제 폭(IKroot 39 등)에 맞춘 값.
LABEL_CHAR_W, LABEL_PAD, LABEL_MIN_W = 5.0, 12.0, 24.0
LEG_DIR = (0.15, 1.0)
LEG_LEN = 175.0


class _Page(object):
    """좌표는 버튼 중심(cx, cy)으로 받아 왼쪽 위 기준으로 저장합니다."""

    def __init__(self, name, counter, scale=1.0):
        self.page = PickerPage(name)
        self._counter = counter
        self.scale = scale       # 기준 좌표에 곱할 배율(버튼 크기는 그대로)

    def put(self, cx, cy, w, h, label, targets, color, shape="rect", tag=None, role=None, anchor=None, raw=False,
            group=False, script=None):
        """cx, cy: 기준 좌표(배율을 곱함). raw=True면 이미 배율이 적용된 최종 좌표
        (기준 자리에서 일정 간격으로 붙여 놓는 버튼 — 배율이 커져도 사이가 벌어지지 않게).
        group=True: 묶음 버튼(사슬 이름·그룹_all 등) — 대상이 하나여도 컨트롤 색을 따르지 않고 팔레트 색 유지."""
        targets = [t for t in targets if t]
        if not targets and script is None:     # 스크립트 버튼은 대상 없이도 만듦
            return None
        if not raw:
            cx, cy = cx * self.scale, cy * self.scale
        if shape == "rect" and label:
            w = label_width(label)
        self._counter[0] += 1
        # 컨트롤 하나짜리 버튼은 실제 컨트롤 색을 따라갑니다(묶음 버튼은 팔레트 색 유지).
        item = PickerItem("item_%04d" % self._counter[0], label=label, targets=targets,
                          pos=(cx - w / 2.0, cy - h / 2.0), size=(w, h), color=color, shape=shape,
                          color_link=(len(targets) == 1 and not group))
        if script is not None:
            item.action = "script"
            item.extra["script"] = dict(script)
        if tag:
            item.extra[TAG_KEY] = tag
        if role:
            item.extra[ROLE_KEY] = role
        if anchor:
            item.extra["anchor"] = anchor      # 피커가 글자 폭으로 다시 맞출 때 고정할 쪽(left)
        self.page.items.append(item)
        return item


def _side_color(side, ik=False):
    return COLORS[side + ("_ik" if ik else "")]



def label_width(label):
    """글자 길이로 정하는 버튼 폭(장면 단위). UI에서는 실제 글꼴 폭으로 다시 맞춥니다."""
    return round(max(LABEL_MIN_W, len(label) * LABEL_CHAR_W + LABEL_PAD), 1)


def _slot_list(slots, count):
    """표의 자리(보통 3개)에 count개를 놓습니다. 개수가 다르면 첫·끝 자리 사이에 고르게."""
    if count == len(slots):
        return list(slots)
    (x0, y0), (x1, y1) = slots[0], slots[-1]
    return [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f) for f in _spread(count, 0.0, 1.0)]


def _pack_row(page, fk_x, y, s, entries, h=18):
    """FK(중심 fk_x) 바깥쪽(s 방향)으로 버튼을 ROW_GAP 간격으로 붙여 놓습니다.
    entries: [(라벨, 대상, 색)] — 대상이 없으면 건너뜀."""
    k = page.scale
    cursor = fk_x * k + s * (label_width("FK") / 2.0 + ROW_GAP)
    for label, targets, color in entries:
        if not targets:
            continue
        w = label_width(label)
        page.put(cursor + s * w / 2.0, y * k, w, h, label, targets, color, raw=True)
        cursor += s * (w + ROW_GAP)


def _between(points, count):
    """FK 자리 사이(관절 사이 뼈 위)에 트위스트 원 자리를 나눕니다.
    트위스트는 뼈 순서(위 → 아래)로 오므로 앞쪽부터 차례로 위 구간, 그다음 아래 구간에 채웁니다
    (예: 허벅지 2·종아리 2 → 허벅지 구간 2개, 종아리 구간 2개)."""
    if count <= 0 or len(points) < 2:
        return []
    segs = list(zip(points[:-1], points[1:]))
    seg_of = [min(len(segs) - 1, (i * len(segs)) // count) for i in range(count)]
    out = []
    for i in range(count):
        si = seg_of[i]
        k = seg_of[:i].count(si)
        per = seg_of.count(si)
        (x0, y0), (x1, y1) = segs[si]
        f = (k + 1.0) / (per + 1.0)
        out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out


def _split_toes(names):
    """다리 toe 역할 → (ball, toe, [(라벨, [마디 이름…])] 발가락, 그 밖).
    마디는 RISO가 기록한 순서(뿌리 → 끝)를 그대로 씁니다."""
    ball, toe, digits, other = [], [], {}, []
    for n in names:
        low = n.lower()
        key = next((k for k, _lbl in TOE_DIGITS if k in low), None)
        if key:
            digits.setdefault(key, []).append(n)
        elif "ball" in low and not ball:
            ball.append(n)
        elif not toe:
            toe.append(n)
        else:
            other.append(n)
    ordered = [(lbl, digits[k]) for k, lbl in TOE_DIGITS if k in digits]
    return ball, toe, ordered, other


def _scale_background(shapes, k):
    """배경 그림(SVG 사각형·대체 실루엣)을 배치와 같은 비율로 키웁니다."""
    if k == 1.0:
        return shapes
    out = []
    for sh in shapes:
        sh = dict(sh)
        for key in ("rect", "c", "p1", "p2"):
            if key in sh:
                sh[key] = [_r(v * k) for v in sh[key]]
        for key in ("r", "width", "radius"):
            if key in sh:
                sh[key] = _r(sh[key] * k)
        out.append(sh)
    return out


def _r(x):
    return round(x, 2)


def _unit(dx, dy):
    n = math.hypot(dx, dy) or 1.0
    return dx / n, dy / n


def _spread(count, start, end):
    """count개의 값을 start~end에 고르게(하나면 start)."""
    if count <= 1:
        return [start]
    return [start + (end - start) * i / (count - 1.0) for i in range(count)]


def _assign_fingers(fingers):
    """[(키, 역할)] → [(축, 역할)]. 이름이 맞는 자리에 먼저 두고, 이름이 없는 손가락(extra_tip 등)은
    남은 자리에, 자리가 모자라면 새끼 바깥쪽으로 평행 이동한 축에 둡니다(캐릭터 왼손 기준 좌표)."""
    axes = dict((name, (b, t)) for name, b, t in FINGER_AXES)
    used, out, pending = set(), [], []
    for key, roles in fingers:
        if key in axes and key not in used:
            used.add(key)
            out.append((key, roles))
        else:
            pending.append((key, roles))
    free = [name for name, _b, _t in FINGER_AXES if name not in used and name != "thumb"]
    extra = 0
    for key, roles in pending:
        if free:
            name = free.pop(0)
            out.append((name, roles))
        else:
            extra += 1
            out.append(("+%d" % extra, roles))
    result = []
    for name, roles in out:
        if name in axes:
            result.append((axes[name], roles))
        else:
            (bx, by), (tx, ty) = axes["pinky"]
            k = int(name[1:])
            ox, oy = 8.0 * k, -9.0 * k            # 새끼손가락 축에 수직, 손 바깥쪽으로 평행 이동
            result.append((((bx + ox, by + oy), (tx + ox, ty + oy)), roles))
    return result


def layout_scale(rig):
    """스파인 FK·목이 고정 구간에 글자가 보이는 높이로 다 들어가지 않으면 전체 배치를 넓힐 배율.
    4개 이하(대부분의 리그)는 1.0 — 지금 배치와 똑같습니다."""
    def need(n, span):
        return n * (ROW_MIN_H + ROW_MIN_GAP) / float(span[1] - span[0]) if n else 0.0   # 행마다 버튼+사이
    parts = dict((p.id, p) for p in rig.parts)        # rig.parts는 목록
    sp = parts["spine"].roles if "spine" in parts else {}
    spine = max(len(sp.get("fk", [])), len(sp.get("ik", [])))     # 스파인 IK도 글자 버튼이라 같이 셈
    neck = len(parts["head"].roles.get("neck", [])) if "head" in parts else 0
    k = max(1.0, need(spine, SPINE_SPAN), need(neck, NECK_SPAN))
    return min(math.ceil(k * 1000.0) / 1000.0, MAX_LAYOUT_SCALE)   # 올림 — 높이가 모자라지 않게


def _fit_rows(names, span, max_h, bottom_up=False, scale=1.0):
    """고정 구간 span(위, 아래)에 버튼 n개를 고르게 나눠 넣습니다 → [((이름, 중심 y 기준 좌표), 높이)].
    높이는 배율이 적용된 최종 구간 기준(최소 7). bottom_up이면 목록 첫 항목이 맨 아래."""
    n = len(names)
    if not n:
        return []
    top, bottom = span
    step = (bottom - top) / float(n)
    h = max(7.0, min(float(max_h), step * scale - ROW_MIN_GAP))
    out = []
    for i, name in enumerate(names):
        row = (n - 1 - i) if bottom_up else i
        out.append(((name, top + step * (row + 0.5)), h))
    return out


def control_label(name):
    """컨트롤 이름 → 버튼 라벨. CTRL 토큰을 빼고, 대소문자만 다른 연속 반복은 하나로.
    head_Head_deform_CTRL_1 → head_deform_1"""
    out = []
    for t in name.split("_"):
        if not t or t.lower() == "ctrl":
            continue
        if out and out[-1].lower() == t.lower():
            continue
        out.append(t)
    return "_".join(out) or name


def _flow(page, items, x0, y0, color, max_w=360.0, gap=4.0, row_h=22.0):
    """이름 버튼을 한 줄에 사이 gap으로 놓다가 max_w를 넘으면 다음 줄로. → 다 놓은 뒤의 y"""
    x, y = x0, y0
    for label, targets in items:
        w = label_width(label)
        if x > x0 and x + w > x0 + max_w:
            x, y = x0, y + row_h
        page.put(x + w / 2.0, y, w, 18, label, targets, color, raw=True)
        x += w + gap
    return y + (row_h if items else 0)


def chain_label(group, chain, keep_digits=False):
    """Addbone 사슬 이름 → 줄 머리 라벨. 그룹 접두어·번호를 빼고 방향은 대문자로 끝에.
    skirt / skirt_front_01_l → front_L,  addbone_set / breast_l → breast_L,
    chest / chest_l → chest_L (빼고 나서 방향만 남으면 그룹 이름을 살림)"""
    tokens = [t for t in chain.split("_") if t]
    side = None
    if tokens and tokens[-1].lower() in ("l", "r"):
        side = tokens.pop().upper()
    body = [t for t in tokens if keep_digits or not t.isdigit()]
    gtok = [t for t in group.split("_") if t]
    # 번호를 살리는 경우(번호가 사슬을 구분)는 그룹 이름도 살려 dress_01_L 처럼 숫자로 시작하지 않게
    stripped = body[len(gtok):] if (body[:len(gtok)] == gtok and not keep_digits) else body
    if not stripped:
        stripped = body or gtok
    return "_".join(stripped + ([side] if side else []))


def _addbone_block(page, rig, x0, y0):
    """Addbone 그룹마다 머리 줄(그룹_all · 그룹_Set), 그 아래 사슬마다 한 줄:
    사슬 이름 버튼(사슬 전체) + 마디 번호 1·2… + IK. 번호는 그룹 안에서 세로로 맞춥니다.
    (x0, y0) = 블록 왼쪽 위. 16줄이 넘으면 옆 열로. → 다 놓은 뒤의 y"""
    x0, y0 = x0 * page.scale, y0 * page.scale
    y = y0
    tag = TAG_ADDBONE
    for group in rig.addbone:
        all_names = []
        for c in group.chains:
            all_names += c.fk + c.ik
        head = group.name + "_all"
        hw = label_width(head)                           # 머리 버튼은 사슬 줄과 같은 왼쪽 끝에서 시작
        page.put(x0 + hw / 2.0, y, hw, 22, head, all_names, COLORS["addbone"], tag=tag, anchor="left", raw=True,
                 group=True)
        set_label = group.name + "_Set"
        sw = label_width(set_label)
        page.put(x0 + hw + 4 + sw / 2.0, y, sw, 22, set_label, [group.set] if group.set else [], COLORS["set"],
                 tag=tag, raw=True)
        y += 28
        labels = [chain_label(group.name, c.name) for c in group.chains]
        dup = set(lb for lb in labels if labels.count(lb) > 1)
        # 번호가 사슬을 구분하는 그룹(dress_01_l, dress_02_l …)은 겹치는 라벨에 번호를 살림
        labels = [chain_label(group.name, c.name, keep_digits=True) if lb in dup else lb
                  for c, lb in zip(group.chains, labels)]
        name_w = max(label_width(lb) for lb in labels) if labels else 0.0
        rows_per_col, col_x, row = 16, x0, 0
        widest = 0.0
        for c, lb in zip(group.chains, labels):
            if row == rows_per_col:
                col_x += widest + 24
                widest, row = 0.0, 0
            ry = y + row * 22
            lw = label_width(lb)
            page.put(col_x + lw / 2.0, ry, lw, 18, lb, c.fk + c.ik, COLORS["addbone"], tag=tag,
                     anchor="left", raw=True, group=True)      # 마디 1개 사슬도 청록색 유지
            x = col_x + name_w + 4                          # 번호는 그룹에서 가장 긴 사슬 이름 뒤부터
            for i, name in enumerate(c.fk):
                page.put(x + 12, ry, 24, 18, str(i + 1), [name], COLORS["addbone"], tag=tag, raw=True)
                x += 26
            if c.ik:
                x += 4
                page.put(x + 12, ry, 24, 18, "IK", c.ik, _side_color("c", True), tag=tag, raw=True)
                x += 26
            widest = max(widest, x - col_x)
            row += 1
        used_rows = rows_per_col if col_x > x0 else row
        y += used_rows * 22 + 18
    return y


def _put_addbone_set(page, g, rig=None):
    """공용 Addbone_Set_CTRL 버튼(Addbone 페이지 블록 위).
    단독 사슬 묶음(addbone_set 그룹)의 Set 버튼이 같은 컨트롤을 가리키면 겹치므로 만들지 않습니다."""
    if rig is not None and any(grp.set and grp.set in g.get("addbone_set", []) for grp in rig.addbone):
        return
    page.put(48, -32, 96, 20, "Addbone Set", g.get("addbone_set", []), COLORS["set"], tag=TAG_ADDBONE)


def _script_columns(body, parts, k):
    """IKFK 전환 · Match IK to FK · Match FK to IK를 바닥 양쪽 구석에 부위마다 한 열로(안 B).
    구석 열과 가로로 겹치는 버튼(발가락 줄 등)이 첫 행보다 아래까지 내려오면 첫 행을 그 아래로 내린다 —
    양쪽 구석은 항상 같은 높이. 전환 속성이 없는 부위는 열 전체를 비우고 다른 열 위치는 그대로."""
    cols = dict((pid, SCRIPT_COLUMNS[pid] * k) for pid in SCRIPT_COLUMNS)
    top = SCRIPT_TOP * k
    lowest = None
    for it in body.page.items:
        x0, x1 = it.pos[0], it.pos[0] + it.size[0]
        if any(x1 > left and x0 < left + SCRIPT_COL_W for left in cols.values()):
            bottom = it.pos[1] + it.size[1]
            lowest = bottom if lowest is None else max(lowest, bottom)
    if lowest is not None and top - SCRIPT_H / 2.0 < lowest + SCRIPT_CLEAR:
        top = lowest + SCRIPT_CLEAR + SCRIPT_H / 2.0
    for pid, label, side in IKFK_BUTTONS:
        part = parts.get(pid)
        attr = part.switch if part else None
        code = ikfk_code(attr)
        if code is None:
            continue                                     # 열 전체를 비워 둠(다른 열 위치 고정)
        left, color = cols[pid], COLORS[side + "_ik"]
        w = label_width(label)
        item = body.put(left + w / 2.0, top, w, SCRIPT_H, label, [], color,
                        role=ROLE_IKFK, anchor="left", raw=True, script={"lang": "mel", "code": code})
        item.extra["switch"] = attr
        r = part.roles
        limb_ctrls = {"fk": list(r.get("fk", [])[:3]), "ik": list(r.get("ik", [])[:1]),
                      "pv": list(r.get("pv", [])[:1]), "switch": attr}
        for row, (mode, mlabel) in enumerate(MATCH_BUTTONS, 1):
            mw = label_width(mlabel)
            m = body.put(left + mw / 2.0, top + SCRIPT_ROW * row, mw, SCRIPT_H, mlabel, [], color,
                         role=ROLE_MATCH, anchor="left", raw=True,
                         script={"lang": "python", "code": match_code(pid, mode)})
            m.extra["limb"] = pid
            m.extra["match"] = mode
            m.extra["limb_ctrls"] = dict((key, list(v) if isinstance(v, list) else v)
                                         for key, v in limb_ctrls.items())


def build_document(rig):
    """RISO 리그 → 피커 문서. 페이지: Body, Addbone(있으면), Extra(있으면)."""
    counter = [0]
    k = layout_scale(rig)
    body = _Page(BODY_PAGE, counter, k)
    extra = _Page(EXTRA_PAGE, counter)
    addbone = _Page(ADDBONE_PAGE, counter)
    leftovers = []      # (라벨, [이름]) — Body에 자리가 없는 역할

    g = rig.globals
    parts = dict((p.id, p) for p in rig.parts)

    def part_role(pid, role):
        p = parts.get(pid)
        return list(p.roles.get(role, [])) if p else []

    placed_roles = set()

    def use(pid, role):
        placed_roles.add((pid, role))
        return part_role(pid, role)

    bg = []             # 실루엣 도형

    # ---------------------------------------------------------------- 머리·눈·목
    # 기본 배경: resources의 SVG 그림. 못 읽으면 fallback 표시가 붙은 단순 실루엣을 그립니다.
    bg.append({"type": "svg", "resource": DEFAULT_BACKGROUND, "rect": list(BACKGROUND_RECT),
               "opacity": BACKGROUND_OPACITY})
    bg.append({"type": "circle", "c": [0, 76], "r": 30, "fallback": True})
    body.put(0, 39, 48, 18, "Eye_All", use("eye", "all"), COLORS["c"])
    # 눈은 이름이 보이는 사각 버튼 — Eye_All 아래 좌우로 나란히(폭은 글자 길이, 사이 4).
    # 손가락 마디처럼 작은 원 버튼에는 이름을 쓰지 않습니다.
    for side, s_ in (("r", -1), ("l", 1)):
        label = "Eye_" + side.upper()
        body.put(s_ * (label_width(label) / 2.0 + 2.0), 66 * k, 0, 18, label, use("eye", side), COLORS[side], raw=True)
    body.put(0, 91, 48, 18, "Head", use("head", "head"), COLORS["c"])
    necks = use("head", "neck")
    for i, ((name, cy), h) in enumerate(_fit_rows(list(reversed(necks)), NECK_SPAN, 16, scale=k)):   # 위(머리 쪽)부터
        body.put(0, cy, 36, h, "Neck", [name], COLORS["c"])

    # ---------------------------------------------------------------- 스파인 (고정 구간에 개수만큼)
    spine_fk = use("spine", "fk")
    spine_ik = use("spine", "ik")
    # FK만 있으면 FK가 몸 가운데. IK도 있으면 IK 열(왼쪽)과 FK 열(오른쪽)을 사이 ROW_GAP로 붙여
    # 두 열을 한 덩어리로 가운데에 둡니다(소리 배치 qq.json). 배율이 커져도 사이는 그대로.
    if spine_ik:
        fk_x = label_width("FK") / 2.0 + ROW_GAP / 2.0
        ik_x = -(label_width("IK") / 2.0 + ROW_GAP / 2.0)
    else:
        fk_x, ik_x = 0.0, 0.0
    for i, ((name, cy), h) in enumerate(_fit_rows(spine_fk, SPINE_SPAN, 18, bottom_up=True, scale=k)):
        body.put(fk_x, cy * k, 52, h, "FK", [name], COLORS["c"], raw=True)
    for (name, cy), h in _fit_rows(spine_ik, SPINE_SPAN, 18, bottom_up=True, scale=k):
        body.put(ik_x, cy * k, 0, h, "IK", [name], COLORS["c_ik"], raw=True)

    # ---------------------------------------------------------------- COG·골반 (스파인 Set은 COG 오른쪽)
    cog_label = "Root" if rig.hierarchy == "master_root" else "COG"     # Master-root: COG 자리 = root_CTRL
    body.put(0, COG_Y, 72, 20, cog_label, g.get("cog", []), COLORS["global"])
    body.put(58, COG_Y, 32, 16, "Set", use("spine", "set"), COLORS["set"])
    body.put(0, COG_SUB_Y, 60, 16, cog_label + " sub", g.get("cog_sub", []), COLORS["global"])
    body.put(0, PELVIS_Y, 60, 18, "Pelvis", g.get("pelvis", []), COLORS["c"])
    body.put(0, PELVIS_SUB_Y, 52, 16, "Pelvis sub", g.get("pelvis_sub", []), COLORS["c"])
    bg.append({"type": "rect", "rect": [-40, TORSO_TOP, 80, TORSO_BOTTOM - TORSO_TOP], "radius": 26, "fallback": True})

    # ---------------------------------------------------------------- 팔 + 손
    shoulder_y = SHOULDER_Y
    a = math.radians(ARM_ANGLE)
    for side, s in (("l", 1), ("r", -1)):
        pid, fpid = "arm_" + side, "finger_" + side
        col, col_ik = _side_color(side), _side_color(side, True)
        sx, sy = s * SHOULDER_X, shoulder_y
        dx, dy = s * math.cos(a), math.sin(a)            # 팔 방향(바깥 아래)
        nx, ny = s * math.cos(a), -math.sin(a)           # 팔 바깥쪽(위)
        at = lambda t, off=0.0: (sx + dx * t + nx * off, sy + dy * t + ny * off)  # noqa: E731
        palm = (s * PALM_C[0], PALM_C[1])
        bg.append({"type": "line", "p1": [_r(sx), _r(sy + 2)], "p2": [_r(palm[0]), _r(palm[1])], "width": 22,
                   "fallback": True})

        mx = lambda pt: (-s * pt[0], pt[1])          # noqa: E731  표는 오른쪽 기준 → 이 쪽으로 뒤집기
        body.put(*mx(ARM_SLOTS["clavicle"]), w=0, h=16, label="Clav", targets=use(pid, "clavicle"), color=col)
        fk = use(pid, "fk")
        fk_pts = [mx(p) for p in _slot_list(ARM_SLOTS["fk"], len(fk))]
        for name, (x, yy) in zip(fk, fk_pts):
            body.put(x, yy, 0, 18, "FK", [name], col)
        for (fx, fy), row in zip([mx(p) for p in ARM_SLOTS["fk"]], LIMB_ROWS):
            _pack_row(body, fx, fy, s, [(label, use(pid, role), COLORS["set"] if role == "set" else col_ik)
                                        for role, label in row])
        for name, (x, yy) in zip(use(pid, "twist"), _between(fk_pts or [mx(p) for p in ARM_SLOTS["fk"]],
                                                             len(part_role(pid, "twist")))):
            body.put(x, yy, 9, 9, "", [name], col, "circle")

        # 손: 손바닥 원 = 손가락 전체, Fingers = 손가락 애님 컨트롤
        fpart = parts.get(fpid)
        all_fingers = []
        for _key, roles in (fpart.fingers if fpart else []):
            for role in ("fk", "ik", "pv"):
                all_fingers += roles.get(role, [])
        placed_roles.update({(fpid, "anim")})
        anim = use(pid, "finger_anim") + [n for n in part_role(fpid, "anim") if n not in part_role(pid, "finger_anim")]
        body.put(*mx(ARM_SLOTS["finger_anim"]), w=0, h=18, label="Finger", targets=anim, color=col)
        body.put(palm[0], palm[1], 20, 20, "", all_fingers, col, "circle")
        for key, roles in _assign_fingers(fpart.fingers if fpart else []):
            (bx, by), (tx, ty) = key
            bx, tx = s * bx, s * tx
            vx, vy = tx - bx, ty - by
            length = math.hypot(vx, vy) or 1.0
            ux, uy = vx / length, vy / length
            fk = roles.get("fk", [])
            fr = _spread(len(fk), FINGER_FRAC[0], FINGER_FRAC[1]) if len(fk) > 1 else [0.55]
            for name, f in zip(fk, fr):
                body.put(bx + vx * f, by + vy * f, FINGER_R * 2, FINGER_R * 2, "", [name], col, "circle")
            dist = length + 9.0                       # 손끝 너머: IK(사각형), PV(원)
            for role, shape in (("ik", "rect"), ("pv", "circle")):
                names = roles.get(role, [])
                if names:
                    body.put(bx + ux * dist, by + uy * dist, 8, 8, "", names, col_ik, shape)
                    dist += 11.0

    # ---------------------------------------------------------------- 다리
    hip_y = HIP_Y
    lx, ly = _unit(*LEG_DIR)
    for side, s in (("l", 1), ("r", -1)):
        pid = "leg_" + side
        col, col_ik = _side_color(side), _side_color(side, True)
        hx = s * HIP_X
        at = lambda t, out=0.0: (hx + s * lx * t + s * out, hip_y + ly * t)  # noqa: E731
        mx = lambda pt: (-s * pt[0], pt[1])          # noqa: E731
        fk = use(pid, "fk")
        fk_pts = [mx(p) for p in _slot_list(LEG_SLOTS["fk"], len(fk))]
        for name, (x, yy) in zip(fk, fk_pts):
            body.put(x, yy, 0, 18, "FK", [name], col)
        # 발: Ball · Toe · 발가락 줄. 있는 것만 위에서부터 차례로 채웁니다
        # (Ball이 없으면 Toe가 Ball 자리로, Toe도 없으면 발가락 줄이 그 자리로). 엄지가 FK 열.
        ball, toe, digits, extra_toes = _split_toes(use(pid, "toe"))
        fx = mx(LEG_SLOTS["ball"])[0] * k
        slot_ys = [LEG_SLOTS[key][1] * k for key in ("ball", "toe", "toe_digits")]
        rows = [r for r in (("Ball", ball), ("Toe", toe)) if r[1]]
        for (label, names), y_ in zip(rows, slot_ys):
            body.put(fx, y_, 0, 18, label, names, col, raw=True)
        dy = slot_ys[len(rows)]
        if any(len(joints) > 1 for _lbl, joints in digits):
            # 여러 마디: 첫 마디부터 작은 원, 발가락마다 세로 한 줄(엄지 줄이 FK 열, 나머지는 바깥쪽)
            for ci, (_lbl, joints) in enumerate(digits):
                x = fx + s * TOE_COL_STEP * ci
                for ri, name in enumerate(joints):
                    body.put(x, dy - 9 + FINGER_R + TOE_ROW_STEP * ri, FINGER_R * 2, FINGER_R * 2, "", [name], col,
                             "circle", raw=True)
            next_y = dy - 9 + FINGER_R * 2 + TOE_ROW_STEP * (max(len(j) for _l, j in digits) - 1) + 15
        else:
            # 모두 1마디: 이름 있는 버튼 한 줄(Toe_b · Toe_i …), 사이 TOE_GAP
            cursor = None
            for label, joints in digits:
                w = label_width(label)
                cx = fx if cursor is None else cursor + s * w / 2.0
                body.put(cx, dy, w, 18, label, joints, col, raw=True)
                cursor = cx + s * (w / 2.0 + TOE_GAP)
            next_y = dy + (24 if digits else 0)
        for i, name in enumerate(extra_toes):   # 규칙 밖 발가락: 맨 아래 줄
            body.put(fx + s * 30 * i, next_y, 0, 18, "Toe", [name], col, raw=True)
        foot = at(LEG_LEN + 28)
        bg.append({"type": "line", "p1": [_r(s * 16.0), _r(hip_y - 22)], "p2": [_r(foot[0]), _r(foot[1] - 2)],
                   "width": 26, "fallback": True})
        for (fx, fy), row in zip([mx(p) for p in LEG_SLOTS["fk"]], LIMB_ROWS):
            _pack_row(body, fx, fy, s, [(label, use(pid, role), COLORS["set"] if role == "set" else col_ik)
                                        for role, label in row])
        for name, (x, yy) in zip(use(pid, "twist"), _between(fk_pts or [mx(p) for p in LEG_SLOTS["fk"]],
                                                             len(part_role(pid, "twist")))):
            body.put(x, yy, 9, 9, "", [name], col, "circle")

    # ---------------------------------------------------------------- 루트(맨 아래, 고정)
    tier1_label = "Master" if rig.hierarchy == "master_root" else "Root"
    body.put(0, ROOT_Y, 100, 22, tier1_label, g.get("tier1", []), COLORS["global"])
    body.put(0, ROOT_SUB_Y, 80, 18, tier1_label + " sub", g.get("tier1_sub", []), COLORS["global"])

    # ---------------------------------------------------------------- 오른쪽 위: Set 컨트롤
    for i, (role, label) in enumerate((("master_set", "Master Set"), ("set_parent", "Set Parent"))):
        body.put(252 * k, 50 * k + 26 * i, 96, 20, label, g.get(role, []), COLORS["set"], raw=True)
    if rig.addbone or g.get("addbone_set"):
        _put_addbone_set(addbone, g, rig)

    # ---------------------------------------------------------------- 왼쪽 위: 묶음 버튼
    def collect(pids, roles=None, fingers=False):
        out = []
        for pid in pids:
            p = parts.get(pid)
            if p is None:
                continue
            for role, names in p.roles.items():
                if roles is None or role in roles:
                    out += names
            if fingers:
                for _k, frs in p.fingers:
                    for names in frs.values():
                        out += names
        return out

    center = []
    for role in ("cog", "cog_sub", "pelvis", "pelvis_sub"):
        center += g.get(role, [])
    center += collect(["spine", "head", "eye"])
    arm_roles = ("clavicle", "fk", "ik", "ik_mid", "ik_root", "pv", "set", "twist")
    # All은 애니메이터가 키를 줄 컨트롤만 — 전체를 옮기는 상위 컨트롤과 Set 컨트롤은 뺍니다.
    not_in_all = set()
    for role in ALL_EXCLUDED_GLOBALS:
        not_in_all.update(g.get(role, []))
    groups = (
        ("All", [n for n in rig.all_controls() if n not in not_in_all]),
        ("Body", center),
        ("Arms", collect(["arm_r", "arm_l"], arm_roles)),
        ("Hands", collect(["arm_r", "arm_l"], ("finger_anim",)) + collect(["finger_r", "finger_l"], None, True)),
        ("Legs", collect(["leg_r", "leg_l"])),
    )
    row = 0
    group_w = 0.0
    for label, names in groups:
        seen, uniq = set(), []
        for n in names:
            if n not in seen:
                seen.add(n)
                uniq.append(n)
        if body.put(-265 * k, 50 * k + 26 * row, 70, 20, label, uniq, COLORS["other"],
                    role=ROLE_ALL if label == "All" else None, raw=True):
            row += 1
            group_w = max(group_w, label_width(label))

    # ---------------------------------------------------------------- 바닥 양쪽 구석: 전환 + 맞추기(부위마다 한 열)
    _script_columns(body, parts, k)
    body.page.background = _scale_background(bg, k)

    # ---------------------------------------------------------------- 자리가 없는 것 모으기
    known_globals = ("master_set", "set_parent", "addbone_set", "cog", "cog_sub",
                     "pelvis", "pelvis_sub", "tier1", "tier1_sub")
    for role, names in sorted(g.items()):
        if role not in known_globals:
            leftovers.append(("global_" + role, names))
    for p in rig.parts:
        for role, names in p.roles.items():
            if (p.id, role) not in placed_roles:
                leftovers.append(("%s_%s" % (p.id, role), names))
        if p.kind not in _KNOWN_KINDS:
            for key, roles in p.fingers:
                for role, names in roles.items():
                    leftovers.append(("%s_%s_%s" % (p.id, key, role), names))

    # ---------------------------------------------------------------- Addbone (항상 별도 페이지)
    _addbone_block(addbone, rig, 0.0, 0.0)

    # ---------------------------------------------------------------- Extra 페이지
    y = 0.0
    for d in rig.deforms:
        if not d.ctrls:
            continue
        head = (d.kind or "deform") + "_all"                  # Addbone 과 같은 이름 규칙
        hw = label_width(head)
        extra.put(hw / 2.0, y, hw, 22, head, d.ctrls, COLORS["deform"], anchor="left", raw=True, group=True)
        y += 28
        y = _flow(extra, [(control_label(n), [n]) for n in d.ctrls], 0.0, y, COLORS["deform"]) + 18

    other_items = [("other", [n]) for n in rig.other] + leftovers
    if other_items:
        all_other = []
        for _label, names in other_items:
            all_other += names
        extra.put(80, y, 160, 22, "Other", all_other, COLORS["other"])
        y += 28
        for i, (label, names) in enumerate(other_items):
            text = names[0] if label == "other" else label
            extra.put((i % 3) * 100 + 48, y + (i // 3) * 22, 96, 18, text, names, COLORS["other"])

    pages = [body.page]
    if addbone.page.items:
        pages.append(addbone.page)
    if extra.page.items:
        pages.append(extra.page)
    doc = PickerDocument(pages)
    doc.extra["riso"] = {
        "layout": LAYOUT,
        "version": rig.version,
        "hierarchy": rig.hierarchy,
        "skeleton_source": rig.skeleton_source,
        "generated": True,
        "options": {"addbone_visible": True},
        "scale": k,
    }
    return doc


def skeleton_points():
    """고정 기준점(장면 좌표). 기본 배경 SVG를 그릴 때 맞출 점들입니다. 이름 → (x, y)."""
    a = math.radians(ARM_ANGLE)
    lx, ly = _unit(*LEG_DIR)
    pts = {"head_center": HEAD_C, "neck_top": (0.0, NECK_SPAN[0]), "chest": (0.0, SPINE_SPAN[0]),
           "cog": (0.0, COG_Y), "pelvis": (0.0, PELVIS_Y)}
    for side, s in (("l", 1), ("r", -1)):
        sx, sy = s * SHOULDER_X, SHOULDER_Y
        dx, dy = s * math.cos(a), math.sin(a)
        mid = (ARM_FK_START + ARM_FK_END) / 2.0
        pts["shoulder_" + side] = (sx, sy)
        pts["elbow_" + side] = (sx + dx * mid, sy + dy * mid)
        pts["wrist_" + side] = (sx + dx * ARM_FK_END, sy + dy * ARM_FK_END)
        pts["palm_" + side] = (s * PALM_C[0], PALM_C[1])
        for name, (bx, by), (tx, ty) in FINGER_AXES:
            pts["%s_base_%s" % (name, side)] = (s * bx, by)
            pts["%s_tip_%s" % (name, side)] = (s * tx, ty)
        hx = s * HIP_X
        pts["hip_" + side] = (hx, HIP_Y)
        pts["knee_" + side] = (hx + s * lx * LEG_LEN / 2.0, HIP_Y + ly * LEG_LEN / 2.0)
        pts["ankle_" + side] = (hx + s * lx * LEG_LEN, HIP_Y + ly * LEG_LEN)
        pts["toe_" + side] = (hx + s * lx * (LEG_LEN + 28), HIP_Y + ly * (LEG_LEN + 28))
    return dict((k, (round(v[0], 2), round(v[1], 2))) for k, v in pts.items())
