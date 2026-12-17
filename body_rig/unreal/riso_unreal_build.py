# -*- coding: utf-8 -*-
"""riso_unreal_build.py — RISO 리그 JSON(스키마 v0)으로 언리얼 Control Rig를 만듭니다.

사용(언리얼 에디터) — 설치 없이 스크립트 하나:
  1) FBX는 평소처럼 직접 임포트합니다(임포트 설정은 사용자 몫).
  2) 콘텐츠 브라우저에서 그 SkeletalMesh를 선택하고 Tools > Execute Python Script 로 이 파일을 실행합니다.
결과: 그 메시와 같은 폴더에 {메시 이름}_RISO_ControlRig 이 생깁니다(있으면 지우고 새로 만듭니다).
리그 데이터: RIG_DATA(Maya가 이 파일 안에 넣은 데이터) → JSON_PATH → 메시 원본 FBX 폴더의 *_RISO_rig.json → 바탕화면.
예전 방식(바탕화면 FBX 임포트)은 IMPORT_FBX = True 일 때만.

v0 범위: FK 전부, 팔·다리 Two Bone IK + PV + IKFK 스위치. 나머지는 RISO_Unreal_Rig_Schema_v0.md 참고.
"""

import json
import math
import os
import time

# ── 설정 ──────────────────────────────────────────────────────────────
RIG_DATA = None                                 # Maya 내보내기가 리그 데이터를 넣는 자리(있으면 JSON을 찾지 않음)
SKELETAL_MESH_PATH = ""                         # 비워 두면 콘텐츠 브라우저에서 선택한 SkeletalMesh
JSON_PATH = ""                                  # 비워 두면 메시 원본 FBX 폴더 → 바탕화면에서 *_RISO_rig.json 을 찾습니다
IMPORT_FBX = False                              # True면 예전처럼 바탕화면 {CHARACTER}.fbx 를 임포트(시험용)
CHARACTER = "CosmoUnreal"                       # IMPORT_FBX일 때만: 바탕화면의 {CHARACTER}.fbx
FBX_PATH = ""                                   # IMPORT_FBX일 때만: 비워 두면 바탕화면에서 {CHARACTER}.fbx
IMPORT_FOLDER = "/Game/RISO/" + CHARACTER       # IMPORT_FBX일 때만: 임포트할 콘텐츠 폴더
RIG_SUFFIX = "_RISO_ControlRig"
LANGUAGE = ""                                   # 로그·표시 문구 언어 "ko"·"en"·"ja" — 비워 두면 JSON의 lang(RISO 플러그인 언어 선택)
SHAPE_BASE_RADIUS = 10.0     # 모양 메시 크기를 못 읽을 때만 쓰는 반지름(cm) 가정값
SHAPE_NORMAL_FALLBACK = (0.0, 0.0, 1.0)   # 원형 모양의 수직축을 못 읽을 때 쓰는 가정값(로컬 Z)
DIAGNOSTIC = True            # True면 IK 축·PV 계산을 [RISO] 진단 로그로 남깁니다.
USE_FUNCTIONS = True         # True면 구역마다 컨트롤릭 함수 하나에 노드를 담고 Forward·Backward Solve에는 함수 호출만 놓습니다(빌드가 몇 배 빠름). 문제가 생기면 False.
SUSPEND_NOTIFICATIONS = True # True면 그래프를 만드는 동안 언리얼 그래프 변경 알림을 멈춥니다(노드가 늘수록 느려지는 것 방지). 문제가 생기면 False.
TIMING = False               # True면 단계별 걸린 시간·API 호출 통계를 로그로 남기고 Saved/Logs에 파일로 저장합니다.

SHAPES = {"fk": "Circle_Thick", "ik": "Box_Thick", "ik_root": "Box_Thick", "ik_mid": "Box_Thick",
          "pv": "Sphere_Thick", "set": "Star4_Thick",
          "global": "Circle_Thick", "other": "Square_Thick"}
# 전역 역할별 모양 지정(위 SHAPES보다 우선). root·COG 큰 원은 얇은 선으로
GLOBAL_ROLE_SHAPES = {"tier1": "Circle_Thin", "tier1_sub": "Circle_Thin",
                      "cog": "Circle_Thin", "cog_sub": "Circle_Thin", "pelvis": "Box_Thick"}
PELVIS_BOX_HEIGHT = 0.5      # pelvis 박스(예전 JSON — Maya 박스 정보가 없을 때): 월드 위쪽에 가까운 축만 이 배율
IK_ROOT_SIZE_RATIO = 0.45    # IK 시작 컨트롤(thigh IK)만: 박스 가장 긴 변 ≥ 위 뼈(허벅지) 길이 × 이 값 — 메쉬에 묻히지 않게(0이면 끔)
MAYA_BOX_ROLES = ("pelvis",) # 이 전역 역할은 Maya 모양의 월드 박스(중심·변 길이·월드 정렬)를 그대로 씀
# 팔다리 끝 스케일 속성(Set 컨트롤) — 끝 뼈(손·발)의 로컬 스케일에 곱합니다. 손가락·발가락은 그대로 물려받습니다
LIMB_SCALE_ATTRS = {"arm": "Hand_Scale", "leg": "Foot_Scale"}
LIMB_STRETCH = True          # IK 스트레치(Stretch·IK_Softness·Softness_Dir·Length_offset·Squash)
LIMB_LOCK = True             # 무릎·팔꿈치 고정(Lock_knee·Lock_elbow) — 뼈 위치로 넣음. 언리얼 IK에서 어색하면 False
LIMB_LOCK_ATTRS = {"arm": "Lock_elbow", "leg": "Lock_knee"}
LEG_AUTO_ROTATE = True       # 다리 Auto_Rotate(발 Yaw → 무릎 방향). 팔은 Maya 설계가 달라 따로
LEG_FK_AUTO_ROTATE = True    # 다리 FK Auto_Rotate(발 FK 롤 → 비틀림 뼈에 비율로 나눔, FK만)
REVERSE_FOOT = True          # 리버스풋(발 IK 채널 → 피벗 사슬) — JSON reverse_foot이 있을 때만
FK_FLAT_SPACE = True         # FK 컨트롤 공간 = Maya처럼 평면 + parentConstraint: 오프셋 = (처음 상대 × 부모 컨트롤)의 위치·회전, 스케일은 전체 스케일만. 부모 스케일은 자식 위치만 밀고 자식 컨트롤·아래 마디로 쌓이지 않음
LIMB_FK_SCALE = True         # 팔·다리 위·아래 FK: 뼈 주축 = 컨트롤 주축 스케일, 나머지 두 축 = lerp(1, 1/s, Squash)(Maya Squash 3단계와 같은 식)
FK_OWN_SCALE = True          # FK 뼈 스케일 = 자기 컨트롤 값 스케일만(Maya Segment Scale Compensate와 같음). 부모 컨트롤 스케일은 위치만 밀고 뼈 크기엔 안 들어감
ADDBONE_SPINE_STRETCH = True # 스파인 계열(spine·neck·head) 뼈에 붙은 에드본: 부모 뼈를 따라가고 크기 × √(W·S²)(Maya 스파인 스트레치와 같은 식)
FINGER_SDK = True            # 손가락·에드본 SDK(Set 컨트롤 채널 → 마디 오프셋 회전) — JSON finger_sdk·addbone_sdk가 있을 때만
MAYA_ROT_ORDERS = {0: "XYZ", 1: "YZX", 2: "ZXY", 3: "XZY", 4: "YXZ", 5: "ZYX"}   # 앞 글자부터 먼저 돎
EULER_ORDER_ROLL_FIRST = {0: "XYZ", 1: "YZX", 2: "ZXY"}   # 롤 축을 오일러 맨 앞에(가운데 축은 ±90°까지만 나옴)
LIMB_IK_ROOT = ("leg", "arm")   # IK 시작 컨트롤(thigh·upperarm_IK_CTRL)을 만드는 부위 — 이동 전용, 위 뼈 시작점(고관절·어깨)을 옮김
LIMB_IK_MID = ("leg", "arm")    # IK 가운데 컨트롤(calf·lowerarm_IK_CTRL)을 만드는 부위 — IK가 푼 무릎·팔꿈치 위에 오프셋(이동 + 비틀기)
IK_ROOT_GROW = ("leg",)      # IK 시작 컨트롤 모양을 위 뼈 길이에 맞춰 키우는 부위(thigh IK만)
LOCK_NOTE_TAG = "const.lock_note"   # Lock_knee·Lock_elbow 채널 표시 이름 끝(면책 문구)
# Length_offset·Volume_offset: 로컬 나누기로 구현(언리얼은 부모·자식 스케일을 축별로 곱하므로 shear 없음).
# JSON에 범위가 없으면 Maya 기본 범위(최소 0.1 · 최대 2 · 기본 1)를 씀
OFFSET_ATTRS = ("Length_offset_upper", "Length_offset_lower", "Volume_offset_upper", "Volume_offset_lower")
OFFSET_RANGE = (0.1, 2.0)
UNSUPPORTED_ATTRS = ()      # 지금은 만들지 않는 채널 없음
VEC_FROM_FLOAT = ("/Script/RigVM.RigVMFunction_MathVectorFromFloat", "/Script/ControlRig.RigUnit_MathVectorFromFloat")
XF_MAKE = ("/Script/RigVM.RigVMFunction_MathTransformMake", "/Script/ControlRig.RigUnit_MathTransformMake")
# 부위 역할별 모양 지정(SHAPES보다 우선) — 손가락 묶음 컨트롤은 PV처럼 구
FOLLOW_LAYERED_TAG = "const.follow_tag"   # Follow 채널 표시 이름 끝 — 컨트롤 릭에 베이크할 때 애니메이션을 받는 공간
ATTR_NOTICE = "const.attr_notice"   # 레이어드 미지원 안내(MSG 표)
PART_ROLE_SHAPES ={"finger_anim": "Sphere_Thick"}
LATE_ROLES = ("finger", "toe", "addbone")
WORLD_ALIGNED_IK = ("leg",)  # 이 부위의 IK 컨트롤은 회전을 월드 정렬로 만듭니다(발 회전은 그래프에서 보정)
PLANE_SHAPES = ("Circle", "Square", "Star")
SET_ALIGN_TO_END_BONE = ("arm",)   # 이 부위의 Set 컨트롤은 끝 뼈(손)와 같은 축을 가짐.
                                   # 모양 면은 Maya 커브 면의 수직축을 손 뼈의 가장 가까운 축으로 맞춰 정합니다.
MUL_PATHS = ("/Script/RigVM.RigVMFunction_MathTransformMul",      # 5.x
             "/Script/ControlRig.RigUnit_MathTransformMul")        # 예전 경로   # IK가 끝난 뒤에 적용할 FK(손가락·발가락·에드본)

_STRUCT = "/Script/ControlRig.RigUnit_"


# ── 작은 벡터 수학(튜플) ─────────────────────────────────────────────
def v_sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def v_add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def v_mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def v_dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def v_len(a): return math.sqrt(v_dot(a, a))


def v_norm(a):
    n = v_len(a)
    return v_mul(a, 1.0 / n) if n > 1e-8 else (0.0, 0.0, 0.0)


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dominant_axis(local_dir):
    """로컬 방향에서 가장 큰 성분 축(부호 포함) → (1,0,0) 같은 튜플. (모양 방향에만 씁니다)"""
    i = max(range(3), key=lambda k: abs(local_dir[k]))
    out = [0.0, 0.0, 0.0]
    out[i] = 1.0 if local_dir[i] >= 0 else -1.0
    return tuple(out)


def frame_orthonormal(a, b):
    """두 방향 → 오른손 정규직교 축 (a, b', a×b'). 퇴화면 None."""
    a = v_norm(a)
    b = v_sub(b, v_mul(a, v_dot(a, b)))
    if v_len(a) < 1e-6 or v_len(b) < 1e-6:
        return None
    b = v_norm(b)
    return (a, b, v_cross(a, b))


def quat_from_basis(a, b, c):
    """열벡터 a·b·c(오른손 정규직교)를 X·Y·Z로 삼는 회전 → 쿼터니언 (x, y, z, w)."""
    m00, m01, m02 = a[0], b[0], c[0]
    m10, m11, m12 = a[1], b[1], c[1]
    m20, m21, m22 = a[2], b[2], c[2]
    tr = m00 + m11 + m22
    if tr > 0:
        k = math.sqrt(tr + 1.0) * 2.0
        q = ((m21 - m12) / k, (m02 - m20) / k, (m10 - m01) / k, 0.25 * k)
    elif m00 > m11 and m00 > m22:
        k = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
        q = (0.25 * k, (m01 + m10) / k, (m02 + m20) / k, (m21 - m12) / k)
    elif m11 > m22:
        k = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
        q = ((m01 + m10) / k, 0.25 * k, (m12 + m21) / k, (m02 - m20) / k)
    else:
        k = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
        q = ((m02 + m20) / k, (m12 + m21) / k, 0.25 * k, (m10 - m01) / k)
    n = math.sqrt(sum(v * v for v in q))
    return tuple(v / n for v in q)


def fit_box(points, frames, tie=0.01):
    """점들을 각 축 세트(frames: [(a,b,c), ...], 컨트롤 로컬)로 잰 상자 중 부피가 가장 작은 것.
    → (frame 번호, 중심(로컬), 변 길이(a·b·c 방향)) 또는 None. 부피 차이가 tie 이내면 앞 번호를 씀."""
    best = None
    for idx, fr in enumerate(frames):
        if fr is None:
            continue
        lo, hi = [], []
        for ax in fr:
            ds = [v_dot(p, ax) for p in points]
            lo.append(min(ds))
            hi.append(max(ds))
        ext = tuple(hi[k] - lo[k] for k in range(3))
        vol = 1.0
        for e in ext:
            vol *= max(e, 1e-3)
        mid = [(hi[k] + lo[k]) * 0.5 for k in range(3)]
        ctr = v_add(v_add(v_mul(fr[0], mid[0]), v_mul(fr[1], mid[1])), v_mul(fr[2], mid[2]))
        if best is None or vol < best[0] * (1.0 - tie):
            best = (vol, idx, ctr, ext)
    return None if best is None else best[1:]


def quat_from_to(a, b):
    """단위 벡터 a를 b로 돌리는 쿼터니언 (x, y, z, w)."""
    a, b = v_norm(a), v_norm(b)
    d = v_dot(a, b)
    if d > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:                               # 반대 방향: a에 수직인 아무 축으로 180°
        axis = v_cross(a, (1.0, 0.0, 0.0))
        if v_len(axis) < 1e-6:
            axis = v_cross(a, (0.0, 1.0, 0.0))
        axis = v_norm(axis)
        return (axis[0], axis[1], axis[2], 0.0)
    axis = v_norm(v_cross(a, b))
    h = math.acos(max(-1.0, min(1.0, d))) * 0.5
    s = math.sin(h)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(h))


def quat_rotate(q, v):
    """쿼터니언 (x,y,z,w)로 벡터를 돌립니다(시험용·순수)."""
    x, y, z, w = q
    u = (x, y, z)
    t = v_mul(v_cross(u, v), 2.0)
    return v_add(v_add(v, v_mul(t, w)), v_cross(u, t))


def is_identity_rot(mm, eps=1e-5):
    """Maya 16개 행렬의 회전부가 단위 행렬인지."""
    ref = (1, 0, 0, 0, 1, 0, 0, 0, 1)
    got = (mm[0], mm[1], mm[2], mm[4], mm[5], mm[6], mm[8], mm[9], mm[10])
    return all(abs(g - r) < eps for g, r in zip(got, ref))


def maya_point(c):
    """컨트롤의 Maya 월드 위치. 모양 중심(maya_center)이 있으면 그것, 없으면 행렬 이동값.
    → (점, 출처) — 행렬이 원점이고 중심값도 없으면 (None, ...)."""
    if c.get("maya_center"):
        return tuple(c["maya_center"]), _t("maya_point.1")
    mm = c["maya_matrix"]
    t = (mm[12], mm[13], mm[14])
    if v_len(t) < 1e-6:
        return None, _t("maya_point.2")
    return t, _t("maya_point.3")


# ── Maya → 언리얼 좌표 자동 보정 ───────────────────────────────────────
def _signed_perms():
    import itertools
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            m = [[0.0] * 3 for _ in range(3)]
            for r in range(3):
                m[r][perm[r]] = float(signs[r])
            det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                   - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                   + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
            yield m, det


def _apply(m, p):
    return tuple(m[r][0] * p[0] + m[r][1] * p[1] + m[r][2] * p[2] for r in range(3))


def calibrate(maya_pts, ue_pts):
    """같은 이름의 뼈 위치 쌍으로 Maya→언리얼 변환(축 대응·부호, 균일 배율, 이동)을 찾습니다.
    → (함수 p→p', 배율, 평균 오차)."""
    keys = [k for k in maya_pts if k in ue_pts]
    if len(keys) < 3:
        raise RuntimeError(_t("calibrate.1"))
    A = [tuple(maya_pts[k]) for k in keys]
    B = [tuple(ue_pts[k]) for k in keys]
    ca = v_mul(tuple(map(sum, zip(*A))), 1.0 / len(A))
    cb = v_mul(tuple(map(sum, zip(*B))), 1.0 / len(B))
    a0 = [v_sub(p, ca) for p in A]
    b0 = [v_sub(p, cb) for p in B]
    sa = math.sqrt(sum(v_dot(p, p) for p in a0) / len(a0)) or 1.0
    sb = math.sqrt(sum(v_dot(p, p) for p in b0) / len(b0)) or 1.0
    scale = sb / sa
    best = None
    for m, det in _signed_perms():
        err = sum(v_len(v_sub(v_mul(_apply(m, p), scale), q)) for p, q in zip(a0, b0)) / len(a0)
        rank = (round(err, 3), 0 if det < 0 else 1)       # 오차가 같으면 손잡이가 바뀌는 쪽(det<0) 우선
        if best is None or rank < best[0]:
            best = (rank, m, err)
    _, m, err = best
    return (lambda p: v_add(v_mul(_apply(m, v_sub(tuple(p), ca)), scale), cb)), scale, err, m


# ── 데이터 해석(순수) ───────────────────────────────────────────────────
def plan(data):
    """JSON → 빌드 계획: fk 목록, ik 목록, 컨트롤별 종류.
    fk: [{"ctrl","bone","late","group"}]  ik: [{"part","ik","pv","switch","root","mid","end"}]"""
    ctrls = data["controls"]
    kind = {}
    fk, ik = [], []

    def add_fk(names, late=False, group="body"):
        for n in names:
            c = ctrls.get(n)
            kind.setdefault(n, "fk")
            if c and c.get("bone"):
                fk.append({"ctrl": n, "bone": c["bone"], "late": late, "group": group})

    for role, n in data.get("globals", {}).items():
        kind.setdefault(n, "set" if role.endswith("set") or role == "set_parent" else "global")
        if role in ("tier1", "pelvis", "cog") and ctrls.get(n, {}).get("bone"):
            fk.append({"ctrl": n, "bone": ctrls[n]["bone"], "late": False, "group": "body"})

    for p in data.get("parts", []):
        r = p.get("roles", {})
        for n in r.get("set", []):
            kind[n] = "set"
        if p["kind"] in ("arm", "leg"):
            add_fk(r.get("clavicle", []), group=p["id"])
            add_fk(r.get("fk", []), group=p["id"])
            add_fk(r.get("toe", []), late=True, group=p["id"])
            for n in r.get("ik_mid", []):             # IK 가운데(무릎·팔꿈치) 컨트롤 — LIMB_IK_MID 부위만, 나머지는 skip
                kind[n] = "ik_mid" if p["kind"] in LIMB_IK_MID else "skip"
            for n in r.get("ik_root", []):            # IK 시작(고관절·어깨) 컨트롤 — LIMB_IK_ROOT 부위만, 나머지는 skip
                kind[n] = "ik_root" if p["kind"] in LIMB_IK_ROOT else "skip"
            iks, pvs = r.get("ik", []), r.get("pv", [])
            fks = [ctrls[n]["bone"] for n in r.get("fk", []) if ctrls.get(n, {}).get("bone")]
            if iks and pvs and len(fks) >= 3 and iks[0] in ctrls and pvs[0] in ctrls:
                end = ctrls[iks[0]].get("bone") or fks[2]
                chain = fks[:fks.index(end) + 1] if end in fks else fks[:3]
                roots = [n for n in r.get("ik_root", []) if n in ctrls] if p["kind"] in LIMB_IK_ROOT else []
                mids = [n for n in r.get("ik_mid", []) if n in ctrls] if p["kind"] in LIMB_IK_MID else []
                fk_end = next((n for n in r.get("fk", []) if ctrls.get(n, {}).get("bone") == chain[-1]), None)
                ik.append({"part": p["id"], "kind": p["kind"], "ik": iks[0], "pv": pvs[0], "switch": p.get("switch"),
                           "root": chain[0], "mid": chain[-2], "end": chain[-1], "fk_end": fk_end,
                           "ik_root": roots[0] if roots else None, "ik_mid": mids[0] if mids else None})
                kind[iks[0]], kind[pvs[0]] = "ik", "pv"
        elif p["kind"] == "finger":
            for f in p.get("fingers", {}).values():
                add_fk(f.get("fk", []), late=True, group=p["id"])
        elif p["kind"] == "spine":
            add_fk(r.get("fk", []))
        elif p["kind"] == "head":
            add_fk(r.get("neck", []) + r.get("head", []))
    for g in data.get("addbone", []):
        if g.get("set"):
            kind[g["set"]] = "set"
        for c in g.get("chains", []):
            add_fk(c.get("fk", []), late=True, group="addbone_" + g["group"])
    for n in ctrls:
        kind.setdefault(n, "other")
    return fk, ik, kind


def resolve_parents(data, fk, ik, kind, bone_parent):
    """언리얼에서 쓸 컨트롤 계층을 정합니다(순수 함수).
    RISO 컨트롤은 Maya에서 서로 직접 부모-자식이 아니라서, FK는 '뼈 계층'으로 계층을 만듭니다.
    bone_parent(뼈) → 부모 뼈 이름 또는 None.
    컨트롤은 뼈 아래에 두지 않고 컨트롤 계층에만 둡니다.
    → (parents, follow)
       parents: {컨트롤: ("ctrl", 부모 컨트롤) | None}
       follow:  {손가락·발가락·에드본 사슬 시작, 팔다리 Set, 손가락 묶음 컨트롤: 따라갈 뼈}
                (IK 결과를 따라가야 하는 경우 그래프에서 이 뼈로 오프셋을 갱신합니다)"""
    ctrls = data["controls"]
    g = data.get("globals", {})
    has = lambda n: bool(n) and n in ctrls  # noqa: E731
    first = lambda *ns: next((n for n in ns if has(n)), None)  # noqa: E731
    top = first(g.get("tier1_sub"), g.get("tier1"))
    base = first(g.get("cog_sub"), g.get("cog"), g.get("tier1_sub"), g.get("tier1"))
    pelvis_ctrls = set(n for n in (g.get("pelvis"), g.get("pelvis_sub")) if has(n))
    spine_ctrls = set()
    for p in data.get("parts", []):
        if p["kind"] == "spine":
            spine_ctrls.update(p.get("roles", {}).get("fk", []))
    global_names = set(n for n in g.values() if has(n))
    late = set(f["ctrl"] for f in fk if f["late"])
    bone_to_ctrl = {}
    for f in fk:
        bone_to_ctrl.setdefault(f["bone"], f["ctrl"])
    out, follow = {}, {}

    def as_ctrl(n):
        return ("ctrl", n) if has(n) else None

    def maya_parent(n):
        p = ctrls[n].get("parent")
        return p if has(p) and p != n else None

    # 전역: root → root_sub → COG → COG_sub → pelvis → pelvis_sub
    chain = [("tier1", None), ("tier1_sub", "tier1"), ("cog", ("tier1_sub", "tier1")),
             ("cog_sub", "cog"), ("pelvis", ("cog_sub", "cog", "tier1_sub", "tier1")), ("pelvis_sub", "pelvis")]
    for role, parent_roles in chain:
        n = g.get(role)
        if not has(n):
            continue
        if parent_roles is None:
            out[n] = None
            continue
        roles = parent_roles if isinstance(parent_roles, tuple) else (parent_roles,)
        out[n] = as_ctrl(first(*[g.get(r) for r in roles]))
    for n in global_names - set(out):                  # Master_Set 등
        out[n] = as_ctrl(maya_parent(n) or top)

    # FK: 가장 가까운 '컨트롤이 있는 조상 뼈'의 컨트롤 밑으로
    for f in fk:
        n = f["ctrl"]
        if n in out:
            continue
        derived, b = None, bone_parent(f["bone"])
        while b:
            if b in bone_to_ctrl and bone_to_ctrl[b] != n:
                derived = bone_to_ctrl[b]
                break
            b = bone_parent(b)
        if n in late and derived not in late:
            pb = bone_parent(f["bone"])                # 손가락·발가락·에드본 사슬 시작
            out[n] = as_ctrl(derived if derived not in (None, g.get("tier1"), g.get("tier1_sub")) else base)
            if pb:
                follow[n] = pb
        elif derived is None or derived in (g.get("tier1"), g.get("tier1_sub")):
            out[n] = as_ctrl(base)
        elif n in spine_ctrls and derived in pelvis_ctrls:
            out[n] = as_ctrl(base)                     # 스파인은 pelvis가 아니라 COG를 따라감
        else:
            out[n] = ("ctrl", derived)

    # Set 계층: Set_parent → Master_Set · 에드본 Set · 팔다리 Set
    set_parent = first(g.get("set_parent"))
    set_root = set_parent or top
    if set_parent:
        out[set_parent] = as_ctrl(top)
    if has(g.get("master_set")):
        out[g["master_set"]] = as_ctrl(set_root)
    for grp in data.get("addbone", []):
        if has(grp.get("set")):
            out[grp["set"]] = as_ctrl(set_root)
    head_ctrl = None
    for p in data.get("parts", []):
        r = p.get("roles", {})
        if p["kind"] == "head":
            head_ctrl = first(*r.get("head", [])) or head_ctrl
        if p["kind"] not in ("arm", "leg"):
            continue
        limb = [n for n in r.get("fk", []) if has(n) and ctrls[n].get("bone")]
        end_ctrl = limb[-1] if limb else None
        end_bone = ctrls[end_ctrl]["bone"] if end_ctrl else None
        for n in r.get("set", []):                     # 계층은 Set_parent 밑, 위치는 손·발 뼈를 따라감
            if has(n):
                out[n] = as_ctrl(set_root)
                if end_bone:
                    follow[n] = end_bone
        for n in r.get("ik_root", []):                 # IK 시작 컨트롤: Maya 오프셋을 잡은 공간 부모(pelvis 등)
            if not has(n):
                continue
            sd = ctrls[n].get("space_driver") or {}
            if sd.get("control") and has(sd.get("node")):
                out[n] = as_ctrl(sd["node"])
            else:                                      # 예전 JSON: 같은 다리 첫 FK 컨트롤의 부모
                out[n] = out.get(limb[0]) if limb else as_ctrl(base)
        roots_ = [n for n in r.get("ik_root", []) if has(n)]
        for n in r.get("ik_mid", []):                  # 무릎 컨트롤: 계층은 IK 시작 컨트롤 밑(위치는 그래프가 매번 무릎에 맞춤)
            if has(n):
                out[n] = as_ctrl(roots_[0]) if roots_ else (out.get(limb[0]) if limb else as_ctrl(base))
        for n in r.get("finger_anim", []):             # 손가락 묶음 컨트롤: 손 FK 밑, 손 뼈를 따라감
            if has(n):
                out[n] = as_ctrl(end_ctrl or base)
                if end_bone:
                    follow[n] = end_bone
    for p in data.get("parts", []):                    # 눈: head 밑, 좌우 눈은 Eye_all 밑
        if p["kind"] != "eye":
            continue
        r = p.get("roles", {})
        eye_all = first(*r.get("all", []))
        if eye_all:
            out[eye_all] = as_ctrl(head_ctrl or base)
        for n in r.get("l", []) + r.get("r", []):
            if has(n) and n not in out:
                out[n] = as_ctrl(eye_all or head_ctrl or base)

    # IK·PV·기타
    for n in ctrls:
        if n in out or kind.get(n) == "skip":
            continue
        k = kind.get(n, "other")
        if k in ("ik", "pv", "set"):
            out[n] = as_ctrl(maya_parent(n) or top)
        else:
            out[n] = as_ctrl(maya_parent(n) or base or top)
    return out, follow


def topo_order(ctrls, parents=None):
    """부모 컨트롤이 먼저 오도록 정렬. parents가 있으면 그 계층을 씁니다."""
    out, seen = [], set()

    def parent_of(n):
        if parents is not None:
            p = parents.get(n)
            return p[1] if p and p[0] == "ctrl" else None
        return ctrls[n].get("parent")

    def visit(n, stack=()):
        if n in seen or n in stack:
            return
        p = parent_of(n)
        if p in ctrls:
            visit(p, stack + (n,))
        seen.add(n)
        out.append(n)
    for n in ctrls:
        visit(n)
    return out


def plan_spaces(ctrls, built, ctrl_parent, kind):
    """Follow(공간 전환) 계획(순수 함수). JSON의 controls[n]["follow"]를 언리얼에 만든 컨트롤 기준으로 정리합니다.
    built: 만든 컨트롤 집합, ctrl_parent: {컨트롤: 언리얼 부모 컨트롤}, kind: {컨트롤: 종류}
    → (spaces, notes)
       spaces: [{"ctrl", "attr", "cands": [(번호, 따라갈 컨트롤 또는 None=World)]}]  따라갈 컨트롤이 먼저 오게 정렬
       notes:  로그로 남길 문장 목록"""
    def above(n):
        out, p = [], ctrl_parent.get(n)
        while p and p not in out:
            out.append(p)
            p = ctrl_parent.get(p)
        return out

    spaces, notes = {}, []
    for n in ctrls:
        fls = ctrls[n].get("follow") or []
        if n not in built or not fls:
            continue
        if len(fls) > 1:
            notes.append(_t("plan_spaces.1") % (n, len(fls), fls[0]["attr"]))
        fl = fls[0]
        by_index = {}
        for t in fl.get("targets", []):
            by_index.setdefault(int(t["index"]), []).append(t.get("driver"))
        cands, dropped = [], []
        for idx in sorted(by_index):
            ok = []
            for d in by_index[idx]:
                if d is None:
                    ok.append(None)
                elif d not in built:
                    dropped.append(_t("plan_spaces.2") % (idx, d))
                elif d == n or n in above(d):
                    dropped.append(_t("plan_spaces.3") % (idx, d))
                else:
                    ok.append(d)
            if not ok:
                continue
            ok.sort(key=lambda d: (d is not None, kind.get(d) != "fk"))   # World, 그다음 FK 우선(스파인은 FK만)
            cands.append((idx, ok[0]))
        if dropped:
            notes.append(_t("plan_spaces.4") % (n, fl["attr"], ", ".join(dropped)))
        if cands:
            spaces[n] = {"ctrl": n, "attr": fl["attr"], "cands": cands}

    # 순서: 따라갈 컨트롤(또는 그 위 컨트롤)이 Follow를 가지면 그쪽을 먼저
    def deps(n):
        out = set()
        for _, d in spaces[n]["cands"]:
            if d:
                out.update(x for x in [d] + above(d) if x in spaces and x != n)
        return out
    order, state = [], {}

    def visit(n):
        if state.get(n) == 2:
            return
        if state.get(n) == 1:
            notes.append(_t("visit.1") % n)
            return
        state[n] = 1
        for m in sorted(deps(n)):
            visit(m)
        state[n] = 2
        order.append(spaces[n])
    for n in sorted(spaces):
        visit(n)
    return order, notes


def limb_stretch(r, soft=0.0, neg=False, lock=0.0, stretch=0.0, ikfk=1.0, lo_up=None, lo_low=None, squash=None,
                 vo_up=None, vo_low=None):
    """Maya 팔다리 Stretch·Softness·Lock 식(순수 함수, 그래프와 같은 식 — 시험용 기준).
    r: 지금 거리 ÷ (뼈 길이 합 × Global_Scale)
    → (위 배율, 아래 배율, 위 Squash, 아래 Squash)  모두 IKFK로 섞은 뒤 값(FK=1)"""
    a, z = soft * 0.01, soft * 0.005
    pos = max(r, 1.0) + a
    t = max(r - z, 1.0 - a) if neg else pos
    c = max(r + z, 1.0) if neg else pos
    lerp = lambda x, y, w: x + (y - x) * w  # noqa: E731
    t_lk, c_lk = lerp(t, 1.0, lock), lerp(c, 1.0, lock)
    t_st, c_st = lerp(1.0, t_lk, stretch), lerp(1.0, c_lk, stretch)
    if lo_up is not None:
        t_st += (lo_up - 1.0) * ikfk
    if lo_low is not None:
        c_st += (lo_low - 1.0) * ikfk
    sq_t = lerp(1.0, 1.0 / t_lk, squash) if squash is not None else 1.0
    sq_c = lerp(1.0, 1.0 / c_lk, squash) if squash is not None else 1.0
    sq_t, sq_c = lerp(1.0, sq_t, ikfk), lerp(1.0, sq_c, ikfk)
    clamp = lambda v: min(max(v, 0.1), 10.0)  # noqa: E731
    if vo_up is not None:
        sq_t = clamp(sq_t + (vo_up - 1.0) * ikfk)
    if vo_low is not None:
        sq_c = clamp(sq_c + (vo_low - 1.0) * ikfk)
    return (lerp(1.0, t_st, ikfk), lerp(1.0, c_st, ikfk), sq_t, sq_c)


def knee_segment_squash(r, squash=0.0, vo=None, ikfk=1.0):
    """무릎 기준 구간 굵기(순수 함수, 그래프와 같은 식 — 시험용 기준). Maya _build_leg_twist A단계와 같은 식.
    r: 지금 구간 길이 ÷ (처음 길이 × GS)  →  clamp(lerp(1, 1/r, Squash) + (Volume_offset − 1) × IKFK, 0.1, 10)"""
    v = 1.0 + (1.0 / r - 1.0) * squash
    if vo is not None:
        v += (vo - 1.0) * ikfk
    return min(max(v, 0.1), 10.0)


FK_ONLY_TAG = "const.fk_only"   # 손가락·에드본 IK 관련 채널 표시 이름 끝(언리얼은 FK만)
FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")


def is_fk_only_attr(data, ctrl, attr):
    """언리얼에서 손가락·에드본은 FK만 만들어서, 그쪽 IK 관련 채널은 눌러도 동작이 없음(순수 함수).
    손가락: Finger_IK…, {손가락}_IKFK / 에드본 Set 컨트롤: 이름에 IK가 든 채널, …SS_Intensity."""
    if attr.startswith("Finger_IK") or any(attr == f + "_IKFK" for f in FINGER_NAMES):
        return True
    ab_sets = set(g.get("set") for g in (data or {}).get("addbone", []) if g.get("set"))
    return ctrl in ab_sets and ("IK" in attr or attr.endswith("SS_Intensity"))


def enum_display_name(attr, items):
    """enum 채널 표시 이름: 'Follow (0 World · 1 root · 2 COG)'."""
    return "%s (%s)" % (attr, " · ".join("%d %s" % (v, n) for n, v in items)) if items else attr


def sdk_chains(data):
    """손가락·에드본 SDK 사슬을 한데 모음 → {컨트롤: [SDK 항목, …]} (FINGER_SDK가 꺼지면 빈 사전)."""
    if not FINGER_SDK:
        return {}
    out = {}
    for key in ("finger_sdk", "addbone_sdk"):
        for per in (data.get(key) or {}).values():
            out.update(per)
    return out


def graph_sections(data, fk, ik, follow_ctrls, depth):
    """그래프를 부위별 구역으로 나눕니다(실행 순서 = 목록 순서, 순수 함수).
    follow_ctrls: IK 결과를 따라가야 하는 사슬 시작 컨트롤 집합. depth(뼈) → 계층 깊이.
    → [(제목, [("fk", 항목) | ("ik", 항목) | ("follow", 컨트롤)])]"""
    by_depth = lambda items: sorted(items, key=lambda f: depth(f["bone"]))  # noqa: E731
    used = set()
    out = []

    def take(items):
        items = [f for f in items if id(f) not in used]
        used.update(id(f) for f in items)
        return items

    fsdk = set(sdk_chains(data))

    def late_ops(items):
        ops = []
        for f in by_depth(take(items)):
            if f["ctrl"] in follow_ctrls:
                ops.append(("follow", f["ctrl"]))
            if f["ctrl"] in fsdk:
                ops.append(("finger_sdk", f["ctrl"]))     # 손가락·에드본 SDK 회전 → 컨트롤 오프셋(FK 읽기 전에)
            ops.append(("fk", f))
        return ops

    groups = {}
    for f in fk:
        groups.setdefault(f.get("group", "body"), []).append(f)
    out.append((_t("graph_sections.1"),
                [("fk", f) for f in by_depth(take([f for f in groups.get("body", []) if not f["late"]]))]))
    ik_by_part = {i["part"]: i for i in ik}
    for p in data.get("parts", []):
        if p["kind"] not in ("arm", "leg"):
            continue
        items = groups.get(p["id"], [])
        ops = [("fk", f) for f in by_depth(take([f for f in items if not f["late"]]))]
        if p["id"] in ik_by_part:
            ops.insert(0, ("scale_ctrls", ik_by_part[p["id"]]))   # 손·발 FK·IK 컨트롤 크기(이 컨트롤을 읽기 전에)
            if ik_by_part[p["id"]].get("ik_root"):
                ops.append(("hip", ik_by_part[p["id"]]))          # IK 시작 컨트롤: 고관절 위치(스트레치·IK보다 먼저)
            ops.append(("stretch", ik_by_part[p["id"]]))          # 스트레치: FK 다음, IK 바로 앞(뼈 길이를 정함)
            ops.append(("ik", ik_by_part[p["id"]]))
            if ik_by_part[p["id"]].get("ik_mid"):
                ops.append(("knee", ik_by_part[p["id"]]))         # 무릎 컨트롤: IK 결과 위에 오프셋(손·발 스케일보다 먼저)
            ops.append(("scale", ik_by_part[p["id"]]))            # 손·발 스케일(IK·FK가 끝난 뒤, 손가락·발가락 전에)
            if p["kind"] == "leg" and LEG_FK_AUTO_ROTATE:
                ops.append(("fk_roll", ik_by_part[p["id"]]))      # FK Auto_Rotate: 발 롤 → 비틀림 뼈(무릎이 비틀림 뼈를 다시 놓은 뒤)
        ops += late_ops([f for f in items if f["late"]])
        r = p.get("roles", {})
        ops += [("follow", n) for n in r.get("set", []) + r.get("finger_anim", []) if n in follow_ctrls]
        out.append(("%s FK · IK" % p["id"], ops))
    for p in data.get("parts", []):
        if p["kind"] == "finger":
            out.append((_t("graph_sections.2") % p["id"], late_ops(groups.get(p["id"], []))))
    for g in data.get("addbone", []):
        out.append((_t("graph_sections.3") % g["group"], late_ops(groups.get("addbone_" + g["group"], []))))
    rest = [f for f in fk if id(f) not in used]
    if rest:
        out.append((_t("graph_sections.4"), [("fk", f) for f in by_depth([f for f in rest if not f["late"]])]
                    + late_ops([f for f in rest if f["late"]])))
    return [(t, ops) for t, ops in out if ops]


# ── 언리얼 ──────────────────────────────────────────────────────────────
_LANG = ["ko"]      # 지금 쓰는 언어(run에서 LANGUAGE · JSON lang으로 정함)


def set_language(lang):
    _LANG[0] = lang if lang in ("ko", "en", "ja") else "en"
    return _LANG[0]


def _t(key):
    """MSG 표의 문구(지금 언어, 없으면 ko)."""
    e = MSG.get(key)
    if not e:
        return key
    return e.get(_LANG[0]) or e["ko"]


_PERF = [None]   # 실행 중인 시간 측정(Perf) — 있으면 로그 앞에 시작 후 경과 초를 붙임


def _stamp():
    p = _PERF[0]
    return "[+%6.1fs] " % p.elapsed() if p else ""


def log(msg):
    import unreal
    unreal.log("[RISO] " + _stamp() + msg)


WARNINGS = []   # 실행 중 남긴 경고(마지막에 요약)


def warn(msg):
    import unreal
    WARNINGS.append(msg)
    unreal.log_warning("[RISO] " + _stamp() + msg)


class Perf(object):
    """시간 측정: 구간(진행 단계)마다 걸린 시간, API 함수별 횟수·시간, 그래프 크기에 따른 호출당 시간 변화,
    작업 종류별 시간을 모읍니다. 빌드 동작은 바꾸지 않습니다."""
    BUCKET = 500          # 그래프 노드 수 구간(호출당 시간이 노드 수에 따라 늘어나는지 보기 위함)
    GROW_FNS = ("gc.add_unit_node_from_struct_path", "gc.add_link", "gc.set_pin_default_value",
                "gc.set_node_position_by_name", "gc.add_comment_node")

    def __init__(self, clock=None):
        self.clock = clock or time.time
        self.t0 = self.clock()
        self.api = 0.0
        self.calls = 0
        self.nodes = 0
        self.links = 0
        self.fn = {}          # 함수 → [횟수, 합계 초, 최대 초]
        self.grow = {}        # (함수, 노드 구간) → [횟수, 합계 초]
        self.ops = {}         # 작업 종류 → [횟수, 합계 초, API 초, API 횟수]
        self.rows = []        # 끝난 구간 (이름, 초, API 초, API 횟수, 시작 노드, 끝 노드)
        self.seg = None
        self.cur_op = None
        self.lines = []

    def elapsed(self):
        return self.clock() - self.t0

    def record(self, name, sec, result=None):
        self.api += sec
        self.calls += 1
        e = self.fn.setdefault(name, [0, 0.0, 0.0])
        e[0] += 1
        e[1] += sec
        e[2] = max(e[2], sec)
        if name in self.GROW_FNS:
            g = self.grow.setdefault((name, self.nodes // self.BUCKET), [0, 0.0])
            g[0] += 1
            g[1] += sec
        if name == "gc.add_unit_node_from_struct_path" and result:
            self.nodes += 1
        elif name == "gc.add_link" and result:
            self.links += 1

    def wrap(self, obj, tag):
        return _Timed(obj, self, tag) if obj is not None else obj

    # 구간
    def begin(self, label):
        self.end()
        self.seg = (label, self.clock(), self.api, self.calls, self.nodes)

    def end(self):
        self.op_flush()
        if not self.seg:
            return
        label, t, a, c, n = self.seg
        self.seg = None
        dt = self.clock() - t
        api = self.api - a
        self.rows.append((label, dt, api, self.calls - c, n, self.nodes))
        log(_t("perf.seg") % (label, dt, api, self.calls - c, max(0.0, dt - api), n, self.nodes))

    # 작업(op)
    def op_start(self, kind):
        self.op_flush()
        self.cur_op = (kind, self.clock(), self.api, self.calls)

    def op_flush(self):
        if not self.cur_op:
            return
        kind, t, a, c = self.cur_op
        self.cur_op = None
        e = self.ops.setdefault(kind, [0, 0.0, 0.0, 0])
        e[0] += 1
        e[1] += self.clock() - t
        e[2] += self.api - a
        e[3] += self.calls - c

    def _out(self, line):
        self.lines.append(line)
        log(line)

    def report(self):
        """마지막 요약: 로그와 Saved/Logs/RISO_timing_*.txt"""
        self.end()
        tot = self.elapsed()
        self._out(_t("perf.total") % (tot, self.api, self.calls, max(0.0, tot - self.api), self.nodes, self.links))
        self._out(_t("perf.h_seg"))
        for label, dt, api, c, n0, n1 in sorted(self.rows, key=lambda r: -r[1])[:12]:
            self._out("  %7.1fs  API %7.1fs / %6d  %s  (%d→%d)" % (dt, api, c, label, n0, n1))
        self._out(_t("perf.h_fn"))
        for name, (n, sec, mx) in sorted(self.fn.items(), key=lambda kv: -kv[1][1])[:16]:
            self._out("  %7.1fs  %6d  avg %7.1fms  max %7.1fms  %s" % (sec, n, 1000.0 * sec / max(1, n), 1000.0 * mx, name))
        self._out(_t("perf.h_grow") % self.BUCKET)
        for name in self.GROW_FNS:
            cells = sorted((b, v) for (f, b), v in self.grow.items() if f == name)
            if cells:
                self._out("  %s: %s" % (name.split(".", 1)[1], ", ".join(
                    "%d~:%.1fms" % (b * self.BUCKET, 1000.0 * v[1] / max(1, v[0])) for b, v in cells)))
        self._out(_t("perf.h_op"))
        for kind, (n, sec, api, c) in sorted(self.ops.items(), key=lambda kv: -kv[1][1]):
            if c == 0 and sec < 0.001:
                continue                                        # 건너뛴 작업(Backward에서 안 하는 종류)
            self._out("  %7.1fs  %5d  avg %6.2fs  API %6.1f%%  calls/op %5.1f  %s" % (
                sec, n, sec / max(1, n), 100.0 * api / max(1e-9, sec), float(c) / max(1, n), kind))
        return self.lines

    def save(self, folder):
        try:
            path = os.path.join(folder, "RISO_timing_%s.txt" % time.strftime("%Y%m%d_%H%M%S"))
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(self.lines + [""] + self.probe_lines()))
            return path
        except Exception:  # noqa: BLE001
            return ""

    def probe_lines(self):
        return list(getattr(self, "probe", []))


class _Timed(object):
    """API 객체를 감싸서 함수 호출마다 걸린 시간을 Perf에 기록합니다(동작은 그대로)."""

    def __init__(self, obj, perf, tag):
        object.__setattr__(self, "_o", obj)
        object.__setattr__(self, "_p", perf)
        object.__setattr__(self, "_tag", tag)

    def __getattr__(self, name):
        a = getattr(self._o, name)
        if not callable(a):
            return a
        perf, key = self._p, self._tag + "." + name

        def timed(*args, **kw):
            t = perf.clock()
            r = None
            try:
                r = a(*args, **kw)
                return r
            finally:
                perf.record(key, perf.clock() - t, r)
        return timed

    def __setattr__(self, name, value):
        setattr(self._o, name, value)

    def __eq__(self, other):
        return self._o == (other._o if isinstance(other, _Timed) else other)

    def __hash__(self):
        return hash(self._o)

    def __bool__(self):
        return bool(self._o)

    __nonzero__ = __bool__


PROBE_WORDS = ("suspend", "notif", "bracket", "batch", "import", "export", "recompil", "compile",
               "interaction", "undo", "transact", "copy", "paste", "text", "layout", "reset", "mute")


def api_probe(objs):
    """속도 개선에 쓸 수 있는 함수가 이 언리얼 버전에 있는지 — 이름에 PROBE_WORDS가 든 공개 함수 목록."""
    out = []
    for tag, o in objs:
        if o is None:
            continue
        o = getattr(o, "_o", o)
        try:
            names = sorted(n for n in dir(o) if not n.startswith("_") and any(w in n.lower() for w in PROBE_WORDS))
        except Exception:  # noqa: BLE001
            names = []
        out.append("%s (%s): %s" % (tag, type(o).__name__, ", ".join(names) or "-"))
    return out


class Progress(object):
    """언리얼 진행 창(취소 버튼 포함). 창을 띄울 수 없으면 로그만 남깁니다. 전체 100 기준."""

    def __init__(self, total=100.0):
        self.task = None
        try:
            import unreal
            self.task = unreal.ScopedSlowTask(total, _t("prog.title"))
            self.task.__enter__()
            self.task.make_dialog(True)
        except Exception:  # noqa: BLE001
            self.task = None

    def step(self, amount, text):
        log(text)
        if not self.task:
            return
        try:
            self.task.enter_progress_frame(amount, text)
            cancel = self.task.should_cancel()
        except Exception:  # noqa: BLE001
            return
        if cancel:
            raise RuntimeError(_t("prog.cancel"))

    def close(self):
        if self.task:
            try:
                self.task.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
            self.task = None


class Builder(object):

    def __init__(self, data, mesh):
        import unreal
        self.u = unreal
        self.data = data
        self.mesh = mesh
        self.ctrls = data["controls"]

    # ── 에셋 ──
    def create_asset(self):
        u = self.u
        mesh_path = self.mesh.get_path_name().split(".")[0]
        folder, name = mesh_path.rsplit("/", 1)
        target = "%s/%s%s" % (folder, name, RIG_SUFFIX)
        if u.EditorAssetLibrary.does_asset_exist(target):
            try:                                               # 지난 빌드가 남긴 참조 정리(함수 그래프 컨트롤러 등)
                u.SystemLibrary.collect_garbage()
            except Exception:  # noqa: BLE001
                pass
            try:                                               # 열려 있는 에디터를 먼저 닫음
                old = u.load_asset(target)
                if old:
                    u.get_editor_subsystem(u.AssetEditorSubsystem).close_all_editors_for_asset(old)
                del old
            except Exception:  # noqa: BLE001
                pass
            deleted = u.EditorAssetLibrary.delete_asset(target)
            if not deleted or u.EditorAssetLibrary.does_asset_exist(target):
                raise RuntimeError(_t("create_asset.1") % target)
        rig = u.ControlRigBlueprintFactory.create_control_rig_from_skeletal_mesh_or_skeleton(
            selected_object=self.mesh)
        if not rig:
            raise RuntimeError(_t("create_asset.2"))
        made = rig.get_path_name().split(".")[0]
        if made != target:
            u.EditorAssetLibrary.rename_asset(made, target)
            rig = u.load_asset(target)
        try:
            rig.set_auto_vm_recompile(False)
        except Exception:  # noqa: BLE001
            pass
        self.rig = rig
        self.hier = rig.hierarchy if hasattr(rig, "hierarchy") else rig.get_editor_property("hierarchy")
        self.hc = rig.get_hierarchy_controller()
        self.gc = self.graph_controller(rig)
        perf = _PERF[0]
        if perf:                                                 # 시간 측정: API 객체를 감싸 호출마다 시간 기록
            perf.probe = api_probe((("graph_controller", self.gc), ("rig", rig),
                                    ("hierarchy_controller", self.hc), ("hierarchy", self.hier)))
            for line in perf.probe:
                log(_t("perf.probe") + line)
            self.gc = perf.wrap(self.gc, "gc")
            self.hc = perf.wrap(self.hc, "hc")
            self.hier = perf.wrap(self.hier, "hier")
        log(_t("create_asset.3") + target)
        return target

    @staticmethod
    def _is_struct(node, short):
        """노드가 RigUnit_{short} 인지 — 구조체 이름으로 판별합니다(파이썬에 노출되지 않는 버전 대비)."""
        try:
            s = node.get_script_struct()
            return bool(s) and s.get_name() in ("RigUnit_" + short, short)
        except Exception:  # noqa: BLE001
            return False

    @classmethod
    def _is_begin(cls, node):
        """Forward Solve(BeginExecution) 노드인지."""
        return cls._is_struct(node, "BeginExecution")

    def graph_controller(self, rig):
        """그래프 컨트롤러를 가져옵니다. 버전마다 되는 방법이 달라 차례로 시도하고, 실패한 방법은 로그로 남깁니다."""
        tried = []

        def attempt(label, fn):
            try:
                c = fn()
            except Exception as e:  # noqa: BLE001
                tried.append("%s: %s" % (label, e))
                return None
            if c is None:
                tried.append("%s: None" % label)
            return c

        model = attempt("get_default_model", rig.get_default_model)
        candidates = [
            ("get_or_create_controller(default_model)", lambda: rig.get_or_create_controller(model) if model else None),
            ("get_controller(default_model)", lambda: rig.get_controller(model) if model else None),
            ("get_or_create_controller()", lambda: rig.get_or_create_controller()),
            ("get_controller_by_name(RigVMModel)", lambda: rig.get_controller_by_name("RigVMModel")),
            ("get_controller()", lambda: rig.get_controller()),
        ]
        for label, fn in candidates:
            c = attempt(label, fn)
            if c is not None:
                log(_t("graph_controller.1") + label)
                return c
        # 마지막 수단 — 모든 그래프 중 Forward Solve가 있는 그래프
        for m in attempt("get_all_models", rig.get_all_models) or []:
            try:
                if any(self._is_begin(n) for n in m.get_nodes()):
                    c = rig.get_or_create_controller(m)
                    if c is not None:
                        log(_t("graph_controller.2") + str(m.get_name()))
                        return c
            except Exception as e:  # noqa: BLE001
                tried.append("get_all_models(%s): %s" % (m, e))
        for t in tried:
            warn(_t("graph_controller.3") + t)
        raise RuntimeError(_t("graph_controller.4"))

    # ── 계층 도우미 ──
    def bkey(self, bone):
        return self.u.RigElementKey(type=self.u.RigElementType.BONE, name=bone)

    def ckey(self, name):
        return self.u.RigElementKey(type=self.u.RigElementType.CONTROL, name=name)

    def has_bone(self, bone):
        return bool(bone) and self.hier.contains(self.bkey(bone))

    def bone_global(self, bone):
        return self.hier.get_global_transform(self.bkey(bone), True)

    def bone_pos(self, bone):
        t = self.bone_global(bone).translation
        return (t.x, t.y, t.z)

    def bone_parent(self, bone):
        try:
            p = self.hier.get_first_parent(self.bkey(bone))
            return p if p and str(p.name) not in ("", "None") else None
        except Exception:  # noqa: BLE001
            return None

    def bone_parent_name(self, bone):
        if not self.has_bone(bone):
            return None
        p = self.bone_parent(bone)
        return str(p.name) if p else None

    def bone_depth(self, bone):
        d, k = 0, self.bkey(bone)
        while True:
            try:
                k = self.hier.get_first_parent(k)
            except Exception:  # noqa: BLE001
                return d
            if not k or str(k.name) in ("", "None"):
                return d
            d += 1

    # ── 좌표 보정 ──
    def calibrate(self):
        ue = {}
        for b in self.data.get("joints", {}):
            if self.has_bone(b):
                ue[b] = self.bone_pos(b)
        self.to_ue, self.scale, err, self.axis_m = calibrate(self.data.get("joints", {}), ue)
        log(_t("calibrate.2") % (len(ue), self.scale, err))
        if err > 1.0:
            warn(_t("calibrate.3"))

    def maya_rot_to_ue(self, mm):
        """Maya 월드 행렬(16개)의 X·Y축을 언리얼 축으로 옮겨 회전을 만듭니다."""
        u = self.u
        x = v_norm(_apply(self.axis_m, (mm[0], mm[1], mm[2])))
        y = v_norm(_apply(self.axis_m, (mm[4], mm[5], mm[6])))
        return u.MathLibrary.make_rot_from_xy(u.Vector(*x), u.Vector(*y))

    # ── 배치 계산 ──
    def maya_pos_ue(self, name):
        """컨트롤의 Maya 위치(모양 중심 우선)를 언리얼 좌표로. 못 구하면 None."""
        p, src = maya_point(self.ctrls[name])
        return (self.to_ue(p) if p else None), src

    def ik_setup(self, item):
        """IK 축과 PV 위치를 한 번에 정합니다(팔다리마다 한 번 계산해 저장).
        축은 반올림하지 않고 정확한 로컬 벡터를 씁니다.
        PV는 '팔꿈치(무릎)에서 위팔(허벅지) 뼈의 secondary 방향'에 둡니다.
        Two Bone IK는 그 축이 PV를 향하도록 비트므로, 이렇게 두면 IK를 켠 순간 포즈가 FK와 같습니다."""
        cache = self.__dict__.setdefault("_ik_cache", {})
        if item["part"] in cache:
            return cache[item["part"]]
        at = self.bone_global(item["root"])
        rot = at.rotation
        a = (at.translation.x, at.translation.y, at.translation.z)
        b, c = self.bone_pos(item["mid"]), self.bone_pos(item["end"])
        primary = v_norm(_unrot(rot, v_sub(b, a)))
        ac = v_sub(c, a)
        t = v_dot(v_sub(b, a), ac) / (v_dot(ac, ac) or 1.0)
        bend = v_sub(b, v_add(a, v_mul(ac, t)))
        length = v_len(v_sub(b, a)) + v_len(v_sub(c, b))
        maya_pv, maya_src = self.maya_pos_ue(item["pv"])
        maya_dir = v_sub(maya_pv, b) if maya_pv else None
        # 굽는 방향: 실제로 굽어 있으면 그 방향, 거의 펴져 있으면 Maya PV 방향, 그것도 없으면 끝 뼈의 자식 방향
        if v_len(bend) > length * 0.01:
            hint, src = bend, _t("ik_setup.1")
        elif maya_dir and v_len(maya_dir) > 1e-3:
            hint, src = maya_dir, _t("ik_setup.2")
        else:
            hint, src = self.end_child_dir(item["end"]), _t("ik_setup.3")
            warn(_t("ik_setup.4") % (item["part"], maya_src))
        loc = _unrot(rot, hint)
        loc = v_sub(loc, v_mul(primary, v_dot(loc, primary)))
        if v_len(loc) < 1e-6:
            loc = v_cross(primary, (0.0, 0.0, 1.0)) if abs(primary[2]) < 0.9 else v_cross(primary, (0.0, 1.0, 0.0))
        secondary = v_norm(loc)
        sec_world = v_norm(_rot(rot, secondary))
        dist = length * 0.75
        if maya_dir and v_len(maya_dir) > length * 0.2:
            dist = v_len(maya_dir)                       # Maya PV와 같은 거리
            if v_dot(v_norm(maya_dir), sec_world) < 0:
                warn(_t("ik_setup.5") % item["part"])
        pv = v_add(b, v_mul(sec_world, dist))
        if src == _t("ik_setup.1") and maya_dir and v_len(maya_dir) > length * 0.2:
            # Maya PV가 이미 굽는 면(어깨·팔꿈치·손) 위에 있고 굽은 쪽이면 그 자리 그대로 — 면 안 어디든 IK 결과는 같다
            nrm = v_cross(v_sub(b, a), v_sub(c, b))
            if v_len(nrm) > 1e-9:
                nrm = v_norm(nrm)
                off = abs(v_dot(v_sub(maya_pv, a), nrm))
                rel = v_sub(maya_pv, a)
                side = v_sub(rel, v_mul(v_norm(v_sub(b, a)), v_dot(rel, v_norm(v_sub(b, a)))))
                if off <= v_len(maya_dir) * math.sin(math.radians(1.0)) and v_dot(side, sec_world) > 0:
                    pv, src = tuple(maya_pv), _t("ik_setup.6")
        cache[item["part"]] = {"primary": primary, "secondary": secondary, "pv": pv, "source": src,
                               "maya_pv": maya_pv, "bend": bend, "length": length}
        return cache[item["part"]]

    def pv_position(self, item):
        return self.ik_setup(item)["pv"]

    def end_child_dir(self, bone):
        """끝 뼈(손·발) → 자식 뼈들 평균 방향(발이면 대략 앞쪽). 자식이 없으면 월드 +Y."""
        kids = self.bone_children(bone)
        if not kids:
            return (0.0, 1.0, 0.0)
        p = self.bone_pos(bone)
        avg = v_mul(tuple(map(sum, zip(*[self.bone_pos(k) for k in kids]))), 1.0 / len(kids))
        return v_sub(avg, p)

    def bone_children(self, bone):
        try:
            kids = self.hier.get_children(self.bkey(bone), False) or []
        except Exception:  # noqa: BLE001
            return []
        return [str(k.name) for k in kids if k.type == self.u.RigElementType.BONE]

    def bone_primary_local(self, bone):
        """뼈가 뻗는 로컬 축(±X/±Y/±Z). 자식 평균 방향, 자식이 없으면 부모에서 이 뼈로 오는 방향."""
        g = self.bone_global(bone)
        p = (g.translation.x, g.translation.y, g.translation.z)
        kids = self.bone_children(bone)
        if kids:
            avg = v_mul(tuple(map(sum, zip(*[self.bone_pos(k) for k in kids]))), 1.0 / len(kids))
            d = v_sub(avg, p)
        else:
            pb = self.bone_parent_name(bone)
            d = v_sub(p, self.bone_pos(pb)) if pb else (1.0, 0.0, 0.0)
        if v_len(d) < 1e-6:
            return (1.0, 0.0, 0.0)
        return dominant_axis(_unrot(g.rotation, d))

    # ── 진단 ──
    def diagnose(self, ik):
        """IK 축·PV 계산 결과를 숫자로 남깁니다(빌드 결과는 바꾸지 않음)."""
        D = lambda msg: log(_t("diagnose.1") + msg)  # noqa: E731
        f3 = lambda v: "(%.3f, %.3f, %.3f)" % tuple(v)  # noqa: E731
        f1 = lambda v: "(%.1f, %.1f, %.1f)" % tuple(v)  # noqa: E731

        def ang(u, v):
            u, v = v_norm(u), v_norm(v)
            return math.degrees(math.acos(max(-1.0, min(1.0, v_dot(u, v))))) if v_len(u) and v_len(v) else -1.0

        D(_t("diagnose.2"))
        for i in ik:
            s = self.ik_setup(i)
            b = self.bone_pos(i["mid"])
            D(_t("diagnose.3") % (
                i["part"], i["root"], i["mid"], i["end"], s["length"],
                100.0 * v_len(s["bend"]) / (s["length"] or 1), s["source"]))
            D(_t("diagnose.4") % (f3(s["primary"]), f3(s["secondary"])))
            if s["maya_pv"]:
                D(_t("diagnose.5") % (
                    f1(s["maya_pv"]), f1(s["pv"]), v_len(v_sub(s["pv"], s["maya_pv"])),
                    ang(v_sub(s["pv"], b), v_sub(s["maya_pv"], b))))
            else:
                D(_t("diagnose.6") % f1(s["pv"]))

    # ── 모양 라이브러리 ──
    def shape_library_info(self):
        """모양 이름 → {"normal": 얇은 축(원의 수직축) 단위 벡터, "radius": 반지름}.
        1) 에셋의 모양 라이브러리 정의에서 메시를 찾습니다(5.8은 ShapeProxy, 5.4는 static_mesh).
        2) 안 되면 /ControlRig/Controls 의 StaticMesh 이름으로 찾습니다.
        3) 그래도 안 되면 정의·에셋 목록을 진단 로그로 남기고 가정값을 씁니다."""
        u = self.u
        wanted = set(SHAPES.values()) | set(GLOBAL_ROLE_SHAPES.values()) | set(PART_ROLE_SHAPES.values())
        found = {}
        diag = []          # 실패했을 때만 출력할 진단 줄

        def bounds_ext(mesh):
            for fn in ("get_bounding_box", "get_bounds"):
                if not hasattr(mesh, fn):
                    continue
                b = getattr(mesh, fn)()
                if hasattr(b, "max") and hasattr(b, "min"):
                    return [b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z]
                if hasattr(b, "box_extent"):
                    e = b.box_extent
                    return [e.x * 2.0, e.y * 2.0, e.z * 2.0]
            raise RuntimeError(_t("bounds_ext.1") % type(mesh).__name__)

        def measure(name, mesh, xf=None, via=""):
            ext = bounds_ext(mesh)
            sc, rq = (1.0, 1.0, 1.0), None
            if xf is not None:
                sc = (abs(xf.scale3d.x), abs(xf.scale3d.y), abs(xf.scale3d.z))
                rq = xf.rotation
            ext = [e * s for e, s in zip(ext, sc)]
            i = min(range(3), key=lambda k: ext[k])
            normal = [0.0, 0.0, 0.0]
            normal[i] = 1.0
            normal = tuple(normal)
            if rq is not None:
                normal = v_norm(_rot(rq, normal))
            found[name] = {"normal": normal, "radius": max(ext) * 0.5 or 1.0}
            log(_t("measure.1") % (
                name, ext[0], ext[1], ext[2], "XYZ"[i], found[name]["radius"], mesh.get_path_name(), via))

        def props(obj):
            return [n for n in dir(obj) if not n.startswith("_")][:40]

        def resolve(obj, depth=0):
            """정의 안의 값(프록시·소프트 참조·메시)을 따라가 크기를 잴 수 있는 메시를 찾습니다."""
            if obj is None or depth > 3:
                return None
            if hasattr(obj, "load_synchronous"):
                try:
                    obj = obj.load_synchronous()
                except Exception:  # noqa: BLE001
                    return None
                if obj is None:
                    return None
            if hasattr(obj, "get_bounding_box") or hasattr(obj, "get_bounds"):
                if isinstance(obj, u.Object):
                    return obj
            for p in ("static_mesh", "mesh", "shape_mesh", "shape", "source_mesh", "proxy", "object", "asset"):
                try:
                    v = obj.get_editor_property(p)
                except Exception:  # noqa: BLE001
                    continue
                m = resolve(v, depth + 1)
                if m is not None:
                    return m
            return None

        def mesh_of(d):
            """5.8: shape_proxy 먼저(static_mesh는 deprecated), 5.4: static_mesh."""
            tried = []
            for p in ("shape_proxy", "static_mesh"):
                try:
                    v = d.get_editor_property(p)
                except Exception as e:  # noqa: BLE001
                    tried.append("%s: %s" % (p, str(e).split(":")[-1].strip()[:80]))
                    continue
                m = resolve(v)
                if m is not None:
                    return m, p
                tried.append(_t("mesh_of.1") % (p, type(v).__name__, v, props(v) if v is not None else "-"))
            return None, " / ".join(tried)

        # 1) 에셋에 지정된 라이브러리 정의
        libs = []
        try:
            for l in self.rig.get_editor_property("shape_libraries") or []:
                l = l.load_synchronous() if hasattr(l, "load_synchronous") else l
                if l:
                    libs.append(l)
        except Exception as e:  # noqa: BLE001
            warn(_t("shape_library_info.1") % e)
        for lib in libs:
            try:
                defs = list(lib.get_editor_property("shapes") or [])
                log(_t("shape_library_info.2") % (lib.get_path_name(), len(defs)))
            except Exception as e:  # noqa: BLE001
                warn(_t("shape_library_info.3") % (lib.get_path_name(), e))
                continue
            for d in defs:
                try:
                    name = str(d.get_editor_property("shape_name"))
                except Exception as e:  # noqa: BLE001
                    diag.append(_t("shape_library_info.4") % (e, props(d)))
                    continue
                if name not in wanted or name in found:
                    continue
                xf = None
                try:
                    xf = d.get_editor_property("transform")
                except Exception:  # noqa: BLE001
                    pass
                mesh, via = mesh_of(d)
                if mesh is None:
                    diag.append(_t("shape_library_info.5") % (name, via, props(d)))
                    continue
                try:
                    measure(name, mesh, xf, ", " + via)
                except Exception as e:  # noqa: BLE001
                    diag.append(_t("shape_library_info.6") % (name, e))

        # 2) 이름으로 메시 찾기: 'Circle_Thick' → circle + (thick | 3mm)
        missing = wanted - set(found)
        if missing:
            try:
                paths = list(u.EditorAssetLibrary.list_assets("/ControlRig/Controls", True, False))
            except Exception as e:  # noqa: BLE001
                paths = []
                diag.append(_t("shape_library_info.7") % e)
            short = lambda p: p.rsplit("/", 1)[-1].split(".")[0].lower()  # noqa: E731
            for name in sorted(missing):
                base, _, variant = name.lower().partition("_")
                tags = {"thick": ("thick", "3mm"), "solid": ("solid",), "thin": ("thin", "1mm")}.get(variant, (variant,))
                hits = [p for p in paths if base in short(p)]
                hits.sort(key=lambda p: (not any(t in short(p) for t in tags), len(short(p))))
                for p in hits:
                    a = u.load_asset(p)
                    if a is None or not (hasattr(a, "get_bounding_box") or hasattr(a, "get_bounds")):
                        continue
                    try:
                        measure(name, a, None, _t("shape_library_info.8"))
                        break
                    except Exception as e:  # noqa: BLE001
                        diag.append(_t("shape_library_info.9") % (name, p, e))
            if wanted - set(found):
                names = sorted(set(short(p) for p in paths))
                diag.append(_t("shape_library_info.10") % (len(names), ", ".join(names[:80])))

        for name in sorted(wanted - set(found)):
            warn(_t("shape_library_info.11")
                 % (name, SHAPE_BASE_RADIUS, SHAPE_NORMAL_FALLBACK))
        if wanted - set(found):
            for line in diag:
                log(_t("shape_library_info.12") + line)
        self.shape_info = found
        return found

    def set_shape_axis(self, name, c, gt):
        """축을 뼈에 맞춘 Set의 모양 면: Maya 커브 면의 수직축을 컨트롤(=뼈) 로컬로 옮긴 뒤 가장 가까운 축으로 맞춤.
        → 로컬 단위 벡터. Maya 면 정보가 없으면 None(모양 회전 없음)과 경고."""
        mn = c.get("maya_shape_normal")
        if not mn:
            warn(_t("set_shape_axis.1") % name)
            return None
        local = v_norm(_unrot(gt.rotation, v_norm(_apply(self.axis_m, tuple(mn)))))
        axis = snap_axis(local)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(local, axis))))))
        log(_t("set_shape_axis.2") % (
            name, "(%.3f, %.3f, %.3f)" % local, "(%d, %d, %d)" % tuple(int(v) for v in axis), ang))
        if ang > 20.0:
            warn(_t("set_shape_axis.3") % (name, ang))
        return axis

    def fk_circle_axis(self, name, c, gt):
        """FK 원의 수직축(컨트롤 로컬 단위 축). Maya 커브가 놓인 면의 수직축을 컨트롤 로컬로 옮겨 가장 가까운 축으로
        맞춥니다 — Maya에서 보이는 방향 그대로. Maya 면 정보가 없는 예전 데이터만 뼈가 뻗는 축(자식 평균).
        (자식 평균은 에드본 자식이 붙은 뼈 — 예: breast가 달린 spine_02 — 에서 엉뚱한 축이 될 수 있음)"""
        bone_axis = self.bone_primary_local(c["bone"])
        mn = c.get("maya_shape_normal")
        if not mn:
            return bone_axis
        axis = snap_axis(v_norm(_unrot(gt.rotation, v_norm(_apply(self.axis_m, tuple(mn))))))
        if any(abs(a) != abs(b) for a, b in zip(axis, bone_axis)):
            self.__dict__.setdefault("_fk_circle_diff", []).append(
                "%s(%s→%s)" % (name, "XYZ"[[abs(v) for v in bone_axis].index(1.0)] if 1.0 in [abs(v) for v in bone_axis]
                                else "?", "XYZ"[[abs(v) for v in axis].index(1.0)]))
        return axis

    def shape_transform(self, shape, size, normal_target=None):
        """모양 변환: 크기를 Maya 커브 크기에 맞추고, normal_target(컨트롤 로컬)이 있으면 원의 수직축을 그쪽으로 돌립니다."""
        u = self.u
        info = getattr(self, "shape_info", {}).get(shape)
        radius = info["radius"] if info else SHAPE_BASE_RADIUS
        normal = info["normal"] if info else SHAPE_NORMAL_FALLBACK
        sc = max(size * self.scale / radius, 0.01)
        q = quat_from_to(normal, normal_target) if normal_target else (0.0, 0.0, 0.0, 1.0)
        rot = u.Quat(q[0], q[1], q[2], q[3]).rotator()
        return u.Transform(location=u.Vector(0, 0, 0), rotation=rot, scale=u.Vector(sc, sc, sc))

    def maya_box_shape(self, name, gt, shape):
        """Maya 커브 박스를 그대로: 모양 중심·월드 변 길이·월드 정렬(컨트롤 회전과 무관). → 모양 변환 또는 None.
        피벗(컨트롤 위치)은 그대로 뼈에 있고, 모양만 Maya처럼 놓입니다(예: pelvis 박스가 허리 아래로)."""
        u = self.u
        c = self.ctrls[name]
        ext, ctr = c.get("maya_extent"), c.get("maya_center")
        if not (ext and ctr and shape.startswith("Box")):
            return None
        info = getattr(self, "shape_info", {}).get(shape)
        radius = info["radius"] if info else SHAPE_BASE_RADIUS
        e_ue = [abs(v) * self.scale for v in _apply(self.axis_m, tuple(ext))]    # 월드 X·Y·Z 변 길이(언리얼)
        sc = [max(v / (2.0 * radius), 0.01) for v in e_ue]
        q = gt.rotation
        q_inv = u.Quat(-q.x, -q.y, -q.z, q.w)                                     # 모양 회전 = 컨트롤 회전의 반대 → 월드 정렬
        p = self.to_ue(tuple(ctr))
        off = _unrot(q, v_sub(p, (gt.translation.x, gt.translation.y, gt.translation.z)))
        log(_t("maya_box_shape.1") % (
            name, e_ue[0], e_ue[1], e_ue[2], *v_sub(p, (gt.translation.x, gt.translation.y, gt.translation.z))))
        return u.Transform(location=u.Vector(*off), rotation=q_inv.rotator(), scale=u.Vector(*sc))

    def maya_cv_box(self, name, gt, shape):
        """박스 모양을 Maya 커브 CV로 잰 크기 그대로: CV를 컨트롤 로컬로 옮겨
        (컨트롤 축 · 월드 축 · Maya 컨트롤 축) 중 가장 꼭 맞는 상자를 고릅니다. → 모양 변환 또는 None."""
        u = self.u
        c = self.ctrls[name]
        cvs = c.get("maya_cvs")
        if not (cvs and len(cvs) >= 2 and shape.startswith("Box")):
            return None
        q = gt.rotation
        t = (gt.translation.x, gt.translation.y, gt.translation.z)
        pts = [_unrot(q, v_sub(self.to_ue(tuple(p)), t)) for p in cvs]
        world = tuple(_unrot(q, ax) for ax in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
        maya_fr = None
        mm = c.get("maya_matrix")
        if mm and len(mm) >= 11:
            ax = [v_norm(_apply(self.axis_m, (mm[r], mm[r + 1], mm[r + 2]))) for r in (0, 4, 8)]
            fr = frame_orthonormal(ax[0], ax[1])
            maya_fr = tuple(_unrot(q, v) for v in fr) if fr else None
        frames = [((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), world, maya_fr]
        fit = fit_box(pts, frames)
        if fit is None:
            return None
        idx, ctr, ext = fit
        info = getattr(self, "shape_info", {}).get(shape)
        radius = info["radius"] if info else SHAPE_BASE_RADIUS
        sc = [max(e / (2.0 * radius), 0.01) for e in ext]
        rq = quat_from_basis(*frames[idx])
        log(_t("maya_cv_box.1") % (
            name, ext[0], ext[1], ext[2], (_t("maya_cv_box.2"), _t("maya_cv_box.3"), _t("maya_cv_box.4"))[idx]))
        return u.Transform(location=u.Vector(*ctr), rotation=u.Quat(*rq).rotator(), scale=u.Vector(*sc))

    def grow_shape(self, name, shape, shape_t, item):
        """모양의 가장 긴 변이 위 뼈 길이 × IK_ROOT_SIZE_RATIO보다 짧으면 세 축을 같은 배율로 키움(모양 비율·중심 방향 유지)."""
        u = self.u
        info = getattr(self, "shape_info", {}).get(shape)
        radius = info["radius"] if info else SHAPE_BASE_RADIUS
        sc = shape_t.scale3d
        edge = max(sc.x, sc.y, sc.z) * 2.0 * radius
        l_up = v_len(v_sub(self.bone_pos(item["mid"]), self.bone_pos(item["root"])))
        want = l_up * IK_ROOT_SIZE_RATIO
        if edge <= 1e-6 or edge >= want:
            log(_t("grow_shape.1") % (name, edge, l_up, IK_ROOT_SIZE_RATIO))
            return shape_t
        k = want / edge
        shape_t.scale3d = u.Vector(sc.x * k, sc.y * k, sc.z * k)
        t = shape_t.translation
        shape_t.translation = u.Vector(t.x * k, t.y * k, t.z * k)
        log(_t("grow_shape.2") % (
            name, edge, want, l_up, IK_ROOT_SIZE_RATIO))
        return shape_t

    def control_global(self, name, kind_of, ik_by_ctrl, pv_pos):
        u = self.u
        c = self.ctrls[name]
        if kind_of == "ik" and name in ik_by_ctrl:
            item = ik_by_ctrl[name]
            bt = self.bone_global(item["end"])
            if item.get("kind") in WORLD_ALIGNED_IK:      # 회전은 월드 정렬, 위치는 Maya 피벗(바닥) — 없으면 끝 뼈
                piv = c.get("maya_pivot")
                loc = u.Vector(*self.to_ue(tuple(piv))) if piv else bt.translation
                return u.Transform(location=loc, rotation=u.Rotator(0, 0, 0), scale=u.Vector(1, 1, 1))
            return bt
        if kind_of in ("ik_root", "ik_mid") and c.get("bone") and self.has_bone(c["bone"]):
            bt = self.bone_global(c["bone"])      # 위치는 뼈. 회전은 다리(Maya 월드 정렬)면 월드, 팔(Maya 뼈 정렬)이면 뼈
            if getattr(self, "ik_ctrl_part_kind", {}).get(name) in WORLD_ALIGNED_IK:
                return u.Transform(location=bt.translation, rotation=u.Rotator(0, 0, 0), scale=u.Vector(1, 1, 1))
            t = u.Transform(location=bt.translation, rotation=u.Rotator(0, 0, 0), scale=u.Vector(1, 1, 1))
            t.rotation = bt.rotation              # Quat 그대로(생성자는 Rotator만 받음 — 변환 오차 없이)
            return t
        if kind_of == "pv" and name in pv_pos:
            return u.Transform(location=u.Vector(*pv_pos[name]), rotation=u.Rotator(0, 0, 0),
                               scale=u.Vector(1, 1, 1))
        if c.get("bone") and self.has_bone(c["bone"]):
            return self.bone_global(c["bone"])
        # 뼈가 없는 컨트롤(Set·Eye 등): 모양 중심 위치, Maya에서 회전이 없으면 언리얼에서도 월드 정렬
        mm = c["maya_matrix"]
        p, src = self.maya_pos_ue(name)
        if p is None:
            self.no_position.append(name)
            p = self.to_ue((0.0, 0.0, 0.0))
        align = getattr(self, "set_align", {}).get(name)
        if align and self.has_bone(align):                # 손 Set: 축은 손 뼈와 같게
            t = u.Transform(location=u.Vector(*p), scale=u.Vector(1, 1, 1))
            t.rotation = self.bone_global(align).rotation
            return t
        rot = u.Rotator(0, 0, 0) if is_identity_rot(mm) else self.maya_rot_to_ue(mm)
        return u.Transform(location=u.Vector(*p), rotation=rot, scale=u.Vector(1, 1, 1))

    # ── 컨트롤 만들기 ──
    def add_transform_control(self, name, parent_key, global_t, parent_global, shape, color, shape_t,
                              position_only=False):
        """position_only: 이동만 되는 컨트롤(Position 타입). 안 되면 일반 컨트롤로 만들고 경고."""
        u = self.u
        s = u.RigControlSettings()
        s.control_type = u.RigControlType.EULER_TRANSFORM
        value = u.RigHierarchy.make_control_value_from_euler_transform(
            u.EulerTransform(location=u.Vector(0, 0, 0), rotation=u.Rotator(0, 0, 0), scale=u.Vector(1, 1, 1)))
        if position_only:
            try:
                s.control_type = u.RigControlType.POSITION
                value = u.RigHierarchy.make_control_value_from_vector(u.Vector(0, 0, 0))
            except Exception as e:  # noqa: BLE001
                s.control_type = u.RigControlType.EULER_TRANSFORM
                warn(_t("add_transform_control.1") % (name, e))
        s.animation_type = u.RigControlAnimationType.ANIMATION_CONTROL
        s.shape_name = shape
        s.shape_color = u.LinearColor(color[0], color[1], color[2], 1.0)
        s.shape_visible = True
        key = self.hc.add_control(name, parent_key or u.RigElementKey(), s, value)
        local = global_t.make_relative(parent_global) if parent_global else global_t
        self.hier.set_control_offset_transform(key, local, True, True)
        try:
            self.hier.set_control_shape_transform(key, shape_t, True)
        except Exception as e:  # noqa: BLE001
            warn(_t("add_transform_control.2") % (name, e))
        return key

    # ── 채널(Animation Channel) ──
    _CH_TYPES = {"float": "FLOAT", "int": "INTEGER", "enum": "INTEGER", "bool": "BOOL"}

    def _ch_value(self, kind, v):
        H = self.u.RigHierarchy
        if kind == "float":
            return H.make_control_value_from_float(float(v))
        if kind == "bool":
            return H.make_control_value_from_bool(bool(v))
        return H.make_control_value_from_int(int(v))

    def _ch_read(self, kind, cv):
        H = self.u.RigHierarchy
        if kind == "float":
            return H.get_float_from_control_value(cv)
        if kind == "bool":
            return float(H.get_bool_from_control_value(cv))
        return float(H.get_int_from_control_value(cv))

    def add_channel(self, ctrl, attr, kind, initial, lo=None, hi=None, label="", display=None):
        """ctrl 아래에 Animation Channel을 만듭니다. → 요소 이름(겹치면 IKFK_2 처럼 바뀜). 실패하면 예외.
        display: 표시 이름(enum은 번호와 항목을 넣음). 없으면 속성 이름."""
        u = self.u
        s = u.RigControlSettings()
        s.control_type = getattr(u.RigControlType, self._CH_TYPES[kind])
        s.animation_type = u.RigControlAnimationType.ANIMATION_CHANNEL
        s.shape_visible = False
        if kind != "bool" and lo is not None and hi is not None:
            try:
                s.minimum_value = self._ch_value(kind, lo)
                s.maximum_value = self._ch_value(kind, hi)
                s.limit_enabled = [u.RigControlLimitEnabled(True, True)]
            except Exception:  # noqa: BLE001
                pass
        key = self.hc.add_animation_channel(attr, self.keys[ctrl], s)
        name = str(key.name) if key else ""
        if not name or name == "None":
            raise RuntimeError(_t("add_channel.1"))
        want = display or attr
        if name != want:                                       # 이름이 겹쳐 바뀌었거나 enum 항목을 넣을 때 표시 이름만 바꿈
            try:
                self.hc.set_display_name(key, want)
            except Exception as e:  # noqa: BLE001
                if not getattr(self, "_display_warned", False):
                    log(_t("add_channel.2") % (name, e))
                    self._display_warned = True
        self.channel_init = getattr(self, "channel_init", [])
        self.channel_init.append((key, ctrl, attr, kind, initial, label))
        return name

    def add_switch(self, set_ctrl, attr, initial):
        """IKFK 값을 Set 컨트롤의 Animation Channel로 만듭니다.
        → ("channel", Set 컨트롤, 채널 이름, 요소 이름) | ("control", float 컨트롤 이름)"""
        try:
            name = self.add_channel(set_ctrl, attr, "float", initial, 0.0, 1.0, label="IKFK")
            self.channels = getattr(self, "channels", {})
            self.channels[(set_ctrl, attr)] = {"name": name, "type": "float", "enum": None}
            self.apply_channel_init()
            log(_t("add_switch.1") % (set_ctrl, attr, name))
            return ("channel", set_ctrl, attr, name)
        except Exception as e:  # noqa: BLE001
            fname = "%s_%s" % (set_ctrl, attr)
            warn(_t("add_switch.2") % (set_ctrl, fname, e))
            self.add_float_control(fname, self.keys[set_ctrl], initial)
            return ("control", fname)

    def build_user_channels(self, switches):
        """Maya 사용자 속성(Stretch, Follow, Leg_FK_visibility …)을 각 컨트롤의 채널로 만듭니다.
        switches: 이미 만든 IKFK 같은 (컨트롤, 속성) 집합 — 건너뜁니다.
        → self.channels[(컨트롤, 속성)] = {"name": 요소 이름, "type", "enum"}"""
        self.channels = getattr(self, "channels", {})
        total = sum(len(c.get("user_attrs") or []) for c in self.ctrls.values())
        if not any("user_attrs" in c for c in self.ctrls.values()):
            warn(_t("build_user_channels.1"))
            return
        counts, enums, failed = {}, {}, []
        skipped = 0
        fk_only = []
        for ctrl in self.keys:
            for a in self.ctrls.get(ctrl, {}).get("user_attrs") or []:
                k = (ctrl, a["name"])
                if k in switches:
                    continue
                if a["name"] in UNSUPPORTED_ATTRS:              # 언리얼 미지원 — 채널을 만들지 않음
                    skipped += 1
                    continue
                init = a.get("value") if a.get("value") is not None else a.get("default", 0)   # Maya 현재 값(빌드가 넣은 값)
                lo_, hi_ = a.get("min"), a.get("max")
                if a["name"] in OFFSET_ATTRS:                  # 범위가 빠진 JSON이어도 0.1~2
                    lo_ = OFFSET_RANGE[0] if lo_ is None else lo_
                    hi_ = OFFSET_RANGE[1] if hi_ is None else hi_
                    if a.get("value") is None and a.get("default") is None:
                        init = 1.0
                disp = (a["name"] + _t(LOCK_NOTE_TAG) if a["name"] in LIMB_LOCK_ATTRS.values()
                        else enum_display_name(a["name"], a.get("enum")))
                if is_fk_only_attr(getattr(self, "data", None), ctrl, a["name"]):
                    disp += _t(FK_ONLY_TAG)
                    fk_only.append("%s.%s" % (ctrl, a["name"]))
                try:
                    name = self.add_channel(ctrl, a["name"], a["type"], init, lo_, hi_, display=disp)
                except Exception as e:  # noqa: BLE001
                    failed.append("%s.%s(%s)" % (ctrl, a["name"], e))
                    continue
                self.channels[k] = {"name": name, "type": a["type"], "enum": a.get("enum")}
                counts[a["type"]] = counts.get(a["type"], 0) + 1
                if a.get("enum"):
                    labels = " / ".join("%d %s" % (v, n) for n, v in a["enum"])
                    enums.setdefault(labels, []).append("%s.%s" % (ctrl, a["name"]))
        made = sum(counts.values())
        log(_t("build_user_channels.2") % (
            made, total, ", ".join("%s %d" % (t, n) for t, n in sorted(counts.items())) or _t("build_user_channels.3")))
        log(_t("build_user_channels.4") + _t(ATTR_NOTICE))
        if skipped:
            log(_t("build_user_channels.5") % skipped)
        if any(a in LIMB_LOCK_ATTRS.values() for _, a in self.channels):
            log(_t("build_user_channels.6"))
        if fk_only:
            log(_t("fk_only.1") % (len(fk_only), ", ".join(fk_only[:8]) + (" …" if len(fk_only) > 8 else "")))
        for labels, plugs in enums.items():                     # enum은 정수 채널 — 번호와 이름은 표시 이름에도 넣음
            log(_t("build_user_channels.7") % (labels, ", ".join(plugs)))
        if failed:
            warn(_t("build_user_channels.8") % (len(failed), ", ".join(failed[:6])))

    def apply_channel_init(self, report=False):
        """채널의 처음 값을 넣습니다. report=True면 실제로 들어간 값을 확인해 로그로 남깁니다."""
        u = self.u
        ok, bad = 0, []
        for key, ctrl, attr, kind, initial, label in getattr(self, "channel_init", []):
            v = self._ch_value(kind, initial)
            try:
                self.hier.set_control_value(key, v, u.RigControlValueType.INITIAL)
                self.hier.set_control_value(key, v, u.RigControlValueType.CURRENT)
            except Exception as e:  # noqa: BLE001
                bad.append("%s.%s(%s)" % (ctrl, attr, e))
                continue
            if not report:
                continue
            try:
                got = self._ch_read(kind, self.hier.get_control_value(key, u.RigControlValueType.INITIAL))
            except Exception as e:  # noqa: BLE001
                log(_t("apply_channel_init.1") % e)
                return
            if abs(got - float(initial)) > 1e-4:
                bad.append(_t("apply_channel_init.2") % (ctrl, attr, got, float(initial)))
            elif label == "IKFK":
                log(_t("apply_channel_init.3") % (ctrl, got))
            else:
                ok += 1
        if report:
            log(_t("apply_channel_init.4") % ok)
        if bad and (report or not getattr(self, "_init_warned", False)):
            warn(_t("apply_channel_init.5") % (len(bad), ", ".join(bad[:6])))
            self._init_warned = True

    def add_float_control(self, name, parent_key, initial):
        u = self.u
        s = u.RigControlSettings()
        s.control_type = u.RigControlType.FLOAT
        s.animation_type = u.RigControlAnimationType.ANIMATION_CONTROL
        s.shape_visible = False
        try:
            s.minimum_value = u.RigHierarchy.make_control_value_from_float(0.0)
            s.maximum_value = u.RigHierarchy.make_control_value_from_float(1.0)
            s.limit_enabled = [u.RigControlLimitEnabled(True, True)]
        except Exception:  # noqa: BLE001
            pass
        return self.hc.add_control(name, parent_key, s, u.RigHierarchy.make_control_value_from_float(initial))

    def plan_space_switch(self, ik, kind):
        """Follow(공간 전환) 계획 → self.spaces. 채널이 없는 항목은 뺍니다."""
        spaces, notes = plan_spaces(self.ctrls, set(self.keys), self.ctrl_parent, kind)
        for s in notes:
            log("Follow: " + s)
        self.spaces = []
        g = self.data.get("globals", {})
        root_ctrls = set(n for n in (g.get("tier1_sub"), g.get("tier1")) if n)
        head_ctrls = set(n for p in self.data.get("parts", []) if p["kind"] == "head"
                         for n in p.get("roles", {}).get("head", []))
        eye_all_ctrls = set(n for p in self.data.get("parts", []) if p["kind"] == "eye"
                            for n in p.get("roles", {}).get("all", []))
        self._eye_all_ctrls = eye_all_ctrls
        for s in spaces:
            ch = getattr(self, "channels", {}).get((s["ctrl"], s["attr"]))
            if not ch or ch["type"] not in ("int", "enum"):
                warn(_t("plan_space_switch.1") % (s["ctrl"], s["attr"]))
                continue
            s["channel"] = ch["name"]
            s["labels"] = dict((v, nm) for nm, v in (ch.get("enum") or []))
            s["base"] = self._space_base(s, ch, root_ctrls, head_ctrls)
            self.spaces.append(s)
        self.space_ctrls = set(s["ctrl"] for s in self.spaces)
        renamed, failed = 0, []
        for s in self.spaces:                     # 시퀀서 채널 이름만 보고도 베이크 기준을 알 수 있게
            ch = self.channels[(s["ctrl"], s["attr"])]
            name = enum_display_name(s["attr"], ch.get("enum")) + _t(FOLLOW_LAYERED_TAG) % s["labels"].get(s["base"], s["base"])
            try:
                self.hc.set_display_name(self.ckey(s["channel"]), name)
                renamed += 1
            except Exception as e:  # noqa: BLE001
                failed.append("%s.%s(%s)" % (s["ctrl"], s["attr"], e))
        if renamed:
            log(_t("plan_space_switch.2") % (
                renamed, (_t(FOLLOW_LAYERED_TAG) % "root").strip()))
        if failed:
            warn(_t("plan_space_switch.3")
                 % ", ".join(failed[:6]))
        self.space_scale = {}                     # IK 컨트롤: Hand_Scale·Foot_Scale도 Follow 결과에 곱함
        for i in ik:
            src = self._limb_scale_src(i)
            if src[0] and i["ik"] in self.space_ctrls:
                self.space_scale[i["ik"]] = src
        if not any("follow" in c for c in self.ctrls.values()):
            warn(_t("plan_space_switch.4"))
        for s in self.spaces:
            log(_t("plan_space_switch.5") % (s["ctrl"], ", ".join(
                "%d %s(%s)" % (i, s["labels"].get(i, "?"), d or "World") for i, d in s["cands"]),
                s["base"], s["labels"].get(s["base"], "?")))
        if self.spaces:
            log(_t("plan_space_switch.6")
                + _t(ATTR_NOTICE))

    def _space_base(self, s, ch, root_ctrls, head_ctrls):
        """베이크 기준 번호 = 채널 처음값(Maya 값). head는 Neck, Eye_all은 Head(항목 이름 우선), 나머지는 root가 맞는지 확인합니다.
        처음값과 같아야 레이어 키가 없을 때 원본 애니메이션이 그대로 나옵니다."""
        idxs = [i for i, _ in s["cands"]]
        a = next((x for x in self.ctrls[s["ctrl"]].get("user_attrs") or [] if x["name"] == s["attr"]), {})
        v = a.get("value") if a.get("value") is not None else a.get("default", idxs[0])
        try:
            base = int(round(float(v)))
        except (TypeError, ValueError):
            base = idxs[0]
        if base not in idxs:
            warn(_t("space_base.1") % (s["ctrl"], s["attr"], v, idxs[0]))
            base = idxs[0]
        if s["ctrl"] in head_ctrls:
            want = ([i for i, _ in s["cands"] if str(s["labels"].get(i, "")).lower() == "neck"]
                    or [i for i, d in s["cands"] if d and d == self.ctrl_parent.get(s["ctrl"])])
            want_name = "Neck"
        elif s["ctrl"] in getattr(self, "_eye_all_ctrls", ()):  # Maya가 Eye_all Follow를 Head로 둠
            want = ([i for i, _ in s["cands"] if str(s["labels"].get(i, "")).lower() == "head"]
                    or [i for i, d in s["cands"] if d and d in head_ctrls])
            want_name = "Head"
        else:
            want = [i for i, d in s["cands"] if d in root_ctrls]
            want_name = "root"
        if want and base != want[0]:
            warn(_t("space_base.2") % (
                     s["ctrl"], s["attr"], base, s["labels"].get(base, "?"), want[0], want_name,
                     s["labels"].get(base, base), want_name))
        return base

    def ik_effector_offset(self, item):
        """월드 정렬 IK 컨트롤이면 '끝 뼈 ÷ IK 컨트롤'(처음 자세) 상대 변환, 아니면 None."""
        if item.get("kind") not in WORLD_ALIGNED_IK or item["ik"] not in getattr(self, "globals_t", {}):
            return None
        return self.bone_global(item["end"]).make_relative(self.globals_t[item["ik"]])

    def under_any(self, bone, roots):
        """bone이 roots 중 하나이거나 그 자손인지."""
        b = bone
        while b:
            if b in roots:
                return True
            b = self.bone_parent_name(b)
        return False

    def build_controls(self, fk, ik, kind):
        u = self.u
        ik_by_ctrl = {i["ik"]: i for i in ik}
        pv_pos = {i["pv"]: self.pv_position(i) for i in ik}
        parents, follow = resolve_parents(self.data, fk, ik, kind, self.bone_parent_name)
        self.ctrl_parent = {n: (p[1] if p else None) for n, p in parents.items()}
        self.end_fk = {f["bone"]: f["ctrl"] for f in fk}
        ik_roots = set(i["root"] for i in ik)
        pelvis_ctrl = self.data.get("globals", {}).get("pelvis")
        ik_root_item = {i["ik_root"]: i for i in ik if i.get("ik_root")}
        self.ik_items = ik
        self.fk_items = fk
        self.part_roles = {p["id"]: p.get("roles", {}) for p in self.data.get("parts", [])}
        self.ik_ctrl_part_kind = {}               # IK 시작·가운데 컨트롤 → 부위 종류(arm·leg)
        for i in ik:
            for r_ in ("ik_root", "ik_mid"):
                if i.get(r_):
                    self.ik_ctrl_part_kind[i[r_]] = i.get("kind")
        maya_box_ctrls = set(self.data.get("globals", {}).get(r) for r in MAYA_BOX_ROLES) - {None}
        self.shape_library_info()
        self.globals_t = {}
        self.keys = {}
        self.no_position = []
        self.follow = []          # [(컨트롤, 따라갈 뼈, 뼈 기준 상대 변환)] — IK 결과를 따라가야 하는 사슬 시작
        self.set_align = {}       # {Set 컨트롤: 축을 맞출 끝 뼈}
        for i in ik:
            if i.get("kind") in SET_ALIGN_TO_END_BONE and i.get("switch") and i["switch"]["ctrl"] in self.ctrls:
                self.set_align[i["switch"]["ctrl"]] = i["end"]
        if self.set_align:
            log(_t("build_controls.1") % ", ".join("%s ← %s" % kv for kv in sorted(self.set_align.items())))
        rotated = 0
        role_shape = {}
        for role, n in self.data.get("globals", {}).items():
            if role in GLOBAL_ROLE_SHAPES:
                role_shape[n] = GLOBAL_ROLE_SHAPES[role]
        for p in self.data.get("parts", []):
            for role, shp in PART_ROLE_SHAPES.items():
                for n in p.get("roles", {}).get(role, []):
                    role_shape[n] = shp
        for n in topo_order(self.ctrls, parents):
            c = self.ctrls[n]
            k = kind.get(n, "other")
            if k == "skip":
                continue
            shape = role_shape.get(n) or SHAPES.get(k, SHAPES["other"])
            gt = self.control_global(n, k, ik_by_ctrl, pv_pos)
            parent_key, parent_t = None, None
            p = parents.get(n)
            if p and p[1] in self.keys:
                parent_key, parent_t = self.keys[p[1]], self.globals_t[p[1]]
            # 원형 모양의 수직축: FK는 뼈가 뻗는 축, 전역 컨트롤은 월드 위쪽
            target = None
            if shape.startswith(PLANE_SHAPES):
                mn = c.get("maya_shape_normal")
                if shape.startswith("Circle") and k == "fk" and c.get("bone") and self.has_bone(c["bone"]):
                    target = self.fk_circle_axis(n, c, gt)           # FK 원: Maya 커브 면(없으면 뼈가 뻗는 축)
                elif mn:
                    world = v_norm(_apply(self.axis_m, tuple(mn)))   # Maya 커브가 놓인 면 → 언리얼 → 컨트롤 로컬
                    target = v_norm(_unrot(gt.rotation, world))
                elif k == "global":
                    target = v_norm(_unrot(gt.rotation, (0.0, 0.0, 1.0)))
                rotated += 1 if target else 0
            if n in self.set_align and shape.startswith(PLANE_SHAPES):
                target = self.set_shape_axis(n, c, gt)            # 손 Set: Maya 면 → 손 뼈의 가장 가까운 축
            size = c.get("size", 1.0)
            shape_t = self.shape_transform(shape, size, target)
            mb = self.maya_box_shape(n, gt, shape) if n in maya_box_ctrls else None
            if mb is None and shape.startswith("Box"):
                mb = self.maya_cv_box(n, gt, shape)          # 박스는 Maya 커브 CV 크기 그대로(예전 JSON이면 None)
            if mb is not None:
                shape_t = mb
            if k == "ik_root" and IK_ROOT_SIZE_RATIO > 0 and n in ik_root_item \
                    and ik_root_item[n].get("kind") in IK_ROOT_GROW:          # thigh IK만 키움(Maya 비율은 유지)
                shape_t = self.grow_shape(n, shape, shape_t, ik_root_item[n])
            elif mb is None and n == pelvis_ctrl and shape.startswith("Box"):   # 예전 JSON(Maya 박스 정보 없음)만: 월드 위쪽에 가까운 로컬 축만 줄임
                up = _unrot(gt.rotation, (0.0, 0.0, 1.0))
                ax = max(range(3), key=lambda a: abs(up[a]))
                sc = shape_t.scale3d
                vals = [sc.x, sc.y, sc.z]
                vals[ax] *= PELVIS_BOX_HEIGHT
                shape_t.scale3d = u.Vector(*vals)
                log(_t("build_controls.2") % (n, "XYZ"[ax], PELVIS_BOX_HEIGHT))
            if k == "ik" and n in ik_by_ctrl and ik_by_ctrl[n].get("kind") in WORLD_ALIGNED_IK and c.get("maya_pivot"):
                ctr, _src = self.maya_pos_ue(n)               # 피벗이 바닥이라 모양은 Maya 모양 중심으로 옮김
                if ctr:
                    shape_t.translation = u.Vector(*_unrot(gt.rotation, v_sub(ctr, (
                        gt.translation.x, gt.translation.y, gt.translation.z))))
                pv_ = gt.translation
                bp = self.bone_pos(ik_by_ctrl[n]["end"])
                log(_t("build_controls.3") % (
                    n, pv_.x, pv_.y, pv_.z, bp[2] - pv_.z))
            try:
                self.keys[n] = self.add_transform_control(
                    n, parent_key, gt, parent_t, shape, c.get("color", [1, 1, 0]), shape_t,
                    position_only=(k == "ik_root"))
                if k == "ik_mid":
                    arm_ = self.ik_ctrl_part_kind.get(n) == "arm"
                    log(_t("build_controls.4")
                        % (n, _t("build_controls.5") if arm_ else _t("build_controls.6"), _t("build_controls.7") if arm_ else _t("build_controls.8"),
                           p[1] if p else _t("build_controls.9"), _t("build_controls.10") if arm_ else _t("build_controls.11")))
                if k == "ik_root":
                    sd = c.get("space_driver") or {}
                    log(_t("build_controls.12") % (n, p[1] if p else _t("build_controls.13"),
                        "" if sd.get("control") else _t("build_controls.14")))
                self.globals_t[n] = gt
            except Exception as e:  # noqa: BLE001
                warn(_t("build_controls.15") % (n, e))
                continue
            fb = follow.get(n)
            if fb and self.has_bone(fb) and (self.under_any(fb, ik_roots)
                                             or (ADDBONE_SPINE_STRETCH and fb in self.spine_family_bones())):
                self.follow.append((n, fb, gt.make_relative(self.bone_global(fb))))
        if self.no_position:
            warn(_t("build_controls.16")
                 % (len(self.no_position), ", ".join(self.no_position[:8])))
        # IKFK 스위치: Set 컨트롤의 Animation Channel(안 되면 Set 아래 float 컨트롤)
        self.switch_names = {}
        made = {}
        for i in ik:
            sw = i.get("switch")
            if not sw or sw["ctrl"] not in self.keys:
                continue
            if sw["ctrl"] not in made:
                made[sw["ctrl"]] = self.add_switch(sw["ctrl"], sw["attr"], float(sw.get("value", 0.0)))
            self.switch_names[i["part"]] = made[sw["ctrl"]]
            if sw.get("fk", 0) != 0 or sw.get("ik", 1) != 1:
                warn(_t("build_controls.17") % i["part"])
        self.build_user_channels(set((i["switch"]["ctrl"], i["switch"]["attr"]) for i in ik if i.get("switch")))
        self.plan_space_switch(ik, kind)
        roots = [n for n in self.keys if not parents.get(n)]
        log(_t("build_controls.18") % (len(self.keys), len(roots), ", ".join(roots[:6]), rotated,
                                          len(self.follow)))
        diff = getattr(self, "_fk_circle_diff", [])
        if diff:                                                   # 자식 평균과 Maya 면이 다른 FK 원(Maya 면을 따름)
            log(_t("fk_circle.1") % (len(diff), ", ".join(diff[:8]) + (" …" if len(diff) > 8 else "")))

    # ── 그래프 ──
    def suspend_notifs(self, on):
        """그래프 변경 알림 멈추기/다시 켜기. 다시 켤 때 언리얼이 그래프를 한 번에 갱신합니다. → 바뀌었으면 True"""
        if not SUSPEND_NOTIFICATIONS or bool(getattr(self, "_suspended", False)) == bool(on):
            return False
        f = getattr(getattr(self, "rig", None), "suspend_notifications", None)
        if f is None:
            if on:
                log(_t("suspend.none"))
            return False
        if not on:
            self._perf_seg("perf.s_resume")
        try:
            f(bool(on))
        except Exception as e:  # noqa: BLE001
            warn(_t("suspend.fail") % e)
            return False
        self._suspended = bool(on)
        log(_t("suspend.on") if on else _t("suspend.off"))
        return True

    def _progress(self, amount, text):
        if _PERF[0]:
            _PERF[0].begin(text)                                # 앞 구간 시간을 남기고 새 구간 시작
        p = getattr(self, "prog", None)
        if p:
            p.step(amount, text)
        else:
            log(text)

    def _perf_seg(self, key):
        """진행 창과 무관한 측정 구간(좌표 보정·진단·컴파일 등)."""
        if _PERF[0]:
            _PERF[0].begin(_t(key))

    def _perf_op(self, kind):
        if _PERF[0]:
            _PERF[0].op_start(kind)

    def _gc_call(self, fn, args):
        """지금 그래프 컨트롤러 호출 — 되돌리기(Undo) 기록 없이(빌드가 훨씬 빠름). 이 인자를 받지 않는 버전이면 기본 호출."""
        return self._call(self.gc, fn, args)

    def _call(self, ctrl, fn, args):
        """컨트롤러 ctrl의 fn 호출 — setup_undo_redo=False를 붙여 보고, 받지 않는 버전이면 기본 호출."""
        f = getattr(ctrl, fn)
        ok = self.__dict__.setdefault("_no_undo", {})          # 함수마다: None 모름 / True 됨 / False 안 됨
        if ok.get(fn) is not False:
            try:
                r = f(*(args + (False,)))                      # setup_undo_redo=False
                ok[fn] = True
                return r
            except TypeError:
                if ok.get(fn):
                    raise
                ok[fn] = False
        return f(*args)

    def _node(self, struct, x, y):
        return self._node_path(_STRUCT + struct, x, y)

    def _node_path(self, path, x, y):
        self._uid = getattr(self, "_uid", 0) + 1                 # 모든 그래프에서 겹치지 않는 노드 이름(함수 사이 핀을 구별)
        short = path.rsplit(".", 1)[-1]
        for pre in ("RigUnit_", "RigVMFunction_"):
            if short.startswith(pre):
                short = short[len(pre):]
        n = self._gc_call("add_unit_node_from_struct_path",
                          (path, "Execute", self.u.Vector2D(x, y), "%s_%d" % (short, self._uid)))
        if not n:
            raise RuntimeError(_t("node_path.1") + path)
        name = n.get_name()
        self.__dict__.setdefault("_node_graph", {})[name] = getattr(self, "_gid", "main")
        if getattr(self, "_lay_op", None) is not None:
            self._lay_op.append((name, x, y))          # 자동 배치용 기록(구역이 끝나면 옮김)
        return name

    # ── 자동 배치: 작업(op)마다 노드 범위를 재서 가로로 이어 붙이고, 구역은 실제 높이만큼 아래로 ──
    LAY_NODE_W = 380     # 노드 하나의 대략 폭(위치는 왼쪽 위 기준)
    LAY_NODE_H = 300     # 노드 하나의 대략 높이
    LAY_GAP_X = 160      # 작업 사이 가로 여백
    LAY_GAP_Y = 520      # 구역 사이 세로 여백(주석 제목 칸 포함)
    LAY_COL_W = 460      # 작업 안 정리: 열 간격(데이터 흐름 단계마다 한 열)
    LAY_ROW_H = 260      # 작업 안 정리: 계산 노드 세로 간격
    LAY_ROW_H_EXEC = 400  # 작업 안 정리: 실행 노드(Set…·IK) 세로 간격(핀이 많아 큼)

    def _lay_begin(self, keep=False):
        self._lay_ops, self._lay_op, self._lay_links = [], [], []
        self._lay_keep = keep           # True면 작업 안 위치는 그대로 두고 작업·구역 간격만 맞춤

    def _lay_arrange(self, o, links):
        """작업 하나를 데이터 흐름 순서로 정리: 앞 단계 → 뒤 단계가 왼쪽 → 오른쪽 열, 같은 열은 위 → 아래.
        → [(이름, x, y)] (작업 왼쪽 위가 원래 자리)"""
        names = [n for n, _, _ in o]
        idx = {n: i for i, n in enumerate(names)}
        preds = dict((n, []) for n in names)
        for a, b in links:
            if a in idx and b in idx and a != b and a not in preds[b]:
                preds[b].append(a)
        rank = {}
        for n in names:                               # 만든 순서 = 대개 위상 순서; 순환이면 만든 순서로 끊음
            rank[n] = 1 + max([rank[p] for p in preds[n] if p in rank] or [-1])
        cols = {}
        for n in names:
            cols.setdefault(rank[n], []).append(n)
        x0 = min(x for _, x, _ in o)
        y0 = min(y for _, _, y in o)
        order, out = {}, []
        for r in sorted(cols):
            col = cols[r]
            col.sort(key=lambda n: (sum(order[p] for p in preds[n] if p in order) /
                                    max(1, len([p for p in preds[n] if p in order])) if any(p in order for p in preds[n])
                                    else idx[n], idx[n]))
            yy = y0
            for k, n in enumerate(col):
                order[n] = k
                out.append((n, x0 + r * self.LAY_COL_W, yy))
                yy += self.LAY_ROW_H_EXEC if self._lay_is_exec(n) else self.LAY_ROW_H
        return out

    @staticmethod
    def _lay_is_exec(name):
        return any(k in name for k in ("Set", "TwoBone", "Execution"))

    def _lay_next(self):
        """지금까지 만든 노드를 작업 하나로 묶습니다."""
        if getattr(self, "_lay_op", None):
            self._lay_ops.append(self._lay_op)
        if getattr(self, "_lay_op", None) is not None:
            self._lay_op = []

    def _move(self, name, x, y):
        try:
            self.gc.set_node_position_by_name(name, self.u.Vector2D(x, y), False, False)
            return True
        except Exception:  # noqa: BLE001
            try:
                self.gc.set_node_position_by_name(name, self.u.Vector2D(x, y))
                return True
            except Exception:  # noqa: BLE001
                return False

    def _lay_end(self, top, title, x0=0):
        self._perf_op("layout")                                  # 자리 옮기기·주석 박스 시간
        try:
            return self._lay_end_impl(top, title, x0)
        finally:
            if _PERF[0]:
                _PERF[0].op_flush()

    def _lay_end_impl(self, top, title, x0=0):
        """구역 마무리: 작업을 왼쪽부터 겹치지 않게 놓고, 주석 박스를 실제 범위에 맞춥니다. → 다음 구역의 위쪽 y"""
        self._lay_next()
        ops, self._lay_ops, self._lay_op = self._lay_ops, [], None
        links, self._lay_links = self._lay_links, []
        ops = [o for o in ops if o]
        if not ops:
            return top
        orig = dict((n, (x, y)) for o in ops for n, x, y in o)
        if not getattr(self, "_lay_keep", False):
            ops = [self._lay_arrange(o, links) for o in ops]
        miny = min(y for o in ops for _, _, y in o)
        cur, maxx, maxy, moved_fail = x0, x0, top, 0
        for o in ops:
            ox = min(x for _, x, _ in o)
            dx, dy = cur - ox, top - miny
            for name, x, y in o:
                nx, ny = x + dx, y + dy
                if (nx, ny) != orig[name] and not self._move(name, nx, ny):
                    moved_fail += 1
            r = max(x for _, x, _ in o) + dx
            maxx = max(maxx, r)
            maxy = max(maxy, max(y + (self.LAY_ROW_H_EXEC if self._lay_is_exec(n) else self.LAY_ROW_H)
                                  for n, _, y in o) + dy - self.LAY_NODE_H)
            cur = r + self.LAY_NODE_W + self.LAY_GAP_X
        if moved_fail and not getattr(self, "_lay_warned", False):
            self._lay_warned = True
            warn(_t("lay_end.1") % moved_fail)
        if title:
            self._comment(title, x0 - 150, top - 200,
                          maxx - x0 + self.LAY_NODE_W + 300, maxy - top + self.LAY_NODE_H + 320)
        return maxy + self.LAY_NODE_H + self.LAY_GAP_Y

    def _node_any(self, paths, x, y):
        """버전마다 경로가 다른 노드 — 차례로 시도합니다."""
        errs = []
        for p in paths:
            try:
                return self._node_path(p, x, y)
            except Exception as e:  # noqa: BLE001
                errs.append(str(e))
        raise RuntimeError(" / ".join(errs))

    def _set(self, pin, value):
        self._gc_call("set_pin_default_value", (pin, value, True))

    def _link(self, a, b):
        """핀 연결. 다른 함수(구역)에서 만든 핀이면 함수 입·출력 핀으로 넘겨 받아 잇습니다. → 성공 여부"""
        if getattr(self, "_lay_op", None) is not None:
            self._lay_links.append((a.split(".")[0], b.split(".")[0]))
        ok = False
        try:
            src_g = getattr(self, "_node_graph", {}).get(a.split(".")[0])
            if getattr(self, "_fns", None) and src_g is not None and src_g != getattr(self, "_gid", "main"):
                a = self._bridge(a, src_g)
            ok = self._gc_call("add_link", (a, b))
        except Exception as e:  # noqa: BLE001
            warn(_t("link.1") % (a, b, e))
            return False
        if not ok:
            warn(_t("link.2") % (a, b))
        return bool(ok)

    # ── 함수 구조: 구역마다 컨트롤릭 함수 하나(연결 비용은 그 그래프의 노드 수에 비례 → 작게 나눔) ──
    @staticmethod
    def _entry_return(graph):
        """함수 안 그래프의 Entry·Return 노드 이름."""
        entry = ret = None
        for n in graph.get_nodes():
            try:
                c = n.get_class().get_name()
            except Exception:  # noqa: BLE001
                c = type(n).__name__
            name = n.get_name()
            if "EntryNode" in c or name == "Entry":
                entry = name
            elif "ReturnNode" in c or name == "Return":
                ret = name
        return entry, ret

    def _wrap_ctrl(self, c):
        return _PERF[0].wrap(c, "gc") if _PERF[0] and c is not None else c

    def _fn_setup(self):
        """함수 라이브러리를 준비합니다. 쓸 수 없으면 예전처럼 한 그래프에 모두 만듭니다. → 함수 구조 여부"""
        self.main_gc = self.gc
        self._gid = "main"
        self._fns = {}
        self._fn_lib = None
        rig = getattr(self, "rig", None)
        if not USE_FUNCTIONS or rig is None:
            return False
        try:
            lib = rig.get_local_function_library()
            lc = None
            for get in [getattr(rig, k, None) for k in ("get_or_create_controller", "get_controller")]:
                try:
                    lc = get(lib) if get else None
                except Exception:  # noqa: BLE001
                    lc = None
                if lc is not None:
                    break
            if lib is None or lc is None:
                raise RuntimeError("function library")
        except Exception as e:  # noqa: BLE001
            warn(_t("fn.none") % e)
            return False
        self._fn_lib = self._wrap_ctrl(lc)
        self._fn_pos = {"fwd": 0, "bwd": 0}
        return True

    @staticmethod
    def _fn_slug(title):
        """구역 제목 → 함수 이름에 쓸 영문 이름."""
        for pre_key, key in (("Finger", "graph_sections.2"), ("Addbone", "graph_sections.3")):
            pre, _, post = _t(key).partition("%s")
            if title.startswith(pre) and title.endswith(post) and len(title) > len(pre) + len(post):
                inner = title[len(pre):len(title) - len(post)]
                return (inner if pre_key == "Finger" else "Addbone_" + inner)
        if title == _t("graph_sections.1"):
            return "Body"
        if title == _t("graph_sections.4"):
            return "Other"
        return title.split(" ")[0]

    def _fn_begin(self, event, slug):
        """함수 하나를 만들고 Forward/Backward 실행 줄에 호출 노드를 이은 뒤, 그 함수 안에서 만들기 시작합니다."""
        u, rig = self.u, self.rig
        k = self._fn_pos[event] + 1
        self._fn_pos[event] = k
        safe = "".join(ch if (ch.isascii() and ch.isalnum()) else "_" for ch in slug).strip("_") or "Part"
        name = "RISO_%s_%02d_%s" % ("Fwd" if event == "fwd" else "Bwd", k, safe)
        fn = self._call(self._fn_lib, "add_function_to_library",
                        (name, True, u.Vector2D(0, 200 * len(self._fns))))
        if not fn:
            raise RuntimeError(_t("fn.fail") % name)
        graph = fn.get_contained_graph()
        fc = None
        for get in [getattr(rig, k, None) for k in ("get_or_create_controller", "get_controller")]:
            try:
                fc = get(graph) if get else None
            except Exception:  # noqa: BLE001
                fc = None
            if fc is not None:
                break
        entry, ret = self._entry_return(graph)
        if fc is None or not entry or not ret:
            raise RuntimeError(_t("fn.fail") % name)
        row = 0 if event == "fwd" else 600
        ref = self._call(self.main_gc, "add_function_reference_node", (fn, u.Vector2D(400 * k, row), ""))
        if not ref:
            raise RuntimeError(_t("fn.fail") % name)
        ref = ref.get_name()
        if not self._call(self.main_gc, "add_link", (self._main_last, "%s.%s" % (ref, self.exec_pin))):
            warn(_t("link.2") % (self._main_last, ref))
        self._main_last = "%s.%s" % (ref, self.exec_pin)
        gid = fn.get_name()
        self._fns[gid] = {"ctrl": self._wrap_ctrl(fc), "entry": entry, "ret": ret, "ref": ref, "event": event}
        self.gc = self._fns[gid]["ctrl"]
        self._gid = gid
        self._last = "%s.%s" % (entry, self.exec_pin)
        return gid

    def _fn_end(self):
        """함수 안 실행 줄을 Return에 잇고 메인 그래프로 돌아갑니다."""
        rec = self._fns.get(getattr(self, "_gid", "main"))
        if not rec:
            return
        self._link(self._last, "%s.%s" % (rec["ret"], self.exec_pin))
        self.gc = self.main_gc
        self._gid = "main"
        self._last = None

    def _section(self, event, slug, y):
        """구역 시작: 함수 구조면 새 함수(안쪽 y는 0부터). → 시작 y"""
        if not getattr(self, "_fns_on", False):
            return y
        if not self._fns:                                          # 첫 함수: 실패하면 함수 없이 진행
            try:
                self._fn_begin(event, slug)
            except Exception as e:  # noqa: BLE001
                warn(_t("fn.none") % e)
                self._fns_on = False
                self.gc, self._gid = self.main_gc, "main"
                return y
        else:
            self._fn_begin(event, slug)
        return 0

    def _section_end(self, y_next):
        """구역 끝: 함수 구조면 함수를 닫음. → 다음 구역 y(함수 구조면 의미 없음)"""
        if getattr(self, "_fns_on", False) and getattr(self, "_gid", "main") != "main":
            self._fn_end()
            return 0
        return y_next

    def _bridge(self, pin, src_g):
        """다른 함수에서 만든 핀 → 그 함수에 출력 핀, 지금 함수에 입력 핀을 만들고 메인 그래프에서 잇습니다.
        → 지금 함수 안에서 쓸 핀(Entry.입력)"""
        cache = self.__dict__.setdefault("_bridges", {})
        key = (pin, src_g, self._gid)
        if key in cache:
            return cache[key]
        fa, fb = self._fns.get(src_g), self._fns.get(self._gid)
        if not fa or not fb:
            raise RuntimeError(_t("bridge.1") % pin)
        if fa["event"] != fb["event"]:
            raise RuntimeError(_t("bridge.2") % pin)
        p = fa["ctrl"].get_graph().find_pin(pin)
        if p is None:
            raise RuntimeError(_t("bridge.1") % pin)
        cpp = p.get_cpp_type()
        obj = p.get_cpp_type_object()
        path = obj.get_path_name() if obj else ""
        try:
            dv = p.get_default_value()
        except Exception:  # noqa: BLE001
            dv = ""
        D = self.u.RigVMPinDirection
        want = "Link_%d" % (len(cache) + 1)
        out = str(self._call(fa["ctrl"], "add_exposed_pin", (want, D.OUTPUT, cpp, path, dv)) or want)
        if not self._call(fa["ctrl"], "add_link", (pin, "%s.%s" % (fa["ret"], out))):
            raise RuntimeError(_t("bridge.1") % pin)
        inn = str(self._call(fb["ctrl"], "add_exposed_pin", (want, D.INPUT, cpp, path, dv)) or want)
        if not self._call(self.main_gc, "add_link", ("%s.%s" % (fa["ref"], out), "%s.%s" % (fb["ref"], inn))):
            raise RuntimeError(_t("bridge.1") % pin)
        res = "%s.%s" % (fb["entry"], inn)
        cache[key] = res
        log(_t("bridge.ok") % (pin, src_g, self._gid))
        return res

    def release(self):
        """빌드가 끝난 뒤 컨트롤러 참조를 놓습니다(다음 빌드에서 이 리그를 지울 수 있게)."""
        for k in ("gc", "main_gc", "hc", "hier", "_fn_lib", "_fns"):
            self.__dict__.pop(k, None)

    def _comment(self, text, x, y, w, h):
        """구역 표시용 Comment 박스. 버전마다 인자 형식이 달라 차례로 시도합니다."""
        u = self.u
        color = u.LinearColor(0.12, 0.12, 0.12, 1.0)
        tries = (
            lambda: self.gc.add_comment_node(text, u.Vector2D(x, y), u.Vector2D(w, h), color, "", False, False),
            lambda: self.gc.add_comment_node(comment_text=text, position=u.Vector2D(x, y),
                                             size=u.Vector2D(w, h), color=color),
        )
        errs = []
        for t in tries:
            try:
                if t():
                    return
            except Exception as e:  # noqa: BLE001
                errs.append(str(e))
        warn(_t("comment.1") % (text, " / ".join(errs) or "None"))

    @staticmethod
    def _key_str(kind, name):
        return '(Type=%s,Name="%s")' % (kind, name)

    @staticmethod
    def _vec_str(v):
        return "(X=%.6f,Y=%.6f,Z=%.6f)" % tuple(v)

    @staticmethod
    def _xf_str(t):
        q, p, s = t.rotation, t.translation, t.scale3d
        return ("(Rotation=(X=%.9f,Y=%.9f,Z=%.9f,W=%.9f),Translation=(X=%.6f,Y=%.6f,Z=%.6f),"
                "Scale3D=(X=%.6f,Y=%.6f,Z=%.6f))" % (q.x, q.y, q.z, q.w, p.x, p.y, p.z, s.x, s.y, s.z))

    def _find_event(self, short, label, y):
        graph = self.gc.get_graph()
        for n in graph.get_nodes():
            if self._is_struct(n, short):
                return n.get_name()
        log(_t("find_event.1") % label)
        return self._node(short, -500, y)

    def _find_begin(self):
        return self._find_event("BeginExecution", "Forward Solve", 0)

    # 행 배치: 구역마다 한 줄, 노드는 오른쪽으로. 구역·작업 간격은 _lay_end가 실제 노드 범위로 정합니다.

    def build_graph(self, fk, ik):
        self.end_fk = {f["bone"]: f["ctrl"] for f in fk}
        self.fk_items, self.ik_items = fk, ik                    # 자기 스케일(손·발 스케일·에드본 스트레치) 계산용
        self.fk_ctrl_set = set(f["ctrl"] for f in fk)
        self._limb_scale_map = self._ab_stretch = self._flat_set = self._limb_seg = None
        self._sdk_done = set()
        self.exec_pin = "ExecuteContext"
        self._fns_on = self._fn_setup()                          # 구역마다 함수(안 되면 한 그래프)
        begin = self._find_begin()
        self._last = "%s.%s" % (begin, self.exec_pin)
        self._main_last = self._last
        if self._fns_on:
            log(_t("fn.on"))
        follow = {c: (b, rel) for c, b, rel in getattr(self, "follow", [])}
        sections = graph_sections(self.data, fk, ik, set(follow), self.bone_depth)
        counts = {"fk": 0, "ik": 0, "follow": 0, "scale": 0, "scale_ctrls": 0, "stretch": 0, "hip": 0, "knee": 0,
                  "fk_roll": 0, "finger_sdk": 0}
        self.stretch_pins = {}
        self.space_offset_pin = {}
        y = 0
        self._perf_seg("perf.s_head")
        y = self._section("fwd", "Head", y)
        self._x, self._y = 0, y
        self._lay_begin()
        self._perf_op("global_scale")
        counts["scale"] += 1 if self._op_global_scale() else 0       # 전체 스케일: 맨 처음
        self._lay_next()
        n_space = 0
        pre = self._flat_prepass() if FK_FLAT_SPACE else [("space", s_) for s_ in getattr(self, "spaces", [])]
        for kind_, it_ in pre:                                         # Follow: 다른 컨트롤이 읽기 전에(대상의 평면 오프셋 먼저)
            self._perf_op(kind_)
            if kind_ == "space":
                n_space += 1 if self._op_space(it_) else 0
            else:
                self._op_flat(it_)
            self._lay_next()
        if FK_FLAT_SPACE:
            log(_t("flat.2") % (len(self.flat_ctrls()), sum(1 for k_, _ in pre if k_ == "flat")))
        y = self._section_end(self._lay_end(y, _t("build_graph.1")))
        for si, (title, ops) in enumerate(sections):
            self._progress(52.0 / max(1, len(sections)), _t("prog.fwd") % (si + 1, len(sections), title))
            y = self._section("fwd", self._fn_slug(title), y)
            self._x, self._y = 0, y
            self._lay_begin()
            for kind, item in ops:
                self._lay_next()
                self._perf_op(kind)
                ok = False
                if kind == "fk":
                    ok = self._op_fk(item)
                elif kind == "ik":
                    ok = self._op_ik(item)
                elif kind == "scale":
                    ok = self._op_limb_scale(item)
                elif kind == "scale_ctrls":
                    ok = self._op_limb_scale_ctrls(item)
                elif kind == "stretch":
                    ok = self._op_stretch(item)
                elif kind == "hip":
                    ok = self._op_hip(item)
                elif kind == "knee":
                    ok = self._op_knee(item)
                elif kind == "fk_roll":
                    ok = self._op_leg_fk_roll(item)
                elif kind == "follow":
                    ok = self._op_follow(item, *follow[item])
                elif kind == "finger_sdk":
                    ok = self._op_finger_sdk(item, follow.get(item))
                counts[kind] += 1 if ok else 0
            y = self._section_end(self._lay_end(y, "RISO | " + title))
        log(_t("build_graph.2") % (
            len(sections), counts["fk"], counts["ik"], counts["hip"], counts["knee"], counts["stretch"], counts["fk_roll"],
            counts["finger_sdk"],
            counts["follow"], counts["scale"], counts["scale_ctrls"], n_space))
        fl = getattr(self, "_fsdk_log", [])
        sk = sorted(getattr(self, "_fsdk_skipped", set()))
        if sk:
            log(_t("build_graph.3")
                % (len(sk), sk[0]))
        done = set(c for c, _ in fl)
        for key, label in (("finger_sdk", _t("build_graph.4")), ("addbone_sdk", _t("build_graph.5"))):
            for grp, per in sorted((self.data.get(key) or {}).items()):
                made = [c for c in per if c in done]
                ex = [txt for c, txt in fl if c in made]
                if made:
                    log(_t("build_graph.6")
                        % (label, grp, len(made), ex[0]))
                if len(made) < len(per):
                    warn(_t("build_graph.7")
                         % (label, grp, len(per), len(made)))
        self._progress(5.0, _t("prog.vis"))
        if any("vis_drivers" in c for c in self.ctrls.values()):
            y = self._section("fwd", "Visibility", y)
        y = self._section_end(self.build_visibility(y))
        self.build_backward(sections, follow, y)
        if self._fns_on:
            log(_t("fn.done") % (len(self._fns), len(getattr(self, "_bridges", {}))))

    # ── 표시·숨김 (Maya visibility 연결 → SetControlVisibility) ──
    _MATH = "/Script/RigVM.RigVMFunction_Math%s"
    _MATH_OLD = "/Script/ControlRig.RigUnit_Math%s"
    _GETTERS = {"float": ("GetControlFloat", "FloatValue"), "int": ("GetControlInteger", "IntegerValue"),
                "enum": ("GetControlInteger", "IntegerValue"), "bool": ("GetControlBool", "BoolValue")}

    def _math(self, op, x, y):
        return self._node_any((self._MATH % op, self._MATH_OLD % op), x, y)

    VIS_COLS = 10        # 표시 조건 노드: Set 줄 아래 격자의 열 수
    VIS_SET_DX = 400     # SetControlVisibility 사이 가로 간격

    def _vx(self):
        """순수 노드 자리: 표시 구역 안, SetControlVisibility 줄 아래 격자로 차례로."""
        self._vis_i += 1
        row, col = divmod(self._vis_i, self.VIS_COLS)
        return col * 440, self._vis_y + 440 + row * 260

    def _vis_read(self, plug):
        """채널 값 읽기 → (값 핀, 종류). 같은 채널은 한 번만 읽습니다."""
        if plug in self._vis_reads:
            return self._vis_reads[plug]
        ctrl, attr = plug.rsplit(".", 1)
        ch = getattr(self, "channels", {}).get((ctrl, attr))
        if not ch:
            raise KeyError(_t("vis_read.1") + plug)
        node, pin = self._GETTERS[ch["type"]]
        n = self._node(node, *self._vx())
        self._set(n + ".Control", ch["name"])
        self._vis_reads[plug] = (n + "." + pin, ch["type"])
        return self._vis_reads[plug]

    def _vis_cond(self, d):
        """표시 조건 하나 → bool 결과 핀. 같은 조건은 한 번만 만듭니다."""
        key = repr(sorted(d.items()))
        if key in self._vis_conds:
            return self._vis_conds[key]
        if d["type"] == "attr":
            val, kind = self._vis_read(d["plug"])
            if kind == "bool":
                if d.get("invert"):
                    n = self._math("BoolNot", *self._vx())
                    self._link(val, n + ".Value")
                    out = n + ".Result"
                else:
                    out = val
            else:
                op = "FloatNotEquals" if kind == "float" else "IntNotEquals"
                n = self._math(op, *self._vx())
                self._link(val, n + ".A")
                self._set(n + ".B", "1" if d.get("invert") else "0")   # 보임 = 값≠0 (invert면 1-값≠0)
                out = n + ".Result"
        elif d["type"] == "ikfk":
            mode, _ = self._vis_read(d["mode"])
            sw, _ = self._vis_read(d["switch"])
            on = self._math("IntEquals", *self._vx())
            self._link(mode, on + ".A")
            self._set(on + ".B", "1")
            auto = self._math("IntEquals", *self._vx())
            self._link(mode, auto + ".A")
            self._set(auto + ".B", "0")
            cmp_ = self._math("FloatLess" if d.get("invert") else "FloatGreater", *self._vx())
            self._link(sw, cmp_ + ".A")
            self._set(cmp_ + ".B", "1.0" if d.get("invert") else "0.0")      # FK: 스위치<1, IK: 스위치>0
            a = self._math("BoolAnd", *self._vx())
            self._link(auto + ".Result", a + ".A")
            self._link(cmp_ + ".Result", a + ".B")
            o = self._math("BoolOr", *self._vx())
            self._link(on + ".Result", o + ".A")
            self._link(a + ".Result", o + ".B")
            out = o + ".Result"
        else:
            raise KeyError(_t("vis_cond.1") + d.get("plug", "?"))
        self._vis_conds[key] = out
        return out

    def build_visibility(self, y):
        """Maya에서 컨트롤(과 위 그룹)의 visibility를 움직이던 조건을 Forward 끝에서 재현합니다.
        조건이 여러 개면 모두 참일 때만 보입니다. → 다음 구역의 y"""
        def expand(ds, seen=()):
            """'다른컨트롤.visibility' 조건 → 그 컨트롤의 표시 조건으로 바꿈(조건이 없으면 항상 보임)."""
            out = []
            for d in ds:
                plug = d.get("plug") or ""
                ctrl, _, attr = plug.rpartition(".")
                if d.get("type") == "attr" and attr == "visibility" and ctrl in self.ctrls and ctrl not in seen:
                    out += expand(self.ctrls[ctrl].get("vis_drivers") or [], seen + (ctrl,))
                else:
                    out.append(d)
            return out
        targets = [(c, expand(self.ctrls[c].get("vis_drivers") or [])) for c in self.keys]
        targets = [(c, ds) for c, ds in targets if ds]
        if not any("vis_drivers" in c for c in self.ctrls.values()):
            warn(_t("build_visibility.1"))
            return y
        self._vis_y, self._vis_i = y, -1
        self._vis_reads, self._vis_conds = {}, {}
        self._x, self._y = 0, y
        self._lay_begin(keep=True)       # 표시·숨김은 자체 격자(Set 줄 + 아래 조건 격자) 유지
        made, skipped = 0, []
        for ctrl, ds in targets:
            pins = []
            for d in ds:
                try:
                    pins.append(self._vis_cond(d))
                except Exception as e:  # noqa: BLE001
                    skipped.append("%s(%s)" % (ctrl, e))
            if not pins:
                continue
            out = pins[0]
            for p in pins[1:]:
                a = self._math("BoolAnd", *self._vx())
                self._link(out, a + ".A")
                self._link(p, a + ".B")
                out = a + ".Result"
            try:
                n = self._node("SetControlVisibility", self._x, self._y)
            except Exception as e:  # noqa: BLE001
                warn(_t("build_visibility.2") % e)
                return self._lay_end(y, _t("build_visibility.3"))
            self._set(n + ".Item", self._key_str("Control", ctrl))
            self._link(out, n + ".bVisible")
            self._chain(n)
            self._x += self.VIS_SET_DX
            made += 1
        y_next = self._lay_end(y, _t("build_visibility.4"))
        log(_t("build_visibility.5") % (made, len(self._vis_conds), len(self._vis_reads)))
        if skipped:
            warn(_t("build_visibility.6") % (len(skipped), ", ".join(skipped[:6])))
        return y_next

    def build_backward(self, sections, follow, y0):
        """Backward Solve: 뼈 자세 → 컨트롤 값. 애니메이션을 컨트롤 릭에 구울 때 씁니다.
        순서는 Forward와 같습니다(부모 컨트롤이 먼저)."""
        try:
            inv = self._find_event("InverseExecution", "Backward Solve", y0)
        except Exception as e:  # noqa: BLE001
            warn(_t("build_backward.1") % e)
            return
        if getattr(self, "_fns_on", False):
            self._move(inv, 0, 600)                              # 함수 구조: Backward 호출 줄 왼쪽
        else:
            self._move(inv, -600, y0)                            # 역방향 구역 바로 위로
        self._last = "%s.%s" % (inv, self.exec_pin)
        self._main_last = self._last
        self._in_backward = True
        counts = {"fk": 0, "ik": 0, "follow": 0}
        tier1 = self.data.get("globals", {}).get("tier1")
        body_done = False
        spaces = dict((s["ctrl"], s) for s in getattr(self, "spaces", []))
        space_done = set()

        def space(ctrl):
            """Follow 컨트롤: 값을 채우기 바로 앞에서 오프셋을 맞춤(따라갈 컨트롤은 이미 채워짐)."""
            if ctrl in spaces and ctrl not in space_done:
                space_done.add(ctrl)
                self._op_space(spaces[ctrl], fixed=spaces[ctrl].get("base"))
        y = y0 + self.LAY_NODE_H + 200                         # Backward Solve 노드 아래부터
        for si, (title, ops) in enumerate(sections):
            self._progress(28.0 / max(1, len(sections)), _t("prog.bwd") % (si + 1, len(sections), title))
            y = self._section("bwd", self._fn_slug(title), y)
            self._x, self._y = 0, y
            self._lay_begin()
            if not body_done and not any(k == "fk" and it["ctrl"] == tier1 for k, it in ops):
                body_done = self._bop_body()                   # root 컨트롤이 FK 목록에 없을 때
            for kind, item in ops:
                self._lay_next()
                self._perf_op("bwd_" + kind)
                ok = False
                if kind == "fk":
                    space(item["ctrl"])
                    ok = self._bop_fk(item)
                    if not body_done and item["ctrl"] == tier1:
                        body_done = self._bop_body()           # root 바로 다음: root_sub · COG · COG_sub
                elif kind == "ik":
                    space(item["ik"])
                    ok = self._bop_ik(item, before_pv=space)
                elif kind == "hip":
                    self._bop_hip(item)
                    continue
                elif kind == "knee":
                    self._bop_knee(item)
                    continue
                elif kind in ("scale", "scale_ctrls", "stretch", "fk_roll", "finger_sdk"):
                    continue                                    # 스케일·스트레치·FK 롤·SDK는 Forward에서만
                elif kind == "follow":
                    ok = self._op_follow(item, *follow[item])
                counts[kind] += 1 if ok else 0
            y = self._section_end(self._lay_end(y, _t("build_backward.2") + title))
        rest = [s for s in getattr(self, "spaces", []) if s["ctrl"] not in space_done]
        if rest:                                                # 뼈로 채우지 않는 컨트롤(Set_parent·Eye_all 등)
            self._perf_seg("perf.s_rest")
            self._perf_op("bwd_space")
            y = self._section("bwd", "Follow_Rest", y)
            self._x, self._y = 0, y
            self._lay_begin()
            for s in rest:
                self._lay_next()
                space(s["ctrl"])
            self._section_end(self._lay_end(y, _t("build_backward.3")))
        log(_t("build_backward.4") % (
            counts["fk"], counts["ik"], counts["follow"], len(space_done)))

    def _bop_rel(self, target, src_kind, src_name, rel):
        """target 컨트롤 글로벌 = rel × src 글로벌."""
        g = self._get_t(src_kind, src_name, 0, 160)
        m = self._node_any(MUL_PATHS, self._x + 300, self._y + 160)
        self._set(m + ".A", self._xf_str(rel))
        self._link(g + ".Transform", m + ".B")
        self._set_ctrl_global(target, m + ".Result", 600)
        self._x += 900

    def _bop_body(self):
        """Backward 몸통: root_sub·COG_sub는 처음 자세(0)로, COG는 pelvis 뼈를 통째로 받습니다.
        COG = (처음 COG ÷ 처음 pelvis 뼈) × pelvis 뼈 → pelvis_CTRL과 스파인에는 이동 값이 남지 않습니다."""
        g = self.data.get("globals", {})
        gt = getattr(self, "globals_t", {})
        has = lambda n: bool(n) and n in self.keys and n in gt  # noqa: E731
        tier1, root_sub, cog, cog_sub, pelvis = (g.get(r) for r in ("tier1", "tier1_sub", "cog", "cog_sub", "pelvis"))
        pelvis_bone = self.ctrls.get(pelvis, {}).get("bone") if pelvis else None
        try:
            if has(root_sub) and has(tier1):
                self._bop_rel(root_sub, "Control", tier1, gt[root_sub].make_relative(gt[tier1]))
            if has(cog) and pelvis_bone and self.has_bone(pelvis_bone):
                self._bop_rel(cog, "Bone", pelvis_bone, gt[cog].make_relative(self.bone_global(pelvis_bone)))
                log(_t("bop_body.1") % (cog, pelvis_bone, pelvis))
            else:
                warn(_t("bop_body.2"))
            if has(cog_sub) and has(cog):
                self._bop_rel(cog_sub, "Control", cog, gt[cog_sub].make_relative(gt[cog]))
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("bop_body.3") % e)
            return True

    def _set_ctrl_global(self, ctrl, value_pin, dx):
        info = getattr(self, "_scaled_ctrls", {}).get(ctrl) if getattr(self, "_in_backward", False) else None
        if info and info.get("src"):
            try:                                        # 스케일 컨트롤: 오프셋 = 기본 × (목표 위치 중심 S배) → 값의 스케일·이동이 Forward와 맞음
                pin, const = self._bwd_base(ctrl, info)
                x = self._scale_pivot_xf(info["src"][0], info["src"][1], value_pin + ".Translation", dx, 520)
                if x:
                    m = self._node_any(MUL_PATHS, self._x + dx + 1000, self._y + 340)
                    if pin:
                        self._link(pin, m + ".A")
                    else:
                        self._set(m + ".A", const)
                    self._link(x, m + ".B")
                    self._set_offset(ctrl, m + ".Result", None, dx + 1250)
                    dx += 1550
            except Exception as e:  # noqa: BLE001
                warn(_t("set_ctrl_global.1") % (ctrl, e))
        s = self._node("SetTransform", self._x + dx, self._y)
        self._set(s + ".Item", self._key_str("Control", ctrl))
        self._set(s + ".Space", "GlobalSpace")
        self._link(value_pin, s + ".Value")
        self._chain(s)
        return s

    def _bwd_base(self, ctrl, info):
        """Backward에서 스케일 컨트롤의 기본 오프셋(글로벌) 핀·고정값."""
        if "bwd_base" in info:
            return info["bwd_base"]
        b = info.get("base")
        if b and b[0] == "parent":
            g = self._get_t("Control", b[1], 0, 340)
            m = self._node_any(MUL_PATHS, self._x + 250, self._y + 340)
            self._set(m + ".A", self._xf_str(b[2]))
            self._link(g + ".Transform", m + ".B")
            if self._flat_on(ctrl):
                return self._strip_scale(m + ".Result", 500, 340), None
            return m + ".Result", None
        if b:
            return None, b[1]
        return None, self._xf_str(self.globals_t[ctrl])

    def _bop_fk(self, f):
        """뼈 글로벌 → 컨트롤 글로벌."""
        if f["ctrl"] not in self.keys or not self.has_bone(f["bone"]):
            return False
        if f["ctrl"] in self.flat_ctrls():
            self._op_flat(f["ctrl"])                         # 값을 Forward와 같은 공간에서 받도록 오프셋 먼저
        g = self._get_t("Bone", f["bone"], 0, 160)
        self._set_ctrl_global(f["ctrl"], g + ".Transform", 300)
        if FK_OWN_SCALE:
            try:
                self._x += self._bwd_own_scale(f["ctrl"], f["bone"], 600) - 600
            except Exception as e:  # noqa: BLE001
                warn(_t("own_scale.1") % (f["ctrl"], e))
        self._x += 600
        return True

    def _bop_ik(self, i, before_pv=None):
        """끝 뼈 → IK 컨트롤, 가운데 뼈 → PV 컨트롤(처음 자세의 상대 위치 유지).
        before_pv(컨트롤): PV 값을 채우기 전에 부름(PV Follow가 IK 컨트롤을 따라갈 때 IK가 먼저 채워져야 함)."""
        if i["ik"] not in self.keys or i["pv"] not in self.keys:
            return False
        try:
            g_end = self._get_t("Bone", i["end"], 0, 160)
            src = g_end + ".Transform"
            if self.ik_effector_offset(i) is not None:   # 월드 정렬 IK: 컨트롤 = (처음 컨트롤 ÷ 처음 끝 뼈) × 끝 뼈
                m = self._node_any(MUL_PATHS, self._x + 300, self._y + 160)
                self._set(m + ".A", self._xf_str(self.globals_t[i["ik"]].make_relative(self.bone_global(i["end"]))))
                self._link(src, m + ".B")
                src = m + ".Result"
            self._set_ctrl_global(i["ik"], src, 600)
            self._x += 900
            if before_pv:
                before_pv(i["pv"])
            g_mid = self._get_t("Bone", i["mid"], 0, 160)
            m = self._node_any(MUL_PATHS, self._x + 300, self._y + 160)
            self._set(m + ".A", self._xf_str(self.globals_t[i["pv"]].make_relative(self.bone_global(i["mid"]))))
            self._link(g_mid + ".Transform", m + ".B")
            self._set_ctrl_global(i["pv"], m + ".Result", 600)
            self._x += 900
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("bop_ik.1") % (i["part"], e))
            self._x += 900
            return False

    def _chain(self, node):
        self._link(self._last, "%s.%s" % (node, self.exec_pin))
        self._last = "%s.%s" % (node, self.exec_pin)

    def _get_t(self, kind, name, dx, dy):
        g = self._node("GetTransform", self._x + dx, self._y + dy)
        self._set(g + ".Item", self._key_str(kind, name))
        self._set(g + ".Space", "GlobalSpace")
        return g

    def _op_hip(self, i):
        """IK 시작 컨트롤(thigh_IK_CTRL) → 위 뼈(허벅지) 위치. Maya: thigh__CopyBone_IK ← parentConstraint(thigh_IK_CTRL),
        바인드 뼈 = FK·IK 복사뼈를 IKFK로 섞음 → 위치 = Lerp(FK 위치, 컨트롤 위치, IKFK).
        스트레치·Lock·IK가 모두 이 뼈를 시작점으로 쓰므로 이 단계가 그보다 먼저 옵니다."""
        n = i.get("ik_root")
        if not n or n not in self.keys:
            return False
        if n in self.flat_ctrls():                         # Maya: IK 오프셋이 pelvis·clavicle을 parentConstraint(스케일 안 받음)
            self._op_flat(n)
        try:
            g_b = self._get_t("Bone", i["root"], 0, 160)
            g_c = self._get_t("Control", n, 0, 340)
            lp = self._math("VectorLerp", self._x + 300, self._y + 160)
            self._link(g_b + ".Transform.Translation", lp + ".A")
            self._link(g_c + ".Transform.Translation", lp + ".B")
            sw = self.switch_names.get(i["part"])
            if sw:
                self._link(self._switch_value(sw, self._x + 300, self._y + 340), lp + ".T")
            else:
                self._set(lp + ".T", "1")
            st = self._node("SetTranslation", self._x + 600, self._y)
            self._set(st + ".Item", self._key_str("Bone", i["root"]))
            self._set(st + ".Space", "GlobalSpace")
            self._set(st + ".bPropagateToChildren", "True")
            self._link(lp + ".Result", st + ".Value")
            self._chain(st)
            log(_t("op_hip.1") % (i["part"], i["root"], n))
            self._x += 900
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_hip.2")
                 % (i["part"], e, n))
            self._x += 900
            return False

    def _knee_offset(self, i, dy=160):
        """무릎 컨트롤 오프셋(글로벌) = 처음 상대 변환 × 가운데 뼈(IK가 푼 무릎). Maya: calf_IK_offset_local ← parentConstraint(calf 복사뼈).
        → (가운데 뼈 GetTransform 노드, 오프셋 값 핀)"""
        n = i["ik_mid"]
        g_mid = self._get_t("Bone", i["mid"], 0, dy)
        m = self._node_any(MUL_PATHS, self._x + 300, self._y + dy)
        self._set(m + ".A", self._xf_str(self.globals_t[n].make_relative(self.bone_global(i["mid"]))))
        # 부모 = 무릎 뼈의 위치·회전만. 뼈 스케일(스트레치의 비균일 스케일)은 컨트롤에 물려주지 않음 — shear 방지.
        # 스케일은 IK 시작 컨트롤(thigh IK)의 것(전체 스케일만 들어 있는 균일 스케일)을 씀.
        par = self._node_any(XF_MAKE, self._x + 150, self._y + dy + 120)
        self._link(g_mid + ".Transform.Translation", par + ".Translation")
        self._link(g_mid + ".Transform.Rotation", par + ".Rotation")
        root_c = i.get("ik_root")
        if root_c and root_c in self.keys:
            g_r = self._get_t("Control", root_c, 0, dy + 240)
            self._link(g_r + ".Transform.Scale3D", par + ".Scale")
        else:
            self._set(par + ".Scale", "(X=1.000000,Y=1.000000,Z=1.000000)")
        self._link(par + ".Result", m + ".B")
        so = self._node("SetControlOffset", self._x + 600, self._y)
        self._set(so + ".Control", n)
        self._set(so + ".Space", "GlobalSpace")
        self._link(m + ".Result", so + ".Offset")
        self._chain(so)
        return g_mid, m + ".Result"

    def _op_leg_fk_roll(self, i):
        """다리 FK Auto_Rotate(Maya _build_limb_roll_pipeline + _build_leg_twist C단계).
        롤 = 발 FK 컨트롤 로컬 회전을 발 주축(발→볼) 둘레로 스윙·트위스트 분해한 트위스트 각도
             × Auto_Rotate(Maya quatSlerp 항등↔롤) × (1 − IKFK)(Maya blendColors: IK면 0).
        비틀림 뼈(와 비율이 있으면 종아리)를 자기 구간 축(허벅지→종아리, 종아리→발) 둘레로 롤 × 비율만큼 더 돌림.
        축은 Maya처럼 '자식 쪽'(+X)을 언리얼 뼈 로컬로 옮긴 벡터 — 재는 축·돌리는 축이 같은 규칙이라 방향이 맞음.
        종아리는 자식 전파 없이 돌려 발은 제자리. 레이어드 미지원(Backward에서는 계산 안 함)."""
        set_ctrl = (i.get("switch") or {}).get("ctrl")
        fk_end = i.get("fk_end")
        if not set_ctrl or not fk_end or fk_end not in self.keys:
            return False
        ar = self._ch_pin(set_ctrl, "Auto_Rotate", 0, 0)
        if not ar:
            log(_t("op_leg_fk_roll.1") % (i["part"], set_ctrl))
            return False
        kids_twist = lambda b: sorted([c for c in self.bone_children(b) if "twist" in c.lower()],   # noqa: E731
                                      key=lambda c: v_len(v_sub(self.bone_pos(c), self.bone_pos(b))))
        given = (self.data.get("twist_ratios") or {}).get("leg") or {}
        plan = leg_fk_roll_ratios(kids_twist(i["root"]), kids_twist(i["mid"]), i["mid"], given)
        if not plan:
            log(_t("op_leg_fk_roll.2") % i["part"])
            return False
        x0 = self._x
        try:
            node = lambda op, dx, dy: self._math(op, self._x + dx, self._y + dy)   # noqa: E731
            # 1) 발 FK 컨트롤 로컬 회전(처음 자세 기준) — 부모 컨트롤 대비 상대를 처음 상대로 한 번 더 나눔
            par = (self.ctrls.get(fk_end) or {}).get("parent")
            g_fk = self._get_t("Control", fk_end, 0, 0)
            if par and par in self.keys:
                g_par = self._get_t("Control", par, 0, 140)
                rn = node("TransformMakeRelative", 250, 0)
                self._link(g_fk + ".Transform", rn + ".Global")
                self._link(g_par + ".Transform", rn + ".Parent")
                loc = node("TransformMakeRelative", 500, 0)
                self._link(rn + ".Local", loc + ".Global")
                self._set(loc + ".Parent", self._xf_str(self.globals_t[fk_end].make_relative(self.globals_t[par])))
            else:
                loc = node("TransformMakeRelative", 500, 0)
                self._link(g_fk + ".Transform", loc + ".Global")
                self._set(loc + ".Parent", self._xf_str(self.globals_t[fk_end]))
            # 2) 발 주축 = 발→볼(가장 축에 나란한 자식) — 컨트롤 처음 축 기준
            rot0 = self.globals_t[fk_end].rotation
            best = None
            for c in self.bone_children(i["end"]):
                d = _unrot(rot0, v_sub(self.bone_pos(c), self.bone_pos(i["end"])))
                if v_len(d) < 1e-6:
                    continue
                k, sg, q_ = dominant_axis_info(d)
                if best is None or q_ > best[3]:
                    best = (c, k, sg, q_)
            if best is None:
                raise RuntimeError(_t("op_leg_fk_roll.3") % i["end"])
            child, k, sg, qual = best
            axv = [0.0, 0.0, 0.0]
            axv[k] = sg
            st = node("QuaternionSwingTwist", 750, 0)
            self._link(loc + ".Local.Rotation", st + ".Input")
            self._set(st + ".TwistAxis", self._vec_str(axv))
            eul = node("QuaternionToEuler", 1000, 0)
            self._link(st + ".Twist", eul + ".Value")
            try:
                self._set(eul + ".RotationOrder", EULER_ORDER_ROLL_FIRST[k])
            except Exception:  # noqa: BLE001
                pass
            # 3) 롤(라디안) = 오일러 롤 축 × 부호 × π/180 × Auto_Rotate × (1 − IKFK)
            ang = node("FloatMul", 1250, 0)
            self._link(eul + ".Result.%s" % "XYZ"[k], ang + ".A")
            self._set(ang + ".B", "%.12g" % (sg * math.pi / 180.0))
            am = node("FloatMul", 1500, 0)
            self._link(ang + ".Result", am + ".A")
            self._link(ar, am + ".B")
            roll = am + ".Result"
            sw = self.switch_names.get(i["part"])
            w = self._switch_value(sw, self._x + 1250, self._y + 140) if sw else None
            if w:
                fkw = node("FloatSub", 1500, 140)
                self._set(fkw + ".A", "1")
                self._link(w, fkw + ".B")
                rm = node("FloatMul", 1750, 0)
                self._link(roll, rm + ".A")
                self._link(fkw + ".Result", rm + ".B")
                roll = rm + ".Result"
            # 4) 뼈마다 로컬 회전 × (자기 구간 축, 롤 × 비율) — 종아리 먼저(자식 전파 없음)
            seg_of = {}
            for b in self.bone_children(i["root"]):
                seg_of[b] = (i["root"], i["mid"])
            for b in self.bone_children(i["mid"]):
                seg_of[b] = (i["mid"], i["end"])
            seg_of[i["mid"]] = (i["mid"], i["end"])
            self._x += 2000
            done = []
            for n_, (b, ratio) in enumerate(plan):
                a_, b_ = seg_of.get(b, (i["mid"], i["end"]))
                d = v_norm(_unrot(self.bone_global(b).rotation, v_sub(self.bone_pos(b_), self.bone_pos(a_))))
                dy = n_ * 300
                rr = node("FloatMul", 0, dy)
                self._link(roll, rr + ".A")
                self._set(rr + ".B", "%.9g" % ratio)
                qa = node("QuaternionFromAxisAndAngle", 250, dy)
                self._set(qa + ".Axis", self._vec_str(d))
                self._link(rr + ".Result", qa + ".Angle")
                gl = self._node("GetTransform", self._x + 250, self._y + dy + 140)
                self._set(gl + ".Item", self._key_str("Bone", b))
                self._set(gl + ".Space", "LocalSpace")
                qm = node("QuaternionMul", 500, dy)
                self._link(gl + ".Transform.Rotation", qm + ".A")
                self._link(qa + ".Result", qm + ".B")
                sr = self._node("SetRotation", self._x + 750, self._y + dy)
                self._set(sr + ".Item", self._key_str("Bone", b))
                self._set(sr + ".Space", "LocalSpace")
                self._set(sr + ".bPropagateToChildren", "False")
                self._link(qm + ".Result", sr + ".Value")
                self._chain(sr)
                done.append("%s %.3g" % (b, ratio))
            self._x += 1100
            log(_t("op_leg_fk_roll.4") % (
                i["part"], fk_end, "+" if sg > 0 else "-", "XYZ"[k], child, qual,
                "" if given else _t("op_leg_fk_roll.5"), ", ".join(done)))
            if qual < 0.9:
                warn(_t("op_leg_fk_roll.6")
                     % (i["part"], child, fk_end, qual))
            return True
        except Exception as e:  # noqa: BLE001
            self._x = max(self._x, x0)
            warn(_t("op_leg_fk_roll.7") % (i["part"], e))
            return False

    def _op_knee(self, i):
        """무릎 컨트롤(calf_IK_CTRL): IK가 푼 무릎을 따라가고, 애니메이터가 오프셋으로 무릎 위치·종아리 비틀기를 미세 조정.
        Maya: 허벅지는 옮긴 무릎을, 종아리는 그 무릎에서 발을 조준(Sub_noTwist SC IK) · 위아래 길이는 거리로 늘어남.
        언리얼: 허벅지 회전 = (무릎 방향 → 새 무릎 방향) × 원래, 종아리 위치 = 새 무릎, 회전 = (발 방향 맞춤) × 비틀기.
        발은 그대로(자식 전파 없음). IKFK만큼만 적용(FK = 0이면 변화 없음). 비틀기 = 컨트롤의 위쪽 축 회전(Maya Ry)."""
        n = i.get("ik_mid")
        if not n or n not in self.keys:
            return False
        x0 = self._x
        try:
            g_mid, off = self._knee_offset(i)
            self._x += 900
            node = lambda op, dx, dy: self._math(op, self._x + dx, self._y + dy)   # noqa: E731
            g_c = self._get_t("Control", n, 0, 160)
            g_h = self._get_t("Bone", i["root"], 0, 300)
            g_f = self._get_t("Bone", i["end"], 0, 440)
            H, M, F = g_h + ".Transform.Translation", g_mid + ".Transform.Translation", g_f + ".Transform.Translation"
            sw = self.switch_names.get(i["part"])
            w = self._switch_value(sw, self._x, self._y + 580) if sw else None
            kp = node("VectorLerp", 250, 160)                       # 새 무릎 = Lerp(IK 무릎, 컨트롤, IKFK)
            self._link(M, kp + ".A")
            self._link(g_c + ".Transform.Translation", kp + ".B")
            if w:
                self._link(w, kp + ".T")
            else:
                self._set(kp + ".T", "1")
            K = kp + ".Result"
            sub = lambda a, b, dx, dy: self._v2(node("VectorSub", dx, dy), a, b)   # noqa: E731
            # 허벅지: 고관절→무릎 방향을 새 무릎으로
            q1 = node("QuaternionFromTwoVectors", 700, 160)
            self._link(sub(M, H, 450, 120), q1 + ".A")
            self._link(sub(K, H, 450, 220), q1 + ".B")
            r1 = node("QuaternionMul", 950, 160)
            self._link(q1 + ".Result", r1 + ".A")
            self._link(g_h + ".Transform.Rotation", r1 + ".B")
            # 종아리: 무릎→발 방향을 새 무릎에서 발로 + 비틀기
            q2 = node("QuaternionFromTwoVectors", 700, 360)
            self._link(sub(F, M, 450, 320), q2 + ".A")
            self._link(sub(F, K, 450, 420), q2 + ".B")
            r2 = node("QuaternionMul", 950, 360)
            self._link(q2 + ".Result", r2 + ".A")
            self._link(g_mid + ".Transform.Rotation", r2 + ".B")
            # 비틀기 = 오프셋 기준 컨트롤 회전 중 '아래 뼈를 따라가는 축'(끝→가운데 방향이 놓인 컨트롤 로컬 축)
            #   다리(월드 정렬): 위쪽 Z(Maya Ry) · 팔(뼈 정렬): 아래팔 축 X(손→팔꿈치면 −X)
            tk, tsg = twist_axis_of(_unrot(self.globals_t[n].rotation,
                                           v_sub(self.bone_pos(i["mid"]), self.bone_pos(i["end"]))))
            rel = node("TransformMakeRelative", 250, 560)
            self._link(g_c + ".Transform", rel + ".Global")
            self._link(off, rel + ".Parent")
            eul = node("QuaternionToEuler", 500, 560)
            self._link(rel + ".Local.Rotation", eul + ".Value")
            if tk != 2:
                try:
                    self._set(eul + ".RotationOrder", EULER_ORDER_ROLL_FIRST[tk])
                except Exception:  # noqa: BLE001
                    pass
            ang = node("FloatMul", 750, 560)
            self._link(eul + ".Result.%s" % "XYZ"[tk], ang + ".A")
            self._set(ang + ".B", "%.12g" % (tsg * math.pi / 180.0))
            if w:
                aw = node("FloatMul", 950, 560)
                self._link(ang + ".Result", aw + ".A")
                self._link(w, aw + ".B")
                ang = aw
            axu = node("VectorUnit", 950, 460)                       # 축 = 끝 뼈 → 새 가운데(다리: 위쪽 = Maya Ry)
            self._link(sub(K, F, 750, 460), axu + ".Value")
            qt = node("QuaternionFromAxisAndAngle", 1200, 500)
            self._link(axu + ".Result", qt + ".Axis")
            self._link(ang + ".Result", qt + ".Angle")
            r3 = node("QuaternionMul", 1200, 360)
            self._link(qt + ".Result", r3 + ".A")
            self._link(r2 + ".Result", r3 + ".B")
            # 스케일(로컬 나누기): a = |K−H| ÷ |M−H|, b = |F−K| ÷ |F−M| — 길이가 변한 만큼 뼈 주축 스케일을 곱함
            #   허벅지(글로벌) St' = St ⊙ (주축만 a)
            #   종아리(로컬)   Sc_local' = (Sc ⊙ (주축만 b)) ⊘ St'   ← Maya inverseScale(부모 스케일 나누기)
            ax_up, ax_low = self._limb_axes(i)
            dist = lambda a_, b_, dx, dy: self._v2(node("VectorDistance", dx, dy), a_, b_)   # noqa: E731
            ka = node("FloatDiv", 1450, 720)
            self._link(dist(K, H, 1200, 680), ka + ".A")
            self._link(dist(M, H, 1200, 760), ka + ".B")
            kb = node("FloatDiv", 1450, 860)
            self._link(dist(F, K, 1200, 820), kb + ".A")
            self._link(dist(F, M, 1200, 900), kb + ".B")

            def axis_vec(k, ax, dx, dy):                             # (주축만 k, 나머지 1)
                v_ = node("VectorMake", dx, dy)
                for c_ in range(3):
                    if c_ == ax:
                        self._link(k + ".Result", v_ + ".%s" % "XYZ"[c_])
                    else:
                        self._set(v_ + ".%s" % "XYZ"[c_], "1")
                return v_ + ".Result"
            st_base = self._v2(node("VectorMul", 1950, 720), g_h + ".Transform.Scale3D", axis_vec(ka, ax_up, 1700, 720))
            sc_base = self._v2(node("VectorMul", 1950, 860), g_mid + ".Transform.Scale3D", axis_vec(kb, ax_low, 1700, 860))
            # 구간 굵기(무릎 기준 Squash): Maya _build_leg_twist A단계와 같은 식을 허벅지·종아리 바인드 뼈에도 씀
            #   r = 지금 구간 길이 ÷ (처음 길이 × GS)
            #   sq = clamp(lerp(1, 1/r, Squash) + (Volume_offset − 1) × IKFK, 0.1, 10)
            #   나머지 축(글로벌) = lerp(스트레치가 넣은 값, GS × sq, IKFK) — 주축은 위 St·a / Sc·b 그대로
            if i.get("ik_root") and i["ik_root"] in self.keys:
                gs = self._get_t("Control", i["ik_root"], 2500, 1450) + ".Transform.Scale3D.X"
            else:
                gs = None
            set_ctrl = (i.get("switch") or {}).get("ctrl")
            sqp = self._ch_pin(set_ctrl, "Squash", 2500, 1600) if set_ctrl else None
            vo_pins = {i["root"]: self._ch_pin(i["ik"], "Volume_offset_upper", 2500, 1700),
                       i["mid"]: self._ch_pin(i["ik"], "Volume_offset_lower", 2500, 1800)}
            l_up0 = v_len(v_sub(self.bone_pos(i["mid"]), self.bone_pos(i["root"])))
            l_low0 = v_len(v_sub(self.bone_pos(i["end"]), self.bone_pos(i["mid"])))
            seg = {}                                                 # 뼈 → (r 핀, sq 핀)
            for par, a_, b_, l0 in ((i["root"], K, H, l_up0), (i["mid"], F, K, l_low0)):
                den = node("FloatMul", 2750, 1450)
                self._set(den + ".A", "%.12g" % l0)
                if gs:
                    self._link(gs, den + ".B")
                else:
                    self._set(den + ".B", "1")
                r_ = node("FloatDiv", 3000, 1450)
                self._link(dist(a_, b_, 2750, 1350), r_ + ".A")
                self._link(den + ".Result", r_ + ".B")
                inv = node("FloatDiv", 3250, 1550)
                self._set(inv + ".A", "1")
                self._link(r_ + ".Result", inv + ".B")
                sq_ = node("FloatLerp", 3500, 1550)
                self._set(sq_ + ".A", "1")
                self._link(inv + ".Result", sq_ + ".B")
                if sqp:
                    self._link(sqp, sq_ + ".T")
                else:
                    self._set(sq_ + ".T", "0")
                sq_out = sq_ + ".Result"
                if vo_pins.get(par):                                 # Volume_offset 델타 = (값 − 1) × IKFK
                    dv = node("FloatSub", 3500, 1700)
                    self._link(vo_pins[par], dv + ".A")
                    self._set(dv + ".B", "1")
                    dvw = dv + ".Result"
                    if w:
                        dm = node("FloatMul", 3600, 1750)
                        self._link(dv + ".Result", dm + ".A")
                        self._link(w, dm + ".B")
                        dvw = dm + ".Result"
                    ad = node("FloatAdd", 3700, 1650)
                    self._link(sq_out, ad + ".A")
                    self._link(dvw, ad + ".B")
                    sq_out = ad + ".Result"
                cl = node("FloatClamp", 3750, 1550)
                self._link(sq_out, cl + ".Value")
                self._set(cl + ".Minimum", "0.1")
                self._set(cl + ".Maximum", "10")
                seg[par] = (r_ + ".Result", cl + ".Result")

            def seg_scale(base, par, ax, dx, dy):                    # 주축 = base, 나머지 = lerp(base, GS × sq, IKFK)
                v_ = node("VectorMake", dx, dy)
                for c_ in range(3):
                    if c_ == ax:
                        self._link(base + ".%s" % "XYZ"[c_], v_ + ".%s" % "XYZ"[c_])
                    elif gs:
                        g_ = node("FloatMul", dx - 120, dy + 60 * c_)
                        self._link(gs, g_ + ".A")
                        self._link(seg[par][1], g_ + ".B")
                        self._link(g_ + ".Result", v_ + ".%s" % "XYZ"[c_])
                    else:
                        self._link(seg[par][1], v_ + ".%s" % "XYZ"[c_])
                if not w:
                    return v_ + ".Result"
                lp = node("VectorLerp", dx + 200, dy)
                self._link(base, lp + ".A")
                self._link(v_ + ".Result", lp + ".B")
                self._link(w, lp + ".T")
                return lp + ".Result"
            st_new = seg_scale(st_base, i["root"], ax_up, 2150, 640)
            sc_new = seg_scale(sc_base, i["mid"], ax_low, 2150, 900)
            sc_loc = self._v2(node("VectorDiv", 2400, 860), sc_new, st_new)
            for item, pin, unit, space in ((i["root"], r1 + ".Result", "SetRotation", "GlobalSpace"),
                                           (i["root"], st_new, "SetScale", "GlobalSpace"),
                                           (i["mid"], sc_loc, "SetScale", "LocalSpace"),
                                           (i["mid"], K, "SetTranslation", "GlobalSpace"),
                                           (i["mid"], r3 + ".Result", "SetRotation", "GlobalSpace")):
                st = self._node(unit, self._x + 2500, self._y)
                self._set(st + ".Item", self._key_str("Bone", item))
                self._set(st + ".Space", space)
                self._set(st + ".bPropagateToChildren", "False")      # 아래 뼈(발)는 제자리 · 글로벌 그대로
                self._link(pin, st + (".Scale" if unit == "SetScale" else ".Value"))
                self._chain(st)
                self._x += 260
            # 발(끝 뼈) 스케일 보정: 손·발 스케일 단계가 발 로컬 = end_comp로 넣으므로,
            # 종아리 글로벌 스케일이 바뀐 만큼(축별 Sc ÷ Sc') 곱해 발 글로벌을 그대로 둠: end_comp' = end_comp ⊙ Sc ⊘ Sc'
            pins = self.stretch_pins.setdefault(i["part"], {}) if hasattr(self, "stretch_pins") else None
            if pins is not None:
                em = node("VectorMul", 2450, 1000)
                if pins.get("end_comp"):
                    self._link(pins["end_comp"], em + ".A")
                else:
                    self._set(em + ".A", "(X=1.000000,Y=1.000000,Z=1.000000)")
                self._link(g_mid + ".Transform.Scale3D", em + ".B")
                ec = node("VectorDiv", 2700, 1000)
                self._link(em + ".Result", ec + ".A")
                self._link(sc_new, ec + ".B")
                pins["end_comp"] = ec + ".Result"
            # 다른 자식 뼈(비틀림·드레스 등): 전파를 꺼서 제자리에 남으므로, 처음 상대 변환 × 새 부모로 다시 놓음
            others = [(c, i["root"], g_h) for c in self.bone_children(i["root"]) if c != i["mid"]] + \
                     [(c, i["mid"], g_mid) for c in self.bone_children(i["mid"]) if c != i["end"]]
            # 비틀림 뼈 스케일(Maya _build_leg_twist A단계): 주축 = 구간 비율 r, 나머지 = 위 구간 굵기 sq
            #   글로벌 스케일 = GS × (주축 r, 나머지 sq) — 부모(허벅지·종아리)의 스케일은 물려받지 않음
            twist_scale = {}
            tw_names = [c for c, _p, _g in others if "twist" in c.lower()]
            for par, ax in ((i["root"], ax_up), (i["mid"], ax_low)):
                if not any(pp == par for c, pp, _g in others if c in tw_names):
                    continue
                v_ = node("VectorMake", 4000, 1500)
                for c_ in range(3):
                    self._link(seg[par][0] if c_ == ax else seg[par][1], v_ + ".%s" % "XYZ"[c_])
                if gs:
                    vs = node("VectorScale", 4250, 1500)
                    self._link(v_ + ".Result", vs + ".Value")
                    self._link(gs, vs + ".Factor")
                    twist_scale[par] = vs + ".Result"
                else:
                    twist_scale[par] = v_ + ".Result"
            for c, par, g_par0 in others:
                g_c = self._get_t("Bone", c, 2500, 1150)
                rel_c = node("TransformMakeRelative", 2700, 1150)
                self._link(g_c + ".Transform", rel_c + ".Global")
                self._link(g_par0 + ".Transform", rel_c + ".Parent")
                g_par = self._get_t("Bone", par, 2500, 1300)          # 새 부모(무릎 단계 뒤)
                m_c = self._node_any(MUL_PATHS, self._x + 2950, self._y + 1200)
                self._link(rel_c + ".Local", m_c + ".A")
                self._link(g_par + ".Transform", m_c + ".B")
                val = m_c + ".Result"
                if c in tw_names and par in twist_scale:              # 비틀림 뼈: 위치·회전은 따라가고 스케일은 직접
                    mk_c = self._node_any(XF_MAKE, self._x + 3100, self._y + 1200)
                    self._link(m_c + ".Result.Translation", mk_c + ".Translation")
                    self._link(m_c + ".Result.Rotation", mk_c + ".Rotation")
                    self._link(twist_scale[par], mk_c + ".Scale")
                    val = mk_c + ".Result"
                st = self._node("SetTransform", self._x + 3200, self._y)
                self._set(st + ".Item", self._key_str("Bone", c))
                self._set(st + ".Space", "GlobalSpace")
                self._set(st + ".bPropagateToChildren", "True")
                self._link(val, st + ".Value")
                self._chain(st)
                self._x += 260
            arm_ = i.get("kind") == "arm"
            log(((_t("op_knee.1"))
                if arm_ else
                (_t("op_knee.2"))) % (
                    i["part"], n, "+" if tsg > 0 else "-", "XYZ"[tk], "XYZ"[ax_up], "XYZ"[ax_low],
                    "·Volume_offset" if any(vo_pins.values()) else "", len(others),
                    "(%s)" % ", ".join(c for c, _p, _g in others) if others else "",
                    sum(1 for c, pp, _g in others if c in tw_names and pp in twist_scale)))
            self._x += 1600
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_knee.3")
                 % (i["part"], e, n))
            self._x = x0 + 2500
            return False

    def _limb_axes(self, i):
        """위·아래 뼈 주축 번호(0·1·2) — 다음 뼈가 놓인 로컬 축(스트레치와 같은 규칙). 못 읽으면 X."""
        out = []
        for child in (i["mid"], i["end"]):
            try:
                t = self.hier.get_local_transform(self.bkey(child), True).translation
                v = (t.x, t.y, t.z)
                out.append(max(range(3), key=lambda k: abs(v[k])))
            except Exception:  # noqa: BLE001
                out.append(0)
        return out[0], out[1]

    def _v2(self, n, a, b):
        self._link(a, n + ".A")
        self._link(b, n + ".B")
        return n + ".Result"

    def _bop_knee(self, i):
        """Backward: 무릎 컨트롤을 오프셋 그대로(값 0)로 — 애니메이션의 무릎은 IK(PV)가 이미 받습니다."""
        n = i.get("ik_mid")
        if not n or n not in self.keys:
            return False
        try:
            _g, off = self._knee_offset(i)
            self._set_ctrl_global(n, off, 900)
            self._x += 1200
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("bop_knee.1") % (i["part"], e))
            self._x += 1200
            return False

    def _bop_hip(self, i):
        """Backward: 위 뼈(허벅지) 위치 → IK 시작 컨트롤. 회전은 처음 그대로(이동 전용)."""
        n = i.get("ik_root")
        if not n or n not in self.keys:
            return False
        if n in self.flat_ctrls():
            self._op_flat(n)
        try:
            g_b = self._get_t("Bone", i["root"], 0, 160)
            mk = self._node_any(XF_MAKE, self._x + 300, self._y + 160)
            self._link(g_b + ".Transform.Translation", mk + ".Translation")
            if FK_FLAT_SPACE:                               # 값 스케일 1(오프셋 스케일 = 전체 스케일)
                ga = (getattr(self, "data", None) or {}).get("global_attrs", {}).get("global_scale") or {}
                gv = self._scale_vec(ga["ctrl"], ga["attr"], 0, 340) if ga.get("ctrl") in self.keys else None
                if gv:
                    self._link(gv, mk + ".Scale")
            self._set_ctrl_global(n, mk + ".Result", 600)
            self._x += 900
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("bop_hip.1") % (i["part"], e))
            self._x += 900
            return False

    def _op_fk(self, f):
        """컨트롤 글로벌 → 뼈 글로벌."""
        if f["ctrl"] not in self.keys or not self.has_bone(f["bone"]):
            return False
        if f["ctrl"] in self.flat_ctrls() and f["ctrl"] not in getattr(self, "_sdk_done", ()):
            self._op_flat(f["ctrl"])                         # SDK 컨트롤은 SDK 단계가 평면 오프셋 × SDK를 이미 넣음
        g = self._get_t("Control", f["ctrl"], 0, 160)
        s = self._node("SetTransform", self._x + 300, self._y)
        self._set(s + ".Item", self._key_str("Bone", f["bone"]))
        self._set(s + ".Space", "GlobalSpace")
        self._set(s + ".bPropagateToChildren", "True")
        self._link(g + ".Transform", s + ".Value")
        self._chain(s)
        if FK_OWN_SCALE:
            try:
                own = self._own_scale_pin(f["ctrl"], f["bone"], 300, 340)
                ss = self._node("SetScale", self._x + 1500, self._y)
                self._set(ss + ".Item", self._key_str("Bone", f["bone"]))
                self._set(ss + ".Space", "GlobalSpace")
                self._set(ss + ".bPropagateToChildren", "True")
                self._link(own, ss + ".Scale")
                self._chain(ss)
                self._x += 1200
            except Exception as e:  # noqa: BLE001
                warn(_t("own_scale.1") % (f["ctrl"], e))
        self._x += 600
        return True

    # ── FK 컨트롤 공간(Maya: 평면 + parentConstraint) ──
    def _flat_on(self, ctrl):
        return FK_FLAT_SPACE and ctrl in getattr(self, "fk_ctrl_set", ())

    def flat_ctrls(self):
        """평면 오프셋을 직접 넣는 FK 컨트롤: 언리얼 부모 컨트롤이 있고, 오프셋을 다른 곳(Follow·뼈 따라가기·
        손·발 스케일)에서 넣지 않는 것. 그 셋은 각자 자리에서 스케일만 뺍니다."""
        if not FK_FLAT_SPACE:
            return set()
        if getattr(self, "_flat_set", None) is None:
            managed = set(s["ctrl"] for s in getattr(self, "spaces", []))
            managed |= set(c for c, _, _ in getattr(self, "follow", []))
            for i in getattr(self, "ik_items", []) or []:
                if self._limb_scale_src(i)[0]:
                    managed.add(getattr(self, "end_fk", {}).get(i["end"]))
            par = getattr(self, "ctrl_parent", {})
            ik_roots = set(i.get("ik_root") for i in getattr(self, "ik_items", []) or [] if i.get("ik_root"))
            self._flat_set = set(c for c in set(getattr(self, "fk_ctrl_set", ())) | ik_roots
                                 if c not in managed and par.get(c) in self.keys
                                 and c in self.globals_t and par.get(c) in self.globals_t)
        return self._flat_set

    def _strip_scale(self, pin, dx, dy):
        """Transform 핀의 위치·회전만 두고 스케일 = 전체 스케일(없으면 1)."""
        mk = self._node_any(XF_MAKE, self._x + dx, self._y + dy)
        self._link(pin + ".Translation", mk + ".Translation")
        self._link(pin + ".Rotation", mk + ".Rotation")
        ga = self.data.get("global_attrs", {}).get("global_scale") or {}
        v = self._scale_vec(ga["ctrl"], ga["attr"], dx - 500, dy + 140) if ga.get("ctrl") in self.keys else None
        if v:
            self._link(v, mk + ".Scale")
        else:
            self._set(mk + ".Scale", "(X=1.000000,Y=1.000000,Z=1.000000)")
        return mk + ".Result"

    def _op_flat(self, ctrl):
        """오프셋(글로벌) = (처음 상대 × 부모 컨트롤 글로벌)의 위치·회전 + 전체 스케일.
        부모는 같은 방식이라 글로벌 스케일 = 자기 값 × 전체 스케일 → 자식 위치는 바로 위 부모의 자기 스케일만큼만 밀림."""
        x0 = self._x
        try:
            p = self.ctrl_parent[ctrl]
            rel = self.globals_t[ctrl].make_relative(self.globals_t[p])
            g = self._get_t("Control", p, 0, 160)
            m = self._node_any(MUL_PATHS, self._x + 250, self._y + 160)
            self._set(m + ".A", self._xf_str(rel))
            self._link(g + ".Transform", m + ".B")
            self._set_offset(ctrl, self._strip_scale(m + ".Result", 1000, 160), None, 1250)
            self._x += 1550
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("flat.1") % (ctrl, e))
            self._x = x0
            return False

    def _flat_prepass(self):
        """Forward 맨 앞: Follow 컨트롤과 그 대상(과 대상의 조상)의 평면 오프셋을 의존 순서대로 먼저 넣습니다.
        Follow가 다른 구역의 FK 컨트롤을 읽을 때 이번 프레임 값이 되도록(오프셋은 프레임 사이에 남으므로)."""
        spaces = {s["ctrl"]: s for s in getattr(self, "spaces", [])}
        flat = self.flat_ctrls()
        par = getattr(self, "ctrl_parent", {})
        need = set(spaces)
        for s in spaces.values():
            need |= set(d for _, d in s["cands"] if d)
        grow = list(need)
        while grow:
            p = par.get(grow.pop())
            if p and p not in need and (p in flat or p in spaces):
                need.add(p)
                grow.append(p)
        order, seen = [], set()

        def visit(n, stack=()):
            if n in seen or n in stack or n not in need:
                return
            if par.get(n):
                visit(par[n], stack + (n,))
            for _, d in (spaces[n]["cands"] if n in spaces else []):
                if d:
                    visit(d, stack + (n,))
            seen.add(n)
            order.append(n)
        for n in sorted(need, key=lambda n_: (n_ not in spaces, n_)):
            visit(n)
        for s in getattr(self, "spaces", []):          # 의존이 없는 Follow는 원래 순서 그대로 뒤에
            visit(s["ctrl"])
        return [(("space", spaces[n]) if n in spaces else ("flat", n)) for n in order
                if n in spaces or n in flat]

    # ── FK 자기 스케일(Maya Segment Scale Compensate) ──
    def spine_family_bones(self):
        """스파인 계열(spine·neck·head) FK 컨트롤이 움직이는 뼈 집합."""
        if getattr(self, "_spine_family", None) is None:
            ctrls = self.data.get("controls", {})
            names = []
            for p in self.data.get("parts", []):
                r = p.get("roles", {})
                if p["kind"] == "spine":
                    names += r.get("fk", [])
                elif p["kind"] == "head":
                    names += r.get("neck", []) + r.get("head", [])
            names.append(self.data.get("globals", {}).get("pelvis"))      # pelvis에 붙은 에드본(dress 등)도 같은 규칙
            self._spine_family = set(ctrls[n]["bone"] for n in names if n and ctrls.get(n, {}).get("bone"))
        return self._spine_family

    def limb_scale_of_bone(self, bone):
        """손·발 끝 뼈와 그 아래 뼈(손가락·발가락) → (Set 컨트롤, Hand_Scale·Foot_Scale). 아니면 None.
        Maya: 끝 FK·IK 컨트롤과 손가락·발가락 컨트롤 scale에 이 채널을 직결 → 뼈 크기에 곱해짐."""
        if getattr(self, "_limb_scale_map", None) is None:
            self._limb_scale_map = []
            for i in getattr(self, "ik_items", []) or []:
                src = self._limb_scale_src(i)
                if src[0] and self.has_bone(i["end"]):
                    self._limb_scale_map.append((i["end"], src))
        for end, src in self._limb_scale_map:
            if self.under_any(bone, {end}):
                return src
        return None

    def addbone_stretch_of_bone(self, bone):
        """스파인 계열 뼈에 붙은 에드본 사슬의 뼈 → (부모 뼈, 부모 뼈 컨트롤, W 3×3). 아니면 None.
        W[i][k] = (이 뼈 축 i · 부모 뼈 축 k)² — 바인드 자세 기준(Maya _build_addbone_spine_stretch와 같음)."""
        if not ADDBONE_SPINE_STRETCH:
            return None
        if getattr(self, "_ab_stretch", None) is None:
            self._ab_stretch = {}
            ctrls = self.data.get("controls", {})
            fam = self.spine_family_bones()
            b2c = {}
            for f in getattr(self, "fk_items", []) or []:
                b2c.setdefault(f["bone"], f["ctrl"])
            for g in self.data.get("addbone", []):
                for c in g.get("chains", []):
                    bones = [ctrls[n]["bone"] for n in c.get("fk", []) if ctrls.get(n, {}).get("bone")]
                    bones = [b for b in bones if self.has_bone(b)]
                    if not bones:
                        continue
                    pb = self.bone_parent_name(bones[0])
                    if pb not in fam or b2c.get(pb) not in self.keys:
                        continue
                    u = self._bone_axes(pb)
                    for b in bones:
                        a = self._bone_axes(b)
                        w = [[sum(x * y for x, y in zip(a[i], u[k])) ** 2 for k in range(3)] for i in range(3)]
                        self._ab_stretch[b] = (pb, b2c[pb], w)
            if self._ab_stretch:
                log(_t("own_scale.2") % (len(self._ab_stretch), ", ".join(sorted(self._ab_stretch)[:8])))
        return self._ab_stretch.get(bone)

    def _bone_axes(self, bone):
        q = self.bone_global(bone).rotation
        return [_rot(q, v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

    def _ctrl_value_scale(self, ctrl, dx, dy):
        """컨트롤 값(오프셋 기준 로컬)의 스케일 벡터 핀."""
        g = self._node("GetTransform", self._x + dx, self._y + dy)
        self._set(g + ".Item", self._key_str("Control", ctrl))
        self._set(g + ".Space", "LocalSpace")
        return g + ".Transform.Scale3D"

    def _own_factor_pin(self, bone, dx, dy):
        """값 스케일에 곱할 몫(없으면 None): 전체 스케일 × 손·발 스케일 × 에드본 √(W·S²)."""
        pins = []
        ga = self.data.get("global_attrs", {}).get("global_scale") or {}
        if ga.get("ctrl") in self.keys:
            v = self._scale_vec(ga["ctrl"], ga["attr"], dx, dy)
            if v:
                pins.append(v)
        ls = self.limb_scale_of_bone(bone)
        if ls:
            v = self._scale_vec(ls[0], ls[1], dx, dy + 140)
            if v:
                pins.append(v)
        ab = self.addbone_stretch_of_bone(bone)
        if ab:
            S = self._ctrl_value_scale(ab[1], dx, dy + 280)
            sq = self._v2(self._math("VectorMul", self._x + dx + 250, self._y + dy + 280), S, S)
            mk = self._math("VectorMake", self._x + dx + 1000, self._y + dy + 280)
            for i, c_ in enumerate("XYZ"):
                d = self._math("VectorDot", self._x + dx + 500, self._y + dy + 280 + i * 120)
                self._link(sq, d + ".A")
                self._set(d + ".B", self._vec_str(ab[2][i]))
                r = self._math("FloatSqrt", self._x + dx + 750, self._y + dy + 280 + i * 120)
                self._link(d + ".Result", r + ".Value")
                self._link(r + ".Result", mk + ".%s" % c_)
            pins.append(mk + ".Result")
        if not pins:
            return None
        out = pins[0]
        for k, p_ in enumerate(pins[1:]):
            out = self._v2(self._math("VectorMul", self._x + dx + 1250, self._y + dy + k * 140), out, p_)
        return out

    def limb_seg_of_bone(self, bone):
        """팔·다리 위·아래 뼈 → (주축 번호, Set 컨트롤). 아니면 None."""
        if not LIMB_FK_SCALE:
            return None
        if getattr(self, "_limb_seg", None) is None:
            self._limb_seg = {}
            for i in getattr(self, "ik_items", []) or []:
                try:
                    ax_up, ax_low = self._limb_axes(i)
                except Exception:  # noqa: BLE001
                    continue
                sw = (i.get("switch") or {}).get("ctrl")
                self._limb_seg[i["root"]] = (ax_up, sw)
                self._limb_seg[i["mid"]] = (ax_low, sw)
            if self._limb_seg:
                log(_t("limb_fk.1") % ", ".join("%s(%s)" % (b, "XYZ"[a]) for b, (a, _) in sorted(self._limb_seg.items())))
        return self._limb_seg.get(bone)

    def _limb_fk_scale_vec(self, v, seg, dx, dy):
        """값 스케일 v → (주축 = v의 주축, 나머지 = lerp(1, 1/s, Squash)). Squash 채널이 없으면 나머지 1."""
        ax, sw = seg
        c = "XYZ"[ax]
        s_ = v + "." + c
        mk = self._math("VectorMake", self._x + dx + 750, self._y + dy)
        self._link(s_, mk + "." + c)
        sq = self._ch_pin(sw, "Squash", dx, dy + 140) if sw else None
        other = None
        if sq:
            inv = self._math("FloatDiv", self._x + dx + 250, self._y + dy + 140)
            self._set(inv + ".A", "1")
            self._link(s_, inv + ".B")
            lp = self._math("FloatLerp", self._x + dx + 500, self._y + dy + 140)
            self._set(lp + ".A", "1")
            self._link(inv + ".Result", lp + ".B")
            self._link(sq, lp + ".T")
            other = lp + ".Result"
        for k in "XYZ":
            if k == c:
                continue
            if other:
                self._link(other, mk + "." + k)
            else:
                self._set(mk + "." + k, "1")
        return mk + ".Result"

    def _own_scale_pin(self, ctrl, bone, dx, dy):
        """Forward: 뼈 글로벌 스케일 = 컨트롤 값 스케일 × 몫. 팔·다리 위·아래 뼈는 주축만 + Squash."""
        v = self._ctrl_value_scale(ctrl, dx, dy)
        seg = self.limb_seg_of_bone(bone)
        if seg:
            v = self._limb_fk_scale_vec(v, seg, dx, dy + 500)
        fac = self._own_factor_pin(bone, dx, dy + 140)
        if fac:
            v = self._v2(self._math("VectorMul", self._x + dx + 1450, self._y + dy), v, fac)
        return v

    def _bwd_own_scale(self, ctrl, bone, dx):
        """Backward: 컨트롤 값 스케일 = 뼈 글로벌 스케일 ÷ 몫(Forward의 거꾸로). 위치·회전은 이미 글로벌로 채움."""
        g = self._get_t("Bone", bone, dx, 340)
        v = g + ".Transform.Scale3D"
        fac = self._own_factor_pin(bone, dx + 250, 480)
        if fac:
            v = self._v2(self._math("VectorDiv", self._x + dx + 1700, self._y + 340), v, fac)
        seg = self.limb_seg_of_bone(bone)
        if seg:                                              # 팔·다리 위·아래: 주축만 값으로(나머지 축은 Squash가 만든 값)
            c = "XYZ"[seg[0]]
            mk = self._math("VectorMake", self._x + dx + 1850, self._y + 480)
            for k in "XYZ":
                if k == c:
                    self._link(v + "." + k, mk + "." + k)
                else:
                    self._set(mk + "." + k, "1")
            v = mk + ".Result"
        ss = self._node("SetScale", self._x + dx + 1950, self._y)
        self._set(ss + ".Item", self._key_str("Control", ctrl))
        self._set(ss + ".Space", "LocalSpace")
        self._set(ss + ".bPropagateToChildren", "False")
        self._link(v, ss + ".Scale")
        self._chain(ss)
        return dx + 2250

    def _op_ik(self, i):
        if i["ik"] not in self.keys or i["pv"] not in self.keys:
            return False
        setup = self.ik_setup(i)
        primary, secondary = setup["primary"], setup["secondary"]
        g_ik = self._get_t("Control", i["ik"], 0, 160)
        g_pv = self._get_t("Control", i["pv"], 0, 340)
        n = self._node("TwoBoneIKSimplePerItem", self._x + 600, self._y)
        self._set(n + ".ItemA", self._key_str("Bone", i["root"]))
        self._set(n + ".ItemB", self._key_str("Bone", i["mid"]))
        self._set(n + ".EffectorItem", self._key_str("Bone", i["end"]))
        self._set(n + ".PrimaryAxis", self._vec_str(primary))
        self._set(n + ".SecondaryAxis", self._vec_str(secondary))
        self._set(n + ".PoleVectorKind", "Location")
        self._set(n + ".bEnableStretch", "False")
        self._set(n + ".bPropagateToChildren", "True")
        eff_pin = g_ik + ".Transform"
        if self.ik_effector_offset(i) is not None:
            # 월드 정렬 IK 컨트롤: Effector = 처음 자세의 끝 뼈 상대 변환 × (리버스풋 피벗 사슬) × IK 컨트롤 글로벌
            try:
                eff_pin = self._effector_pin(i, g_ik + ".Transform", 300, 160)
            except Exception as e:  # noqa: BLE001
                warn(_t("op_ik.1")
                     % (i["part"], e))
        self._link(eff_pin, n + ".Effector")
        pv_pin = g_pv + ".Transform.Translation"
        if LEG_AUTO_ROTATE and i.get("kind") == "leg":
            pv_pin = self._auto_rotate_pv(i, g_ik + ".Transform", eff_pin + ".Translation", pv_pin) or pv_pin
        self._link(pv_pin, n + ".PoleVector")
        sw = self.switch_names.get(i["part"])
        if sw:
            self._link(self._switch_value(sw, self._x + 300, self._y - 160), n + ".Weight")
        sp = getattr(self, "stretch_pins", {}).get(i["part"])
        if sp:                                                  # 스트레치·Lock 길이로 풂(처음 길이 대신)
            for pin, v in (("ItemALength", sp["len_a"]), ("ItemBLength", sp["len_b"])):
                if isinstance(v, str):
                    self._link(v, n + "." + pin)
                else:
                    self._set(n + "." + pin, "%.9g" % v)
        self._chain(n)
        if sp and sp.get("mid_local"):
            self._ik_restore_mid_scale(i, sp["mid_local"])
        log(_t("op_ik.2") % (
            i["part"], self._vec_str(primary), self._vec_str(secondary), setup["source"]))
        self._x += 950
        return True

    def _ik_restore_mid_scale(self, i, mid_local):
        """IK 뒤 가운데 뼈 스케일 되돌리기.
        언리얼 TwoBoneIK는 가운데 뼈(종아리·아래팔)를 위 뼈 트랜스폼을 복사해 시작하므로, IK를 지나면
        가운데 뼈 글로벌 스케일이 위 뼈 것이 됩니다(Length·Volume_offset처럼 위아래가 다르면 손·발까지 번짐).
          1) 끝 뼈(손·발) 글로벌을 읽어 둠(제자리 Set으로 이 시점 값을 고정)
          2) 가운데 뼈 로컬 스케일 = 스트레치가 정한 값(아래 ÷ 위), 자식 따라옴(비틀림 뼈도 맞음)
          3) 끝 뼈를 1)의 글로벌로 되돌림(IK가 맞춘 위치·회전 그대로)"""
        try:
            self._ik_restore_mid_scale_nodes(i, mid_local)
            log(_t("ik_restore_mid_scale.1") % (
                i["part"], i["mid"], i["end"]))
        except Exception as e:  # noqa: BLE001
            warn(_t("ik_restore_mid_scale.2")
                 % (i["part"], i["mid"], e))

    def _ik_restore_mid_scale_nodes(self, i, mid_local):
        g_e = self._get_t("Bone", i["end"], 300, 600)
        hold = self._node("SetTransform", self._x + 600, self._y + 480)
        self._set(hold + ".Item", self._key_str("Bone", i["end"]))
        self._set(hold + ".Space", "GlobalSpace")
        self._set(hold + ".bPropagateToChildren", "False")
        self._link(g_e + ".Transform", hold + ".Value")
        self._chain(hold)
        ss = self._node("SetScale", self._x + 850, self._y + 480)
        self._set(ss + ".Item", self._key_str("Bone", i["mid"]))
        self._set(ss + ".Space", "LocalSpace")
        self._set(ss + ".bPropagateToChildren", "True")
        self._link(mid_local, ss + ".Scale")
        self._chain(ss)
        back = self._node("SetTransform", self._x + 1100, self._y + 480)
        self._set(back + ".Item", self._key_str("Bone", i["end"]))
        self._set(back + ".Space", "GlobalSpace")
        self._set(back + ".bPropagateToChildren", "True")
        self._link(g_e + ".Transform", back + ".Value")
        self._chain(back)

    def _auto_rotate_pv(self, i, ik_xf, eff_pos, pv_pos):
        """다리 Auto_Rotate — 발을 수직축으로 돌린 만큼 무릎(IK 평면)이 따라 돎. → 돌린 PV 위치 핀(없으면 None).
        Maya: twist = -(발 IK 오프셋 기준 발볼 로케이터 rotateY) × Auto_Rotate, Lock_knee=1이면 0.
        언리얼 투 본 IK엔 twist가 없어서, PV를 고관절→발 축으로 같은 각도만큼 돌려 같은 효과를 냅니다.
        각도 = 발 IK 컨트롤의 오프셋(Follow 공간) 기준 수직축(Yaw) 회전 × Auto_Rotate × (1 − Lock_knee).
        축은 발 → 고관절(위쪽)이라 발을 돌린 방향과 무릎이 도는 방향이 같습니다(Maya의 -1과 같은 뜻)."""
        set_ctrl = (i.get("switch") or {}).get("ctrl")
        ar = self._ch_pin(set_ctrl, "Auto_Rotate", 0, 1300) if set_ctrl else None
        if not ar:
            return None
        x0, y0 = self._x, self._y + 1300
        try:
            node = lambda op, dx, dy: self._math(op, x0 + dx, y0 + dy)   # noqa: E731
            lk = self._ch_pin(i["ik"], LIMB_LOCK_ATTRS.get("leg"), 0, 1420)
            k = ar
            if lk:                                          # × (1 − Lock_knee)
                inv = node("FloatSub", 250, 120)
                self._set(inv + ".A", "1")
                self._link(lk, inv + ".B")
                mk = node("FloatMul", 480, 0)
                self._link(ar, mk + ".A")
                self._link(inv + ".Result", mk + ".B")
                k = mk + ".Result"
            rad = node("FloatMul", 700, 0)                  # 도 → 라디안
            self._link(k, rad + ".A")
            self._set(rad + ".B", "%.12g" % (math.pi / 180.0))
            # 발 회전: 오프셋(Follow 공간) 기준 상대 회전의 Yaw
            rel = node("TransformMakeRelative", 250, 260)
            self._link(ik_xf, rel + ".Global")
            pin, const = getattr(self, "space_offset_pin", {}).get(i["ik"], (None, None))
            if not (pin and self._link(pin, rel + ".Parent")):          # 함수 사이 넘기기가 실패해도 고정값으로 계속
                self._set(rel + ".Parent", const or self._xf_str(self.globals_t[i["ik"]]))
                if not const:
                    log(_t("auto_rotate_pv.1") % i["part"])
            eul = node("QuaternionToEuler", 500, 260)
            self._link(rel + ".Local.Rotation", eul + ".Value")
            ang = node("FloatMul", 950, 120)
            self._link(eul + ".Result.Z", ang + ".A")
            self._link(rad + ".Result", ang + ".B")
            # 축 = 발 → 고관절(단위), PV를 고관절 기준으로 돌림
            g_root = self._get_t("Bone", i["root"], 250, 420)
            root_pos = g_root + ".Transform.Translation"
            ax = node("VectorSub", 500, 420)
            self._link(root_pos, ax + ".A")
            self._link(eff_pos, ax + ".B")
            axu = node("VectorUnit", 720, 420)
            self._link(ax + ".Result", axu + ".Value")
            q = node("QuaternionFromAxisAndAngle", 1200, 260)
            self._link(axu + ".Result", q + ".Axis")
            self._link(ang + ".Result", q + ".Angle")
            v = node("VectorSub", 950, 560)
            self._link(pv_pos, v + ".A")
            self._link(root_pos, v + ".B")
            rv = node("QuaternionRotateVector", 1450, 400)
            self._link(q + ".Result", rv + ".Transform")
            self._link(v + ".Result", rv + ".Vector")
            out = node("VectorAdd", 1700, 400)
            self._link(root_pos, out + ".A")
            self._link(rv + ".Result", out + ".B")
            log(_t("auto_rotate_pv.2") % (
                i["part"], " × (1 − Lock_knee)" if lk else ""))
            return out + ".Result"
        except Exception as e:  # noqa: BLE001
            warn(_t("auto_rotate_pv.3") % (i["part"], e))
            return None

    def _switch_value(self, sw, x, y):
        """IKFK 값을 읽는 노드 → 값 핀 경로."""
        # 채널은 표시 이름이 아니라 언리얼이 돌려준 요소 이름(IKFK, IKFK_2 …)으로 읽습니다 — 겹치지 않음
        name = sw[3] if sw[0] == "channel" else sw[1]
        gf = self._node("GetControlFloat", x, y)
        self._set(gf + ".Control", name)
        return gf + ".FloatValue"

    def _scale_xf(self, plug_ctrl, attr, dx, dy):
        """스케일 채널 → (S,S,S) 스케일만 가진 Transform 핀. 채널이 없으면 None."""
        ch = getattr(self, "channels", {}).get((plug_ctrl, attr))
        if not ch or ch["type"] != "float":
            return None
        gf = self._node("GetControlFloat", self._x + dx, self._y + dy)
        self._set(gf + ".Control", ch["name"])
        vf = self._node_any(VEC_FROM_FLOAT, self._x + dx + 250, self._y + dy)
        self._link(gf + ".FloatValue", vf + ".Value")
        mk = self._node_any(XF_MAKE, self._x + dx + 500, self._y + dy)
        self._link(vf + ".Result", mk + ".Scale")
        return mk + ".Result"

    def _scale_pivot_xf(self, plug_ctrl, attr, pos_pin, dx, dy):
        """스케일 채널 S와 점 P → "P를 중심으로 S배" Transform 핀(이동 (1−S)·P, 스케일 S). 채널이 없으면 None.
        컨트롤 글로벌 G 뒤에 곱하면(G × X) 컨트롤은 제자리에서 S배 — Maya에서 컨트롤 scale에 직결한 것과 같음."""
        ch = getattr(self, "channels", {}).get((plug_ctrl, attr))
        if not ch or ch["type"] != "float":
            return None
        gf = self._node("GetControlFloat", self._x + dx, self._y + dy)
        self._set(gf + ".Control", ch["name"])
        vf = self._node_any(VEC_FROM_FLOAT, self._x + dx + 250, self._y + dy)
        self._link(gf + ".FloatValue", vf + ".Value")
        om = self._math("FloatSub", self._x + dx + 250, self._y + dy + 140)
        self._set(om + ".A", "1")
        self._link(gf + ".FloatValue", om + ".B")
        vs = self._math("VectorScale", self._x + dx + 500, self._y + dy + 140)
        self._link(pos_pin, vs + ".Value")
        self._link(om + ".Result", vs + ".Factor")
        mk = self._node_any(XF_MAKE, self._x + dx + 750, self._y + dy)
        self._link(vs + ".Result", mk + ".Translation")
        self._link(vf + ".Result", mk + ".Scale")
        return mk + ".Result"

    def _set_offset(self, ctrl, pin, const, dx):
        so = self._node("SetControlOffset", self._x + dx, self._y)
        self._set(so + ".Control", ctrl)
        self._set(so + ".Space", "GlobalSpace")
        if pin:
            self._link(pin, so + ".Offset")
        else:
            self._set(so + ".Offset", const)
        self._chain(so)
        return so

    def _set_offset_scaled(self, ctrl, pin, const, src, dx):
        """Forward: 오프셋(글로벌) = 기본 → 그때 컨트롤 위치 P를 읽음 → 오프셋 = 기본 × (P 중심 S배).
        → 컨트롤 값의 이동은 스케일되지 않고, 컨트롤이 있는 자리에서 커집니다. 쓴 가로 폭을 돌려줌."""
        self._set_offset(ctrl, pin, const, dx)
        g = self._get_t("Control", ctrl, dx + 250, 340)           # 위 SetControlOffset 다음에 계산됨
        x = self._scale_pivot_xf(src[0], src[1], g + ".Transform.Translation", dx + 500, 340)
        if not x:
            return 350
        m = self._node_any(MUL_PATHS, self._x + dx + 1300, self._y + 160)
        if pin:
            self._link(pin, m + ".A")
        else:
            self._set(m + ".A", const)
        self._link(x, m + ".B")
        self._set_offset(ctrl, m + ".Result", None, dx + 1550)
        self.__dict__.setdefault("_scaled_ctrls", {}).setdefault(ctrl, {})["src"] = src
        return 1900

    def _op_global_scale(self):
        """root의 Global_Scale → root 컨트롤 오프셋 스케일. 컨트롤·뼈 전체가 함께 커집니다."""
        ga = self.data.get("global_attrs", {}).get("global_scale") or {}
        ctrl, attr = ga.get("ctrl"), ga.get("attr")
        if not ctrl or ctrl not in self.keys or ctrl not in getattr(self, "globals_t", {}):
            return False
        try:
            ch = getattr(self, "channels", {}).get((ctrl, attr))
            if not ch or ch["type"] != "float":
                return False
            base = self._xf_str(self.globals_t[ctrl])                  # 처음 오프셋(최상위라 글로벌과 같음)
            w = self._set_offset_scaled(ctrl, None, base, (ctrl, attr), 0)
            self._scaled_ctrls[ctrl]["base"] = ("const", base)
            self._x += w + 300
            log(_t("op_global_scale.1") % (ctrl, attr, ctrl))
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_global_scale.2") % e)
            self._x += 1300
            return False

    def _scale_vec(self, ctrl, attr, dx, dy):
        """스케일 채널 → (S,S,S) 벡터 핀. 채널이 없으면 None."""
        ch = getattr(self, "channels", {}).get((ctrl, attr))
        if not ch or ch["type"] != "float":
            return None
        gf = self._node("GetControlFloat", self._x + dx, self._y + dy)
        self._set(gf + ".Control", ch["name"])
        vf = self._node_any(VEC_FROM_FLOAT, self._x + dx + 250, self._y + dy)
        self._link(gf + ".FloatValue", vf + ".Value")
        return vf + ".Result"

    def _limb_scale_src(self, i):
        attr = LIMB_SCALE_ATTRS.get(i.get("kind"))
        sw = i.get("switch") or {}
        return (sw.get("ctrl"), attr) if attr and sw.get("ctrl") else (None, None)

    def _op_limb_scale_ctrls(self, i):
        """Hand_Scale·Foot_Scale → 끝 FK 컨트롤과 IK 컨트롤의 오프셋 스케일(Maya에서 두 컨트롤 scale에 직결하던 것)."""
        ctrl, attr = self._limb_scale_src(i)
        if not ctrl:
            return False
        targets = [c for c in (getattr(self, "end_fk", {}).get(i["end"]), i.get("ik")) if c and c in self.keys
                   and c not in getattr(self, "space_ctrls", ())]      # Follow 컨트롤은 Follow에서 스케일까지 넣음
        if not targets:
            return False
        try:
            ch = getattr(self, "channels", {}).get((ctrl, attr))
            if not ch or ch["type"] != "float":
                return False
            for t in targets:
                pin, const, base = self._local_base(t)            # 처음 로컬 오프셋 × 지금 부모(글로벌)
                w = self._set_offset_scaled(t, pin, const, (ctrl, attr), 0)
                self._scaled_ctrls[t]["base"] = base
                self._x += w + 200
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_limb_scale_ctrls.1") % (i["part"], attr, e))
            self._x += 1300
            return False

    def _local_base(self, t):
        """컨트롤 t의 처음 오프셋을 글로벌로 → (핀, 고정값, 기록). 부모 컨트롤이 있으면 처음 로컬 오프셋 × 지금 부모 글로벌."""
        par = getattr(self, "ctrl_parent", {}).get(t)
        if par in self.globals_t and par in self.keys:
            off0 = self.globals_t[t].make_relative(self.globals_t[par])
            g = self._get_t("Control", par, 0, 160)
            m = self._node_any(MUL_PATHS, self._x + 250, self._y + 160)
            self._set(m + ".A", self._xf_str(off0))
            self._link(g + ".Transform", m + ".B")
            if self._flat_on(t):
                return self._strip_scale(m + ".Result", 500, 160), None, ("parent", par, off0)
            return m + ".Result", None, ("parent", par, off0)
        c = self._xf_str(self.globals_t[t])
        return None, c, ("const", c)

    def _op_limb_scale(self, i):
        """Hand_Scale·Foot_Scale → 끝 뼈(손·발) 로컬 스케일 = (S,S,S). 손가락·발가락은 물려받습니다.
        FK 컨트롤에서 이미 S를 받아 오므로 곱하지 않고 S로 맞춥니다(Maya처럼 뼈 스케일 = 스케일 속성).
        스트레치가 있으면 아래 뼈 스케일을 되돌리는 보정을 곱합니다(IK 뒤라 IK가 덮어써도 다시 맞춤)."""
        ctrl, attr = self._limb_scale_src(i)
        comp = getattr(self, "stretch_pins", {}).get(i["part"], {}).get("end_comp")
        if not self.has_bone(i["end"]) or not (ctrl or comp):
            return False
        try:
            sv = self._scale_vec(ctrl, attr, 0, 160) if ctrl else None
            if not sv and not comp:
                return False
            if sv and comp:
                vm = self._math("VectorMul", self._x + 500, self._y + 160)
                self._link(sv, vm + ".A")
                self._link(comp, vm + ".B")
                sv = vm + ".Result"
            st = self._node("SetScale", self._x + 750, self._y)
            self._set(st + ".Item", self._key_str("Bone", i["end"]))
            self._set(st + ".Space", "LocalSpace")
            self._set(st + ".bPropagateToChildren", "True")
            self._link(sv or comp, st + ".Scale")
            self._chain(st)
            self._x += 1050
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_limb_scale.1") % (i["part"], attr or _t("op_limb_scale.2"), e))
            self._x += 1050
            return False

    # ── 스트레치 (Maya Stretch·Softness·Lock 식, limb_stretch와 같은 식) ──
    def _ch_pin(self, ctrl, attr, dx, dy):
        """채널 값 핀(float이면 FloatValue, 정수·enum이면 IntegerValue). 없으면 None."""
        ch = getattr(self, "channels", {}).get((ctrl, attr))
        if not ch:
            return None
        node, pin = self._GETTERS[ch["type"]]
        n = self._node(node, self._x + dx, self._y + dy)
        self._set(n + ".Control", ch["name"])
        return n + "." + pin

    def _sm(self, op, *args):
        """스트레치 구역의 순수 수학 노드. args: 핀 경로(문자열, '.' 포함) 또는 숫자 — 핀 이름 순서대로."""
        pins = {"FloatLerp": ("A", "B", "T"), "FloatSelectBool": ("Condition", "IfTrue", "IfFalse"),
                "FloatClamp": ("Value", "Minimum", "Maximum"),
                "VectorMake": ("X", "Y", "Z"), "VectorScale": ("Value", "Factor")}.get(op, ("A", "B"))
        self._st_i += 1
        col, row = divmod(self._st_i, 5)
        n = self._math(op, self._x + 300 + col * 230, self._y + 160 + row * 120)
        for name, v in zip(pins, args):
            if isinstance(v, str) and not v.startswith("("):
                self._link(v, "%s.%s" % (n, name))
            elif isinstance(v, str):
                self._set("%s.%s" % (n, name), v)                 # 고정 벡터 "(X=..,Y=..,Z=..)"
            else:
                self._set("%s.%s" % (n, name), "%.9g" % v)
        return n + ".Result"

    def _op_stretch(self, i):
        """IK 스트레치: 위·아래 뼈 주축 스케일 + 자식 스케일 보정 + (Lock) 뼈 위치 + IK 길이.
        Maya와 같은 식: r → Softness·Dir → Lock → Stretch → Length_offset → IKFK.
        결과 길이는 IK 노드의 ItemALength/ItemBLength로, 끝 뼈 보정은 손·발 스케일 노드로 넘깁니다."""
        if not LIMB_STRETCH or i["ik"] not in self.keys:
            return False
        ctrl, kind = i["ik"], i.get("kind")
        st_ch = getattr(self, "channels", {}).get((ctrl, "Stretch"))
        if not st_ch:
            if not getattr(self, "_stretch_warned", False):
                log(_t("op_stretch.1"))
                self._stretch_warned = True
            return False
        x0 = self._x
        try:
            self._st_i = -1
            sw = self.switch_names.get(i["part"])
            ikfk = self._switch_value(sw, self._x, self._y - 160) if sw else 1.0
            st = self._ch_pin(ctrl, "Stretch", 0, 160)
            soft = self._ch_pin(ctrl, "IK_Softness", 0, 280) or 0.0
            dirp = self._ch_pin(ctrl, "Softness_Dir", 0, 400)
            lk_attr = LIMB_LOCK_ATTRS.get(kind)
            lk = self._ch_pin(ctrl, lk_attr, 0, 520) if (LIMB_LOCK and lk_attr) else None
            lo_up = self._ch_pin(ctrl, "Length_offset_upper", 0, 640)     # 없으면 None(채널이 없는 리그)
            lo_low = self._ch_pin(ctrl, "Length_offset_lower", 0, 700)
            vo_up = self._ch_pin(ctrl, "Volume_offset_upper", 0, 760)
            vo_low = self._ch_pin(ctrl, "Volume_offset_lower", 0, 820)
            set_ctrl = (i.get("switch") or {}).get("ctrl")
            sq = self._ch_pin(set_ctrl, "Squash", 0, 880) if set_ctrl else None
            ga = self.data.get("global_attrs", {}).get("global_scale") or {}
            gs = self._ch_pin(ga.get("ctrl"), ga.get("attr"), 0, 1000) if ga.get("ctrl") else None
            gs = gs or 1.0

            root, mid, end = i["root"], i["mid"], i["end"]
            t_mid = self.hier.get_local_transform(self.bkey(mid), True).translation
            t_end = self.hier.get_local_transform(self.bkey(end), True).translation
            v_mid, v_end = (t_mid.x, t_mid.y, t_mid.z), (t_end.x, t_end.y, t_end.z)
            ax_up = max(range(3), key=lambda k: abs(v_mid[k]))          # 위 뼈 주축(아래 뼈가 놓인 축)
            ax_low = max(range(3), key=lambda k: abs(v_end[k]))         # 아래 뼈 주축
            l_up = v_len(v_sub(self.bone_pos(mid), self.bone_pos(root)))
            l_low = v_len(v_sub(self.bone_pos(end), self.bone_pos(mid)))

            # 위치: 위 뼈 시작 · IK 목표(끝 뼈 자리) · PV
            p_root = self._get_t("Bone", root, 0, 1200) + ".Transform.Translation"
            g_ik = self._get_t("Control", ctrl, 0, 1320)
            if self.ik_effector_offset(i) is not None:
                p_eff = self._effector_pin(i, g_ik + ".Transform", 250, 1320) + ".Translation"
            else:
                p_eff = g_ik + ".Transform.Translation"

            sm = self._sm
            d = sm("VectorDistance", p_root, p_eff)
            r = sm("FloatDiv", d, sm("FloatMul", l_up + l_low, gs))
            a = sm("FloatMul", soft, 0.01)
            z = sm("FloatMul", soft, 0.005)
            pos = sm("FloatAdd", sm("FloatMax", r, 1.0), a)
            if dirp:
                neg = sm("IntEquals", dirp, 1)
                t = sm("FloatSelectBool", neg, sm("FloatMax", sm("FloatSub", r, z), sm("FloatSub", 1.0, a)), pos)
                c = sm("FloatSelectBool", neg, sm("FloatMax", sm("FloatAdd", r, z), 1.0), pos)
            else:
                t = c = pos
            t_lk = sm("FloatLerp", t, 1.0, lk) if lk else t
            c_lk = sm("FloatLerp", c, 1.0, lk) if lk else c
            t_st = sm("FloatLerp", 1.0, t_lk, st)
            c_st = sm("FloatLerp", 1.0, c_lk, st)
            t_ik, c_ik = t_st, c_st                            # IK 길이용(IKFK로 섞기 전) — Length_offset 델타를 그대로 더함
            if lo_up:
                d_up = sm("FloatSub", lo_up, 1.0)
                t_ik = sm("FloatAdd", t_st, d_up)
                t_st = sm("FloatAdd", t_st, sm("FloatMul", d_up, ikfk))       # Maya: + (값 − 1) × IKFK
            if lo_low:
                d_low = sm("FloatSub", lo_low, 1.0)
                c_ik = sm("FloatAdd", c_st, d_low)
                c_st = sm("FloatAdd", c_st, sm("FloatMul", d_low, ikfk))
            t_f = sm("FloatLerp", 1.0, t_st, ikfk)
            c_f = sm("FloatLerp", 1.0, c_st, ikfk)
            if sq:
                sq_t = sm("FloatLerp", 1.0, sm("FloatLerp", 1.0, sm("FloatDiv", 1.0, t_lk), sq), ikfk)
                sq_c = sm("FloatLerp", 1.0, sm("FloatLerp", 1.0, sm("FloatDiv", 1.0, c_lk), sq), ikfk)
            else:
                sq_t = sq_c = 1.0
            # Volume_offset(Maya Limb Squash 1단계): 굵기 = clamp(Squash + (Volume_offset − 1) × IKFK, 0.1, 10)
            if vo_up:
                sq_t = sm("FloatClamp", sm("FloatAdd", sq_t, sm("FloatMul", sm("FloatSub", vo_up, 1.0), ikfk)), 0.1, 10.0)
            if vo_low:
                sq_c = sm("FloatClamp", sm("FloatAdd", sq_c, sm("FloatMul", sm("FloatSub", vo_low, 1.0), ikfk)), 0.1, 10.0)

            # Lock: 뼈 위치(처음 로컬 위치 × 비율) — 비율 = lerp(1, PV 거리 ÷ GS ÷ 처음 길이, Lock), IKFK로 섞음
            k_up = k_low = 1.0
            k_up_ik = k_low_ik = 1.0                           # IK 쪽 값(IKFK로 섞기 전) — IK 길이용
            if lk:
                p_pv = self._get_t("Control", i["pv"], 0, 1440) + ".Transform.Translation"
                du = sm("FloatDiv", sm("VectorDistance", p_root, p_pv), sm("FloatMul", l_up, gs))
                dl = sm("FloatDiv", sm("VectorDistance", p_pv, p_eff), sm("FloatMul", l_low, gs))
                k_up_ik = sm("FloatLerp", 1.0, du, lk)
                k_low_ik = sm("FloatLerp", 1.0, dl, lk)
                k_up = sm("FloatLerp", 1.0, k_up_ik, ikfk)
                k_low = sm("FloatLerp", 1.0, k_low_ik, ikfk)

            # 뼈 스케일: 위 = (주축 T, 나머지 Squash), 아래 = 원하는 스케일 ÷ 위(언리얼은 부모 스케일을 축별로 곱함)
            up = [t_f if k == ax_up else sq_t for k in range(3)]
            low = [c_f if k == ax_low else sq_c for k in range(3)]
            # Maya: 뼈 스케일 = blendColors(IK, FK, IKFK). 위 식은 FK = 1로 둔 값(lerp(1, IK, IKFK))이라
            #   FK 쪽 = 컨트롤 값(주축·Squash) − 1을 (1 − IKFK)만큼 더함 → IK·w + FK·(1 − w)
            if LIMB_FK_SCALE and isinstance(ikfk, str):
                one_m = sm("FloatSub", 1.0, ikfk)
                for vec, bone, ax in ((up, root, ax_up), (low, mid, ax_low)):
                    fc = getattr(self, "end_fk", {}).get(bone)
                    if not fc or fc not in self.keys:
                        continue
                    fv = self._limb_fk_scale_vec(self._ctrl_value_scale(fc, 0, 1400), (ax, set_ctrl), 0, 1540)
                    for k in range(3):
                        vec[k] = sm("FloatAdd", vec[k], sm("FloatMul", sm("FloatSub", fv + "." + "XYZ"[k], 1.0), one_m))
            low_local = [sm("FloatDiv", low[k], up[k]) if isinstance(low[k], str) or isinstance(up[k], str)
                         else low[k] / up[k] for k in range(3)]
            end_comp = [sm("FloatDiv", 1.0, low[k]) if isinstance(low[k], str) else 1.0 / low[k] for k in range(3)]
            x_set = self._x + 300 + (self._st_i // 5 + 1) * 230
            self._x = x_set
            mid_local = None
            # 위 뼈는 글로벌(× 전체 스케일)로 — 로컬로 넣으면 부모(pelvis·clavicle) 스케일을 물려받음(Maya는 SSC)
            up_g = ([sm("FloatMul", v_, gs) if (isinstance(v_, str) or isinstance(gs, str)) else v_ * gs for v_ in up]
                    if FK_FLAT_SPACE else up)
            for bone, vec in ((root, up_g), (mid, low_local)):
                s_ = self._node("SetScale", self._x, self._y)
                self._set(s_ + ".Item", self._key_str("Bone", bone))
                self._set(s_ + ".Space", "GlobalSpace" if (FK_FLAT_SPACE and bone == root) else "LocalSpace")
                self._set(s_ + ".bPropagateToChildren", "True")
                vm_ = sm("VectorMake", *vec)
                if bone == mid:
                    mid_local = vm_
                self._link(vm_, s_ + ".Scale")
                self._chain(s_)
                self._x += 260
            if lk:
                for bone, v0, k in ((mid, v_mid, k_up), (end, v_end, k_low)):
                    s_ = self._node("SetTranslation", self._x, self._y)
                    self._set(s_ + ".Item", self._key_str("Bone", bone))
                    self._set(s_ + ".Space", "LocalSpace")
                    self._set(s_ + ".bPropagateToChildren", "True")
                    self._link(sm("VectorScale", self._vec_str(v0), k), s_ + ".Value")
                    self._chain(s_)
                    self._x += 260
            # IK 길이 = 처음 길이 × GS × Lock 비율 × 스트레치 배율 — IKFK로 섞기 전 IK 쪽 값
            # (IK 노드의 Weight가 IKFK로 FK와 섞으므로, 길이까지 섞으면 IKFK 0~1 사이에서 이중으로 줄어듦)
            mul = lambda *xs: self._mul_all(xs)  # noqa: E731
            self.stretch_pins[i["part"]] = {
                "len_a": mul(l_up, gs, k_up_ik, t_ik), "len_b": mul(l_low, gs, k_low_ik, c_ik),
                "end_comp": sm("VectorMake", *end_comp), "mid_local": mid_local}
            log(_t("op_stretch.2") % (
                i["part"], l_up, l_low, "XYZ"[ax_up], "XYZ"[ax_low],
                " · Softness_Dir" if dirp else "", " · Lock" if lk else "",
                " · Length_offset" if (lo_up or lo_low) else "", " · Squash" if sq else "",
                " · Volume_offset" if (vo_up or vo_low) else ""))
            self._x = max(self._x + 200, x0 + 1300)
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_stretch.3") % (i["part"], e))
            self.stretch_pins.pop(i["part"], None)
            self._x = x0 + 1300
            return False

    def _mul_all(self, xs):
        """숫자와 핀을 모두 곱함 → 핀(또는 숫자)."""
        const, pins = 1.0, []
        for v in xs:
            if isinstance(v, str):
                pins.append(v)
            else:
                const *= v
        if not pins:
            return const
        out = self._sm("FloatMul", pins[0], const)
        for p in pins[1:]:
            out = self._sm("FloatMul", out, p)
        return out

    def _op_space(self, s, fixed=None):
        """Follow(공간 전환): 정수 채널 값에 맞는 후보를 골라 컨트롤 오프셋(글로벌)으로 넣습니다.
        후보(따라갈 컨트롤 D) = (처음 컨트롤 ÷ 처음 D) × 지금 D   — Maya parentConstraint(maintainOffset)와 같음
        후보(World)          = 처음 컨트롤 × 전체 스케일           — Maya의 World 로케이터(Global_Scale만 받음)
        고르기: 번호가 같으면 1, 아니면 0인 가중치로 차례로 Interpolate(0·1만 쓰므로 섞이지 않음).
        IK 컨트롤이면 Hand_Scale·Foot_Scale을 앞에 곱합니다.
        fixed: 번호를 채널 대신 고정(Backward — 베이크 기준 공간으로 애니메이션을 받음)."""
        ctrl = s["ctrl"]
        x0 = self._x
        try:
            gt = self.globals_t[ctrl]
            src_cands = s["cands"]
            if fixed is not None:
                src_cands = [c for c in s["cands"] if c[0] == fixed] or s["cands"][:1]
                idx_pin = None
            else:
                gi = self._node("GetControlInteger", self._x, self._y + 160)
                self._set(gi + ".Control", s["channel"])
                idx_pin = gi + ".IntegerValue"
            cands = []                                     # (번호, 값 핀 또는 None, 고정값 문자열 또는 None)
            dx = 250
            for idx, d in src_cands:
                if d:
                    g = self._get_t("Control", d, dx, 340)
                    m = self._node_any(MUL_PATHS, self._x + dx + 250, self._y + 340)
                    self._set(m + ".A", self._xf_str(gt.make_relative(self.globals_t[d])))
                    self._link(g + ".Transform", m + ".B")
                    cands.append((idx, m + ".Result", None))
                    dx += 500
                else:
                    ga = self.data.get("global_attrs", {}).get("global_scale") or {}
                    sx = self._scale_xf(ga["ctrl"], ga["attr"], dx, 520) if ga.get("ctrl") in self.keys else None
                    if sx:
                        m = self._node_any(MUL_PATHS, self._x + dx + 750, self._y + 520)
                        self._set(m + ".A", self._xf_str(gt))
                        self._link(sx, m + ".B")
                        cands.append((idx, m + ".Result", None))
                        dx += 1000
                    else:
                        cands.append((idx, None, self._xf_str(gt)))
            idx0, pin, const = cands[0]
            for idx, p, c in cands[1:]:
                eq = self._math("IntEquals", self._x + dx, self._y + 160)
                self._link(idx_pin, eq + ".A")
                self._set(eq + ".B", str(idx))
                w = self._math("BoolToFloat", self._x + dx + 220, self._y + 160)
                self._link(eq + ".Result", w + ".Value")
                lp = self._math("TransformLerp", self._x + dx + 440, self._y + 160)
                if pin:
                    self._link(pin, lp + ".A")
                else:
                    self._set(lp + ".A", const)
                if p:
                    self._link(p, lp + ".B")
                else:
                    self._set(lp + ".B", c)
                self._link(w + ".Result", lp + ".T")
                pin, const = lp + ".Result", None
                dx += 700
            if pin and FK_FLAT_SPACE:                       # Maya Follow = parentConstraint: 따라갈 컨트롤의 스케일은 받지 않음
                pin = self._strip_scale(pin, dx, 520)
                dx += 500
            sc = getattr(self, "space_scale", {}).get(ctrl)
            if fixed is None:                              # Forward: Auto_Rotate가 이 오프셋 기준으로 발 회전을 잼
                getattr(self, "space_offset_pin", {})[ctrl] = (pin, const)
            if sc and fixed is None and (sc[0], sc[1]) in getattr(self, "channels", {}):
                w = self._set_offset_scaled(ctrl, pin, const, sc, dx)   # Hand·Foot_Scale: 컨트롤 자리 중심
                self._x += dx + w
                return True
            self._set_offset(ctrl, pin, const, dx)
            if sc and fixed is not None and ctrl in getattr(self, "_scaled_ctrls", {}):
                self._scaled_ctrls[ctrl]["bwd_base"] = (pin, const)    # Backward: 값을 채울 때 스케일 중심을 맞춤
            self._x += dx + 350
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_space.1") % (ctrl, e))
            self._x = x0 + 1300
            return False

    # ── 손가락·에드본 SDK ──
    def _expr_pin(self, e, dy):
        """JSON 식 트리 → 값 핀(또는 숫자). 채널이 없거나 풀지 못한 연결이면 ValueError."""
        if "const" in e:
            return float(e["const"])
        if "attr" in e:
            node_, attr = e["attr"]
            pin = self._ch_pin(node_, attr, 0, dy)
            if not pin:
                raise ValueError(_t("expr_pin.1") % (node_, attr))
            return pin
        if e.get("op") in ("mul", "div", "add", "sub"):
            a = self._expr_pin(e["a"], dy)
            b = self._expr_pin(e["b"], dy + 40)
            if not isinstance(a, str) and not isinstance(b, str):
                return {"mul": a * b, "div": a / b if b else 0.0, "add": a + b, "sub": a - b}[e["op"]]
            n = self._math({"mul": "FloatMul", "div": "FloatDiv", "add": "FloatAdd", "sub": "FloatSub"}[e["op"]],
                           self._x + 200, self._y + dy)
            for k, v in (("A", a), ("B", b)):
                if isinstance(v, str):
                    self._link(v, "%s.%s" % (n, k))
                else:
                    self._set("%s.%s" % (n, k), "%.12g" % v)
            return n + ".Result"
        raise ValueError(_t("expr_pin.2") % e.get("unknown", "?"))

    def _fsdk_missing(self, sd):
        """SDK 항목 식에 언리얼에 없는 입력이 있으면 그 이름(없으면 None)."""
        miss = []

        def walk(e):
            if "attr" in e:
                if (e["attr"][0], e["attr"][1]) not in self.channels:
                    miss.append("%s.%s" % tuple(e["attr"]))
            elif "unknown" in e:
                miss.append(str(e["unknown"]))
            for k in ("a", "b"):
                if k in e:
                    walk(e[k])
        for e in sd.get("channels", {}).values():
            walk(e)
        return ", ".join(sorted(set(miss))) if miss else None

    def _op_finger_sdk(self, ctrl, follow=None):
        """손가락·에드본 SDK 회전(Maya: 마디 위 SDK 그룹 회전 = Finger·dress·hair 등 Set 컨트롤 채널 식) → 컨트롤 오프셋.
        SDK마다 L = (회전 q, 이동 p − q·p) — p·축은 컨트롤 처음 축 기준, q는 Maya 회전 순서대로 축 회전을 곱함.
        사슬 S = L_자식 × … × L_부모. 오프셋 = S × (따라가기면 처음 상대 × 부모 뼈 · 글로벌 / 아니면 처음 로컬 오프셋 · 로컬).
        FK 컨트롤 값은 그 위에 그대로 얹힘. Backward에서는 계산 안 함(레이어드 미지원)."""
        chain = sdk_chains(self.data).get(ctrl)
        if not chain or ctrl not in self.keys or ctrl not in self.globals_t:
            return False
        x0 = self._x
        try:
            gt = self.globals_t[ctrl]
            g0 = (gt.translation.x, gt.translation.y, gt.translation.z)
            det = _det3(self.axis_m)
            node = lambda op, dx, dy: self._math(op, self._x + dx, self._y + dy)   # noqa: E731
            Ls, used = [], []
            for k, sd in enumerate(chain):
                dy = k * 360
                bad = self._fsdk_missing(sd)
                if bad:                                # 언리얼에 없는 입력(예: 따라가기 컨스트레인트) — 이 항목만 건너뜀
                    self.__dict__.setdefault("_fsdk_skipped", set()).add("%s(%s)" % (sd["name"], bad))
                    continue
                p_loc = _unrot(gt.rotation, v_sub(self.to_ue(tuple(sd["pivot"])), g0))
                rest = sd.get("rest") or [0.0, 0.0, 0.0]
                q = None
                for j, ax in enumerate(MAYA_ROT_ORDERS.get(sd.get("order", 0), "XYZ")):
                    e = sd["channels"].get(ax)
                    if not e:
                        continue
                    v = self._expr_pin(e, dy + j * 120)
                    if not isinstance(v, str):
                        continue                                       # 상수 — 처음 자세에 이미 들어 있음
                    r0 = rest["XYZ".index(ax)]
                    if abs(r0) > 1e-6:
                        sb = node("FloatSub", 400, dy + j * 120)
                        self._link(v, sb + ".A")
                        self._set(sb + ".B", "%.12g" % r0)
                        v = sb + ".Result"
                    rad = node("FloatMul", 600, dy + j * 120)
                    self._link(v, rad + ".A")
                    self._set(rad + ".B", "%.12g" % (math.pi / 180.0))
                    a_w = tuple(det * c for c in _apply(self.axis_m, tuple(sd["axes"]["XYZ".index(ax)])))
                    qa = node("QuaternionFromAxisAndAngle", 800, dy + j * 120)
                    self._set(qa + ".Axis", self._vec_str(v_norm(_unrot(gt.rotation, a_w))))
                    self._link(rad + ".Result", qa + ".Angle")
                    if q:                                              # 나중 축 × 먼저 축(먼저 축이 먼저 돎)
                        qm = node("QuaternionMul", 1000, dy + j * 120)
                        self._link(qa + ".Result", qm + ".A")
                        self._link(q, qm + ".B")
                        q = qm + ".Result"
                    else:
                        q = qa + ".Result"
                    used.append("%s.r%s" % (sd["name"], ax.lower()))
                if not q:
                    continue
                rv = node("QuaternionRotateVector", 1200, dy)
                self._link(q, rv + ".Transform")
                self._set(rv + ".Vector", self._vec_str(p_loc))
                tr = node("VectorSub", 1400, dy)
                self._set(tr + ".A", self._vec_str(p_loc))
                self._link(rv + ".Result", tr + ".B")
                mk = self._node_any(XF_MAKE, self._x + 1600, self._y + dy)
                self._link(tr + ".Result", mk + ".Translation")
                self._link(q, mk + ".Rotation")
                self._set(mk + ".Scale", "(X=1.000000,Y=1.000000,Z=1.000000)")
                Ls.append(mk + ".Result")
            if not Ls:
                return False
            acc = None
            for n_, pin in enumerate(reversed(Ls)):                    # 자식 먼저: S = L_자식 × … × L_부모
                if acc is None:
                    acc = pin
                    continue
                m = self._node_any(MUL_PATHS, self._x + 1850 + n_ * 220, self._y)
                self._link(acc, m + ".A")
                self._link(pin, m + ".B")
                acc = m + ".Result"
            out = self._node_any(MUL_PATHS, self._x + 2400, self._y + 160)
            self._link(acc, out + ".A")
            par = getattr(self, "ctrl_parent", {}).get(ctrl)
            if follow:                                                 # 첫 마디: 손 뼈를 따라가는 오프셋 앞에
                bone, rel = follow
                gb = self._get_t("Bone", bone, 2200, 320)
                base = self._node_any(MUL_PATHS, self._x + 2400, self._y + 320)
                self._set(base + ".A", self._xf_str(rel))
                self._link(gb + ".Transform", base + ".B")
                bp = base + ".Result"
                if self._flat_on(ctrl):                                # 뼈 스케일은 받지 않음(위치만 밀림)
                    bp = self._strip_scale(bp, 2650, 480)
                self._link(bp, out + ".B")
                space = "GlobalSpace"
            elif self._flat_on(ctrl) and par in self.keys and par in self.globals_t:
                # 평면 공간(Maya parentConstraint): 처음 상대 × 부모 컨트롤 글로벌의 위치·회전 + 전체 스케일
                g_p = self._get_t("Control", par, 2200, 320)
                base = self._node_any(MUL_PATHS, self._x + 2400, self._y + 320)
                self._set(base + ".A", self._xf_str(gt.make_relative(self.globals_t[par])))
                self._link(g_p + ".Transform", base + ".B")
                self._link(self._strip_scale(base + ".Result", 2650, 480), out + ".B")
                space = "GlobalSpace"
            else:
                if par and par in self.globals_t:
                    off = gt.make_relative(self.globals_t[par])
                    space = "LocalSpace"
                else:
                    off = gt
                    space = "GlobalSpace"
                self._set(out + ".B", self._xf_str(off))
            so = self._node("SetControlOffset", self._x + 2650, self._y)
            self._set(so + ".Control", ctrl)
            self._set(so + ".Space", space)
            self._link(out + ".Result", so + ".Offset")
            self._chain(so)
            self.__dict__.setdefault("_fsdk_log", []).append((ctrl, "%s(%s)" % (ctrl, ", ".join(used))))
            self.__dict__.setdefault("_sdk_done", set()).add(ctrl)     # FK 단계가 이 오프셋을 평면 오프셋으로 덮지 않게
            self._x += 2900
            return True
        except Exception as e:  # noqa: BLE001
            self._x = max(self._x, x0 + 2900)
            warn(_t("op_finger_sdk.1") % (ctrl, e))
            return False

    # ── 리버스풋 ──
    def _rf_data(self, i):
        """이 다리의 리버스풋 사슬(JSON reverse_foot) — 없거나 다리가 아니면 None."""
        if not REVERSE_FOOT or i.get("kind") != "leg" or i["ik"] not in getattr(self, "globals_t", {}):
            return None
        rf = (self.data.get("reverse_foot") or {}).get(i["part"])
        return rf if rf and rf.get("chain") else None

    def _rf_pins(self, i):
        """리버스풋 피벗 사슬(IK 컨트롤 로컬, 처음 자세 기준) → {"eff": 전체 사슬 핀, "ball": 발볼까지 핀 또는 None}.
        피벗마다 L = (회전 q, 이동 p − q·p) — p·축은 컨트롤 처음 축 기준. 순서는 Maya 계층(부모 먼저)과 같고
        언리얼 곱(자식 × 부모)으로 묶음: Q = L_마지막 × … × L_처음. 같은 다리는 한 번만 만들고 다시 씀(순수 노드)."""
        cache = self.__dict__.setdefault("_rf_cache", {})
        ck = (getattr(self, "_gid", "main"), i["part"])          # 그래프(함수)마다 따로 — 순수 노드라 다시 만들어도 같음
        if ck in cache:
            return cache[ck]
        rf = self._rf_data(i)
        if not rf:
            cache[ck] = None
            return None
        c0 = self.globals_t[i["ik"]]
        c0p = (c0.translation.x, c0.translation.y, c0.translation.z)
        det = _det3(self.axis_m)
        x0, y0 = self._x, self._y + 1800
        node = lambda op, dx, dy: self._math(op, x0 + dx, y0 + dy)   # noqa: E731
        Ls, used = [], []
        for k, c in enumerate(rf["chain"]):
            dy = k * 220
            p_loc = _unrot(c0.rotation, v_sub(self.to_ue(tuple(c["pivot"])), c0p))
            q = None
            for j, d in enumerate(c["drivers"]):
                v = self._ch_pin(rf.get("ctrl") or i["ik"], d["attr"], 0, dy + 1800 + j * 60)
                if not v:
                    continue
                if d["when"] in ("pos", "neg"):
                    cl = node("FloatMax" if d["when"] == "pos" else "FloatMin", 200, dy + j * 60)
                    self._link(v, cl + ".A")
                    self._set(cl + ".B", "0")
                    v = cl + ".Result"
                ang = node("FloatMul", 400, dy + j * 60)
                self._link(v, ang + ".A")
                self._set(ang + ".B", "%.12g" % (d["gain"] * math.pi / 180.0))
                ax = v_norm(_unrot(c0.rotation, tuple(det * x for x in _apply(self.axis_m, tuple(d["axis"])))))
                qa = node("QuaternionFromAxisAndAngle", 600, dy + j * 60)
                self._set(qa + ".Axis", self._vec_str(ax))
                self._link(ang + ".Result", qa + ".Angle")
                if q:
                    qm = node("QuaternionMul", 800, dy + j * 60)
                    self._link(q, qm + ".A")
                    self._link(qa + ".Result", qm + ".B")
                    q = qm + ".Result"
                else:
                    q = qa + ".Result"
                used.append("%s%s" % (d["attr"], {"pos": "+", "neg": "−"}.get(d["when"], "")))
            if not q:
                continue
            rv = node("QuaternionRotateVector", 1000, dy)
            self._link(q, rv + ".Transform")
            self._set(rv + ".Vector", self._vec_str(p_loc))
            tr = node("VectorSub", 1200, dy)
            self._set(tr + ".A", self._vec_str(p_loc))
            self._link(rv + ".Result", tr + ".B")
            mk = self._node_any(XF_MAKE, x0 + 1400, y0 + dy)
            self._link(tr + ".Result", mk + ".Translation")
            self._link(q, mk + ".Rotation")
            self._set(mk + ".Scale", "(X=1.000000,Y=1.000000,Z=1.000000)")
            Ls.append((k, mk + ".Result"))
        if not Ls:
            cache[ck] = None
            return None

        def compose(items, dy):
            acc = None
            for n_, (_k, pin) in enumerate(reversed(items)):
                if acc is None:
                    acc = pin
                    continue
                m = self._node_any(MUL_PATHS, x0 + 1650 + n_ * 220, y0 + dy)
                self._link(acc, m + ".A")
                self._link(pin, m + ".B")
                acc = m + ".Result"
            return acc
        upto = rf.get("ball_upto")
        out = {"eff": compose(Ls, 0), "ball": None}
        if upto is not None:
            ball_items = [(k, pin) for k, pin in Ls if k < upto]
            out["ball"] = compose(ball_items, 200) if ball_items else "IDENTITY"
        first = not any(k[1] == i["part"] for k in cache)             # 다른 함수에서 다시 만들 땐 로그 생략
        cache[ck] = out
        if first:
            log(_t("rf_pins.1") % (
                i["part"], len(Ls), " → ".join(rf["chain"][k]["name"] for k, _p in Ls),
                _t("rf_pins.2") % rf["chain"][upto - 1]["name"] if upto else ""))
            log(_t("rf_pins.3") % (i["part"], ", ".join(used)))
        return out

    def _effector_pin(self, i, ik_xf_pin, dx, dy):
        """발 IK 목표 글로벌 = 처음 끝 뼈 상대 × (리버스풋 사슬) × IK 컨트롤 글로벌 → 핀(Transform)."""
        eff_rel = self.ik_effector_offset(i)
        m = self._node_any(MUL_PATHS, self._x + dx, self._y + dy)
        self._set(m + ".A", self._xf_str(eff_rel))
        rfp = self._rf_pins(i)
        if rfp:
            m0 = m
            self._link(rfp["eff"], m0 + ".B")
            m = self._node_any(MUL_PATHS, self._x + dx + 150, self._y + dy)
            self._link(m0 + ".Result", m + ".A")
        self._link(ik_xf_pin, m + ".B")
        return m + ".Result"

    def _rf_ball_fix(self, ctrl, bone):
        """발볼 컨트롤이 발 뼈를 따라갈 때 끼울 보정(발 뼈 기준) 핀 — eff × lerp(I, D, IKFK) × eff⁻¹,
        D = 발볼까지 사슬 × 전체 사슬⁻¹(Ball_Roll만 있으면 ball 피벗 회전의 역). 리버스풋이 없으면 None.
        Maya: 발가락 IK 핸들은 toe 피벗 밑, 다리 IK 핸들은 ball 피벗 밑이라 Ball_Roll에 발볼 방향이 남음."""
        for i in getattr(self, "ik_items", []):
            toes = [n for n in (self.part_roles.get(i["part"], {}).get("toe") or [])]
            if ctrl not in toes or bone != i["end"]:
                continue
            rfp = self._rf_pins(i)
            if not rfp or not rfp.get("ball"):
                return None
            eff_rel = self.ik_effector_offset(i)
            ident = "(Rotation=(X=0.000000000,Y=0.000000000,Z=0.000000000,W=1.000000000),Translation=(X=0.000000,Y=0.000000,Z=0.000000),Scale3D=(X=1.000000,Y=1.000000,Z=1.000000))"
            node = lambda op, dx, dy: self._math(op, self._x + dx, self._y + dy)   # noqa: E731
            rel = node("TransformMakeRelative", 0, 420)                 # D = 발볼까지 × 전체⁻¹
            if rfp["ball"] == "IDENTITY":
                self._set(rel + ".Global", ident)
            else:
                self._link(rfp["ball"], rel + ".Global")
            self._link(rfp["eff"], rel + ".Parent")
            d_pin = rel + ".Local"
            sw = self.switch_names.get(i["part"])
            if sw:
                lp = node("TransformLerp", 200, 420)
                self._set(lp + ".A", ident)
                self._link(d_pin, lp + ".B")
                self._link(self._switch_value(sw, self._x + 100, self._y + 560), lp + ".T")
                d_pin = lp + ".Result"
            a = self._node_any(MUL_PATHS, self._x + 350, self._y + 420)
            self._set(a + ".A", self._xf_str(eff_rel))
            self._link(d_pin, a + ".B")
            b = self._node_any(MUL_PATHS, self._x + 500, self._y + 420)
            self._link(a + ".Result", b + ".A")
            self._set(b + ".B", self._xf_str(self.u.Transform().make_relative(eff_rel)))
            if not getattr(self, "_in_backward", False):           # Forward에서만 한 번
                log(_t("rf_ball_fix.1") % (i["part"], ctrl))
            return b + ".Result"
        return None

    def _op_follow(self, ctrl, bone, rel):
        """IK 결과를 따라가야 하는 사슬 시작: 부모 뼈 × 처음 상대 변환 → 컨트롤 오프셋(글로벌).
        발볼(toe) 컨트롤은 리버스풋이 있으면 발 대신 '발볼 피벗까지의 사슬'을 따름(Ball_Roll에 발볼이 바닥에 남음)."""
        try:
            gb = self._get_t("Bone", bone, 0, 160)
            m = self._node_any(MUL_PATHS, self._x + 300, self._y + 160)
            self._set(m + ".A", self._xf_str(rel))
            ball_fix = self._rf_ball_fix(ctrl, bone)
            if ball_fix:                                   # rel × (eff × D × eff⁻¹) × 발 뼈
                m2 = self._node_any(MUL_PATHS, self._x + 450, self._y + 160)
                self._link(m + ".Result", m2 + ".A")
                self._link(ball_fix, m2 + ".B")
                m3 = self._node_any(MUL_PATHS, self._x + 450, self._y + 300)
                self._link(m2 + ".Result", m3 + ".A")
                self._link(gb + ".Transform", m3 + ".B")
                m = None
                out_pin = m3 + ".Result"
            else:
                self._link(gb + ".Transform", m + ".B")
                out_pin = m + ".Result"
            if self._flat_on(ctrl):                         # 컨트롤은 뼈 스케일을 받지 않음(위치만 밀림)
                out_pin = self._strip_scale(out_pin, 450, 440)
            so = self._node("SetControlOffset", self._x + 600, self._y)
            self._set(so + ".Control", ctrl)
            self._set(so + ".Space", "GlobalSpace")
            self._link(out_pin, so + ".Offset")
            self._chain(so)
            self._x += 900
            return True
        except Exception as e:  # noqa: BLE001
            warn(_t("op_follow.1")
                 % (ctrl, bone, e))
            self._x += 900
            return False

    # ── 마무리 ──
    def finish(self):
        u = self.u
        self.suspend_notifs(False)                               # 컴파일 전에 알림을 다시 켜서 그래프를 갱신
        self._perf_seg("perf.s_compile")
        try:
            self.rig.set_auto_vm_recompile(True)
        except Exception:  # noqa: BLE001
            pass
        try:
            u.BlueprintEditorLibrary.compile_blueprint(self.rig)
        except Exception:  # noqa: BLE001
            try:
                self.rig.recompile_vm()
            except Exception as e:  # noqa: BLE001
                warn(_t("finish.1") % e)
        if getattr(self, "channel_init", None):                # 컴파일 뒤 채널 처음 값을 다시 넣고 확인
            self._perf_seg("perf.s_chinit")
            self.apply_channel_init()
            try:
                u.BlueprintEditorLibrary.compile_blueprint(self.rig)
            except Exception:  # noqa: BLE001
                pass
            self.apply_channel_init(report=True)
        self._perf_seg("perf.s_save")
        u.EditorAssetLibrary.save_loaded_asset(self.rig)
        if _PERF[0]:
            _PERF[0].end()
        log(_t("finish.2") + _t(ATTR_NOTICE) + _t("finish.3"))


def snap_axis(v):
    """벡터 → 가장 가까운 로컬 축(부호 포함) 단위 벡터."""
    i = max(range(3), key=lambda k: abs(v[k]))
    out = [0.0, 0.0, 0.0]
    out[i] = 1.0 if v[i] >= 0 else -1.0
    return tuple(out)


def leg_fk_roll_ratios(thigh_twists, calf_twists, mid, given):
    """FK Auto_Rotate 롤 분배 비율(Maya _build_leg_twist C단계). → [(뼈, 비율)], 0인 뼈는 뺌.
    비틀림 뼈: 허벅지→종아리 순서로 n/m(m = 전체 개수), 종아리 자신: 비틀림 뼈가 있으면 0, 없으면 1.
    given(익스포터가 담은 Maya 실제 값)이 있으면 그 값. 종아리를 돌릴 땐 자식 전파를 끄므로
    종아리 비틀림 뼈는 Maya의 (자기 비율 − 종아리 비율)을 따로 빼지 않고 자기 비율을 그대로 씀(결과 같음)."""
    tw = list(thigh_twists) + list(calf_twists)
    m = len(tw)
    out = []
    rc = given.get(mid, 0.0 if tw else 1.0)
    if abs(rc) > 1e-9:
        out.append((mid, float(rc)))
    for n, b in enumerate(tw, start=1):
        r = float(given.get(b, round(n / m, 4)))
        if abs(r) > 1e-9:
            out.append((b, r))
    return out


def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def twist_axis_of(v):
    """무릎·팔꿈치 컨트롤 비틀기 축 = 끝→가운데 방향 v가 가장 크게 놓인 로컬 축(번호, 부호). 길이 0이면 (Z, +)."""
    if v_len(v) < 1e-9:
        return 2, 1.0
    k, sg, _q = dominant_axis_info(v)
    return k, sg


def dominant_axis_info(v):
    """가장 큰 성분의 축 번호·부호·정렬도(|성분| / 길이). (모양용 dominant_axis와 다름 — 그쪽은 단위 벡터)"""
    k = max(range(3), key=lambda c: abs(v[c]))
    ln = v_len(v) or 1.0
    return k, (1.0 if v[k] >= 0 else -1.0), abs(v[k]) / ln


def _unrot(quat, v):
    import unreal
    r = quat.unrotate_vector(unreal.Vector(*v))
    return (r.x, r.y, r.z)


def _rot(quat, v):
    import unreal
    r = quat.rotate_vector(unreal.Vector(*v))
    return (r.x, r.y, r.z)


def desktop_dirs():
    """바탕화면 후보(일반 · OneDrive로 옮겨진 바탕화면, 한국어 폴더 이름 포함)."""
    home = os.path.expanduser("~")
    roots = [home] + [os.environ[k] for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
                      if os.environ.get(k)]
    roots.append(os.path.join(home, "OneDrive"))
    out = []
    for r in roots:
        for d in ("Desktop", "바탕 화면", "바탕화면"):
            p = os.path.join(r, d)
            if os.path.isdir(p) and p not in out:
                out.append(p)
    return out


def find_on_desktop(names):
    """names 중 하나라도 바탕화면에 있으면 그 경로(대소문자 무시)."""
    want = [n.lower() for n in names]
    for d in desktop_dirs():
        for f in os.listdir(d):
            if f.lower() in want:
                return os.path.join(d, f)
    raise RuntimeError(_t("find_on_desktop.1")
                       % (" / ".join(names), ", ".join(desktop_dirs()) or _t("find_on_desktop.2")))


def import_fbx(fbx_path, folder):
    """FBX를 SkeletalMesh로 임포트(같은 이름이 있으면 덮어씀) → SkeletalMesh 에셋."""
    import unreal
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", fbx_path)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    try:
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("import_animations", False)
        ui.set_editor_property("import_materials", True)
        ui.set_editor_property("import_textures", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        task.set_editor_property("options", ui)
    except Exception as e:  # noqa: BLE001  (Interchange 임포터에서는 옵션 없이 진행)
        warn(_t("import_fbx.1") % e)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = list(task.get_editor_property("imported_object_paths") or [])
    for p in paths:
        a = unreal.load_asset(p)
        if isinstance(a, unreal.SkeletalMesh):
            return a
    # 임포터가 경로를 돌려주지 않는 경우 — 폴더에서 SkeletalMesh를 찾습니다
    for p in unreal.EditorAssetLibrary.list_assets(folder, recursive=True, include_folder=False):
        a = unreal.load_asset(p)
        if isinstance(a, unreal.SkeletalMesh):
            return a
    raise RuntimeError(_t("import_fbx.2")
                       + fbx_path)


def _editor_language():
    """언리얼 에디터 언어(ko·ja면 그대로, 아니면 en) — 리그 데이터를 읽기 전 안내에 씀."""
    import unreal
    try:
        c = str(unreal.InternationalizationLibrary.get_current_language() or "")[:2].lower()
        return c if c in ("ko", "en", "ja") else "en"
    except Exception:  # noqa: BLE001
        return "en"


def _dialog(text):
    """언리얼 메시지 창(확인 버튼 하나). 창을 띄우지 못해도 로그에는 남깁니다."""
    import unreal
    try:
        unreal.EditorDialog.show_message("RISO", text, unreal.AppMsgType.OK)
    except Exception:  # noqa: BLE001
        pass


def selected_skeletal_mesh():
    """콘텐츠 브라우저에서 선택한 첫 SkeletalMesh(없으면 None) → (에셋, 선택한 SkeletalMesh 수)."""
    import unreal
    assets = []
    try:
        assets = list(unreal.EditorUtilityLibrary.get_selected_assets() or [])
    except Exception:  # noqa: BLE001
        pass
    meshes = [a for a in assets if isinstance(a, unreal.SkeletalMesh)]
    return (meshes[0] if meshes else None), len(meshes)


def mesh_source_file(mesh):
    """메시를 임포트한 원본 파일 경로(모르면 "")."""
    try:
        aid = mesh.get_editor_property("asset_import_data")
    except Exception:  # noqa: BLE001
        return ""
    if not aid:
        return ""
    for f in ("get_first_filename", "extract_filenames"):
        try:
            r = getattr(aid, f)()
            r = r[0] if isinstance(r, (list, tuple)) and r else r
            if r:
                return str(r)
        except Exception:  # noqa: BLE001
            pass
    return ""


def json_candidates(mesh):
    """리그 JSON을 찾아볼 (폴더, 이름들) 순서 — 원본 FBX 폴더 → 바탕화면."""
    name = mesh.get_name()
    src = mesh_source_file(mesh)
    out = []
    if src:
        stem = os.path.splitext(os.path.basename(src))[0]
        out.append((os.path.dirname(src), [stem + "_RISO_rig.json", name + "_RISO_rig.json"], True))
    for d in desktop_dirs():
        out.append((d, [name + "_RISO_rig.json"], False))
    return out


def find_rig_json(mesh):
    """메시에 맞는 리그 JSON 경로(못 찾으면 None, 찾아본 위치)."""
    tried = []
    for folder, names, any_ok in json_candidates(mesh):
        if not os.path.isdir(folder):
            continue
        tried.append(folder)
        files = {f.lower(): f for f in os.listdir(folder)}
        for n in names:
            if n.lower() in files:
                return os.path.join(folder, files[n.lower()]), tried
        rigs = [f for f in files.values() if f.lower().endswith("_riso_rig.json")]
        if any_ok and len(rigs) == 1:                 # 원본 폴더에 리그 JSON이 하나뿐이면 그것
            return os.path.join(folder, rigs[0]), tried
    return None, tried


def run(json_path=JSON_PATH, mesh_path=SKELETAL_MESH_PATH, fbx_path=FBX_PATH):
    import unreal
    del WARNINGS[:]
    data = RIG_DATA
    set_language(LANGUAGE or (data or {}).get("lang") or _editor_language())   # 데이터를 읽기 전 안내
    # ── 메시: 설정 경로 → 선택한 SkeletalMesh → (IMPORT_FBX) 바탕화면 FBX ──
    if mesh_path:
        mesh = unreal.load_asset(mesh_path)
        if not isinstance(mesh, unreal.SkeletalMesh):
            raise RuntimeError(_t("run.4") + mesh_path)
    else:
        mesh, n_sel = selected_skeletal_mesh()
        if mesh is None and IMPORT_FBX:
            fbx_path = fbx_path or find_on_desktop([CHARACTER + ".fbx"])
            log(_t("run.5") % (fbx_path, IMPORT_FOLDER))
            mesh = import_fbx(fbx_path, IMPORT_FOLDER)
        if mesh is None:
            _dialog(_t("run.12"))
            raise RuntimeError(_t("run.12"))
        if n_sel > 1:
            log(_t("run.13") % (n_sel, mesh.get_name()))
    # ── 리그 데이터: RIG_DATA → JSON_PATH → 원본 FBX 폴더 → 바탕화면 ──
    if data is None:
        if not json_path:
            json_path, tried = find_rig_json(mesh)
            if not json_path:
                msg = _t("run.14") % (mesh.get_name(), "\n".join(tried) or _t("find_on_desktop.2"))
                _dialog(msg)
                raise RuntimeError(msg)
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        src_txt = json_path
    else:
        src_txt = _t("run.15")
    set_language(LANGUAGE or data.get("lang") or "ko")    # RISO 플러그인 언어(예전 JSON은 lang이 없어 한국어)
    try:
        log(_t("run.1") + unreal.SystemLibrary.get_engine_version())
    except Exception:  # noqa: BLE001
        pass
    log(_t("run.2") + src_txt)
    if data.get("schema") != "riso.unreal_rig":
        raise RuntimeError(_t("run.3") + src_txt)
    log("SkeletalMesh: " + mesh.get_path_name())
    _PERF[0] = Perf() if TIMING else None
    fk, ik, kind = plan(data)
    log(_t("run.6") % (len(fk), len(ik), len(data["controls"])))
    b = Builder(data, mesh)
    b.prog = Progress()
    try:
        target = _build(b, fk, ik, kind)
    finally:
        try:
            b.suspend_notifs(False)                             # 실패·취소해도 알림은 반드시 다시 켬
        except Exception:  # noqa: BLE001
            pass
        b.release()                                             # 컨트롤러 참조를 놓아 다음 빌드에서 지울 수 있게
        b.prog.close()
        perf = _PERF[0]
        if perf:                                                # 실패·취소해도 여기까지 잰 결과는 남김
            perf.report()
            path = perf.save(_log_dir())
            if path:
                log(_t("perf.saved") + path)
            _PERF[0] = None
    if WARNINGS:
        warn(_t("run.9") % len(WARNINGS))
    else:
        log(_t("run.10"))
    log(_t("run.11") + target)
    return target


def _log_dir():
    try:
        import unreal
        return os.path.abspath(unreal.Paths.project_log_dir())
    except Exception:  # noqa: BLE001
        return os.path.expanduser("~")


def _build(b, fk, ik, kind):
    """에셋 만들기 → 컨트롤 → 그래프(Forward·표시·Backward) → 컴파일·저장. → 에셋 경로"""
    b._progress(5.0, _t("prog.asset"))
    target = b.create_asset()
    b._perf_seg("perf.s_calib")
    b.calibrate()
    missing = sorted(set(f["bone"] for f in fk if not b.has_bone(f["bone"])))
    if missing:
        warn(_t("run.7") % (len(missing), ", ".join(missing[:8])))
    b._progress(5.0, _t("prog.ctrls"))
    b.build_controls(fk, ik, kind)
    if DIAGNOSTIC:
        b._perf_seg("perf.s_diag")
        try:
            b.diagnose(ik)
        except Exception as e:  # noqa: BLE001  진단이 실패해도 빌드는 계속
            warn(_t("run.8") % e)
    b._progress(0.0, _t("prog.graph"))
    b.suspend_notifs(True)
    b.build_graph(fk, ik)
    b._progress(5.0, _t("prog.finish"))
    b.finish()
    return target


# ── 로그·표시 문구(ko/en/ja) — 언어는 LANGUAGE 또는 JSON lang(RISO 플러그인 언어 선택)을 따름 ──
MSG = {
    'maya_point.1': {"ko": '모양 중심',
        "en": 'shape center',
        "ja": 'シェイプ中心'},
    'maya_point.2': {"ko": '행렬이 원점(CV에 얼려 넣은 컨트롤)',
        "en": 'matrix at origin (control frozen into CVs)',
        "ja": '行列が原点（CVにフリーズされたコントロール）'},
    'maya_point.3': {"ko": '행렬',
        "en": 'matrix',
        "ja": '行列'},
    'calibrate.1': {"ko": '좌표 보정에 쓸 공통 뼈가 3개보다 적습니다.',
        "en": 'Fewer than 3 common bones are available for coordinate calibration.',
        "ja": '座標補正に使える共通ボーンが3つ未満です。'},
    'plan_spaces.1': {"ko": '%s: Follow 속성이 %d개라 첫 번째(%s)만 씁니다.',
        "en": '%s: has %d Follow attributes; only the first (%s) is used.',
        "ja": '%s: Follow属性が%d個あるため、最初の（%s）のみ使用します。'},
    'plan_spaces.2': {"ko": '%d %s(언리얼에 없음)',
        "en": '%d %s (not in Unreal)',
        "ja": '%d %s（Unrealにありません）'},
    'plan_spaces.3': {"ko": '%d %s(자기 아래 컨트롤)',
        "en": '%d %s (control below itself)',
        "ja": '%d %s（自身の下位コントロール）'},
    'plan_spaces.4': {"ko": '%s.%s: 빠진 항목 — %s',
        "en": '%s.%s: skipped entries — %s',
        "ja": '%s.%s: 除外した項目 — %s'},
    'visit.1': {"ko": '%s: Follow가 서로 맞물려 순서를 정하지 못했습니다(한 프레임 늦게 따라갈 수 있음).',
        "en": '%s: Follow targets depend on each other, so the order could not be resolved (may follow one frame late).',
        "ja": '%s: Followが相互に依存しており順序を決められません（1フレーム遅れて追従する場合があります）。'},
    'graph_sections.1': {"ko": '몸통 FK (root·COG·pelvis·스파인·목·머리)',
        "en": 'Body FK (root·COG·pelvis·spine·neck·head)',
        "ja": '体幹 FK（root・COG・pelvis・スパイン・首・頭）'},
    'graph_sections.2': {"ko": '%s 손가락',
        "en": '%s fingers',
        "ja": '%s 指'},
    'graph_sections.3': {"ko": '에드본 %s',
        "en": 'Addbone %s',
        "ja": 'アドボーン %s'},
    'graph_sections.4': {"ko": '기타',
        "en": 'Other',
        "ja": 'その他'},
    'create_asset.1': {"ko": '기존 리그를 지우지 못했습니다: %s — 에디터에서 이 리그를 닫거나, 에디터를 다시 켠 뒤 실행해 주십시오.',
        "en": 'Could not delete the existing rig: %s — close this rig in the editor, or restart the editor and run again.',
        "ja": '既存のリグを削除できませんでした: %s — エディタでこのリグを閉じるか、エディタを再起動してから実行してください。'},
    'create_asset.2': {"ko": 'Control Rig 에셋을 만들지 못했습니다.',
        "en": 'Could not create the Control Rig asset.',
        "ja": 'Control Rigアセットを作成できませんでした。'},
    'create_asset.3': {"ko": 'Control Rig 에셋을 만들었습니다: ',
        "en": 'Created the Control Rig asset: ',
        "ja": 'Control Rigアセットを作成しました: '},
    'graph_controller.1': {"ko": '그래프 컨트롤러: ',
        "en": 'Graph controller: ',
        "ja": 'グラフコントローラー: '},
    'graph_controller.2': {"ko": '그래프 컨트롤러: get_all_models → ',
        "en": 'Graph controller: get_all_models → ',
        "ja": 'グラフコントローラー: get_all_models → '},
    'graph_controller.3': {"ko": '그래프 컨트롤러 시도 실패 — ',
        "en": 'Graph controller attempt failed — ',
        "ja": 'グラフコントローラーの取得に失敗 — '},
    'graph_controller.4': {"ko": "그래프 컨트롤러를 가져오지 못했습니다. 위의 '시도 실패' 로그를 보내 주십시오.",
        "en": "Could not get the graph controller. Please send the 'attempt failed' log lines above.",
        "ja": 'グラフコントローラーを取得できませんでした。上の「取得に失敗」ログを送ってください。'},
    'calibrate.2': {"ko": '좌표 보정: 공통 뼈 %d개, 배율 %.4f, 평균 오차 %.3f cm',
        "en": 'Coordinate calibration: %d common bones, scale %.4f, mean error %.3f cm',
        "ja": '座標補正: 共通ボーン%d個、倍率 %.4f、平均誤差 %.3f cm'},
    'calibrate.3': {"ko": '좌표 보정 오차가 큽니다. FBX와 JSON이 같은 씬에서 나온 것인지 확인해 주십시오.',
        "en": 'Coordinate calibration error is large. Check that the mesh and the JSON come from the same scene.',
        "ja": '座標補正の誤差が大きいです。メッシュとJSONが同じシーンから出力されたか確認してください。'},
    'ik_setup.1': {"ko": '굽은 방향',
        "en": 'bend direction',
        "ja": '曲がり方向'},
    'ik_setup.2': {"ko": 'Maya PV 방향',
        "en": 'Maya PV direction',
        "ja": 'Maya PV方向'},
    'ik_setup.6': {"ko": '굽은 방향(Maya PV 자리 그대로 — 이미 굽는 면 위)',
        "en": 'bend direction (Maya PV position kept — already on the bend plane)',
        "ja": '曲がり方向（Maya PVの位置をそのまま — すでに曲げ面の上）'},
    'ik_setup.3': {"ko": '끝 뼈의 자식 방향(대체)',
        "en": 'end bone child direction (fallback)',
        "ja": '末端ボーンの子方向（代替）'},
    'ik_setup.4': {"ko": '%s: 팔다리가 펴져 있고 Maya PV 위치도 없어(%s) PV 방향을 추정합니다. Maya에서 JSON을 다시 내보내 주십시오.',
        "en": '%s: the limb is straight and there is no Maya PV position (%s), so the PV direction is estimated. Please re-export the JSON from Maya.',
        "ja": '%s: 手足がまっすぐでMaya PV位置もないため（%s）、PV方向を推定します。MayaでJSONを再出力してください。'},
    'ik_setup.5': {"ko": '%s: Maya PV가 굽은 방향의 반대쪽에 있습니다. 굽은 방향을 따릅니다.',
        "en": '%s: the Maya PV is on the opposite side of the bend. The bend direction is used.',
        "ja": '%s: Maya PVが曲がり方向の反対側にあります。曲がり方向に従います。'},
    'diagnose.1': {"ko": '진단 | ',
        "en": 'Diagnostics | ',
        "ja": '診断 | '},
    'diagnose.2': {"ko": '===== IK 팔다리 =====',
        "en": '===== IK limbs =====',
        "ja": '===== IK 手足 ====='},
    'diagnose.3': {"ko": '[%s] 뼈 %s → %s → %s, 길이 %.1f cm, 굽음 %.1f%%, 기준=%s',
        "en": '[%s] bones %s → %s → %s, length %.1f cm, bend %.1f%%, basis=%s',
        "ja": '[%s] ボーン %s → %s → %s、長さ %.1f cm、曲がり %.1f%%、基準=%s'},
    'diagnose.4': {"ko": '  primary(로컬)=%s  secondary(로컬)=%s',
        "en": '  primary(local)=%s  secondary(local)=%s',
        "ja": '  primary(ローカル)=%s  secondary(ローカル)=%s'},
    'diagnose.5': {"ko": '  Maya PV=%s, 놓은 PV=%s, 거리 %.1f cm, 방향 차이 %.1f°',
        "en": '  Maya PV=%s, placed PV=%s, distance %.1f cm, direction difference %.1f°',
        "ja": '  Maya PV=%s、配置PV=%s、距離 %.1f cm、方向差 %.1f°'},
    'diagnose.6': {"ko": '  Maya PV 위치 없음, 놓은 PV=%s',
        "en": '  no Maya PV position, placed PV=%s',
        "ja": '  Maya PV位置なし、配置PV=%s'},
    'bounds_ext.1': {"ko": '크기를 읽을 함수가 없습니다(%s)',
        "en": 'No function to read the size (%s)',
        "ja": 'サイズを読む関数がありません（%s）'},
    'measure.1': {"ko": '모양 %-14s 크기=(%.2f, %.2f, %.2f) 얇은 축=%s → 반지름 %.2f (%s%s)',
        "en": 'Shape %-14s size=(%.2f, %.2f, %.2f) thin axis=%s → radius %.2f (%s%s)',
        "ja": 'シェイプ %-14s サイズ=(%.2f, %.2f, %.2f) 薄い軸=%s → 半径 %.2f（%s%s）'},
    'mesh_of.1': {"ko": '%s: 값=%s %s, 속성=%s',
        "en": '%s: value=%s %s, properties=%s',
        "ja": '%s: 値=%s %s、プロパティ=%s'},
    'shape_library_info.1': {"ko": 'shape_libraries 읽기 실패: %s',
        "en": 'Failed to read shape_libraries: %s',
        "ja": 'shape_librariesの読み込みに失敗: %s'},
    'shape_library_info.2': {"ko": '모양 라이브러리 %s: 정의 %d개',
        "en": 'Shape library %s: %d definitions',
        "ja": 'シェイプライブラリ %s: 定義%d個'},
    'shape_library_info.3': {"ko": '모양 라이브러리 %s 의 shapes 읽기 실패: %s',
        "en": 'Failed to read shapes of shape library %s: %s',
        "ja": 'シェイプライブラリ %s のshapes読み込みに失敗: %s'},
    'shape_library_info.4': {"ko": '정의 이름 읽기 실패: %s / 속성=%s',
        "en": 'Failed to read definition name: %s / properties=%s',
        "ja": '定義名の読み込みに失敗: %s / プロパティ=%s'},
    'shape_library_info.5': {"ko": '정의 %s: 메시를 못 찾음 — %s / 정의 속성=%s',
        "en": 'Definition %s: mesh not found — %s / definition properties=%s',
        "ja": '定義 %s: メッシュが見つかりません — %s / 定義プロパティ=%s'},
    'shape_library_info.6': {"ko": '정의 %s: 크기 측정 실패 — %s',
        "en": 'Definition %s: size measurement failed — %s',
        "ja": '定義 %s: サイズ計測に失敗 — %s'},
    'shape_library_info.7': {"ko": '/ControlRig/Controls 목록 읽기 실패: %s',
        "en": 'Failed to list /ControlRig/Controls: %s',
        "ja": '/ControlRig/Controls の一覧取得に失敗: %s'},
    'shape_library_info.8': {"ko": ', 이름으로 찾음',
        "en": ', found by name',
        "ja": '、名前で検索'},
    'shape_library_info.9': {"ko": '모양 %s 측정 실패(%s): %s',
        "en": 'Failed to measure shape %s (%s): %s',
        "ja": 'シェイプ %s の計測に失敗（%s）: %s'},
    'shape_library_info.10': {"ko": '/ControlRig/Controls 에셋 %d개: %s',
        "en": '/ControlRig/Controls assets %d: %s',
        "ja": '/ControlRig/Controls アセット%d個: %s'},
    'shape_library_info.11': {"ko": '모양 %s 의 메시를 찾지 못해 가정값(반지름 %.1f, 수직축 %s)을 씁니다.',
        "en": 'Could not find the mesh for shape %s; using assumed values (radius %.1f, normal axis %s).',
        "ja": 'シェイプ %s のメッシュが見つからないため仮定値（半径 %.1f、法線軸 %s）を使います。'},
    'shape_library_info.12': {"ko": '모양 진단 | ',
        "en": 'Shape diagnostics | ',
        "ja": 'シェイプ診断 | '},
    'set_shape_axis.1': {"ko": '%s 의 Maya 모양 면 정보가 없어 모양을 돌리지 않습니다. Maya에서 JSON을 다시 내보내 주십시오.',
        "en": '%s has no Maya shape plane data, so the shape is not rotated. Please re-export the JSON from Maya.',
        "ja": '%s にMayaシェイプの面情報がないため、シェイプを回転しません。MayaでJSONを再出力してください。'},
    'fk_circle.1': {"ko": 'FK 원 %d개는 Maya 커브 면 방향을 따랐습니다(뼈 자식 평균 축과 다름 — 에드본 자식 등): %s',
        "en": '%d FK circles follow the Maya curve plane (differs from the bone child-average axis — e.g. addbone children): %s',
        "ja": 'FK円%d個はMayaカーブ面の向きに合わせました（ボーン子平均の軸と異なる — アドボーンの子など）: %s'},
    'set_shape_axis.2': {"ko": '%s 모양 면: Maya 수직축(뼈 로컬) %s → 뼈 축 %s (차이 %.1f°)',
        "en": '%s shape plane: Maya normal (bone local) %s → bone axis %s (difference %.1f°)',
        "ja": '%s シェイプ面: Maya法線（ボーンローカル）%s → ボーン軸 %s（差 %.1f°）'},
    'set_shape_axis.3': {"ko": '%s 의 Maya 모양 면이 뼈 축과 %.0f° 어긋납니다. 가장 가까운 축으로 맞췄습니다.',
        "en": '%s: the Maya shape plane is %.0f° off the bone axes. Snapped to the nearest axis.',
        "ja": '%s のMayaシェイプ面がボーン軸と%.0f°ずれています。最も近い軸に合わせました。'},
    'maya_box_shape.1': {"ko": '%s 모양: Maya 박스 그대로 — 변 %.1f × %.1f × %.1f cm, 중심이 피벗에서 (%.1f, %.1f, %.1f) cm',
        "en": '%s shape: Maya box as is — sides %.1f × %.1f × %.1f cm, center (%.1f, %.1f, %.1f) cm from the pivot',
        "ja": '%s シェイプ: Mayaボックスそのまま — 辺 %.1f × %.1f × %.1f cm、中心はピボットから (%.1f, %.1f, %.1f) cm'},
    'maya_cv_box.1': {"ko": '%s 모양: Maya 커브 크기 — 변 %.1f × %.1f × %.1f cm (%s 축 기준)',
        "en": '%s shape: Maya curve size — sides %.1f × %.1f × %.1f cm (%s axes)',
        "ja": '%s シェイプ: Mayaカーブのサイズ — 辺 %.1f × %.1f × %.1f cm（%s 軸基準）'},
    'maya_cv_box.2': {"ko": '컨트롤',
        "en": 'control',
        "ja": 'コントロール'},
    'maya_cv_box.3': {"ko": '월드',
        "en": 'world',
        "ja": 'ワールド'},
    'maya_cv_box.4': {"ko": 'Maya 컨트롤',
        "en": 'Maya control',
        "ja": 'Mayaコントロール'},
    'grow_shape.1': {"ko": '%s 모양 크기: Maya 그대로(가장 긴 변 %.1f cm ≥ 위 뼈 %.1f cm × %.2f)',
        "en": '%s shape size: Maya as is (longest side %.1f cm ≥ upper bone %.1f cm × %.2f)',
        "ja": '%s シェイプサイズ: Mayaのまま（最長辺 %.1f cm ≥ 上ボーン %.1f cm × %.2f）'},
    'grow_shape.2': {"ko": '%s 모양 크기: Maya %.1f cm → %.1f cm로 키움(위 뼈 %.1f cm × %.2f, 메쉬에 묻히지 않게)',
        "en": '%s shape size: enlarged from Maya %.1f cm to %.1f cm (upper bone %.1f cm × %.2f, so it is not hidden in the mesh)',
        "ja": '%s シェイプサイズ: Maya %.1f cm → %.1f cm に拡大（上ボーン %.1f cm × %.2f、メッシュに埋もれないように）'},
    'add_transform_control.1': {"ko": '%s 를 이동 전용(Position)으로 만들지 못해 일반 컨트롤로 만듭니다(%s). 회전·스케일은 쓰지 마세요.',
        "en": 'Could not make %s translate-only (Position), so it is a regular control (%s). Do not use rotate/scale.',
        "ja": '%s を移動専用（Position）にできなかったため通常のコントロールにします（%s）。回転・スケールは使わないでください。'},
    'add_transform_control.2': {"ko": '%s 모양 변환을 적용하지 못했습니다(%s).',
        "en": 'Could not apply the shape transform of %s (%s).',
        "ja": '%s のシェイプ変換を適用できませんでした（%s）。'},
    'add_channel.1': {"ko": '채널 키가 비어 있습니다',
        "en": 'The channel key is empty',
        "ja": 'チャンネルキーが空です'},
    'add_channel.2': {"ko": '채널 표시 이름을 바꾸지 못해 요소 이름(%s 등)으로 둡니다(%s).',
        "en": 'Could not rename the channel display name; keeping the element name (%s etc.) (%s).',
        "ja": 'チャンネル表示名を変更できず、要素名（%s など）のままにします（%s）。'},
    'add_switch.1': {"ko": 'IKFK 채널: %s 의 %s (요소 이름 %s)',
        "en": 'IKFK channel: %s of %s (element name %s)',
        "ja": 'IKFKチャンネル: %s の %s（要素名 %s）'},
    'add_switch.2': {"ko": '%s 에 Animation Channel을 만들지 못해 float 컨트롤 %s 로 대신합니다(%s).',
        "en": 'Could not create an Animation Channel on %s; using float control %s instead (%s).',
        "ja": '%s にAnimation Channelを作成できないため、floatコントロール %s で代用します（%s）。'},
    'build_user_channels.1': {"ko": 'JSON에 사용자 속성(user_attrs)이 없습니다. Maya에서 JSON을 다시 내보내면 Stretch·Follow 등이 채널로 들어옵니다.',
        "en": 'The JSON has no user attributes (user_attrs). Re-export the JSON from Maya to bring in Stretch, Follow, etc. as channels.',
        "ja": 'JSONにユーザー属性（user_attrs）がありません。MayaでJSONを再出力するとStretch・Follow等がチャンネルとして入ります。'},
    'build_user_channels.2': {"ko": '사용자 속성 채널 %d개를 만들었습니다(JSON %d개 중, IKFK 제외 · %s).',
        "en": 'Created %d user attribute channels (of %d in the JSON, excluding IKFK · %s).',
        "ja": 'ユーザー属性チャンネルを%d個作成しました（JSON %d個中、IKFK除く・%s）。'},
    'build_user_channels.3': {"ko": '없음',
        "en": 'none',
        "ja": 'なし'},
    'build_user_channels.4': {"ko": '어트리뷰트 안내: ',
        "en": 'Attribute note: ',
        "ja": 'アトリビュートの案内: '},
    'build_user_channels.5': {"ko": '언리얼에서 지원하지 않는 채널 %d개는 만들지 않았습니다.',
        "en": 'Did not create %d channels that Unreal does not support.',
        "ja": 'Unrealで未対応のチャンネル%d個は作成しませんでした。'},
    'build_user_channels.6': {"ko": 'Lock 안내: Lock_knee·Lock_elbow는 뼈 위치로 흉내 낸 기능이라 DCC 환경에서의 동작과 다를 수 있습니다(채널 표시 이름에도 표시).',
        "en": 'Lock note: Lock_knee and Lock_elbow are emulated with bone positions, so they may behave differently than in the DCC (also marked in the channel display names).',
        "ja": 'Lockの案内: Lock_knee・Lock_elbowはボーン位置で再現した機能のため、DCC環境での動作と異なる場合があります（チャンネル表示名にも表示）。'},
    'build_user_channels.7': {"ko": 'enum(정수 채널, 표시 이름에 항목 표시) %s ← %s',
        "en": 'enum (integer channel, items shown in the display name) %s ← %s',
        "ja": 'enum（整数チャンネル、表示名に項目を表示）%s ← %s'},
    'build_user_channels.8': {"ko": '채널을 만들지 못한 속성 %d개: %s',
        "en": 'Could not create channels for %d attributes: %s',
        "ja": 'チャンネルを作成できなかった属性%d個: %s'},
    'apply_channel_init.1': {"ko": '채널 처음 값을 다시 읽지 못했습니다(%s). 에디터에서 확인해 주십시오.',
        "en": 'Could not read back the channel initial values (%s). Please check in the editor.',
        "ja": 'チャンネル初期値を再取得できませんでした（%s）。エディタで確認してください。'},
    'apply_channel_init.2': {"ko": '%s.%s = %.3f (넣은 값 %.3f)',
        "en": '%s.%s = %.3f (set %.3f)',
        "ja": '%s.%s = %.3f（設定値 %.3f）'},
    'apply_channel_init.3': {"ko": 'IKFK 처음값: %s = %.1f',
        "en": 'IKFK initial value: %s = %.1f',
        "ja": 'IKFK初期値: %s = %.1f'},
    'apply_channel_init.4': {"ko": '사용자 속성 채널 처음 값 확인: %d개 일치',
        "en": 'User attribute channel initial values checked: %d match',
        "ja": 'ユーザー属性チャンネル初期値の確認: %d個一致'},
    'apply_channel_init.5': {"ko": '채널 처음 값이 맞지 않는 항목 %d개: %s',
        "en": '%d channels have mismatched initial values: %s',
        "ja": '初期値が一致しないチャンネル%d個: %s'},
    'plan_space_switch.1': {"ko": '%s.%s 정수 채널이 없어 Follow를 만들지 않습니다.',
        "en": '%s.%s has no integer channel, so Follow is not created.',
        "ja": '%s.%s の整数チャンネルがないため、Followを作成しません。'},
    'plan_space_switch.2': {"ko": 'Follow 채널 표시 이름 끝에 베이크 기준을 붙였습니다(%d개, 예: %s).',
        "en": 'Appended the bake basis to Follow channel display names (%d, e.g. %s).',
        "ja": 'Followチャンネル表示名の末尾にベイク基準を付けました（%d個、例: %s）。'},
    'plan_space_switch.3': {"ko": 'Follow 채널 표시 이름을 바꾸지 못했습니다(시퀀서에서 베이크 기준 표시가 안 보임): %s',
        "en": 'Could not rename Follow channel display names (the bake basis will not show in Sequencer): %s',
        "ja": 'Followチャンネル表示名を変更できませんでした（シーケンサーにベイク基準が表示されません）: %s'},
    'plan_space_switch.4': {"ko": 'JSON에 Follow 연결(follow)이 없습니다. Maya에서 JSON을 다시 내보내면 Follow 공간 전환이 들어옵니다.',
        "en": 'The JSON has no Follow connections (follow). Re-export the JSON from Maya to bring in Follow space switching.',
        "ja": 'JSONにFollow接続（follow）がありません。MayaでJSONを再出力するとFollowの空間切り替えが入ります。'},
    'plan_space_switch.5': {"ko": 'Follow: %s ← %s / 베이크 기준 %d %s',
        "en": 'Follow: %s ← %s / bake basis %d %s',
        "ja": 'Follow: %s ← %s / ベイク基準 %d %s'},
    'plan_space_switch.6': {"ko": "Follow 안내: 컨트롤 릭에 베이크하면 Backward가 애니메이션을 '베이크 기준' 공간(head는 Neck, Eye_all은 Head, 나머지는 root)으로 받습니다. Follow가 기준과 같으면 원본 그대로이고, 다른 번호로 바꾸면 그 공간을 실제로 따라갑니다(그 순간 튈 수 있음). ",
        "en": "Follow note: when baked to the Control Rig, Backward receives the animation in the 'bake basis' space (head: Neck, Eye_all: Head, others: root). If Follow equals the basis the result matches the source; switching to another index actually follows that space (it may pop at that moment). ",
        "ja": 'Followの案内: コントロールリグにベイクすると、Backwardはアニメーションを「ベイク基準」の空間（headはNeck、Eye_allはHead、その他はroot）で受け取ります。Followが基準と同じなら元のままで、別の番号に変えるとその空間に実際に追従します（切り替えた瞬間に飛ぶ場合があります）。'},
    'space_base.1': {"ko": '%s.%s 처음값 %s 이 후보에 없어 베이크 기준을 %d 로 둡니다.',
        "en": '%s.%s initial value %s is not a candidate, so the bake basis is set to %d.',
        "ja": '%s.%s の初期値 %s が候補にないため、ベイク基準を %d にします。'},
    'space_base.2': {"ko": '%s.%s 처음값이 %d %s 입니다(기본은 %d %s). 베이크 기준도 %s 가 됩니다. %s 기준을 원하시면 Maya에서 기본값으로 둔 뒤 JSON을 다시 내보내 주십시오.',
        "en": '%s.%s initial value is %d %s (default %d %s). The bake basis will also be %s. If you want %s as the basis, set the default in Maya and re-export the JSON.',
        "ja": '%s.%s の初期値が %d %s です（既定は %d %s）。ベイク基準も %s になります。%s 基準にしたい場合は、Mayaで既定値に戻してからJSONを再出力してください。'},
    'build_controls.1': {"ko": 'Set 축을 끝 뼈에 맞춤: %s',
        "en": 'Set axes matched to the end bone: %s',
        "ja": 'Setの軸を末端ボーンに合わせました: %s'},
    'build_controls.2': {"ko": '%s 모양: 박스, 높이(로컬 %s축) × %.2f',
        "en": '%s shape: box, height (local %s axis) × %.2f',
        "ja": '%s シェイプ: ボックス、高さ（ローカル%s軸）× %.2f'},
    'build_controls.3': {"ko": '%s 위치 = Maya 피벗 (%.1f, %.1f, %.1f) — 끝 뼈보다 %.1f cm 아래. Foot_Scale·회전은 이 점 기준입니다.',
        "en": '%s position = Maya pivot (%.1f, %.1f, %.1f) — %.1f cm below the end bone. Foot_Scale and rotation use this point.',
        "ja": '%s 位置 = Mayaピボット (%.1f, %.1f, %.1f) — 末端ボーンより %.1f cm 下。Foot_Scale・回転はこの点が基準です。'},
    'build_controls.4': {"ko": '%s: %s 오프셋(이동 · 비틀기는 %s 회전만 씀) · 계층 부모 %s — 위치는 IK가 푼 %s 따라갑니다',
        "en": '%s: %s offset (translate · twist uses only %s rotation) · hierarchy parent %s — position follows the %s solved by IK',
        "ja": '%s: %s オフセット（移動・ひねりは%s回転のみ使用）・階層の親 %s — 位置はIKが解いた%sに追従します'},
    'build_controls.5': {"ko": '팔꿈치',
        "en": 'elbow',
        "ja": '肘'},
    'build_controls.6': {"ko": '무릎',
        "en": 'knee',
        "ja": '膝'},
    'build_controls.7': {"ko": '아래 뼈 축',
        "en": 'lower bone axis',
        "ja": '下ボーン軸'},
    'build_controls.8': {"ko": '위쪽 축',
        "en": 'upper axis',
        "ja": '上側の軸'},
    'build_controls.9': {"ko": '없음',
        "en": 'none',
        "ja": 'なし'},
    'build_controls.10': {"ko": '팔꿈치를',
        "en": 'elbow',
        "ja": '肘'},
    'build_controls.11': {"ko": '무릎을',
        "en": 'knee',
        "ja": '膝'},
    'build_controls.12': {"ko": '%s: 이동 전용 · 부모 %s%s',
        "en": '%s: translate-only · parent %s%s',
        "ja": '%s: 移動専用・親 %s%s'},
    'build_controls.13': {"ko": '없음',
        "en": 'none',
        "ja": 'なし'},
    'build_controls.14': {"ko": ' (JSON에 공간 부모가 없어 같은 팔·다리 FK의 부모를 씀 — JSON을 다시 내보내세요)',
        "en": ' (the JSON has no space parent, so the parent of the same limb FK is used — please re-export the JSON)',
        "ja": '（JSONに空間の親がないため同じ手足FKの親を使用 — JSONを再出力してください）'},
    'build_controls.15': {"ko": '컨트롤을 만들지 못했습니다: %s (%s)',
        "en": 'Could not create control: %s (%s)',
        "ja": 'コントロールを作成できませんでした: %s（%s）'},
    'build_controls.16': {"ko": '위치 정보가 없어 원점에 둔 컨트롤 %d개: %s — Maya에서 JSON을 다시 내보내면 모양 중심으로 놓입니다.',
        "en": '%d controls were placed at the origin because they have no position: %s — re-export the JSON from Maya to place them at the shape center.',
        "ja": '位置情報がなく原点に置いたコントロール%d個: %s — MayaでJSONを再出力するとシェイプ中心に配置されます。'},
    'build_controls.17': {"ko": '%s 스위치 값 범위가 fk=0·ik=1이 아닙니다. v0에서는 그대로 가중치로 씁니다.',
        "en": '%s switch range is not fk=0·ik=1. In v0 it is used as a weight as is.',
        "ja": '%s スイッチの値範囲が fk=0・ik=1 ではありません。v0ではそのまま重みとして使います。'},
    'build_controls.18': {"ko": '컨트롤 %d개를 만들었습니다(컨트롤 계층만 사용, 최상위 %d개: %s / 모양 방향 맞춤 %d개 / IK를 따라가는 사슬 시작 %d개).',
        "en": 'Created %d controls (control hierarchy only, %d top-level: %s / %d shape orientations matched / %d chain starts following IK).',
        "ja": 'コントロールを%d個作成しました（コントロール階層のみ使用、最上位%d個: %s / シェイプ向き合わせ%d個 / IKに追従するチェーン開始%d個）。'},
    'node_path.1': {"ko": '노드를 만들지 못했습니다: ',
        "en": 'Could not create node: ',
        "ja": 'ノードを作成できませんでした: '},
    'lay_end.1': {"ko": '일부 노드 위치를 옮기지 못했습니다(%d개). 그래프 동작에는 영향이 없습니다.',
        "en": 'Could not move some nodes (%d). This does not affect how the graph works.',
        "ja": '一部のノード位置を移動できませんでした（%d個）。グラフの動作には影響しません。'},
    'link.1': {"ko": '연결 실패: %s → %s (%s)',
        "en": 'Link failed: %s → %s (%s)',
        "ja": '接続失敗: %s → %s（%s）'},
    'link.2': {"ko": '연결 실패: %s → %s',
        "en": 'Link failed: %s → %s',
        "ja": '接続失敗: %s → %s'},
    'comment.1': {"ko": "Comment '%s' 를 만들지 못했습니다(%s). 그래프 동작에는 영향이 없습니다.",
        "en": "Could not create comment '%s' (%s). This does not affect how the graph works.",
        "ja": "コメント '%s' を作成できませんでした（%s）。グラフの動作には影響しません。"},
    'find_event.1': {"ko": '%s 노드가 없어 새로 만듭니다.',
        "en": 'There is no %s node; creating one.',
        "ja": '%s ノードがないため新規作成します。'},
    'build_graph.1': {"ko": 'RISO | 전체 스케일 · Follow(공간 전환) — 레이어드 미지원, 컨트롤 릭에 베이크해서 사용',
        "en": 'RISO | Global scale · Follow (space switching) — layered not supported, bake to the Control Rig',
        "ja": 'RISO | 全体スケール・Follow（空間切り替え）— レイヤード非対応、コントロールリグにベイクして使用'},
    'build_graph.2': {"ko": '그래프: 구역 %d개 / FK %d · IK %d · IK 시작 %d · 무릎 %d · 스트레치 %d · FK 롤 %d · SDK %d · 따라가기 %d · 스케일 %d(컨트롤 %d) · Follow %d',
        "en": 'Graph: %d sections / FK %d · IK %d · IK root %d · knee %d · stretch %d · FK roll %d · SDK %d · follow %d · scale %d (controls %d) · Follow %d',
        "ja": 'グラフ: 区画%d個 / FK %d・IK %d・IK開始 %d・膝 %d・ストレッチ %d・FKロール %d・SDK %d・追従 %d・スケール %d（コントロール %d）・Follow %d'},
    'build_graph.3': {"ko": 'SDK: 언리얼에 없는 입력이라 건너뛴 항목 %d개(따라가기 컨스트레인트 등 — 따라가기가 대신 처리합니다). 예: %s',
        "en": 'SDK: skipped %d entries whose inputs do not exist in Unreal (follow constraints etc. — handled by follow instead). e.g. %s',
        "ja": 'SDK: Unrealにない入力のため除外した項目%d個（追従コンストレイント等 — 追従が代わりに処理します）。例: %s'},
    'build_graph.4': {"ko": '손가락',
        "en": 'Finger',
        "ja": '指'},
    'build_graph.5': {"ko": '에드본',
        "en": 'Addbone',
        "ja": 'アドボーン'},
    'build_graph.6': {"ko": '%s SDK(%s): 컨트롤 %d개 — Set 컨트롤 채널 식 → 마디 오프셋 회전(Maya SDK 순서·회전 순서 그대로). 예: %s',
        "en": '%s SDK(%s): %d controls — Set control channel expressions → joint offset rotation (Maya SDK order · rotate order as is). e.g. %s',
        "ja": '%s SDK(%s): コントロール%d個 — Setコントロールのチャンネル式 → 関節オフセット回転（MayaのSDK順・回転順そのまま）。例: %s'},
    'build_graph.7': {"ko": '%s SDK(%s): 컨트롤 %d개 중 %d개만 만들었습니다(나머지는 컨트롤이 없거나 입력 채널이 없음).',
        "en": '%s SDK(%s): of %d controls, only %d were created (the rest have no control or no input channel).',
        "ja": '%s SDK(%s): コントロール%d個中%d個のみ作成しました（残りはコントロールまたは入力チャンネルがありません）。'},
    'vis_read.1': {"ko": '채널 없음: ',
        "en": 'No channel: ',
        "ja": 'チャンネルなし: '},
    'vis_cond.1': {"ko": '해석하지 못한 연결: ',
        "en": 'Unresolved connection: ',
        "ja": '解析できない接続: '},
    'build_visibility.1': {"ko": 'JSON에 표시 조건(vis_drivers)이 없습니다. Maya에서 JSON을 다시 내보내면 IKFK에 따라 컨트롤이 켜지고 꺼집니다.',
        "en": 'The JSON has no visibility conditions (vis_drivers). Re-export the JSON from Maya so controls turn on/off with IKFK.',
        "ja": 'JSONに表示条件（vis_drivers）がありません。MayaでJSONを再出力するとIKFKに応じてコントロールが表示・非表示になります。'},
    'build_visibility.2': {"ko": 'SetControlVisibility 노드를 만들지 못해 표시 연동을 건너뜁니다(%s).',
        "en": 'Could not create a SetControlVisibility node; skipping visibility (%s).',
        "ja": 'SetControlVisibilityノードを作成できないため、表示連動をスキップします（%s）。'},
    'build_visibility.3': {"ko": 'RISO | 표시·숨김 (IKFK · Ball · Toe · Finger …)',
        "en": 'RISO | Visibility (IKFK · Ball · Toe · Finger …)',
        "ja": 'RISO | 表示・非表示（IKFK・Ball・Toe・Finger …）'},
    'build_visibility.4': {"ko": 'RISO | 표시·숨김 (IKFK · Ball · Toe · Finger …)',
        "en": 'RISO | Visibility (IKFK · Ball · Toe · Finger …)',
        "ja": 'RISO | 表示・非表示（IKFK・Ball・Toe・Finger …）'},
    'build_visibility.5': {"ko": '표시·숨김: 컨트롤 %d개 / 조건 %d개 / 채널 읽기 %d개',
        "en": 'Visibility: %d controls / %d conditions / %d channel reads',
        "ja": '表示・非表示: コントロール%d個 / 条件%d個 / チャンネル読み取り%d個'},
    'build_visibility.6': {"ko": '표시 조건을 옮기지 못한 컨트롤 %d개(항상 보임): %s',
        "en": '%d controls whose visibility conditions could not be transferred (always visible): %s',
        "ja": '表示条件を移せなかったコントロール%d個（常に表示）: %s'},
    'build_backward.1': {"ko": 'Backward Solve 노드를 만들지 못해 건너뜁니다(%s).',
        "en": 'Could not create a Backward Solve node; skipping (%s).',
        "ja": 'Backward Solveノードを作成できないためスキップします（%s）。'},
    'build_backward.2': {"ko": 'RISO 역방향 | ',
        "en": 'RISO backward | ',
        "ja": 'RISO 逆方向 | '},
    'build_backward.3': {"ko": 'RISO 역방향 | Follow(뼈 없는 컨트롤)',
        "en": 'RISO backward | Follow (controls without bones)',
        "ja": 'RISO 逆方向 | Follow（ボーンのないコントロール）'},
    'build_backward.4': {"ko": 'Backward Solve: FK %d · IK %d · 따라가기 %d · Follow %d',
        "en": 'Backward Solve: FK %d · IK %d · follow %d · Follow %d',
        "ja": 'Backward Solve: FK %d・IK %d・追従 %d・Follow %d'},
    'bop_body.1': {"ko": 'Backward 몸통: %s 가 %s 뼈 움직임을 받습니다(%s 는 거의 0).',
        "en": 'Backward body: %s receives the %s bone motion (%s stays near 0).',
        "ja": 'Backward 体幹: %s が %s ボーンの動きを受けます（%s はほぼ0）。'},
    'bop_body.2': {"ko": 'COG 또는 pelvis 뼈를 찾지 못해 Backward에서 COG를 채우지 않습니다. 몸 이동이 pelvis 컨트롤로 갑니다.',
        "en": 'Could not find COG or the pelvis bone, so Backward does not fill COG. Body motion goes to the pelvis control.',
        "ja": 'COGまたはpelvisボーンが見つからないため、BackwardでCOGを埋めません。体の移動はpelvisコントロールに入ります。'},
    'bop_body.3': {"ko": 'Backward 몸통(root_sub·COG) 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create Backward body (root_sub·COG) nodes (%s).',
        "ja": 'Backward 体幹（root_sub・COG）ノードを作成できませんでした（%s）。'},
    'set_ctrl_global.1': {"ko": '%s Backward 스케일 오프셋을 만들지 못했습니다(%s). 스케일이 1이 아니면 베이크 값이 어긋날 수 있습니다.',
        "en": 'Could not create the Backward scale offset for %s (%s). If the scale is not 1, baked values may be off.',
        "ja": '%s のBackwardスケールオフセットを作成できませんでした（%s）。スケールが1でない場合、ベイク値がずれることがあります。'},
    'bop_ik.1': {"ko": '%s Backward Solve IK 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create Backward Solve IK nodes for %s (%s).',
        "ja": '%s のBackward Solve IKノードを作成できませんでした（%s）。'},
    'op_hip.1': {"ko": '%s IK 시작: %s 위치 = Lerp(FK, %s, IKFK)',
        "en": '%s IK root: %s position = Lerp(FK, %s, IKFK)',
        "ja": '%s IK開始: %s 位置 = Lerp(FK, %s, IKFK)'},
    'op_hip.2': {"ko": '%s IK 시작 컨트롤 노드를 만들지 못했습니다(%s). %s 는 움직여도 고관절이 따라오지 않습니다.',
        "en": 'Could not create the %s IK root control nodes (%s). Moving %s will not move the hip.',
        "ja": '%s IK開始コントロールのノードを作成できませんでした（%s）。%s を動かしても股関節が追従しません。'},
    'op_leg_fk_roll.1': {"ko": '%s FK Auto_Rotate: %s.Auto_Rotate 채널이 없어 만들지 않았습니다.',
        "en": '%s FK Auto_Rotate: not created because %s.Auto_Rotate channel is missing.',
        "ja": '%s FK Auto_Rotate: %s.Auto_Rotate チャンネルがないため作成しませんでした。'},
    'op_leg_fk_roll.2': {"ko": '%s FK Auto_Rotate: 롤을 나눠 받을 뼈가 없어 만들지 않았습니다.',
        "en": '%s FK Auto_Rotate: not created because there are no bones to share the roll.',
        "ja": '%s FK Auto_Rotate: ロールを分配するボーンがないため作成しませんでした。'},
    'op_leg_fk_roll.3': {"ko": '%s 아래에 자식 뼈가 없어 발 주축을 정하지 못했습니다',
        "en": '%s has no child bone, so the foot main axis cannot be determined',
        "ja": '%s の下に子ボーンがないため、足の主軸を決められません'},
    'op_leg_fk_roll.4': {"ko": '%s FK Auto_Rotate: %s 로컬 회전의 %s%s축(→%s, 정렬 %.2f) 롤 × Auto_Rotate × (1 − IKFK)%s → %s',
        "en": '%s FK Auto_Rotate: %s local rotation %s%s-axis (→%s, alignment %.2f) roll × Auto_Rotate × (1 − IKFK)%s → %s',
        "ja": '%s FK Auto_Rotate: %s ローカル回転の%s%s軸（→%s、整列 %.2f）ロール × Auto_Rotate × (1 − IKFK)%s → %s'},
    'op_leg_fk_roll.5': {"ko": ' · 비율은 Maya 기본값(JSON에 없음)',
        "en": ' · ratios are Maya defaults (not in the JSON)',
        "ja": '・比率はMayaの既定値（JSONにありません）'},
    'op_leg_fk_roll.6': {"ko": '%s FK Auto_Rotate: 발→%s 방향이 %s의 축과 잘 맞지 않습니다(정렬 %.2f). 롤이 Maya와 조금 다를 수 있습니다.',
        "en": '%s FK Auto_Rotate: the foot→%s direction does not align well with the axes of %s (alignment %.2f). The roll may differ slightly from Maya.',
        "ja": '%s FK Auto_Rotate: 足→%s 方向が %s の軸とよく合いません（整列 %.2f）。ロールがMayaと少し異なる場合があります。'},
    'op_leg_fk_roll.7': {"ko": '%s FK Auto_Rotate 노드를 만들지 못했습니다(%s). 발 롤이 비틀림 뼈로 나눠지지 않습니다.',
        "en": 'Could not create %s FK Auto_Rotate nodes (%s). The foot roll is not distributed to the twist bones.',
        "ja": '%s FK Auto_Rotate ノードを作成できませんでした（%s）。足のロールがツイストボーンに分配されません。'},
    'op_knee.1': {"ko": '%s 팔꿈치: %s 오프셋 → 위팔 조준 · 아래팔 위치·조준·비틀기(%s%s축) · 길이만큼 주축 스케일(%s·%s, 아래팔은 위팔 스케일로 나눔) · 구간 굵기(팔꿈치 기준 Squash%s) · 손 스케일 보정 · 함께 따라가는 자식 뼈 %d개%s · 비틀림 뼈 스케일(구간 비율·Squash) %d개 (IKFK만큼, 손은 제자리)',
        "en": '%s elbow: %s offset → upper arm aim · forearm position·aim·twist (%s%s axis) · main-axis scale by length (%s·%s, forearm divided by upper-arm scale) · segment thickness (Squash%s at the elbow) · hand scale compensation · %d child bones following%s · %d twist bone scales (segment ratio·Squash) (by IKFK, hand stays in place)',
        "ja": '%s 肘: %s オフセット → 上腕エイム・前腕の位置・エイム・ひねり（%s%s軸）・長さ分の主軸スケール（%s・%s、前腕は上腕スケールで割る）・区間の太さ（肘基準 Squash%s）・手のスケール補正・一緒に追従する子ボーン%d個%s・ツイストボーンスケール（区間比率・Squash）%d個（IKFK分、手はその場）'},
    'op_knee.2': {"ko": '%s 무릎: %s 오프셋 → 허벅지 조준 · 종아리 위치·조준·비틀기(%s%s축) · 길이만큼 주축 스케일(%s·%s, 종아리는 허벅지 스케일로 나눔) · 구간 굵기(무릎 기준 Squash%s) · 발 스케일 보정 · 함께 따라가는 자식 뼈 %d개%s · 비틀림 뼈 스케일(구간 비율·Squash) %d개 (IKFK만큼, 발은 제자리)',
        "en": '%s knee: %s offset → thigh aim · calf position·aim·twist (%s%s axis) · main-axis scale by length (%s·%s, calf divided by thigh scale) · segment thickness (Squash%s at the knee) · foot scale compensation · %d child bones following%s · %d twist bone scales (segment ratio·Squash) (by IKFK, foot stays in place)',
        "ja": '%s 膝: %s オフセット → 太ももエイム・すねの位置・エイム・ひねり（%s%s軸）・長さ分の主軸スケール（%s・%s、すねは太ももスケールで割る）・区間の太さ（膝基準 Squash%s）・足のスケール補正・一緒に追従する子ボーン%d個%s・ツイストボーンスケール（区間比率・Squash）%d個（IKFK分、足はその場）'},
    'op_knee.3': {"ko": '%s 무릎 컨트롤 노드를 만들지 못했습니다(%s). %s 는 움직여도 무릎이 따라오지 않습니다.',
        "en": 'Could not create the %s knee control nodes (%s). Moving %s will not move the knee.',
        "ja": '%s 膝コントロールのノードを作成できませんでした（%s）。%s を動かしても膝が追従しません。'},
    'bop_knee.1': {"ko": '%s Backward 무릎 컨트롤 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create the %s Backward knee control nodes (%s).',
        "ja": '%s Backward 膝コントロールのノードを作成できませんでした（%s）。'},
    'bop_hip.1': {"ko": '%s Backward IK 시작 컨트롤 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create the %s Backward IK root control nodes (%s).',
        "ja": '%s Backward IK開始コントロールのノードを作成できませんでした（%s）。'},
    'op_ik.1': {"ko": '%s 발 회전 보정 노드를 만들지 못했습니다(%s). IK일 때 발이 월드 방향으로 돌아갑니다.',
        "en": 'Could not create the %s foot rotation correction nodes (%s). In IK the foot turns to world orientation.',
        "ja": '%s 足回転補正ノードを作成できませんでした（%s）。IK時に足がワールド方向に回ります。'},
    'op_ik.2': {"ko": '%s IK: primary=%s secondary=%s, PV 기준=%s',
        "en": '%s IK: primary=%s secondary=%s, PV basis=%s',
        "ja": '%s IK: primary=%s secondary=%s、PV基準=%s'},
    'ik_restore_mid_scale.1': {"ko": '%s IK 뒤: %s 스케일을 스트레치 값으로 되돌림(언리얼 IK가 위 뼈 스케일을 복사) · %s 위치는 그대로',
        "en": '%s after IK: restore %s scale to the stretch value (Unreal IK copies the upper bone scale) · %s position unchanged',
        "ja": '%s IK後: %s のスケールをストレッチ値に戻す（UnrealのIKが上ボーンのスケールをコピーするため）・%s の位置はそのまま'},
    'ik_restore_mid_scale.2': {"ko": '%s IK 뒤 %s 스케일 되돌리기 노드를 만들지 못했습니다(%s). Length·Volume_offset을 바꾸면 손·발 크기가 변할 수 있습니다.',
        "en": 'Could not create the %s post-IK %s scale restore nodes (%s). Changing Length/Volume_offset may change the hand/foot size.',
        "ja": '%s IK後の %s スケール復元ノードを作成できませんでした（%s）。Length・Volume_offsetを変えると手足の大きさが変わる場合があります。'},
    'auto_rotate_pv.1': {"ko": '%s Auto_Rotate: Follow가 없어 처음 자세의 IK 컨트롤을 기준으로 발 회전을 잽니다.',
        "en": '%s Auto_Rotate: no Follow, so the foot rotation is measured against the IK control in the initial pose.',
        "ja": '%s Auto_Rotate: Followがないため、初期姿勢のIKコントロールを基準に足の回転を測ります。'},
    'auto_rotate_pv.2': {"ko": '%s Auto_Rotate: 발 Yaw × Auto_Rotate%s만큼 PV를 고관절→발 축으로 돌립니다.',
        "en": '%s Auto_Rotate: rotates the PV around the hip→foot axis by foot Yaw × Auto_Rotate%s.',
        "ja": '%s Auto_Rotate: 足のYaw × Auto_Rotate%s 分、PVを股関節→足の軸で回します。'},
    'auto_rotate_pv.3': {"ko": '%s Auto_Rotate 노드를 만들지 못했습니다(%s). 무릎이 발 회전을 따라 돌지 않습니다.',
        "en": 'Could not create %s Auto_Rotate nodes (%s). The knee does not follow foot rotation.',
        "ja": '%s Auto_Rotate ノードを作成できませんでした（%s）。膝が足の回転に追従しません。'},
    'op_global_scale.1': {"ko": '전체 스케일: %s.%s → %s 오프셋(컨트롤이 있는 자리를 중심으로 커짐)',
        "en": 'Global scale: %s.%s → %s offset (scales around where the control is)',
        "ja": '全体スケール: %s.%s → %s オフセット（コントロールのある位置を中心に拡大）'},
    'op_global_scale.2': {"ko": '전체 스케일 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create global scale nodes (%s).',
        "ja": '全体スケールのノードを作成できませんでした（%s）。'},
    'op_limb_scale_ctrls.1': {"ko": '%s %s 컨트롤 스케일 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create %s %s control scale nodes (%s).',
        "ja": '%s %s コントロールのスケールノードを作成できませんでした（%s）。'},
    'op_limb_scale.1': {"ko": '%s %s 노드를 만들지 못했습니다(%s).',
        "en": 'Could not create %s %s nodes (%s).',
        "ja": '%s %s ノードを作成できませんでした（%s）。'},
    'op_limb_scale.2': {"ko": '끝 뼈 스트레치 보정',
        "en": 'end bone stretch compensation',
        "ja": '末端ボーンのストレッチ補正'},
    'op_stretch.1': {"ko": '스트레치: IK 컨트롤에 Stretch 채널이 없어 건너뜁니다(JSON을 다시 내보내면 들어옵니다).',
        "en": 'Stretch: skipped because the IK control has no Stretch channel (re-export the JSON to include it).',
        "ja": 'ストレッチ: IKコントロールにStretchチャンネルがないためスキップします（JSONを再出力すると入ります）。'},
    'op_stretch.2': {"ko": '%s 스트레치: 위 %.2f·아래 %.2f (주축 %s·%s)%s%s%s%s%s',
        "en": '%s stretch: upper %.2f · lower %.2f (main axes %s·%s)%s%s%s%s%s',
        "ja": '%s ストレッチ: 上 %.2f・下 %.2f（主軸 %s・%s）%s%s%s%s%s'},
    'op_stretch.3': {"ko": '%s 스트레치 노드를 만들지 못했습니다(%s). 스트레치 없이 IK만 동작합니다.',
        "en": 'Could not create %s stretch nodes (%s). Only IK works, without stretch.',
        "ja": '%s ストレッチノードを作成できませんでした（%s）。ストレッチなしでIKのみ動作します。'},
    'flat.1': {"ko": '%s 평면 오프셋 노드를 만들지 못했습니다(%s). 이 컨트롤은 부모 컨트롤의 스케일을 그대로 받습니다.',
        "en": 'Could not create flat-offset nodes for %s (%s). This control inherits the parent control scale as is.',
        "ja": '%s のフラットオフセットノードを作成できませんでした（%s）。このコントロールは親コントロールのスケールをそのまま受け取ります。'},
    'flat.2': {"ko": 'FK 컨트롤 공간: Maya처럼 평면 + 부모 위치·회전만(스케일은 쌓이지 않음) — 컨트롤 %d개, 그중 Follow 대상이라 맨 앞에서 먼저 넣는 것 %d개',
        "en": 'FK control space: flat like Maya, parent position/rotation only (scale does not accumulate) — %d controls, %d set first because Follow reads them',
        "ja": 'FK コントロール空間: Maya と同じくフラット、親の位置・回転のみ（スケールは累積しません）— コントロール %d 個、そのうち Follow の対象として先に設定するもの %d 個'},
    'limb_fk.1': {"ko": '팔·다리 FK 스케일: 뼈 주축 = 컨트롤 주축 스케일, 나머지 = lerp(1, 1/s, Squash) — %s',
        "en": 'Arm/leg FK scale: bone primary = control primary scale, others = lerp(1, 1/s, Squash) — %s',
        "ja": '腕・脚 FK スケール: 骨の主軸 = コントロールの主軸スケール、残り = lerp(1, 1/s, Squash) — %s'},
    'own_scale.1': {"ko": '%s 뼈 자기 스케일 노드를 만들지 못했습니다(%s). 이 뼈는 컨트롤 글로벌 스케일을 그대로 받습니다.',
        "en": 'Could not create own-scale nodes for %s (%s). This bone takes the control global scale as is.',
        "ja": '%s の骨の自己スケールノードを作成できませんでした（%s）。この骨はコントロールのグローバルスケールをそのまま受け取ります。'},
    'own_scale.2': {"ko": '스파인 계열 에드본 스트레치: 뼈 %d개(%s) — 부모 뼈를 따라가고 크기 × √(W·S²)',
        "en": 'Spine-family addbone stretch: %d bones (%s) — follow the parent bone, size × √(W·S²)',
        "ja": 'スパイン系アドボーンストレッチ: 骨 %d 本（%s）— 親の骨に追従し、サイズ × √(W·S²)'},
    'op_space.1': {"ko": '%s Follow 노드를 만들지 못했습니다(%s). 이 컨트롤은 처음 부모만 따라갑니다.',
        "en": 'Could not create %s Follow nodes (%s). This control follows only its initial parent.',
        "ja": '%s Followノードを作成できませんでした（%s）。このコントロールは最初の親にのみ追従します。'},
    'expr_pin.1': {"ko": '%s.%s 채널이 없습니다',
        "en": '%s.%s channel does not exist',
        "ja": '%s.%s チャンネルがありません'},
    'expr_pin.2': {"ko": '풀지 못한 연결(%s)',
        "en": 'unresolved connection (%s)',
        "ja": '解析できない接続（%s）'},
    'op_finger_sdk.1': {"ko": '%s SDK 노드를 만들지 못했습니다(%s). Set 컨트롤 채널이 이 마디를 돌리지 않습니다.',
        "en": 'Could not create %s SDK nodes (%s). The Set control channels will not rotate this joint.',
        "ja": '%s SDKノードを作成できませんでした（%s）。Setコントロールのチャンネルがこの関節を回しません。'},
    'rf_pins.1': {"ko": '%s 리버스풋: 피벗 %d개(부모 먼저) %s — 발 IK 목표 = 처음 끝 뼈 상대 × 사슬 × IK 컨트롤%s',
        "en": '%s reverse foot: %d pivots (parent first) %s — foot IK target = initial end-bone relative × chain × IK control%s',
        "ja": '%s リバースフット: ピボット%d個（親から）%s — 足IKターゲット = 初期の末端ボーン相対 × チェーン × IKコントロール%s'},
    'rf_pins.2': {"ko": ' · 발볼은 %s까지만 따름',
        "en": ' · the ball follows only up to %s',
        "ja": '・母趾球は %s まで追従'},
    'rf_pins.3': {"ko": '%s 리버스풋 채널: %s',
        "en": '%s reverse foot channels: %s',
        "ja": '%s リバースフットのチャンネル: %s'},
    'rf_ball_fix.1': {"ko": '%s 리버스풋: %s 는 발볼 피벗까지의 사슬을 따릅니다(IKFK만큼).',
        "en": '%s reverse foot: %s follows the chain up to the ball pivot (by IKFK).',
        "ja": '%s リバースフット: %s は母趾球ピボットまでのチェーンに追従します（IKFK分）。'},
    'op_follow.1': {"ko": '%s 가 %s 를 따라가게 하는 노드를 만들지 못했습니다(%s). IK일 때 이 사슬이 따라가지 않습니다.',
        "en": 'Could not create nodes for %s to follow %s (%s). In IK this chain will not follow.',
        "ja": '%s が %s に追従するノードを作成できませんでした（%s）。IK時にこのチェーンが追従しません。'},
    'finish.1': {"ko": '컴파일을 직접 눌러 주십시오(%s).',
        "en": 'Please press Compile manually (%s).',
        "ja": 'コンパイルを手動で押してください（%s）。'},
    'finish.2': {"ko": '사용 안내: ',
        "en": 'Usage note: ',
        "ja": '使用上の案内: '},
    'finish.3': {"ko": ' (애니메이션 에디터 → 시퀀서에서 편집 → 컨트롤 릭에 베이크)',
        "en": ' (Animation editor → Edit in Sequencer → Bake to Control Rig)',
        "ja": '（アニメーションエディタ → シーケンサーで編集 → コントロールリグにベイク）'},
    'find_on_desktop.1': {"ko": '바탕화면에서 %s 을(를) 찾지 못했습니다. 찾아본 폴더: %s',
        "en": 'Could not find %s on the desktop. Folders searched: %s',
        "ja": 'デスクトップに %s が見つかりません。探したフォルダー: %s'},
    'find_on_desktop.2': {"ko": '없음',
        "en": 'none',
        "ja": 'なし'},
    'import_fbx.1': {"ko": 'FBX 임포트 옵션을 적용하지 못해 기본값으로 진행합니다(%s).',
        "en": 'Could not apply FBX import options; continuing with defaults (%s).',
        "ja": 'FBXインポートオプションを適用できず、既定値で続行します（%s）。'},
    'import_fbx.2': {"ko": 'FBX를 임포트했지만 SkeletalMesh가 없습니다. FBX에 스킨이 들어 있는지 확인해 주십시오: ',
        "en": 'The FBX was imported but there is no SkeletalMesh. Check that the FBX contains a skin: ',
        "ja": 'FBXをインポートしましたがSkeletalMeshがありません。FBXにスキンが含まれているか確認してください: '},
    'run.1': {"ko": '언리얼 버전: ',
        "en": 'Unreal version: ',
        "ja": 'Unrealバージョン: '},
    'run.2': {"ko": '리그 데이터: ',
        "en": 'Rig data: ',
        "ja": 'リグデータ: '},
    'run.3': {"ko": 'RISO 리그 JSON이 아닙니다: ',
        "en": 'Not a RISO rig JSON: ',
        "ja": 'RISOリグのJSONではありません: '},
    'run.4': {"ko": 'SkeletalMesh를 찾지 못했습니다: ',
        "en": 'Could not find the SkeletalMesh: ',
        "ja": 'SkeletalMeshが見つかりません: '},
    'run.5': {"ko": 'FBX 임포트: %s → %s',
        "en": 'FBX import: %s → %s',
        "ja": 'FBXインポート: %s → %s'},
    'run.6': {"ko": '계획: FK %d개, IK %d개, 컨트롤 %d개',
        "en": 'Plan: FK %d, IK %d, controls %d',
        "ja": '計画: FK %d個、IK %d個、コントロール %d個'},
    'run.7': {"ko": '언리얼 스켈레톤에 없는 뼈 %d개를 건너뜁니다: %s',
        "en": 'Skipping %d bones that are not in the Unreal skeleton: %s',
        "ja": 'Unrealのスケルトンにないボーン%d個をスキップします: %s'},
    'run.8': {"ko": '진단 로그를 남기지 못했습니다(%s).',
        "en": 'Could not write the diagnostic log (%s).',
        "ja": '診断ログを出力できませんでした（%s）。'},
    'run.9': {"ko": '요약: 경고 %d개 — 위의 [RISO] 경고 줄을 확인해 주십시오.',
        "en": 'Summary: %d warnings — please check the [RISO] warning lines above.',
        "ja": 'まとめ: 警告%d個 — 上の [RISO] 警告行を確認してください。'},
    'run.10': {"ko": '요약: 경고 없음',
        "en": 'Summary: no warnings',
        "ja": 'まとめ: 警告なし'},
    'run.12': {"ko": '콘텐츠 브라우저에서 SkeletalMesh를 선택한 뒤 다시 실행해 주십시오. (FBX는 미리 임포트해 두어야 합니다.)',
        "en": 'Select a SkeletalMesh in the Content Browser and run again. (Import the FBX beforehand.)',
        "ja": 'コンテンツブラウザでSkeletalMeshを選択してから、もう一度実行してください。（FBXは先にインポートしておいてください。）'},
    'run.13': {"ko": 'SkeletalMesh %d개를 선택했습니다. 첫 번째(%s)만 씁니다.',
        "en": '%d SkeletalMeshes are selected. Only the first (%s) is used.',
        "ja": 'SkeletalMeshが%d個選択されています。最初の（%s）のみ使います。'},
    'run.14': {"ko": '%s 에 맞는 리그 JSON(*_RISO_rig.json)을 찾지 못했습니다. 찾아본 폴더:\n%s\n\nMaya에서 내보낸 JSON을 원본 FBX 옆에 두거나, 스크립트 위쪽 JSON_PATH에 경로를 적어 주십시오.',
        "en": 'Could not find a rig JSON (*_RISO_rig.json) for %s. Folders searched:\n%s\n\nPut the JSON exported from Maya next to the source FBX, or set its path in JSON_PATH at the top of the script.',
        "ja": '%s に合うリグJSON（*_RISO_rig.json）が見つかりません。探したフォルダー:\n%s\n\nMayaから出力したJSONを元のFBXの隣に置くか、スクリプト上部のJSON_PATHにパスを入力してください。'},
    'run.15': {"ko": '이 파일에 들어 있는 데이터(RIG_DATA)',
        "en": 'data embedded in this file (RIG_DATA)',
        "ja": 'このファイルに埋め込まれたデータ（RIG_DATA）'},
    'perf.seg': {"ko": '[시간] 끝: %s — %.1f초 (API %.1f초 / %d회, 파이썬 %.1f초, 노드 %d→%d)',
        "en": '[Time] done: %s — %.1fs (API %.1fs / %d calls, Python %.1fs, nodes %d→%d)',
        "ja": '[時間] 終了: %s — %.1f秒（API %.1f秒 / %d回、Python %.1f秒、ノード %d→%d）'},
    'perf.total': {"ko": '[시간] 전체 %.1f초 — API %.1f초 / %d회, 파이썬 %.1f초, 노드 %d개, 연결 %d개',
        "en": '[Time] total %.1fs — API %.1fs / %d calls, Python %.1fs, %d nodes, %d links',
        "ja": '[時間] 合計 %.1f秒 — API %.1f秒 / %d回、Python %.1f秒、ノード %d個、リンク %d個'},
    'perf.h_seg': {"ko": '[시간] 오래 걸린 구간(초 · API 초/횟수 · 이름 · 노드 수 변화):',
        "en": '[Time] slowest sections (s · API s/calls · name · node count change):',
        "ja": '[時間] 時間のかかった区間（秒・API 秒/回数・名前・ノード数の変化）:'},
    'perf.h_fn': {"ko": '[시간] API 함수별(합계 · 횟수 · 평균 · 최대 · 함수):',
        "en": '[Time] per API function (total · calls · avg · max · function):',
        "ja": '[時間] API関数別（合計・回数・平均・最大・関数）:'},
    'perf.h_grow': {"ko": '[시간] 그래프 노드 수에 따른 호출당 평균(%d개 단위 — 뒤로 갈수록 커지면 그래프 크기 때문):',
        "en": '[Time] avg per call by graph node count (per %d — growing values mean graph size is the cause):',
        "ja": '[時間] グラフのノード数ごとの1回あたり平均（%d個単位 — 後ろほど大きければグラフサイズが原因）:'},
    'perf.h_op': {"ko": '[시간] 작업 종류별(합계 · 개수 · 평균 · API 비율 · 작업당 호출 · 종류):',
        "en": '[Time] per operation kind (total · count · avg · API share · calls/op · kind):',
        "ja": '[時間] 作業の種類別（合計・個数・平均・API割合・作業あたり呼び出し・種類）:'},
    'perf.probe': {"ko": '[진단] 이 버전의 관련 함수 — ', "en": '[Diag] related functions in this version — ',
        "ja": '[診断] このバージョンの関連関数 — '},
    'perf.saved': {"ko": '[시간] 측정 결과를 파일로 저장했습니다: ', "en": '[Time] saved the timing report: ',
        "ja": '[時間] 計測結果をファイルに保存しました: '},
    'perf.s_head': {"ko": '그래프 맨 앞(전체 스케일·Follow)', "en": 'graph head (global scale · Follow)',
        "ja": 'グラフ先頭（全体スケール・Follow）'},
    'perf.s_rest': {"ko": 'Backward 남은 Follow', "en": 'Backward remaining Follow', "ja": 'Backward 残りのFollow'},
    'perf.s_calib': {"ko": '좌표 보정', "en": 'coordinate calibration', "ja": '座標補正'},
    'perf.s_diag': {"ko": '진단 로그', "en": 'diagnostic log', "ja": '診断ログ'},
    'perf.s_compile': {"ko": '컴파일', "en": 'compile', "ja": 'コンパイル'},
    'perf.s_chinit': {"ko": '채널 처음 값·다시 컴파일', "en": 'channel initial values · recompile',
        "ja": 'チャンネル初期値・再コンパイル'},
    'fn.on': {"ko": '구역마다 컨트롤릭 함수를 하나씩 만들고, Forward·Backward Solve에는 함수 호출 노드만 놓습니다(빌드 속도).',
        "en": 'Building one Control Rig function per section; Forward/Backward Solve hold only function call nodes (for build speed).',
        "ja": '区画ごとにコントロールリグ関数を1つずつ作り、Forward・Backward Solveには関数呼び出しノードだけを置きます（ビルド速度のため）。'},
    'fn.done': {"ko": '함수 %d개를 만들었습니다(함수 사이로 넘긴 값 %d개).',
        "en": 'Created %d functions (%d values passed between functions).',
        "ja": '関数を%d個作成しました（関数間で渡した値 %d個）。'},
    'fn.none': {"ko": '컨트롤릭 함수를 쓸 수 없어 예전처럼 한 그래프에 만듭니다(느릴 수 있음): %s',
        "en": 'Control Rig functions are unavailable, so everything is built in one graph as before (may be slow): %s',
        "ja": 'コントロールリグ関数を使えないため、従来どおり1つのグラフに作成します（遅くなる場合があります）: %s'},
    'fn.fail': {"ko": '컨트롤릭 함수를 만들지 못했습니다: %s', "en": 'Could not create the Control Rig function: %s',
        "ja": 'コントロールリグ関数を作成できませんでした: %s'},
    'bridge.ok': {"ko": '함수 사이 값 넘기기: %s (%s → %s)', "en": 'Passing a value between functions: %s (%s → %s)',
        "ja": '関数間で値を受け渡し: %s（%s → %s）'},
    'bridge.1': {"ko": '다른 함수의 값을 넘겨받지 못했습니다: %s', "en": 'Could not pass a value from another function: %s',
        "ja": '別の関数の値を受け渡せませんでした: %s'},
    'bridge.2': {"ko": 'Forward와 Backward 사이로는 값을 넘길 수 없습니다: %s',
        "en": 'Values cannot be passed between Forward and Backward: %s',
        "ja": 'ForwardとBackwardの間では値を受け渡せません: %s'},
    'perf.s_resume': {"ko": '그래프 알림 다시 켜기·갱신', "en": 'resume graph notifications · refresh',
        "ja": 'グラフ通知の再開・更新'},
    'suspend.on': {"ko": '그래프를 만드는 동안 그래프 변경 알림을 멈춥니다(속도 개선).',
        "en": 'Suspending graph change notifications while building the graph (for speed).',
        "ja": 'グラフ作成中はグラフ変更通知を停止します（高速化）。'},
    'suspend.off': {"ko": '그래프 변경 알림을 다시 켰습니다.', "en": 'Resumed graph change notifications.',
        "ja": 'グラフ変更通知を再開しました。'},
    'suspend.none': {"ko": '이 버전에는 그래프 알림 멈추기 함수가 없어 그대로 진행합니다.',
        "en": 'This version has no function to suspend graph notifications; continuing without it.',
        "ja": 'このバージョンにはグラフ通知を停止する関数がないため、そのまま続行します。'},
    'suspend.fail': {"ko": '그래프 알림 멈추기/다시 켜기에 실패했습니다: %s',
        "en": 'Failed to suspend/resume graph notifications: %s',
        "ja": 'グラフ通知の停止/再開に失敗しました: %s'},
    'perf.s_save': {"ko": '저장', "en": 'save', "ja": '保存'},
    'prog.title': {"ko": 'RISO 컨트롤릭 만드는 중…', "en": 'Building the RISO Control Rig…', "ja": 'RISOコントロールリグを作成中…'},
    'prog.cancel': {"ko": '진행 창에서 취소했습니다. 만들던 컨트롤릭은 완성되지 않았으니 다시 실행해 주십시오.',
        "en": 'Canceled from the progress window. The Control Rig is incomplete; please run again.',
        "ja": '進行ウィンドウでキャンセルしました。作成中のコントロールリグは未完成のため、もう一度実行してください。'},
    'prog.asset': {"ko": '진행: 컨트롤릭 에셋·좌표 보정', "en": 'Progress: Control Rig asset · coordinate calibration', "ja": '進行: コントロールリグアセット・座標補正'},
    'prog.ctrls': {"ko": '진행: 컨트롤·채널 만들기', "en": 'Progress: creating controls · channels', "ja": '進行: コントロール・チャンネル作成'},
    'prog.graph': {"ko": '진행: 그래프 만들기(구역마다 몇십 초~몇 분 걸릴 수 있습니다)',
        "en": 'Progress: building the graph (each section can take tens of seconds to minutes)',
        "ja": '進行: グラフ作成（区画ごとに数十秒〜数分かかる場合があります）'},
    'prog.fwd': {"ko": '진행: Forward 구역 %d/%d — %s', "en": 'Progress: Forward section %d/%d — %s', "ja": '進行: Forward 区画 %d/%d — %s'},
    'prog.vis': {"ko": '진행: 표시·숨김', "en": 'Progress: visibility', "ja": '進行: 表示・非表示'},
    'prog.bwd': {"ko": '진행: Backward 구역 %d/%d — %s', "en": 'Progress: Backward section %d/%d — %s', "ja": '進行: Backward 区画 %d/%d — %s'},
    'prog.finish': {"ko": '진행: 컴파일·저장', "en": 'Progress: compile · save', "ja": '進行: コンパイル・保存'},
    'run.11': {"ko": '완료했습니다: ',
        "en": 'Done: ',
        "ja": '完了しました: '},
    'const.fk_only': {"ko": ' [언리얼 FK 전용]', "en": ' [Unreal: FK only]', "ja": ' [Unreal は FK のみ]'},
    'fk_only.1': {"ko": '손가락·에드본은 언리얼에서 FK만 만듭니다 — IK 관련 채널 %d개는 표시 이름에 [언리얼 FK 전용]을 붙였습니다(눌러도 동작 없음): %s',
        "en": 'Fingers and addbones are FK only in Unreal — %d IK-related channels are tagged [Unreal: FK only] (no effect): %s',
        "ja": '指・アドボーンは Unreal では FK のみです — IK 関連チャンネル %d 個の表示名に [Unreal は FK のみ] を付けました（操作しても動作しません）: %s'},
    'const.lock_note': {"ko": ' [DCC 환경에서의 동작과 다를 수 있습니다]',
        "en": ' [may behave differently than in the DCC]',
        "ja": ' [DCC環境での動作と異なる場合があります]'},
    'const.follow_tag': {"ko": ' [베이크 기준 %s]',
        "en": ' [bake basis %s]',
        "ja": ' [ベイク基準 %s]'},
    'const.attr_notice': {"ko": '레이어드 컨트롤 릭은 지원하지 않습니다. 애니메이션을 컨트롤 릭에 베이크하셔야 어트리뷰트(IKFK·Follow·Stretch 등)를 쓸 수 있습니다.',
        "en": 'Layered Control Rig is not supported. Bake the animation to the Control Rig to use the attributes (IKFK, Follow, Stretch, etc.).',
        "ja": 'レイヤードコントロールリグには対応していません。アトリビュート（IKFK・Follow・Stretch等）を使うには、アニメーションをコントロールリグにベイクしてください。'},
}


if __name__ == "__main__":
    run()
