# -*- coding: utf-8 -*-
"""
core/rig_normalizers.py — 플랫폼 리그 일반화 엔진 + 프로파일 레지스트리

AI 모델링 플랫폼(Tripo 등)이 내보내는 오토 리깅 스켈레톤은 Blender 계열
관례(최상위 Armature 널, 블렌더 단위 스케일 등)를 그대로 갖고 있어서, 우리
분석기/빌더가 기대하는 "표준 스켈레톤"과 다르다. 이 모듈은 그 차이를
"일반화" 한 번으로 전부 흡수해서, 이후의 ① 계층 검사 / ② 컴포넌트 분석 /
Guide / CTRL Build가 플랫폼을 몰라도 되게 만든다.

구조
    프로파일(RigProfile)  — 플랫폼마다 달라지는 "데이터": 감지 규칙, 오리엔트
                            규칙, preferredAngle, 이름 정리 규칙
    엔진(run_normalization) — 모든 플랫폼이 공유하는 "절차": 사전 점검 →
                            보호/개명 → 복제 → 오리엔트 → 스킨 이전 → 정리
                            → 마무리 → 이름 정리 → 마커/검증
    새 플랫폼 추가 = 프로파일 하나를 register_profile()로 등록하는 것.
    UI 쪽 드롭다운/버튼 라벨은 레지스트리에서 자동으로 만들어진다.

Tripo 프로파일의 오리엔트/스킨 이전 절차는 준비한 일반화 스크립트
(TripoSkinCustom)를 그대로 옮긴 것이다. 단계 순서와 maya 명령 인자는 원본과
같게 유지했고, 아래 항목만 의도적으로 다르다.

    원본과 다른 점(전부 "실패/데이터 손실을 줄이는" 방향)
    1. catchQuiet 제거 — 실패를 로그로 남긴다(없는 노드는 조용히 건너뜀).
    2. MLdeleteUnused 제거 — 씬 전체의 미사용 머티리얼/텍스처를 지울 수 있어서.
       대신 이번 작업이 남긴 dagPose 잔재만 정리한다.
    3. 스킨 이전을 2단계(A: 임시 메쉬에 전부 복사, B: 원본 재바인딩)로 나눴다.
       메쉬별 순차 진행이면 중간 실패 시 이미 재바인딩된 메쉬 때문에 롤백이
       불가능해진다. 결과는 동일하다.
    4. 복제 조인트의 이름 복원을 "리스트 인덱스"가 아니라 "_OLD_TRASH 접미사
       제거"로 한다(순서 의존 제거). 복원 후 이름 집합이 원본과 같은지 검증한다.
    5. 사전 점검 + 1~4단계 실패 시 롤백(OLD_TRASH 복구, 복제본 삭제).
    6. 스킨이 없어도 중단하지 않고 웨이트 이전만 건너뛴다.
    7. Armature 밑에 다른 트랜스폼이 남아 있으면 같이 지우지 않고 월드로 뺀다.
    8. 끝에 이름 정리(손가락 순서)와 검증을 추가했다. ball은 살린다 — 엔진에서
       foot→ball 구조가 유리하고, Leg 빌더가 카피본에서 toe를 합성해 쓴다.
"""
from __future__ import annotations

import math
import re
import traceback
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import maya.cmds as cmds

# ── 상수 ──────────────────────────────────────────────────────
def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(지연). core가 불러오는 순간 utils를 건드리지 않아
    utils/__init__.py와 순환 가져오기가 생기지 않고, 실패해도 한국어로 동작한다."""
    try:
        from ..utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text


RIG_SOURCE_ATTR = "rigSource"       # root 조인트에 심는 마커(문자열: 프로파일 id)
_OLD_SUFFIX = "_OLD_TRASH"
_OLD_RE = re.compile(r"_OLD_TRASH[0-9]*$")

# 플러그인이 ① 계층 검사에서 스스로 만드는 널 — 플랫폼 Armature가 아니다.
_PLUGIN_NULL_NAMES = {"GlobalScale_bone"}

# 스크립트 4단계의 바인드 인자(원본 그대로)
_BIND_KW = dict(
    toSelectedBones=True, bindMethod=0, normalizeWeights=1,
    weightDistribution=0, maximumInfluences=5, obeyMaxInfluences=True,
    dropoffRate=4, removeUnusedInfluence=False,
)

LogFn = Callable[..., None]


# ══════════════════════════════════════════════════════════════
# 순수 헬퍼(maya 없이 테스트 가능)
# ══════════════════════════════════════════════════════════════
def _short(path: str) -> str:
    return path.split("|")[-1]


def _depth(path: str) -> int:
    return path.count("|")


def parse_enum_names(enum_str: str) -> Dict[int, str]:
    """attributeQuery(listEnum=True)의 문자열 → {값: 이름}.
    'A:B:C'(0부터 순번)와 'A=0:B=5'(값 명시) 형식을 모두 처리한다.
    값이 명시되지 않은 항목은 바로 앞 값 + 1 이다(Maya enumName 규칙)."""
    out: Dict[int, str] = {}
    nxt = 0
    for part in (enum_str or "").split(":"):
        if not part:
            continue
        if "=" in part:
            name, val = part.rsplit("=", 1)
            try:
                nxt = int(val)
            except ValueError:
                name = part
        else:
            name = part
        out[nxt] = name
        nxt += 1
    return out


# ── 방향 계산(Custom 3단계) ────────────────────────────────────
# Maya 행렬은 행 우선 + 행 벡터 규약: 회전 행렬의 각 행이 로컬 X/Y/Z 축의
# 월드 방향이고, 월드 = 로컬 × 부모월드 이다.
_IDENTITY3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
# 오른쪽 보조축 = 왼쪽 보조축을 거울(월드 X)에 비춘 것의 반대. 몸통 표가 전부
# 이 공식이다(팔 yup→ydown, 손가락 zup→zdown, 엄지 ydown→yup, 다리
# xdown→xdown) — 좌우 비교가 모두 X +1, Y -1, Z +1. 치마·머리 애드본은 몸 둘레
# 접선 규칙이 같은 결과를 자동으로 내고, 나머지 애드본은 이 공식을 쓴다.
_R_SAO = {"xup": "xup", "xdown": "xdown", "yup": "ydown", "ydown": "yup",
          "zup": "zdown", "zdown": "zup"}
# 몸 둘레 접선 규칙을 쓰는 애드본(체인 이름에 들어 있으면)
_TANGENT_ADDBONE_KEYS = ("skirt", "dress", "hair")

_SIDE_R_RE = re.compile(r"(?i)(?:^|[_.])(r|right)(?:$|[_.\d])")


def _mirror_x(v):
    return [-v[0], v[1], v[2]]


def _positive(v):
    """가장 큰 성분이 양수가 되게 부호를 맞춘다(xup/yup/zup과 같은 관례)."""
    i = max(range(3), key=lambda n: abs(v[n]))
    return list(v) if v[i] >= 0 else [-c for c in v]
_WORLD_AXIS = {"xup": (1.0, 0.0, 0.0), "xdown": (-1.0, 0.0, 0.0),
               "yup": (0.0, 1.0, 0.0), "ydown": (0.0, -1.0, 0.0),
               "zup": (0.0, 0.0, 1.0), "zdown": (0.0, 0.0, -1.0)}


def _v_sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_len(a):
    return _v_dot(a, a) ** 0.5


def _v_norm(a):
    n = _v_len(a)
    return [a[0] / n, a[1] / n, a[2] / n]


def _v_cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def _m_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)]
            for i in range(3)]


def _m_t(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def rot_from_m16(m16: Sequence[float]):
    """월드 행렬(16개 값)에서 스케일을 뺀 3×3 회전만 꺼낸다."""
    return [_v_norm([m16[i * 4], m16[i * 4 + 1], m16[i * 4 + 2]]) for i in range(3)]


def matrix_from_euler_xyz(deg: Sequence[float]):
    """회전 순서 xyz(Maya 기본, jointOrient도 같은 순서)의 각도 → 3×3."""
    import math
    a, b, c = (math.radians(v) for v in deg)
    ca, sa, cb, sb, cc, sc = (math.cos(a), math.sin(a), math.cos(b),
                              math.sin(b), math.cos(c), math.sin(c))
    rx = [[1, 0, 0], [0, ca, sa], [0, -sa, ca]]
    ry = [[cb, 0, -sb], [0, 1, 0], [sb, 0, cb]]
    rz = [[cc, sc, 0], [-sc, cc, 0], [0, 0, 1]]
    return _m_mul(_m_mul(rx, ry), rz)


def euler_xyz_from_matrix(m):
    """3×3 → 회전 순서 xyz 각도(도). matrix_from_euler_xyz의 역."""
    import math
    sb = max(-1.0, min(1.0, -m[0][2]))
    b = math.asin(sb)
    if abs(math.cos(b)) > 1e-8:
        a = math.atan2(m[1][2], m[2][2])
        c = math.atan2(m[0][1], m[0][0])
    else:  # 짐벌락 — c를 0으로 두고 a만 구한다
        a = math.atan2(-m[2][1], m[1][1])
        c = 0.0
    return [math.degrees(a), math.degrees(b), math.degrees(c)]


def aim_frame(oj: str, aim: Sequence[float], sao: str):
    """joint -oj/-sao와 같은 규칙으로 월드 회전(3×3)을 계산한다.
    oj의 첫 글자 축이 aim 방향, 두 번째 글자 축이 sao 월드 축에 최대한
    가깝게, 세 번째 축은 오른손 좌표계가 되게. sao가 aim과 평행해서
    정할 수 없으면 다른 월드 축으로 대신한다."""
    return aim_frame_vec(oj, aim, _WORLD_AXIS[sao])


def aim_frame_vec(oj: str, aim: Sequence[float], up_vec: Sequence[float]):
    """aim_frame과 같지만 보조축 목표를 월드 축 이름 대신 임의의 벡터로 받는다
    (애드본의 '몸 둘레 접선'처럼 월드 축에 딱 맞지 않는 방향용)."""
    a, b, c = oj[0], oj[1], oj[2]
    p = _v_norm(aim)
    sec = None
    for up in (up_vec, (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
        cand = _v_sub(up, [p[0] * _v_dot(up, p), p[1] * _v_dot(up, p),
                           p[2] * _v_dot(up, p)])
        if _v_len(cand) > 1e-6:
            sec = _v_norm(cand)
            break
    v = {a: p, b: sec}
    v[c] = _v_cross(v[a], v[b]) if (a + b) in ("xy", "yz", "zx") else _v_cross(v[b], v[a])
    return [v["x"], v["y"], v["z"]]


def remap_weights(old_flat: Sequence[float], old_names: Sequence[str],
                  new_names: Sequence[str], n_verts: int):
    """원본 스킨 웨이트(정점 × 원본 영향을 한 줄로 펼친 배열)를 새 스킨의 영향
    순서로 옮긴다. 영향은 _OLD_TRASH 접미사를 뗀 이름으로 1:1 짝을 짓는다
    (같은 메쉬라 정점 순서가 같다). 반환: (새 배열, 짝 없는 원본 영향 이름들)."""
    n_old, n_new = len(old_names), len(new_names)
    pure_old = [strip_trash_suffix(_short(nm)) for nm in old_names]
    col = {nm: i for i, nm in enumerate(pure_old)}
    src_of = [col.get(_short(nm)) for nm in new_names]
    unmatched = sorted(set(pure_old) - set(_short(nm) for nm in new_names))
    out = [0.0] * (n_verts * n_new)
    for v in range(n_verts):
        ob, nb = v * n_old, v * n_new
        for i, j in enumerate(src_of):
            if j is not None:
                out[nb + i] = old_flat[ob + j]
    return out, unmatched


def bind_rotation_degrees(bind_pre: Sequence[float], world: Sequence[float]) -> float:
    """바인드 대비 회전이 몇 도 벗어났는지(표시용)."""
    a = [list(bind_pre[i * 4:i * 4 + 4]) for i in range(4)]
    b = [list(world[i * 4:i * 4 + 4]) for i in range(4)]
    m = [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(3)] for i in range(3)]
    tr = m[0][0] + m[1][1] + m[2][2]
    return math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))


def _mesh_points(shape: str):
    """메쉬 셰이프의 오브젝트 공간 점 [(x, y, z), …]."""
    import maya.api.OpenMaya as om2
    sl = om2.MSelectionList()
    sl.add(shape)
    return [(p.x, p.y, p.z) for p in om2.MFnMesh(sl.getDagPath(0)).getPoints(om2.MSpace.kObject)]


def _skin_meshes(sc: str) -> List[Tuple[str, str]]:
    """스킨이 변형하는 메쉬마다 (출력 셰이프, 원래 모델링 셰이프 Orig)."""
    out = []
    for g in cmds.skinCluster(sc, query=True, geometry=True) or []:
        g = (cmds.ls(g, long=True) or [g])[0]
        if cmds.nodeType(g) != "mesh":
            continue
        try:
            orig_plug = (cmds.deformableShape(g, originalGeometry=True) or [""])[0]
        except Exception:  # noqa: BLE001
            orig_plug = ""
        orig = orig_plug.split(".")[0] if orig_plug else ""
        if orig and cmds.objExists(orig):
            out.append((g, (cmds.ls(orig, long=True) or [orig])[0]))
    return out


def bake_current_shape(sc: str, log: Optional[LogFn] = None, tol: float = 1e-6) -> int:
    """스킨 sc가 변형하는 메쉬의 '지금 보이는 모양'을 원래 모델링 모양(Orig)에 굽는다 — 바인드를 지금
    위치로 바꾸기 '전에' 부른다. 새 Orig = Orig + (지금 모양 − 스킨에 들어가는 모양):
    블렌드쉐입 등 스킨 앞 변형이 더하는 양은 빼고 구워서 두 번 더해지지 않는다.
    점은 Orig의 pnts(트윅)에 더한다 — setAttr이라 실행 취소로 함께 되돌아간다. 옮긴 점 수."""
    moved = 0
    env_plug = f"{sc}.envelope"
    for out, orig in _skin_meshes(sc):
        try:
            p_out = _mesh_points(out)
            p_orig = _mesh_points(orig)
            # 스킨에 들어가는 모양 — envelope 0일 때의 출력
            p_in = None
            try:
                if not cmds.listConnections(env_plug, source=True, destination=False) and \
                        not cmds.getAttr(env_plug, lock=True):
                    env = cmds.getAttr(env_plug)
                    cmds.setAttr(env_plug, 0.0)
                    try:
                        p_in = _mesh_points(out)
                    finally:
                        cmds.setAttr(env_plug, env)
            except Exception:  # noqa: BLE001
                p_in = None
            if p_in is None:
                p_in = p_orig           # envelope를 못 바꾸면 스킨 앞 변형이 없다고 본다
            if not (len(p_out) == len(p_orig) == len(p_in)):
                if log:
                    log(tr("{p0}: 점 수가 맞지 않아 모양을 굽지 못했습니다", p0=_short(out)), level="경고")
                continue
            for i, (a, b) in enumerate(zip(p_out, p_in)):
                d = (a[0] - b[0], a[1] - b[1], a[2] - b[2])
                if abs(d[0]) < tol and abs(d[1]) < tol and abs(d[2]) < tol:
                    continue
                plug = f"{orig}.pnts[{i}]"
                cur = cmds.getAttr(plug)[0]
                cmds.setAttr(plug, cur[0] + d[0], cur[1] + d[1], cur[2] + d[2])
                moved += 1
        except Exception as e:  # noqa: BLE001
            if log:
                log(tr("{p0}: 모양 굽기 실패 — {p1}", p0=_short(out), p1=e), level="경고")
    return moved


def accept_current_as_bind(issues: Sequence[dict], log: Optional[LogFn] = None) -> int:
    """어긋난 영향들의 bindPreMatrix를 지금 위치로 갱신한다 — 지금 보이는 모양 그대로.

    바인드한 뒤 뼈나 메쉬를 옮겨, 원래 모델링 모양과 지금 보이는 모양이 다른 에셋이 있다(스킨마다
    따로 — 같은 뼈라도 어떤 스킨은 맞고 어떤 스킨은 어긋난다). 바인드 기록만 바꾸면 그 메쉬가 원래
    모델링 자리로 튀었다(실제로 겪은 문제: 머리카락·눈·이·양말이 뜸). 그래서 어긋난 스킨마다 먼저
    지금 모양을 Orig에 굽고(bake_current_shape) 바인드를 갱신한다. 원래 모양과 지금 모양이 같으면
    굽기는 아무것도 바꾸지 않는다. 실행 취소 한 번에 전부 되돌아간다. 갱신한 바인드 기록 개수."""
    n = 0
    cmds.undoInfo(openChunk=True, chunkName="accept_current_as_bind")
    try:
        skins = []
        for it in issues:
            if it["skin"] not in skins and cmds.objExists(it["skin"]):
                skins.append(it["skin"])
        for sc in skins:                    # 바인드를 바꾸기 전에 — 지금 모양은 옛 바인드로 계산된 것
            moved = bake_current_shape(sc, log)
            if moved and log:
                log(tr("{p0}: 지금 모양을 원래 모델링 모양에 구웠습니다(점 {p1}개)", p0=sc, p1=moved))
        for it in issues:
            j, sc, idx = it["joint"], it["skin"], it["index"]
            plug = f"{sc}.bindPreMatrix[{idx}]"
            if not (cmds.objExists(j) and cmds.objExists(sc)):
                continue
            if cmds.listConnections(plug, source=True, destination=False):
                if log:
                    log(tr("{p0}: {p1}의 bindPreMatrix가 다른 노드에 연결돼 있어 건너뜀", p0=sc, p1=_short(j)),
                        level="경고")
                continue
            cmds.setAttr(plug, *cmds.getAttr(f"{j}.worldInverseMatrix[0]"), type="matrix")
            n += 1
    finally:
        cmds.undoInfo(closeChunk=True)
    return n


def bind_pose_deviation(bind_pre: Sequence[float],
                        world: Sequence[float]) -> Tuple[float, float]:
    """bindPreMatrix(바인드 때 월드 행렬의 역행렬)와 지금 월드 행렬을 곱해
    단위행렬에서 얼마나 벗어났는지 돌려준다 → (회전·스케일 편차, 이동 편차).
    바인드 포즈 그대로면 둘 다 0에 가깝다. 행렬은 Maya 순서의 16개 값."""
    a = [list(bind_pre[i * 4:i * 4 + 4]) for i in range(4)]
    b = [list(world[i * 4:i * 4 + 4]) for i in range(4)]
    m = [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)]
         for i in range(4)]
    rs = max(abs(m[i][j] - (1.0 if i == j else 0.0))
             for i in range(3) for j in range(3))
    t = max(abs(m[3][j]) for j in range(3))
    return rs, t


def strip_trash_suffix(name: str) -> str:
    """'spine_01_OLD_TRASH' / 'root_OLD_TRASH1' → 원래 이름."""
    return _OLD_RE.sub("", name)


# ══════════════════════════════════════════════════════════════
# 프로파일
# ══════════════════════════════════════════════════════════════
@dataclass
class SkeletonContext:
    """프로파일의 match()가 보는 정보."""
    # 스켈레톤 조인트 짧은 이름 집합 — 대소문자를 바꾸지 않는다. 오리엔트 규칙이
    # 정확한 이름(objExists)으로 대상을 찾기 때문에, 감지도 같은 기준이어야
    # "감지는 됐는데 규칙이 전부 조용히 건너뛰어지는" 상황이 안 생긴다.
    names: frozenset
    null: Optional[str] = None  # 플랫폼 널(Armature류) long path — 없으면 None
    # ① 계층 검사가 이미 알아낸 정보(UI가 넘겨줌). Mixamo처럼 감지/완료
    # 판정을 분석기가 이미 하는 플랫폼은 여기서 그 결과를 그대로 쓴다.
    hints: Dict[str, object] = field(default_factory=dict)
    root: Optional[str] = None  # 최상위 노드 long path(표식 확인용 — 3ds Max Biped)


@dataclass
class RigProfile:
    id: str
    label: str
    # 감지 조건은 프로파일마다 다르다(Tripo: Armature 널 + 이름,
    # Mixamo: 분석기의 is_mixamo). 그래서 공통 조건 없이 각자 판단한다.
    match: Callable[[SkeletonContext], bool]
    # exists(name) -> bool 을 받아 "순서 있는" 오리엔트 규칙 리스트를 돌려준다.
    # 순서가 결과를 바꾸므로(root -ch가 먼저 전체를 칠하고 뒤 항목이 덮어씀)
    # dict가 아니라 리스트다. (공용 엔진을 쓰는 프로파일만 필요)
    orient_rules: Optional[Callable[[Callable[[str], bool]], List[tuple]]] = None
    preferred_angle_y: Sequence[Tuple[str, float]] = ()
    rename_plan: Optional[Callable[[Sequence[str]], List[Tuple[str, str]]]] = None
    # rigSource 마커가 아닌 자체 방식으로 "이미 끝났는지" 아는 플랫폼용
    is_done: Optional[Callable[[SkeletonContext], bool]] = None
    # 공용 엔진 대신 자체 절차를 쓰는 플랫폼용:
    # runner(root_long, log, analyzer, hints) -> NormalizeResult
    runner: Optional[Callable[..., object]] = None
    # 드롭다운 표시 순서(작을수록 위). 등록 순서와 무관하게 명시적으로 정한다.
    order: int = 100
    # 2단계(복제·월드 분리) 직후 새 뼈대를 손보는 자리 — (new_root, old_root, log) → new_root.
    # Tripo: 플랫폼 이름(ActorCore·VRM·Unity) 리그의 root 만들기·원점 이동(platform_names.prepare_new_skeleton)
    prepare_skeleton: Optional[Callable[[str, str, Callable], str]] = None
    # 사전 점검에서 "지금 포즈 = 바인드 포즈"인지 확인한다(Custom 전용).
    # 회전값이 남은 리그는 오리엔트를 안 한 리그일 수도, 포즈를 잡아둔 리그일
    # 수도 있어서 — 포즈 상태로 정규화하면 그 포즈가 기본 자세로 굳는다.
    check_bind_pose: bool = False
    # 마무리 단계에서 root 이동값을 0으로 만든다(Tripo 전용, Custom은 안 함).
    zero_root_translate: bool = True
    # 역할 기반 오리엔트(Custom): 이름 대신 ② 컴포넌트 정보로 규칙을 만든다.
    # role_orient(위에서 아래 순서의 조인트 이름들, hints) -> 규칙 리스트.
    # 있으면 orient_rules 대신 이걸 쓴다.
    role_orient: Optional[Callable[[List[str], Dict[str, object]], List[tuple]]] = None
    # 역할 기반 preferredAngleY(Custom): hints → [(조인트, 값)]. 있으면
    # preferred_angle_y(이름 고정 목록) 대신 쓴다.
    role_preferred_angle_y: Optional[Callable[[Dict[str, object]], List[Tuple[str, float]]]] = None
    # 웨이트 정확 이전(Custom): 임시 메쉬·가장 가까운 조인트/점 방식 대신 원본
    # 웨이트 표를 그대로 읽어 이름으로 열만 바꿔 써넣는다. 원본 스킨 설정
    # (최대 영향, 스키닝 방식, 정규화 방식)도 그대로 쓴다.
    exact_weights: bool = False
    # 스킨 연결 교체(Custom): 스킨을 풀지 않고, 스킨이 바라보는 조인트만 옛 뼈대
    # → 새 뼈대로 갈아 끼운다. 스킨 노드·웨이트·설정과 블렌드쉐입 등 다른
    # 디포머가 전부 그대로 남는다. 쓸 수 없는 스킨이면 exact_weights로 넘어간다.
    skin_swap: bool = False
    # 바닥 맞추기(Custom): 발에 웨이트가 실린 정점 중 가장 낮은 점이 y=0이
    # 되도록 바인드 포즈 자체를 옮긴다(root는 원점 그대로).
    ground_align: bool = False
    # 바닥 맞추기 발 범위(게임 에셋): 다리의 foot · toe에 그 아래 모든 뼈를 더하고 프랍 뼈는 뺀다 —
    # 발 피부가 보조 뼈에 실린 리그(젠존제 Skn_L_Pes_* 등), 발 근처 무기가 바닥을 끌어내리지 않게.
    ground_foot_tree: bool = False


_PROFILES: Dict[str, RigProfile] = {}


def register_profile(profile: RigProfile) -> None:
    _PROFILES[profile.id] = profile


def get_profile(profile_id: str) -> Optional[RigProfile]:
    return _PROFILES.get(profile_id)


def get_profiles() -> List[RigProfile]:
    return sorted(_PROFILES.values(), key=lambda p: p.order)


# ── Tripo 프로파일 ───────────────────────────────────────────
_TRIPO_REQUIRED = frozenset({
    "root", "pelvis", "spine_01", "clavicle_l", "upperarm_l", "lowerarm_l",
    "hand_l", "thigh_l", "calf_l", "foot_l",
})


def _tripo_match(ctx: SkeletonContext) -> bool:
    # Tripo FBX는 Armature 널 밑에 뼈대가 있다. ①이 ActorCore·VRM·Unity 이름을 RISO(Tripo 기본) 이름으로
    # 바꿔 두므로 여기서 Tripo로 묶인다. Unity는 root 조인트가 없어(③ 준비 단계가 만든다) 표시가 있으면 root는 빼고 본다.
    if ctx.null is not None and ctx.root:
        try:
            from .platform_names import platform_label
            if platform_label(ctx.root):
                return (_TRIPO_REQUIRED - {"root"}).issubset(ctx.names)
        except Exception:  # noqa: BLE001
            pass
    return ctx.null is not None and _TRIPO_REQUIRED.issubset(ctx.names)


def _tripo_orient_rules(exists: Callable[[str], bool]) -> List[tuple]:
    """TripoSkinCustom 3단계의 오리엔트 구간을 그대로 옮긴 것.

    규칙 튜플
      ("orient", name, oj, sao, ch, zso)
      ("none", name, ch)
      ("isolate_orient", name, detach_child, oj, sao, ch, zso)
      ("detach_none", name)
      ("world_align", (names...), (rx, ry, rz))
    """
    R: List[tuple] = []

    # root / COG
    if exists("root") and exists("COG"):
        R.append(("isolate_orient", "root", "COG", "zxy", "ydown", True, True))
    elif exists("root"):
        R.append(("orient", "root", "zxy", "ydown", True, True))

    # pelvis
    if exists("COG"):
        R.append(("none", "pelvis", False))
    else:
        R.append(("detach_none", "pelvis"))

    # spine / head / eye
    R.append(("orient", "spine_01", "yxz", "xup", True, True))
    R.append(("none", "spine_03", False))
    R.append(("world_align", ("head",), (0.0, 0.0, 0.0)))
    R.append(("none", "Eye_L", False))
    R.append(("none", "Eye_R", False))
    R.append(("none", "eye_l", False))          # VRM·Unity를 ①이 바꾼 이름
    R.append(("none", "eye_r", False))
    R.append(("none", "L_Eye", False))          # ActorCore 눈(FacialBone 밑, 이름 그대로)
    R.append(("none", "R_Eye", False))

    # 팔(L → R)
    for side, sao in (("l", "yup"), ("r", "ydown")):
        R.append(("orient", f"clavicle_{side}", "xyz", sao, False, False))
        R.append(("orient", f"upperarm_{side}", "xyz", sao, False, False))
        R.append(("none", f"upperarm_twist_01_{side}", False))
        R.append(("none", f"upperarm_twist_02_{side}", False))     # ActorCore는 트위스트가 2개
        R.append(("orient", f"lowerarm_{side}", "xyz", sao, False, False))
        R.append(("none", f"lowerarm_twist_01_{side}", False))
        R.append(("none", f"lowerarm_twist_02_{side}", False))
        R.append(("none", f"hand_{side}", False))

    # 손가락(L 전체 → R 전체, 손가락 순서: index middle ring pinky thumb)
    # 손 기준(Custom aim_hand와 같은 규칙). 월드 축 대신 손
    # 가로·손바닥 방향에서 보조축을 뽑아, 손이 기울어진(A-pose) 모델에서도 손에
    # 대해 같은 축. 기준을 못 구하면 예전 월드 규칙(fsao/tsao)으로.
    for side, fsao, tsao in (("l", "zup", "ydown"), ("r", "zdown", "yup")):
        _refs = (f"hand_{side}", f"pinky_01_{side}", f"index_01_{side}",
                 f"middle_01_{side}")
        for f in ("index", "middle", "ring", "pinky"):
            _fch = tuple(f"{f}_0{k}_{side}" for k in (1, 2, 3))
            for i in (1, 2):
                R.append(("hand_orient", f"{f}_0{i}_{side}", f"{f}_0{i + 1}_{side}",
                          "finger", side.upper(), _refs, fsao, _fch))
            R.append(("none", f"{f}_03_{side}", True))
        _tch = tuple(f"thumb_0{k}_{side}" for k in (1, 2, 3))
        for i in (1, 2):
            R.append(("hand_orient", f"thumb_0{i}_{side}", f"thumb_0{i + 1}_{side}",
                      "thumb", side.upper(), _refs, tsao, _tch))
        R.append(("none", f"thumb_03_{side}", True))

    # 다리(L → R)
    for side in ("l", "r"):
        R.append(("orient", f"thigh_{side}", "xyz", "xdown", True, False))
        R.append(("none", f"thigh_twist_01_{side}", True))
        R.append(("none", f"thigh_twist_02_{side}", True))
        R.append(("orient", f"calf_{side}", "xyz", "xdown", True, False))
        R.append(("none", f"calf_twist_01_{side}", True))
        R.append(("none", f"calf_twist_02_{side}", True))
        R.append(("orient", f"foot_{side}", "xyz", "xdown", True, False))

    # ball/toe 월드 정렬(tempNull2: rotateX 90, rotateY -90)
    R.append(("world_align", ("ball_l", "toe_l", "ball_r", "toe_r"),
              (90.0, -90.0, 0.0)))

    # 목 트위스트 보조 뼈(Unity Humanoid의 Neck_Twist_A — neck과 head 사이 목 축 위, ②에서 Addbone).
    # 끝 뼈면 neck과 같은 방향으로(joint -e -oj none -ch: jointOrient 0 = 부모와 같은 행렬 방향).
    # 자식이 있으면 다른 Addbone처럼 spine_01 규칙(-ch)이 이미 자식을 향하게 잡아 두었으니 그대로 둔다.
    R.append(("leaf_none", "Neck_Twist_A"))
    return R


_TRIPO_PREFERRED_ANGLE_Y: List[Tuple[str, float]] = (
    [(f"{n}_{s}", -90.0) for s in ("l", "r") for n in ("thigh", "calf", "foot", "ball")]
    + [(f"{n}_{s}", -90.0) for s in ("l", "r") for n in ("upperarm", "lowerarm", "hand")]
)

def hand_finger_up(kind: str, side: str, hand, a0, a1, fw):
    """손 기준 손가락 보조축(Custom aim_hand와 같은 규칙) — 위치 4개로 계산.
    손가락: 손 가로(새끼 → 검지), 오른쪽은 반대. 엄지: 손바닥 쪽(좌우는 식이
    자동으로 뒤집음). 못 구하면 None."""
    across, fwd = _v_sub(a1, a0), _v_sub(fw, hand)
    if _v_len(across) < 1e-6 or _v_len(fwd) < 1e-6:
        return None
    across, fwd = _v_norm(across), _v_norm(fwd)
    if kind == "thumb":
        up = [-x for x in _v_cross(across, fwd)]
    else:
        up = across if side != "R" else [-x for x in across]
    return up if _v_len(up) > 1e-6 else None


# 손가락 굽힘 평면 판정 — 몇 도짜리 굽힘의 방향은 모델링 오차에 가까워서, 거의 곧은 손
# (마디 사이 4~8°)에서 손가락마다 굽힘 축이 제각각(최대 약 24°)이 되고 엄지는 손바닥 쪽
# 규칙에서 약 70° 어긋났다. 굽힘이 충분하고(MIN) 굽힘 법선이 손 기준 축과 크게 다르지
# 않을 때(MAX_DEV)만 굽힘 평면 법선을 쓰고, 아니면 손 기준 보조축(up)을 그대로 쓴다.
# 네 손가락은 7°부터 — 게임 캐릭터 325명의 왼손에서 7~15° 굽힘은 손 기준 축과 최대 22° 차이로 방향이 튀지 않았고,
# 벌어진 손(검지 8°·축 차이 16°)은 보정이 없으면 굽힐 때 옆으로 쓸렸다. 엄지는 같은 구간에서 38°까지 벌어져 15° 그대로.
# 원복(예전 동작): MIN 4.6, MAX_DEV 180(검사 없음).
FINGER_BEND_MIN_DEG = 7.0
THUMB_BEND_MIN_DEG = 15.0
FINGER_BEND_MAX_DEV_DEG = 45.0


def finger_bend_up(up, chain_pos, thumb=False):
    """손가락 보조축을 그 손가락의 굽힘 평면 법선으로(CosmoBunny처럼
    손가락이 말리고 벌어진 손에서, 손 전체에 하나뿐인 '손 가로' 벡터는 손가락마다
    실제로 말린 방향과 어긋나 굽힐 때 옆으로 쓸렸다).
      법선 = (02 − 01) × (03 − 02), 부호는 up(손 기준 보조축)과 같은 쪽 — 좌우·축 관례 유지.
      마디 사이 각이 FINGER_BEND_MIN_DEG(엄지는 THUMB_BEND_MIN_DEG) 미만(거의 곧음)·180 − MIN 초과(거의 되접힘)이거나, 법선이 손 기준 축과
      FINGER_BEND_MAX_DEV_DEG보다 크게 어긋나면(둘 다 첫 마디에 수직인 성분끼리 비교) up 그대로."""
    if up is None or not chain_pos or len(chain_pos) < 3:
        return up
    a, b = _v_sub(chain_pos[1], chain_pos[0]), _v_sub(chain_pos[2], chain_pos[1])
    la, lb = _v_len(a), _v_len(b)
    if la < 1e-6 or lb < 1e-6:
        return up
    cosab = max(-1.0, min(1.0, sum(a[i] * b[i] for i in range(3)) / (la * lb)))
    bend = math.degrees(math.acos(cosab))
    # 거의 곧거나 거의 되접힌(180°에 가까움) 경우 — 둘 다 굽힘 평면이 정해지지 않는다(예전 사인 문턱과 같은 판정)
    lim = THUMB_BEND_MIN_DEG if thumb else FINGER_BEND_MIN_DEG
    if bend < lim or bend > 180.0 - lim:
        return up
    n = _v_cross(a, b)
    ln = _v_len(n)
    if ln < 1e-9:
        return up
    n = [x / ln for x in n]
    if sum(n[i] * up[i] for i in range(3)) < 0:
        n = [-x for x in n]
    # 손 기준 축과 비교 — 첫 마디 방향에 수직인 성분끼리
    ad = [x / la for x in a]
    d = sum(up[i] * ad[i] for i in range(3))
    u = [up[i] - ad[i] * d for i in range(3)]
    lu = _v_len(u)
    if lu > 1e-6:
        u = [x / lu for x in u]
        c = max(-1.0, min(1.0, sum(n[i] * u[i] for i in range(3))))
        if math.degrees(math.acos(c)) > FINGER_BEND_MAX_DEV_DEG:
            return up
    return n


def _set_world_rot_keep_children(node: str, W) -> None:
    """조인트의 월드 회전을 W로(jointOrient에 넣고 rotate·rotateAxis는 0) —
    자식 조인트의 월드 위치와 월드 방향을 둘 다 그대로 되돌린다. 위치만
    되돌리면 자식이 부모를 따라 돌아가면서 손자 뼈가 밀려, 다음 마디가 밀린
    위치를 향해 꺾였다(Tripo 손가락이 02에서 꺾임)."""
    kids = cmds.listRelatives(node, children=True, type="joint", fullPath=True) or []
    kid_state = [(k, cmds.xform(k, q=True, ws=True, t=True),
                  rot_from_m16(cmds.xform(k, q=True, ws=True, matrix=True))) for k in kids]
    par = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
    P = rot_from_m16(cmds.xform(par, q=True, ws=True, matrix=True)) if par else \
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    jo = euler_xyz_from_matrix(_m_mul(W, _m_t(P)))
    cmds.setAttr(f"{node}.rotate", 0, 0, 0, type="double3")
    cmds.setAttr(f"{node}.rotateAxis", 0, 0, 0, type="double3")
    cmds.setAttr(f"{node}.jointOrient", jo[0], jo[1], jo[2], type="double3")
    Wn = rot_from_m16(cmds.xform(node, q=True, ws=True, matrix=True))
    for k, pos, Wk in kid_state:
        if cmds.attributeQuery("jointOrient", node=k, exists=True) and \
                all(abs(v) < 1e-9 for v in cmds.getAttr(f"{k}.rotate")[0]) and \
                all(abs(v) < 1e-9 for v in cmds.getAttr(f"{k}.rotateAxis")[0]):
            kjo = euler_xyz_from_matrix(_m_mul(Wk, _m_t(Wn)))
            cmds.setAttr(f"{k}.jointOrient", kjo[0], kjo[1], kjo[2], type="double3")
        cmds.xform(k, ws=True, t=pos)





# ── 업벡터(최상위 root 조인트)·언리얼 IK 본 ──────────────────────────
# Plugin Setting "업벡터": Z(Unreal) = 월드 Rx −90(로컬 Z가 위), Y(Unity) = 회전 없음.
# root 조인트는 예전엔 pelvis를 조준(zxy/ydown)해서 pelvis가 비켜 있으면 기울었다 — 고정 방향으로.
# 언리얼 IK 본(ik_ 접두): 부모가 root인 IK root(ik_hand_root·ik_foot_root)는 root와 같은 자리·방향
# (로컬 이동 0, Joint Orient 0 — 바닥 맞추기 dy를 받지 않음), 그 자손도 IK root와 같은 방향(Joint Orient 0).
# (Maya 장면 월드 정렬이 아님 — IK 사슬 전체가 root의 업벡터 축을 그대로 쓴다)
UP_AXIS_ATTR = "rbUpAxis"


def up_axis_world_rot(axis: str):
    """업벡터 → root의 월드 회전(행 = 로컬 축)."""
    if (axis or "Z").upper() == "Y":
        return [list(r) for r in _IDENTITY3]
    return matrix_from_euler_xyz([-90.0, 0.0, 0.0])


def is_ik_bone(name: str) -> bool:
    return _short(name).lower().startswith("ik_")


def ik_layout(order: Sequence[str], parent_of: Dict[str, Optional[str]], root: str):
    """order(위→아래 짧은 이름)·parent_of → (IK root 목록, IK 자손 목록). 순서는 order를 따른다."""
    roots = [k for k in order if is_ik_bone(k) and parent_of.get(k) == root]
    rs = set(roots)
    desc = []
    for k in order:
        p = parent_of.get(k)
        while p is not None:
            if p in rs:
                desc.append(k)
                break
            p = parent_of.get(p)
    return roots, desc


def _set_up_marker(node: str, axis: str) -> None:
    if not cmds.attributeQuery(UP_AXIS_ATTR, node=node, exists=True):
        cmds.addAttr(node, longName=UP_AXIS_ATTR, dataType="string")
    cmds.setAttr(f"{node}.{UP_AXIS_ATTR}", (axis or "Z").upper(), type="string")


def _tripo_rename_plan(names: Sequence[str]) -> List[Tuple[str, str]]:
    """Tripo 개명 계획 — 지금은 바꾸는 이름이 없다.
    - 손가락: 언리얼 이름(index_01_l) 그대로 — 빌더가 두 관례를 다 찾는다(_finger_base).
    - ball: 그대로 — 엔진에선 foot→ball 구조가 유리하고, Leg 빌더가 카피본에서 toe를 합성.
    프로파일의 개명 단계 자리는 남겨둔다(나중에 개명이 필요해지면 여기에)."""
    return []


def _tripo_prepare(new_root: str, old_root: str, log: Callable) -> str:
    """플랫폼 이름(ActorCore·VRM·Unity)으로 바꾼 Tripo 리그만 — 복제한 새 뼈대에 root 만들기·원점 이동."""
    from .platform_names import prepare_new_skeleton
    return prepare_new_skeleton(new_root, old_root, lambda m: log(m))


TRIPO_PROFILE = RigProfile(
    id="tripo",
    label="Tripo",
    match=_tripo_match,
    orient_rules=_tripo_orient_rules,
    preferred_angle_y=_TRIPO_PREFERRED_ANGLE_Y,
    rename_plan=_tripo_rename_plan,
    prepare_skeleton=_tripo_prepare,
    order=20,
)
register_profile(TRIPO_PROFILE)


# ══════════════════════════════════════════════════════════════
# 감지
# ══════════════════════════════════════════════════════════════
@dataclass
class PlatformInfo:
    profile_id: str
    label: str
    done: bool                  # 일반화가 이미 끝났는가(마커 존재)
    null: Optional[str] = None


def _is_platform_null(node: str) -> bool:
    """조인트가 아니고 셰이프(locator)가 달린 트랜스폼 + 플러그인 자체 널이 아님 — Armature류."""
    return (cmds.nodeType(node) != "joint" and _short(node) not in _PLUGIN_NULL_NAMES
            and bool(cmds.listRelatives(node, shapes=True, fullPath=True) or []))


def _is_plugin_top_null(node: str) -> bool:
    """① 계층 검사가 만든 최상위 널(업벡터 표시 rbUpAxis가 있는 조인트 아닌 트랜스폼)."""
    from . import rig_markers as _rm
    return _rm.is_plugin_top_null(node)


def find_platform_null(root_long: str) -> Optional[str]:
    """root의 부모가 '플랫폼 Armature'면 그 long path, 아니면 None.

    조건: 조인트가 아닌 트랜스폼 + 셰이프가 달려 있음(Armature는 locator
    셰이프를 가진다) + 플러그인 자체 널(GlobalScale_bone)이 아님.
    GlobalScale_bone은 ① 계층 검사가 cmds.group(empty=True)로 만드는 빈
    트랜스폼이라, 부모가 비조인트라는 조건만 쓰면 이걸 Armature로 오인해서
    지워버릴 수 있다.
    """
    parents = cmds.listRelatives(root_long, parent=True, fullPath=True) or []
    if not parents:
        return None
    p = parents[0]
    if cmds.nodeType(p) == "joint":
        return None
    if _short(p) in _PLUGIN_NULL_NAMES:
        return None
    if not (cmds.listRelatives(p, shapes=True, fullPath=True) or []):
        return None
    return p


def _build_context(root_long: str,
                   hints: Optional[Dict[str, object]] = None) -> SkeletonContext:
    desc = cmds.listRelatives(
        root_long, allDescendents=True, fullPath=True, type="joint") or []
    joints = list(desc)
    if cmds.nodeType(root_long) == "joint":
        joints.append(root_long)
    names = frozenset(_short(p) for p in joints)
    null = find_platform_null(root_long)
    if null is None and _is_platform_null(root_long):
        null = root_long            # root 조인트가 없는 리그(Unity)는 ①이 Armature 널을 Root로 잡는다
    return SkeletonContext(names=names, null=null,
                           hints=dict(hints or {}), root=root_long)


def detect_platform(root_joint: str,
                    hints: Optional[Dict[str, object]] = None
                    ) -> Optional[PlatformInfo]:
    """① 계층 검사 뒤에 호출. 해당 없으면 None.

    1) rigSource 마커가 있으면 → 일반화 완료(done=True)
    2) 프로파일 자체 완료 판정(예: Mixamo의 mixamoRig 마커) → 완료
    3) 각 프로파일의 match로 감지 → 일반화 필요
    """
    if not root_joint or not cmds.objExists(root_joint):
        return None
    from . import rig_markers as _rm
    pid = _rm.read(root_joint).get(RIG_SOURCE_ATTR) or ""   # 최상위 널·맨 위 조인트 어느 쪽이든
    if pid:
        prof = _PROFILES.get(pid)
        return PlatformInfo(pid, prof.label if prof else pid, True)
    longs = cmds.ls(root_joint, long=True) or []
    if len(longs) != 1:
        return None
    ctx = _build_context(longs[0], hints)
    for prof in get_profiles():
        if prof.is_done is not None and prof.is_done(ctx):
            return PlatformInfo(prof.id, prof.label, True)
    for prof in get_profiles():
        if prof.match(ctx):
            return PlatformInfo(prof.id, prof.label, False, ctx.null)
    return None


# ══════════════════════════════════════════════════════════════
# 엔진
# ══════════════════════════════════════════════════════════════
class NormalizeError(Exception):
    pass


class BindPoseError(NormalizeError):
    """바인드 포즈가 틀어진 영향이 있어 멈춤 — issues에 어긋난 목록.
    NormalizeError의 한 종류라, 이걸 따로 안 잡는 경로(dry_run 등)에서도
    기존처럼 실패로 처리된다."""

    def __init__(self, msg: str, issues: List[dict]):
        super().__init__(msg)
        self.issues = issues


@dataclass
class NormalizeResult:
    ok: bool
    reason: str = ""
    new_root: str = ""          # 짧은 이름
    new_root_long: str = ""
    warnings: int = 0
    irreversible: bool = False  # 실패했지만 롤백이 불가능한 지점을 넘었는가
    # 실패가 아니라 안내(예: 아직 구현 전)일 때 True — UI가 오류 대신 경고로 보여준다.
    notice: bool = False
    # 바인드 포즈가 틀어져 멈췄을 때 — 어긋난 영향 목록(UI가 "지금 위치를 바인드로
    # 인정"할지 물어볼 때 쓴다). 각 항목: joint(긴 경로), skin, index, rot, move.
    bind_issues: List[dict] = field(default_factory=list)
    # 1차 단계만 끝났고 ①② 재실행 뒤 ③을 한 번 더 돌려야 함(3ds Max Biped: 이름 정리 → 일반화)
    rerun: bool = False


def _from_uuid(uid: str) -> str:
    r = cmds.ls(uid, long=True) or []
    if not r:
        raise NormalizeError(tr("노드를 찾을 수 없습니다(UUID {p0})", p0=uid))
    return r[0]


def _long(name: str) -> str:
    r = cmds.ls(name, long=True) or []
    return r[0] if r else name


_GROUND_EPS = 0.01   # 이보다 작게 어긋나면 바닥 맞추기를 건너뜀


def _mesh_shape(node: str) -> Optional[str]:
    """트랜스폼이면 중간 셰이프가 아닌 첫 메쉬 셰이프, 셰이프면 그대로."""
    if cmds.nodeType(node) == "mesh":
        return node
    for sh in cmds.listRelatives(node, shapes=True, fullPath=True, type="mesh") or []:
        if not cmds.getAttr(f"{sh}.intermediateObject"):
            return sh
    return None


def _orig_shape(mesh: str) -> Optional[str]:
    """디포머 체인의 입력이 되는 원본 셰이프(Orig)."""
    sh = _mesh_shape(mesh)
    if not sh:
        return None
    try:
        r = cmds.deformableShape(sh, originalGeometry=True) or []
    except Exception:  # noqa: BLE001
        r = []
    r = [x.split(".")[0] for x in r if x]
    return r[0] if r and cmds.objExists(r[0]) else None


def _live_blendshape_targets(mesh: str) -> Dict[str, List[str]]:
    """타깃 형상이 실제 노드로 연결된 블렌드쉐입 → {블렌드쉐입: [타깃 노드]}.
    inputGeomTarget 연결만 본다(웨이트 맵 등 다른 연결은 무관). 이런
    블렌드쉐입은 "타깃 − 원본"으로 변화량을 계산해서, 원본만 옮기면 틀어진다."""
    out: Dict[str, List[str]] = {}
    for h in cmds.listHistory(mesh, pruneDagObjects=True) or []:
        if cmds.nodeType(h) != "blendShape":
            continue
        conns = cmds.listConnections(h, source=True, destination=False,
                                     connections=True, plugs=True) or []
        tg = sorted({(cmds.ls(src.split(".")[0], long=True) or [src.split(".")[0]])[0]
                     for dst, src in zip(conns[0::2], conns[1::2])
                     if ".inputGeomTarget" in dst})
        if tg:
            out[h] = tg
    return out


def _m3_inv(m):
    """3x3 일반 역행렬(스케일 포함)."""
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def world_dy_to_local(m16: Sequence[float], dy: float) -> List[float]:
    """월드 (0, dy, 0) 이동을 그 행렬(행 벡터 관례, 월드 행렬 16개)의 로컬
    이동량으로 환산 — 회전·스케일만 쓴다(이동은 방향 벡터에 무관)."""
    m3 = [list(m16[0:3]), list(m16[4:7]), list(m16[8:11])]
    inv = _m3_inv(m3)
    return [dy * inv[1][j] for j in range(3)]


def _get_points(shape: str, local: bool):
    """셰이프 정점 전체를 한 번에 읽는다(OpenMaya — 정점 하나씩 묻는 것보다
    훨씬 빠르다). local이면 오브젝트 기준, 아니면 월드 기준."""
    import maya.api.OpenMaya as om
    sel = om.MSelectionList()
    sel.add(shape)
    fn = om.MFnMesh(sel.getDagPath(0))
    return fn.getPoints(om.MSpace.kObject if local else om.MSpace.kWorld)


def _pxyz(p):
    """MPoint(.x/.y/.z) 또는 [x, y, z] → [x, y, z]."""
    return [p.x, p.y, p.z] if hasattr(p, "x") else [p[0], p[1], p[2]]


def _shift_points_y(shape: str, dy: float) -> None:
    """셰이프의 정점을 월드 Y로 dy만큼 옮긴다(중간 셰이프 Orig 포함)."""
    import maya.api.OpenMaya as om
    sel = om.MSelectionList()
    sel.add(shape)
    fn = om.MFnMesh(sel.getDagPath(0))
    pts = fn.getPoints(om.MSpace.kWorld)
    fn.setPoints(om.MPointArray([om.MPoint(p.x, p.y + dy, p.z) for p in pts]),
                 om.MSpace.kWorld)


class _Progress:
    """Maya 기본 진행 표시 창 — 오래 걸리는 작업이 멈춘 게 아니라는 걸 보여준다.
    UI가 없는 환경(배치 등)이거나 창을 못 열면 아무것도 안 한다."""

    def __init__(self, title: str, total: int):
        self.on = False
        try:
            cmds.progressWindow(title=tr("Custom 일반화"), status=title, progress=0,
                                maxValue=max(1, total), isInterruptable=False)
            self.on = True
        except Exception:  # noqa: BLE001
            pass

    def step(self, k: int, what: str = "") -> None:
        if self.on:
            try:
                cmds.progressWindow(edit=True, progress=k, status=what)
            except Exception:  # noqa: BLE001
                self.on = False

    def end(self) -> None:
        if self.on:
            try:
                cmds.progressWindow(endProgress=True)
            except Exception:  # noqa: BLE001
                pass
            self.on = False


def _skin_api(sc: str):
    """스킨 클러스터의 OpenMaya 핸들 — (om, fn, 지오메트리 경로, 전체 정점
    컴포넌트, 정점 수, 영향 이름들[내부 순서])."""
    import maya.api.OpenMaya as om
    import maya.api.OpenMayaAnim as oma
    sel = om.MSelectionList()
    sel.add(sc)
    fn = oma.MFnSkinCluster(sel.getDependNode(0))
    dag = fn.getPathAtIndex(fn.indexForOutputConnection(0))
    n_verts = om.MFnMesh(dag).numVertices
    fc = om.MFnSingleIndexedComponent()
    comp = fc.create(om.MFn.kMeshVertComponent)
    fc.setCompleteData(n_verts)
    names = [p.partialPathName() for p in fn.influenceObjects()]
    return om, fn, dag, comp, n_verts, names


_SKIN_LABEL_4A = {
    "swap": "스킨 연결 교체 준비 — 메쉬 {n}개", "swap_short": "연결 교체 준비 {n}개",
    "exact": "웨이트 원본 표 읽기 — 메쉬 {n}개", "exact_short": "원본 표 읽기 {n}개",
    "temp": "웨이트 임시 복사 — 메쉬 {n}개", "temp_short": "임시 복사 {n}개"}
_SKIN_LABEL_4B = {
    "swap": "스킨 연결 교체 — 메쉬 {n}개", "swap_short": "연결 교체 {n}개",
    "exact": "재바인딩 — 메쉬 {n}개", "exact_short": "재바인딩 {n}개",
    "temp": "재바인딩 — 메쉬 {n}개", "temp_short": "재바인딩 {n}개"}
_SKIN_LABEL_DONE = {
    "swap": "메쉬 {n}개 스킨 연결 교체", "swap_short": "연결 교체 {n}개",
    "exact": "메쉬 {n}개 재바인딩", "exact_short": "재바인딩 {n}개",
    "temp": "메쉬 {n}개 재바인딩", "temp_short": "재바인딩 {n}개"}


class _Normalizer:
    def __init__(self, root_input: str, profile: RigProfile, log: LogFn,
                 hints: Optional[Dict[str, object]] = None):
        self.hints: Dict[str, object] = dict(hints or {})
        self.root_input = root_input
        self.profile = profile
        self._logfn = log
        self._tag = tr("{p0} 일반화", p0=profile.label)
        self.warn_count = 0

        self.root: str = ""
        self.null: Optional[str] = None
        self.all_joints: List[str] = []      # 깊은 것 먼저
        self.pure_names: set = set()
        # (skinCluster, mesh UUID) — 보호 단계에서 조인트 밑 메쉬를 월드로
        # 옮기면 전체 경로가 바뀌므로 경로가 아니라 UUID로 기억한다.
        self.skin_pairs: List[Tuple[str, str]] = []
        self.old_dagposes: List[str] = []
        self.orphans: List[Tuple[str, Optional[str]]] = []
        self.trashed_root: str = ""
        self.new_root: str = ""
        self.skin_jobs: List[dict] = []
        self.irreversible = False

    # ── 로그 ─────────────────────────────────────────────────
    def log(self, msg: str, level: str = "정보") -> None:
        if level == "경고":
            self.warn_count += 1
        text = f"{self._tag}: {msg}"
        try:
            self._logfn(text, level=level)
        except TypeError:
            self._logfn(text)

    # ── 사전 점검만(씬 변경 없음) ───────────────────────────
    def dry_run(self) -> NormalizeResult:
        """0단계 사전 점검과 보호 대상만 확인하고 씬은 건드리지 않는다.
        엔진이 다 갖춰지기 전의 Custom이 이걸로 점검 결과를 보여준다."""
        try:
            self.step0_preflight()
            targets = self._protect_targets()
        except NormalizeError as e:
            self.log(tr("사전 점검에서 멈춤 — {p0}", p0=e), level="경고")
            return NormalizeResult(
                False, tr("{p0} 일반화는 아직 구현 전입니다 — 사전 점검에서 멈췄습니다(위 로그 참고). 씬은 바뀌지 않았습니다.", p0=self.profile.label),
                notice=True)
        n_mesh = sum(1 for n, _p in targets
                     if cmds.listRelatives(n, allDescendents=True, type="mesh"))
        self.log(tr("보호 대상 — 조인트 밑 트랜스폼 {p0}개(메쉬 포함 {p1}개): {p2}", p0=len(targets), p1=n_mesh, p2=[_short(n) for n, _p in targets[:5]]))
        return NormalizeResult(
            False, tr("{p0} 일반화는 아직 구현 전입니다 — 사전 점검(바인드 포즈, 보호 대상)까지만 확인했고 씬은 바뀌지 않았습니다.", p0=self.profile.label),
            notice=True)

    # ── 진입점 ───────────────────────────────────────────────
    def run(self) -> NormalizeResult:
        cmds.undoInfo(openChunk=True, chunkName="RigNormalize")
        try:
            # 되돌릴 수 있는 구간(0~4A)
            try:
                self.step0_preflight()
                self.step1_protect_and_trash()
                self.step2_duplicate()
                if self.profile.prepare_skeleton is not None:
                    self.new_root = self.profile.prepare_skeleton(self.new_root, self.trashed_root, self.log)
                self.step3_orient()
                self.step4a_skin_to_temp()
            except BindPoseError as e:
                self.log(tr("멈춤 — {p0}", p0=e), level="경고")
                self.rollback()
                return NormalizeResult(False, str(e), warnings=self.warn_count,
                                       bind_issues=list(e.issues))
            except NormalizeError as e:
                self.log(tr("실패 — {p0}", p0=e), level="오류")
                self.rollback()
                return NormalizeResult(False, str(e), warnings=self.warn_count)
            except Exception as e:  # noqa: BLE001
                self.log(tr("예상치 못한 오류 — {p0}", p0=e), level="오류")
                self.log(traceback.format_exc(), level="오류")
                self.rollback()
                return NormalizeResult(False, str(e), warnings=self.warn_count)

            # 여기서부터는 원본 스킨을 풀기 때문에 롤백할 수 없다.
            self.irreversible = True
            try:
                self.step4b_rebind_skin()
                self.step5_cleanup()
                self.step6_finish()
                self.step7_rename()
                self.step8_marker_and_verify()
            except Exception as e:  # noqa: BLE001
                self.log(tr("롤백 불가 구간에서 실패 — {p0}", p0=e), level="오류")
                self.log(traceback.format_exc(), level="오류")
                self.log(tr("일부 메쉬가 이미 재바인딩된 상태일 수 있습니다. "
                         "Ctrl+Z로 되돌리거나 저장해 둔 씬을 사용해 주십시오."),
                         level="오류")
                return NormalizeResult(
                    False, str(e), warnings=self.warn_count, irreversible=True)

            short = _short(self.new_root)
            return NormalizeResult(
                True, new_root=short, new_root_long=_long(short),
                warnings=self.warn_count)
        finally:
            cmds.undoInfo(closeChunk=True)

    # ── 0. 사전 점검 ─────────────────────────────────────────
    def step0_preflight(self) -> None:
        found = cmds.ls(self.root_input, long=True) or []
        if not found:
            raise NormalizeError(tr("최상위 조인트를 찾을 수 없습니다: {p0}", p0=self.root_input))
        if len(found) > 1:
            raise NormalizeError(
                tr("이름이 모호합니다(같은 이름 {p0}개): {p1}", p0=len(found), p1=found))
        self.root = found[0]
        if cmds.nodeType(self.root) != "joint" and (_is_platform_null(self.root)
                                                    or _is_plugin_top_null(self.root)):
            # Armature 널이 입력이면(root 조인트가 없는 Unity) 그 밑 맨 위 조인트로 — 널은 2단계에서 떨어진다.
            # ①이 만든 최상위 널(맨 위가 Pelvis·COG라 만든 "root", rbUpAxis 표시)도 같다 — 널은 그대로 두고,
            # 끝난 뒤 ①을 다시 돌리면 새 뼈대가 그 널 밑으로 다시 들어간다.
            kids = cmds.listRelatives(self.root, children=True, type="joint", fullPath=True) or []
            if len(kids) == 1:
                self.root = kids[0]
        if cmds.nodeType(self.root) != "joint":
            raise NormalizeError(tr("최상위 노드가 조인트가 아닙니다: {p0}", p0=self.root))

        self.null = find_platform_null(self.root)

        desc = cmds.listRelatives(
            self.root, allDescendents=True, fullPath=True, type="joint") or []
        self.all_joints = sorted(
            set(desc) | {self.root}, key=_depth, reverse=True)
        shorts = [_short(p) for p in self.all_joints]

        dups = sorted({s for s in shorts if shorts.count(s) > 1})
        if dups:
            raise NormalizeError(tr("스켈레톤 안에 같은 이름의 조인트가 있습니다: {p0}", p0=dups))
        self.pure_names = set(shorts)

        # 스크립트는 전역 짧은 이름(objExists "root" 등)을 쓴다 — 씬에 같은
        # 이름의 다른 노드가 있으면 오리엔트가 엉뚱한 노드에 걸리거나 조용히
        # 실패하므로 시작 전에 막는다.
        joint_set = set(self.all_joints)
        collisions = [
            s for s in shorts
            if [m for m in (cmds.ls(s, long=True) or []) if m not in joint_set]
        ]
        if collisions:
            raise NormalizeError(
                tr("씬에 같은 이름의 다른 노드가 있습니다: {p0}", p0=collisions))

        leftovers = cmds.ls(f"*{_OLD_SUFFIX}*", long=True) or []
        if leftovers:
            raise NormalizeError(
                tr("이전 실행의 {p0} 잔재가 씬에 남아 있습니다: {p1}", p0=_OLD_SUFFIX, p1=leftovers[:5]))

        # 스킨/메쉬
        sc_list: List[str] = []
        for j in self.all_joints:
            for sc in cmds.listConnections(j, type="skinCluster") or []:
                if sc not in sc_list:
                    sc_list.append(sc)
        for sc in sc_list:
            geoms = cmds.skinCluster(sc, query=True, geometry=True) or []
            if not geoms:
                continue
            ps = cmds.listRelatives(geoms[0], parent=True, fullPath=True) or []
            if ps:
                self.skin_pairs.append((sc, cmds.ls(ps[0], uuid=True)[0]))

        dp = set()
        for j in self.all_joints:
            dp.update(cmds.listConnections(j, type="dagPose") or [])
        self.old_dagposes = sorted(dp)

        self.log(
            tr("0. 사전 점검 — 조인트 {p0}개, 스킨 {p1}개, 플랫폼 널: {p2}", p0=len(self.all_joints), p1=len(self.skin_pairs), p2=_short(self.null) if self.null else tr('없음')))
        if not self.skin_pairs:
            self.log(tr("스킨이 연결돼 있지 않아 웨이트 이전은 건너뜁니다."), level="경고")

        # 조인트에 걸린 제약은 옛 뼈대와 함께 사라지므로 미리 알린다.
        cons = sorted(set(cmds.listConnections(self.all_joints, type="constraint") or []))
        if cons:
            self.log(tr("제약 {p0}개가 지금 뼈대에 연결돼 있습니다 — 새 뼈대로 옮겨지지 않으니 정규화 후 다시 걸어야 합니다: {p1}", p0=len(cons), p1=cons[:5]),
                     level="경고")

        # 조인트 밑 그룹 안에 다시 조인트가 있으면, 그룹을 보호하려고 옮기는
        # 순간 뼈대 일부가 빠져나간다 — 지원하지 않으니 명확히 멈춘다.
        nested = [n for n, _p in self._protect_targets()
                  if cmds.listRelatives(n, allDescendents=True, type="joint")]
        if nested:
            raise NormalizeError(
                tr("조인트 밑의 그룹 안에 조인트가 있는 구조는 아직 지원하지 않습니다: {p0}", p0=[_short(n) for n in nested[:5]]))

        if self.profile.check_bind_pose:
            self._check_bind_pose()
        self.ground_dy = 0.0
        if self.profile.ground_align:
            self._measure_ground()

    def _measure_ground(self) -> None:
        """바닥 맞추기 보정값. 발(다리 컴포넌트의 foot·ball·
        toe)에 웨이트가 절반 이상 실린 정점 중 가장 낮은 점을 바닥으로 본다 —
        꼬리·긴 치마가 발보다 아래로 내려와도 틀리지 않게. 발 웨이트를 못
        찾으면 메쉬 전체의 가장 낮은 점으로 대신한다. 씬은 바꾸지 않는다.
        블렌드쉐입 타깃이 메쉬로 연결돼 있으면 그 타깃들도 같이 옮긴다
        (_shift_blend_targets). 같이 옮길 수 없는 경우(조인트 밑 오브젝트,
        메쉬가 아닌 타깃, Orig 셰이프 없음)는 아무것도 안 바꾸고 건너뛴다."""
        if self._protect_targets():
            self.log(tr("바닥 맞추기: 조인트 밑에 다른 오브젝트가 있어 건너뜀"
                     "(같이 옮길 수 없습니다)"), level="경고")
            return
        meshes = [_from_uuid(u) for _sc, u in self.skin_pairs]
        self.ground_targets = {}
        for m in meshes:
            live = _live_blendshape_targets(m)
            bad = [t for ts in live.values() for t in ts if cmds.nodeType(t) != "mesh"]
            if bad:
                self.log(tr("바닥 맞추기: {p0}의 블렌드쉐입 타깃 중 메쉬가 아닌 것이 있어 건너뜀({p1})", p0=_short(m), p1=_short(bad[0])), level="경고")
                return
            if live:
                self.ground_targets[m] = live
            if not _orig_shape(m):
                self.log(tr("바닥 맞추기: {p0}의 원본 셰이프(Orig)를 찾지 못해 건너뜀", p0=_short(m)),
                         level="경고")
                return
        foot = set()
        for comp in self.hints.get("components") or []:
            if comp.get("type") == "limb" and comp.get("name") == "leg":
                foot.update((comp.get("joints") or [])[2:])
        if self.profile.ground_foot_tree and foot:
            foot = _foot_tree(foot, self.all_joints, self.hints.get("components") or [])
        low, src = None, tr("발에 붙은 정점")
        try:
            import maya.api.OpenMaya as om
            for whole in (False, True):
                for sc, _u in self.skin_pairs:
                    _om, fn, dag, comp_, n, names = _skin_api(sc)
                    pts = om.MFnMesh(dag).getPoints(om.MSpace.kWorld)
                    if whole:
                        ys = [p.y for p in pts]
                    else:
                        idx = [i for i, nm in enumerate(names) if _short(nm) in foot]
                        if not idx:
                            continue
                        w, n_inf = fn.getWeights(dag, comp_)
                        ys = [pts[v].y for v in range(n)
                              if sum(w[v * n_inf + i] for i in idx) >= 0.5]
                    if ys:
                        low = min(ys) if low is None else min(low, min(ys))
                if low is not None:
                    break
                src = tr("메쉬 전체(발 웨이트를 못 찾음)")
        except Exception as e:  # noqa: BLE001
            self.log(tr("바닥 맞추기: 높이를 재지 못해 건너뜀({p0})", p0=e), level="경고")
            return
        if low is None:
            return
        if abs(low) < _GROUND_EPS:
            self.log(tr("바닥 맞추기 — 이미 바닥입니다(가장 낮은 점 y={p0:.4f})", p0=low))
            return
        self.ground_dy = -low
        self.log(tr("바닥 맞추기 — {p0} 중 가장 낮은 점 y={p1:.3f} → 0 (root를 뺀 뼈대와 바인드를 {p2:+.3f} 이동)", p0=src, p1=low, p2=self.ground_dy))

    def _protect_targets(self) -> List[Tuple[str, Optional[str]]]:
        """조인트(또는 플랫폼 널) 바로 밑의 트랜스폼 전부 — 빈 그룹뿐 아니라
        메쉬·소품·로케이터까지. 옛 뼈대를 지울 때 같이 사라지지 않게 월드로
        빼뒀다가 같은 이름의 새 조인트 밑으로 되돌린다.
        반환: [(node_long, 부모 조인트 이름 또는 None(널 밑))]"""
        out: List[Tuple[str, Optional[str]]] = []
        search_top = self.null or self.root
        for node in cmds.listRelatives(
                search_top, allDescendents=True, fullPath=True) or []:
            if not cmds.objExists(node) or cmds.nodeType(node) != "transform":
                continue
            ps = cmds.listRelatives(node, parent=True, fullPath=True) or []
            if not ps:
                continue
            p = ps[0]
            under_null = bool(self.null) and p == self.null
            if cmds.nodeType(p) == "joint" or under_null:
                out.append((node, None if under_null else _short(p)))
        return out

    def _check_bind_pose(self) -> None:
        """스킨 영향 조인트마다 바인드 시점 행렬과 지금 행렬을 비교한다."""
        bad: List[dict] = []
        for sc, _uid in self.skin_pairs:
            for idx in cmds.getAttr(f"{sc}.matrix", multiIndices=True) or []:
                src = cmds.listConnections(f"{sc}.matrix[{idx}]",
                                           source=True, destination=False) or []
                if not src:
                    continue
                bpm = cmds.getAttr(f"{sc}.bindPreMatrix[{idx}]")
                wm = cmds.getAttr(f"{src[0]}.worldMatrix[0]")
                rs, t = bind_pose_deviation(bpm, wm)
                if rs > 1e-3 or t > 1e-2:
                    bad.append({"joint": _long(src[0]), "skin": sc, "index": idx,
                                "rot": bind_rotation_degrees(bpm, wm), "move": t})
        if bad:
            # 뼈별로 모아 양과 스킨 수를 보여준다(같은 뼈가 스킨마다 중복되던 표시 정리)
            per: Dict[str, dict] = {}
            for b in bad:
                k = _short(b["joint"])
                e = per.setdefault(k, {"rot": 0.0, "move": 0.0, "skins": 0})
                e["rot"], e["move"] = max(e["rot"], b["rot"]), max(e["move"], b["move"])
                e["skins"] += 1
            desc = ", ".join(tr("{p0}(이동 {p1:.3f}, 회전 {p2:.2f}도, 스킨 {p3}개)", p0=k, p1=v['move'], p2=v['rot'], p3=v['skins'])
                             for k, v in list(per.items())[:5])
            raise BindPoseError(
                tr("바인드 포즈가 아닌 뼈가 {p0}개 있습니다: {p1}{p2} — 포즈 상태로 정규화하면 그 포즈가 기본 자세로 굳습니다. 바인드 포즈로 되돌리거나, 상위 뼈를 지우거나 옮겨서 생긴 어긋남이면 지금 위치를 바인드로 인정할 수 있습니다.", p0=len(per), p1=desc, p2=tr(' 외') if len(per) > 5 else ''), bad)
        self.log(tr("바인드 포즈 확인 — 통과"))

    # ── 1. 보호 + 개명 ──────────────────────────────────────
    def step1_protect_and_trash(self) -> None:
        # 조인트/널 밑의 트랜스폼(빈 그룹, 메쉬, 소품 등)을 월드로 빼서 보호.
        # 예전엔 셰이프 없는 빈 트랜스폼만 옮겨서, 조인트 밑에 붙은 메쉬나
        # 소품은 옛 뼈대와 함께 지워졌다(Fab 모델 대비).
        _n_mesh = 0
        for node, parent_pure in self._protect_targets():
            if cmds.listRelatives(node, allDescendents=True, type="mesh"):
                _n_mesh += 1
            moved = cmds.parent(node, world=True)[0]
            self.orphans.append((_long(moved), parent_pure))

        # 기존 뼈대를 _OLD_TRASH로 개명(깊은 것부터 — 부모 경로가 안 바뀌게)
        for path in self.all_joints:
            cmds.rename(path, _short(path) + _OLD_SUFFIX)
        root_pure = _short(self.root)
        self.trashed_root = _long(root_pure + _OLD_SUFFIX)
        self.log(tr("1. 보호/개명 — 조인트 밑 트랜스폼 {p0}개 보호(메쉬 포함 {p1}개), 조인트 {p2}개 개명", p0=len(self.orphans), p1=_n_mesh, p2=len(self.all_joints)))

    # ── 2. 뼈대만 복제 + 분리 + 이름 복원 ───────────────────
    def step2_duplicate(self) -> None:
        dup = cmds.duplicate(self.trashed_root, returnRootsOnly=True)
        self.new_root = _long(dup[0])

        for node in cmds.listRelatives(
                self.new_root, allDescendents=True, fullPath=True) or []:
            if cmds.objExists(node) and cmds.nodeType(node) != "joint":
                try:
                    cmds.delete(node)
                except Exception as e:  # noqa: BLE001
                    self.log(tr("복제본의 비조인트 노드 삭제 실패: {p0} ({p1})", p0=node, p1=e),
                             level="경고")

        if cmds.listRelatives(self.new_root, parent=True, fullPath=True):
            try:
                self.new_root = _long(cmds.parent(self.new_root, world=True)[0])
            except Exception as e:  # noqa: BLE001
                self.log(tr("복제본 월드 분리 실패 — 폴백 사용: {p0}", p0=e), level="경고")

        # 폴백(원본 스크립트와 동일): 분리에 실패해 아직 래퍼 밑에 있으면
        # 래퍼를 프리즈한 뒤 빼고 래퍼를 지운다.
        wrapper = cmds.listRelatives(self.new_root, parent=True, fullPath=True)
        if wrapper:
            w = wrapper[0]
            cmds.select(w, replace=True)
            cmds.makeIdentity(apply=True, translate=True, rotate=True,
                              scale=True, normal=0, preserveNormals=False)
            self.new_root = _long(cmds.parent(self.new_root, world=True)[0])
            cmds.delete(w)

        # 이름 복원(깊은 것부터)
        dup_joints = cmds.listRelatives(
            self.new_root, allDescendents=True, fullPath=True, type="joint") or []
        for path in sorted(set(dup_joints) | {self.new_root},
                           key=_depth, reverse=True):
            cmds.rename(path, strip_trash_suffix(_short(path)))
        self.new_root = _long(strip_trash_suffix(_short(self.new_root)))

        after = set(
            _short(p) for p in
            (cmds.listRelatives(self.new_root, allDescendents=True,
                                fullPath=True, type="joint") or [])
            + [self.new_root])
        if after != self.pure_names:
            missing = sorted(self.pure_names - after)
            extra = sorted(after - self.pure_names)
            raise NormalizeError(
                tr("복제 뼈대의 이름 복원이 원본과 다릅니다 (누락 {p0}, 초과 {p1})", p0=missing, p1=extra))
        self.log(tr("2. 복제 — 새 뼈대 {p0}개 조인트", p0=len(after)))

    # ── 3. 프리즈 + 오리엔트 ────────────────────────────────
    def _new_joints(self) -> List[str]:
        desc = cmds.listRelatives(
            self.new_root, allDescendents=True, fullPath=True, type="joint") or []
        return sorted(set(desc) | {self.new_root}, key=_depth, reverse=True)

    def step3_orient(self) -> None:
        # 오리엔트를 다시 잡으므로 원래 리그의 preferredAngle(옛 축 기준)은 의미가 없다 —
        # 전체 뼈를 0으로 초기화하고, 우리 규칙 값 하나는 6단계(step6_finish)에서 넣는다.
        # (한 채널만 덮어쓰면 나머지 채널에 원본 값이 남아 IK 굽힘 힌트·경첩 축 판정이 섞인다)
        pa_reset = 0
        for j in self._new_joints():
            try:
                if cmds.attributeQuery("segmentScaleCompensate", node=j, exists=True):
                    cmds.setAttr(f"{j}.segmentScaleCompensate", 1)
                cmds.makeIdentity(j, apply=True, translate=False, rotate=True,
                                  scale=False, normal=0, preserveNormals=True)
            except Exception as e:  # noqa: BLE001
                self.log(tr("프리즈 실패: {p0} ({p1})", p0=_short(j), p1=e), level="경고")
            try:
                if any(abs(v) > 1e-6 for v in cmds.getAttr(f"{j}.preferredAngle")[0]):
                    cmds.setAttr(f"{j}.preferredAngle", 0, 0, 0)
                    pa_reset += 1
            except Exception:  # noqa: BLE001 — 잠김·연결 등은 그대로 둔다
                pass
        if pa_reset:
            self.log(tr("   preferredAngle 초기화 — 값이 있던 조인트 {p0}개", p0=pa_reset))

        if self.profile.role_orient is not None:
            self._step3_computed()
            return
        rules = self.profile.orient_rules(cmds.objExists)
        applied = skipped = 0
        for rule in rules:
            try:
                if self._apply_rule(rule):
                    applied += 1
                else:
                    skipped += 1
            except Exception as e:  # noqa: BLE001
                self.log(tr("오리엔트 규칙 실패: {p0} {p1} ({p2})", p0=rule[0], p1=rule[1], p2=e), level="경고")
        self.log(tr("3. 오리엔트 — 규칙 {p0}개 적용, {p1}개는 대상 없음", p0=applied, p1=skipped))
        if getattr(self, "new_root", None):
            try:
                self._apply_up_and_ik_cmd()
            except Exception as e:  # noqa: BLE001 — 실패해도 일반화는 계속(root는 규칙 방향 그대로)
                self.log(tr("업벡터·IK 본 정리 실패: {p0}", p0=e), level="경고")

    @property
    def up_axis(self) -> str:
        return "Y" if str(self.hints.get("up_axis") or "Z").upper() == "Y" else "Z"

    def _log_up_and_ik(self, ik_roots, ik_desc) -> None:
        self.log(tr("   업벡터 {p0}: root {p1} 고정 방향(Joint Orient, rotate 0)", p0=self.up_axis, p1=_short(self.new_root)))
        if ik_roots:
            self.log(tr("   IK 본: root와 같은 자리·방향 {p0}개({p1}), 같은 방향 자손 {p2}개",
                        p0=len(ik_roots), p1=", ".join(ik_roots), p2=len(ik_desc)))

    def _apply_up_and_ik_cmd(self) -> None:
        """명령 경로(Tripo 등) — 규칙을 다 적용한 뒤 root 고정 방향과 IK 본을 정리."""
        root = self.new_root
        joints = self._new_joints()
        order = [_short(p) for p in sorted(joints, key=lambda p: p.count("|"))]
        parent_of = {}
        for p in joints:
            pp = cmds.listRelatives(p, parent=True, fullPath=True) or []
            parent_of[_short(p)] = _short(pp[0]) if pp else None
        ik_roots, ik_desc = ik_layout(order, parent_of, _short(root))
        up_rot = up_axis_world_rot(self.up_axis)
        _set_world_rot_keep_children(root, up_rot)
        root_pos = cmds.xform(root, q=True, ws=True, t=True)
        for k in ik_roots:
            n = _long(k)
            kids = cmds.listRelatives(n, children=True, type="joint", fullPath=True) or []
            keep = [(c, cmds.xform(c, q=True, ws=True, t=True)) for c in kids]
            cmds.xform(n, ws=True, t=root_pos)
            for c, pos in keep:                       # 자식은 제자리
                cmds.xform(c, ws=True, t=pos)
            _set_world_rot_keep_children(n, up_rot)
        for k in ik_desc:                                 # IK root와 같은 방향(Joint Orient 0)
            _set_world_rot_keep_children(_long(k), up_rot)
        _set_up_marker(root, self.up_axis)
        self._log_up_and_ik(ik_roots, ik_desc)

    def _step3_computed(self) -> None:
        """Custom 3단계 — 부모를 옮기지 않고 방향을 계산한다.

        1) 복제 직후(아직 아무것도 안 돌린 상태) 모든 조인트의 월드 위치와
           방향을 기록한다 = 원본.
        2) 위에서 아래로 조인트마다: 원본 위치로 다시 맞춘다 → 규칙대로
           계산한 월드 방향을 jointOrient에 넣는다(rotate·rotateAxis는 0).
        부모 방향이 바뀌면 자식이 끌려가지만, 자식 차례에 원본 위치로 다시
        맞추므로 끝나면 모두 원본 위치 그대로다. 뼈 방향은 기록해둔 원본
        위치로 계산하므로 분기점에서 어느 자식을 향할지 헷갈리지 않는다.
        예전 방식(joint -oj + 자식 떼었다 붙이기)에서 생기던 트랜스폼 삽입과,
        월드 정렬이 자식(트윈테일 등)을 끌고 가던 문제를 함께 없앤다.
        규칙이 없는 조인트(애드본 등 — 다음 단계)는 원본 방향을 그대로 둔다."""
        joints = sorted(self._new_joints(), key=_depth)
        order = [_short(p) for p in joints]
        ref_pos, ref_rot = {}, {}
        for p in joints:
            k = _short(p)
            ref_pos[k] = cmds.xform(p, q=True, ws=True, t=True)
            ref_rot[k] = rot_from_m16(cmds.xform(p, q=True, ws=True, matrix=True))
        root_k = _short(self.new_root)
        parent_of = {}
        for p in joints:
            pp = cmds.listRelatives(p, parent=True, fullPath=True) or []
            parent_of[_short(p)] = _short(pp[0]) if pp else None
        ik_roots, ik_desc = ik_layout(order, parent_of, root_k)
        up_rot = up_axis_world_rot(self.up_axis)
        dy = getattr(self, "ground_dy", 0.0)
        if dy:
            for k in ref_pos:
                if k != root_k and k not in ik_roots:     # IK root는 바닥 기준 — root와 같이 움직이지 않음
                    ref_pos[k] = [ref_pos[k][0], ref_pos[k][1] + dy, ref_pos[k][2]]
        for k in ik_roots:                                # IK root = root 자리(로컬 이동 0)
            ref_pos[k] = list(ref_pos[root_k])

        rule_of = {}
        for r in self.profile.role_orient(order, self.hints):
            rule_of[r[1][0] if r[0] == "world_align" else r[1]] = r

        n_rule = n_keep = 0
        for k in order:
            node = _long(k)
            cmds.xform(node, ws=True, t=ref_pos[k])
            par = cmds.listRelatives(node, parent=True, fullPath=True) or []
            par_rot = (rot_from_m16(cmds.xform(par[0], q=True, ws=True, matrix=True))
                       if par else _IDENTITY3)
            r = rule_of.get(k)
            if k == root_k or k in ik_roots:              # 업벡터 고정 방향(IK root는 root와 같게)
                want = up_rot
                n_rule += 1
            elif k in ik_desc:                            # IK 자손 — IK root(= root)와 같은 방향, Joint Orient 0
                want = up_rot
                n_rule += 1
            elif r is None:
                want = ref_rot[k]
                n_keep += 1
            else:
                want = self._computed_world_rot(k, node, r, ref_pos, par_rot)
                n_rule += 1
            jo = euler_xyz_from_matrix(_m_mul(want, _m_t(par_rot)))
            cmds.setAttr(f"{node}.rotate", 0, 0, 0, type="double3")
            cmds.setAttr(f"{node}.rotateAxis", 0, 0, 0, type="double3")
            cmds.setAttr(f"{node}.jointOrient", jo[0], jo[1], jo[2], type="double3")

        err = max((_v_len(_v_sub(cmds.xform(_long(k), q=True, ws=True, t=True),
                                 ref_pos[k])) for k in order), default=0.0)
        self.log(tr("3. 오리엔트(계산 방식) — 규칙 {p0}개 적용, 원래 방향 유지 {p1}개(애드본 등), 원본 위치와의 오차 최대 {p2:.5f}", p0=n_rule, p1=n_keep, p2=err))
        _set_up_marker(self.new_root, self.up_axis)
        self._log_up_and_ik(ik_roots, ik_desc)
        if err > 1e-3:
            self.log(tr("원본 위치와 {p0:.4f}만큼 어긋난 조인트가 있습니다.", p0=err), level="경고")

    def _addbone_tangent(self, c_root, c_end, ref_pos):
        """애드본 보조축(Y) 목표 = 체인이 붙어 있는 몸 뼈를 중심으로, 위에서 볼 때
        체인 시작점에서의 시계방향 접선.

        치마처럼 몸 둘레에 놓인 조각들이 몸 기준으로 전부 같은 좌표계를 갖게
        된다 — X는 뼈 방향, Y는 몸 둘레 접선, Z는 몸 중심 쪽. 그래서 로컬 Y를
        +로 돌리면 모든 조각이 바깥으로 벌어지고, Z를 +로 돌리면 모두 몸 둘레를
        같은 방향으로 돈다. 좌우 대칭도 따로 공식 없이 몸통과 같은 방식
        (X +1, Y -1, Z +1)이 된다. 체인 전체에 같은 접선을 써서 중간에 축이
        바뀌지 않는다.
        중심 = 체인 시작점에서 위로 올라가 처음 만나는 '애드본이 아닌' 조인트
        (애드본 체인에서 갈라져 나온 체인도 몸 뼈를 중심으로 삼게)."""
        extra = getattr(self, "_extra_names", None)
        if extra is None:
            extra = set()
            for comp in self.hints.get("components") or []:
                if comp.get("type") == "extra":
                    extra.update(comp.get("joints") or [])
            self._extra_names = extra
        anchor = None
        cur = c_root
        while True:
            ps = cmds.listRelatives(_long(cur), parent=True, fullPath=True) or []
            if not ps:
                break
            cur = _short(ps[0])
            if cur not in extra:
                anchor = cur
                break
        r = [0.0, 0.0, 0.0]
        if anchor in ref_pos:
            d = _v_sub(ref_pos[c_root], ref_pos[anchor])
            r = [d[0], 0.0, d[2]]
        if _v_len(r) < 1e-6 and c_end in ref_pos:
            # 중심의 수직선 위에서 시작하는 체인 — 체인이 뻗은 수평 방향을 대신 쓴다
            d = _v_sub(ref_pos[c_end], ref_pos[c_root])
            r = [d[0], 0.0, d[2]]
        if _v_len(r) < 1e-6:
            return _WORLD_AXIS["xup"]
        return _v_norm(_v_cross(r, (0.0, 1.0, 0.0)))

    def _computed_world_rot(self, k, node, rule, ref_pos, par_rot):
        op = rule[0]
        if op == "aim_orient":
            _, _name, keep, oj, sao, _zso = rule
            tgt = keep
            if not tgt:
                kids = cmds.listRelatives(node, children=True, type="joint",
                                          fullPath=True) or []
                tgt = _short(kids[0]) if kids else None
            if tgt in ref_pos:
                aim = _v_sub(ref_pos[tgt], ref_pos[k])
                if _v_len(aim) > 1e-6:
                    return aim_frame(oj, aim, sao)
            return par_rot                       # 향할 본이 없으면 none과 같게
        if op == "aim_auto":
            _, _name, nxt, c_root, c_end, _side = rule
            if nxt in ref_pos and c_root in ref_pos:
                aim = _v_sub(ref_pos[nxt], ref_pos[k])
                if _v_len(aim) > 1e-6:
                    return aim_frame_vec("xyz", aim,
                                         self._addbone_tangent(c_root, c_end, ref_pos))
            return par_rot
        if op == "aim_hand":
            _, _name, nxt, kind, side, refs, sao = rule[:7]
            _chain = rule[7] if len(rule) > 7 else ()
            hand, a0, a1, fw = refs
            if nxt in ref_pos:
                aim = _v_sub(ref_pos[nxt], ref_pos[k])
                if _v_len(aim) > 1e-6:
                    if all(x in ref_pos for x in (hand, a0, a1, fw)):
                        across = _v_sub(ref_pos[a1], ref_pos[a0])      # 새끼 → 검지
                        fwd = _v_sub(ref_pos[fw], ref_pos[hand])       # 손 → 중지
                        if _v_len(across) > 1e-6 and _v_len(fwd) > 1e-6:
                            across, fwd = _v_norm(across), _v_norm(fwd)
                            if kind == "thumb":
                                # 손바닥 쪽 — 식이 좌우를 자동으로 뒤집는다(L ydown·R yup)
                                up = [-x for x in _v_cross(across, fwd)]
                            else:
                                # 손 가로 방향 — 오른쪽은 반대(몸통 공식, L zup·R zdown)
                                up = across if side != "R" else [-x for x in across]
                            if _v_len(up) > 1e-6:
                                if all(c in ref_pos for c in _chain):
                                    up = finger_bend_up(up, [ref_pos[c] for c in _chain], kind == "thumb")
                                return aim_frame_vec("xyz", aim, up)
                    return aim_frame("xyz", aim, sao)   # 기준을 못 구하면 월드 규칙
            return par_rot
        if op == "aim_perp":
            # 치마·머리가 아닌 애드본: 보조축은 체인 전체
            # 방향과 가장 수직인 월드 축, 오른쪽 체인은 몸통 공식(_R_SAO).
            _, _name, nxt, c_root, c_end, side = rule
            if nxt in ref_pos and c_root in ref_pos and c_end in ref_pos:
                aim = _v_sub(ref_pos[nxt], ref_pos[k])
                chain_dir = _v_sub(ref_pos[c_end], ref_pos[c_root])
                if _v_len(aim) > 1e-6 and _v_len(chain_dir) > 1e-6:
                    ax = min(range(3), key=lambda n: abs(chain_dir[n]))
                    sao = "xyz"[ax] + "up"
                    if side == "R":
                        sao = _R_SAO[sao]
                    return aim_frame("xyz", aim, sao)
            return par_rot
        if op == "detach_none":
            return _IDENTITY3                    # 월드 정렬(Tripo의 떼어낸 none과 같음)
        if op == "world_align":
            return matrix_from_euler_xyz(rule[2])
        return par_rot                           # none: 부모와 같은 방향

    def _orient(self, name, oj, sao, ch, zso) -> bool:
        if not cmds.objExists(name):
            return False
        kw = {"orientJoint": oj}
        if sao and oj != "none":
            kw["secondaryAxisOrient"] = sao
        if ch:
            kw["children"] = True
        if zso:
            kw["zeroScaleOrient"] = True
        cmds.joint(name, edit=True, **kw)
        return True

    def _apply_rule(self, rule: tuple) -> bool:
        op = rule[0]
        if op == "hand_orient":
            _, name, nxt, kind, side, refs, sao = rule[:7]
            _chain = rule[7] if len(rule) > 7 else ()
            if not cmds.objExists(name):
                return False
            if cmds.objExists(nxt) and all(cmds.objExists(r) for r in refs):
                _p = lambda n: cmds.xform(n, q=True, ws=True, t=True)
                aim = _v_sub(_p(nxt), _p(name))
                up = hand_finger_up(kind, side, *(_p(r) for r in refs))
                if up is not None and _chain and all(cmds.objExists(c) for c in _chain):
                    up = finger_bend_up(up, [_p(c) for c in _chain], kind == "thumb")
                if up is not None and _v_len(aim) > 1e-6:
                    _set_world_rot_keep_children(name, aim_frame_vec("xyz", aim, up))
                    return True
            return self._orient(name, "xyz", sao, False, False)   # 예전 월드 규칙
        if op == "orient":
            _, name, oj, sao, ch, zso = rule
            return self._orient(name, oj, sao, ch, zso)
        if op == "leaf_none":
            # 끝 뼈만 부모와 같은 방향(joint -e -oj none -ch). 자식이 있으면 앞 규칙이 잡은 방향(자식을 향함) 그대로.
            _, name = rule
            if not cmds.objExists(name):
                return False
            if cmds.listRelatives(name, children=True, type="joint"):
                return False
            return self._orient(name, "none", None, True, False)
        if op == "none":
            _, name, ch = rule
            return self._orient(name, "none", None, ch, False)
        if op == "isolate_orient":
            _, name, child, oj, sao, ch, zso = rule
            if not cmds.objExists(name):
                return False
            detached = False
            if cmds.objExists(child):
                cmds.parent(child, world=True)
                detached = True
            try:
                return self._orient(name, oj, sao, ch, zso)
            finally:
                if detached and cmds.objExists(child):
                    cmds.parent(child, name)
        if op == "aim_orient":
            _, name, keep, oj, sao, zso = rule
            if not cmds.objExists(name):
                return False
            others = []
            if keep:
                for c in (cmds.listRelatives(name, children=True, type="joint",
                                             fullPath=True) or []):
                    if _short(c) != keep:
                        others.append(cmds.parent(c, world=True)[0])
            try:
                return self._orient(name, oj, sao, False, zso)
            finally:
                for c in others:
                    if cmds.objExists(c):
                        cmds.parent(c, name)
        if op == "detach_none":
            _, name = rule
            if not cmds.objExists(name):
                return False
            ps = cmds.listRelatives(name, parent=True, fullPath=True) or []
            if ps:
                cmds.parent(name, world=True)
            try:
                return self._orient(name, "none", None, False, False)
            finally:
                if ps and cmds.objExists(name):
                    cmds.parent(name, ps[0])
        if op == "world_align":
            _, names, rot = rule
            present = [n for n in names if cmds.objExists(n)]
            if not present:
                return False
            tmp = cmds.group(empty=True, world=True)
            try:
                cmds.setAttr(f"{tmp}.rotate", rot[0], rot[1], rot[2], type="double3")
                for n in present:
                    cmds.matchTransform(n, tmp, rotation=True)
                    cmds.makeIdentity(n, apply=True, translate=False, rotate=True,
                                      scale=False, normal=0)
            finally:
                cmds.delete(tmp)
            return True
        raise NormalizeError(tr("알 수 없는 오리엔트 규칙: {p0}", p0=op))

    # ── 4A. 임시 메쉬에 웨이트 복사(원본 불변) ─────────────
    def step4a_skin_to_temp(self) -> None:
        for sc, mesh_uid in self.skin_pairs:
            mesh = _from_uuid(mesh_uid)
            old_infs = cmds.skinCluster(sc, query=True, influence=True) or []
            new_infs = []
            for oi in old_infs:
                pure = strip_trash_suffix(_short(oi))
                if cmds.objExists(pure):
                    new_infs.append(pure)
            if not new_infs:
                raise NormalizeError(tr("스킨 {p0}의 영향 조인트가 새 뼈대에 없습니다.", p0=sc))

            method = max_inf = None
            _cur = _keep = None
            try:
                method = cmds.getAttr(f"{sc}.skinningMethod")
                names = parse_enum_names((cmds.attributeQuery(
                    "skinningMethod", node=sc, listEnum=True) or [""])[0])
                # Tripo 스킨은 목록 밖의 값(-1)이 들어 있다.
                method_txt = names.get(method, tr("정의 안 된 값({p0})", p0=method))
                max_inf = cmds.skinCluster(sc, query=True, maximumInfluences=True)
                _cur = tr("스킨 {p0}: 스키닝 방식={p1}, 최대 영향={p2}", p0=_short(mesh), p1=method_txt, p2=max_inf)
                _keep = names.get(method, tr("Classic Linear(정의 안 된 값이라 기본값)"))
            except Exception:  # noqa: BLE001
                pass

            if self.profile.skin_swap:
                plan, why = self._plan_skin_swap(sc)
                if plan is not None:
                    if _cur:
                        self.log(tr("{p0} — 스킨 노드를 그대로 써서 설정·웨이트도 그대로", p0=_cur))
                    self.skin_jobs.append({
                        "sc": sc, "mesh": mesh, "temp": "", "temp_sc": "",
                        "new_infs": new_infs, "swap": plan,
                        "samples": self._sample_points(mesh),
                        "deformers": self._other_deformers(mesh),
                        "blend_before": self._read_blend_deltas(mesh)})
                    continue
                self.log(tr("스킨 {p0}: 연결 교체를 쓸 수 없어 웨이트 정확 이전으로 대신합니다({p1}). 블렌드쉐입 등 다른 디포머가 유지되지 않을 수 있습니다.", p0=sc, p1=why),
                         level="경고")

            if self.profile.exact_weights:
                if _cur:
                    self.log(tr("{p0} — 새 스킨도 같은 설정({p1}, {p2})으로 바인딩", p0=_cur, p1=_keep, p2=max_inf))
                # 임시 메쉬 없이 원본 웨이트 표를 통째로 읽어 둔다(원본은 그대로).
                try:
                    _om, fn, dag, comp, n_verts, inf_names = _skin_api(sc)
                    weights, _n = fn.getWeights(dag, comp)
                except Exception as e:  # noqa: BLE001
                    raise NormalizeError(tr("스킨 {p0}의 웨이트를 읽지 못했습니다: {p1}", p0=sc, p1=e))
                self.skin_jobs.append({
                    "sc": sc, "mesh": mesh, "temp": "", "temp_sc": "",
                    "new_infs": new_infs,
                    "exact": {"weights": list(weights), "names": inf_names,
                              "n_verts": n_verts, "max_inf": max_inf, "method": method,
                              "normalize": cmds.getAttr(f"{sc}.normalizeWeights")}})
                continue

            if _cur:
                self.log(tr("{p0} — 새 스킨은 Classic Linear/최대 영향 5로 바인딩", p0=_cur))
            temp = _long(cmds.duplicate(mesh, returnRootsOnly=True)[0])
            job = {"sc": sc, "mesh": mesh, "temp": temp, "temp_sc": "",
                   "new_infs": new_infs}
            self.skin_jobs.append(job)   # 실패 시 롤백이 temp를 지울 수 있게 먼저 등록
            if cmds.listRelatives(temp, parent=True):
                job["temp"] = temp = _long(cmds.parent(temp, world=True)[0])
            cmds.setAttr(f"{temp}.visibility", 0)

            job["temp_sc"] = cmds.skinCluster(new_infs + [temp], **_BIND_KW)[0]
            cmds.copySkinWeights(
                sourceSkin=sc, destinationSkin=job["temp_sc"], noMirror=True,
                surfaceAssociation="closestPoint",
                influenceAssociation=["closestJoint", "name"])
        self.log(f"4A. {self._skin_summary(_SKIN_LABEL_4A)}")

    # ── 4B. 원본 메쉬 재바인딩(여기서부터 롤백 불가) ──────
    def step4b_rebind_skin(self) -> None:
        for job in self.skin_jobs:
            if "swap" in job:
                self._swap_skin(job)
                continue
            if "exact" in job:
                self._rebind_exact(job)
                continue
            sc, mesh, temp = job["sc"], job["mesh"], job["temp"]
            cmds.skinCluster(sc, edit=True, unbind=True)
            if cmds.objExists(sc):
                cmds.delete(sc)
            new_sc = cmds.skinCluster(job["new_infs"] + [mesh], **_BIND_KW)[0]
            job["new_sc"] = new_sc
            cmds.copySkinWeights(
                sourceSkin=job["temp_sc"], destinationSkin=new_sc, noMirror=True,
                surfaceAssociation="closestPoint",
                influenceAssociation=["oneToOne", "name"])
            if cmds.objExists(temp):
                cmds.delete(temp)
        self.log(f"4B. {self._skin_summary(_SKIN_LABEL_4B)}")

    def _skin_summary(self, labels: Dict[str, str]) -> str:
        """스킨 작업 요약 — 실제로 쓴 경로(연결 교체 / 정확 이전 / 임시 복사)를
        세서 표시한다. 한 가지면 예전 문구 형태 그대로(Tripo 로그 불변)."""
        cnt: Dict[str, int] = {}
        for j in self.skin_jobs:
            k = "swap" if "swap" in j else "exact" if "exact" in j else "temp"
            cnt[k] = cnt.get(k, 0) + 1
        if len(cnt) <= 1:
            k = next(iter(cnt), "swap" if self.profile.skin_swap else
                     "exact" if self.profile.exact_weights else "temp")
            return tr(labels[k]).format(n=cnt.get(k, 0))
        return tr("스킨 — ") + ", ".join(tr(labels[k + "_short"]).format(n=v)
                                     for k, v in cnt.items())

    def _plan_skin_swap(self, sc: str):
        """스킨의 영향 연결(matrix[i])을 옛 뼈대 → 새 뼈대로 바꿀 계획.
        반환: ([(인덱스, 옛 조인트, 새 조인트)...], None) 또는 (None, 이유).
        우리가 개명한 옛 뼈대(_OLD_TRASH)가 아닌 영향은 건드리지 않는다."""
        conns = cmds.listConnections(f"{sc}.matrix", connections=True, plugs=True,
                                     source=True, destination=False) or []
        plan = []
        for dst, src in zip(conns[0::2], conns[1::2]):
            old = src.split(".")[0]
            if not _OLD_RE.search(_short(old)):
                continue
            idx = int(dst[dst.rindex("[") + 1:dst.rindex("]")])
            new = strip_trash_suffix(_short(old))
            if not cmds.objExists(new) or cmds.nodeType(new) != "joint":
                return None, tr("새 뼈대에 {p0}가 없음", p0=new)
            if cmds.listConnections(f"{sc}.bindPreMatrix[{idx}]", source=True,
                                    destination=False):
                return None, tr("bindPreMatrix[{p0}]가 다른 노드에 연결돼 있음", p0=idx)
            plan.append((idx, old, new))
        if not plan:
            return None, tr("옛 뼈대에 연결된 영향이 없음")
        return plan, None

    @staticmethod
    def _sample_points(mesh: str, n: int = 300):
        """확인용 — 정점 몇 개의 월드 위치(교체 전후 비교)."""
        try:
            total = cmds.polyEvaluate(mesh, vertex=True)
            step = max(1, total // n)
            idx = list(range(0, total, step))
            return idx, [cmds.xform(f"{mesh}.vtx[{i}]", q=True, ws=True, t=True)
                         for i in idx]
        except Exception:  # noqa: BLE001
            return [], []

    @staticmethod
    def _other_deformers(mesh: str):
        hist = cmds.listHistory(mesh, pruneDagObjects=True) or []
        return [h for h in hist if cmds.nodeType(h) == "blendShape"]

    _DELTA_SAMPLES = 200

    def _read_blend_deltas(self, mesh: str):
        """4A(되돌릴 수 있는 단계)에서 미리 읽는다 — 실패하면 롤백."""
        if not getattr(self, "ground_dy", 0.0):
            return {}
        try:
            return self._blend_deltas(mesh, _orig_shape(mesh))
        except Exception as e:  # noqa: BLE001
            raise NormalizeError(tr("{p0}의 블렌드쉐입 타깃을 읽지 못했습니다: {p1}", p0=_short(mesh), p1=e))

    def _blend_deltas(self, mesh: str, orig: str):
        """메쉬로 연결된 타깃마다 "타깃 − 원본" 변화량을 정점 샘플로 기록
        (블렌드쉐입 origin에 맞춰 local이면 오브젝트 기준, world면 월드 기준)."""
        out = {}
        orig_pts = {}
        for bs, targets in (getattr(self, "ground_targets", {}) or {}).get(mesh, {}).items():
            local = cmds.getAttr(f"{bs}.origin", asString=True) == "local"
            if local not in orig_pts:
                orig_pts[local] = _get_points(orig, local)
            op = orig_pts[local]
            n = len(op)
            idx = list(range(0, n, max(1, n // self._DELTA_SAMPLES)))
            for t in targets:
                tp = _get_points(t, local)
                if len(tp) != n:
                    continue
                out[(bs, t)] = (local, idx, [_v_sub(_pxyz(tp[i]), _pxyz(op[i])) for i in idx])
        return out

    def _shift_blend_targets(self, mesh: str, orig: str, dy: float, before) -> None:
        """원본(Orig)과 같은 만큼 블렌드쉐입 타깃 메쉬도 옮긴다 — 변화량이 그대로라
        표정이 안 깨진다(시험 중). origin이 local이면 원본이 로컬로
        움직인 양(world_dy_to_local)만큼 오브젝트 기준으로, world면 월드 dy만큼."""
        if not before:
            return
        d_local = world_dy_to_local(cmds.xform(
            cmds.listRelatives(orig, parent=True, fullPath=True)[0],
            q=True, ws=True, matrix=True), dy)
        moves = {}
        for (bs, t), (local, _idx, _d) in before.items():
            moves.setdefault(t, local)
        total = len(moves)
        _progress = _Progress(tr("바닥 맞추기 — 블렌드쉐입 타깃 {p0}개 이동 중", p0=total), total)
        try:
            for k, (t, local) in enumerate(moves.items()):
                # 정점 전체를 Maya 안에서 한 번에 옮긴다(메쉬당 호출 한 번).
                if local:
                    cmds.move(d_local[0], d_local[1], d_local[2], f"{t}.vtx[*]",
                              relative=True, objectSpace=True)
                else:
                    cmds.move(0, dy, 0, f"{t}.vtx[*]", relative=True, worldSpace=True)
                _progress.step(k + 1, _short(t))
        finally:
            _progress.end()
        done = set(moves)
        err = 0.0
        orig_pts = {}
        for (bs, t), (local, idx, d0) in before.items():
            if local not in orig_pts:
                orig_pts[local] = _get_points(orig, local)
            op, tp = orig_pts[local], _get_points(t, local)
            for i, a in zip(idx, d0):
                b = _v_sub(_pxyz(tp[i]), _pxyz(op[i]))
                err = max(err, _v_len(_v_sub(a, b)))
        self.log(tr("블렌드쉐입 타깃 {p0}개도 같이 이동 — 표정 변화량 어긋남 최대 {p1:.5f}", p0=len(done), p1=err))
        if err > 1e-3:
            self.log(tr("블렌드쉐입 표정 변화량이 {p0:.4f}만큼 어긋났습니다.", p0=err), level="경고")

    def _swap_skin(self, job: dict) -> None:
        """스킨을 풀지 않고 영향 연결만 새 조인트로 바꾼다.
        - matrix[i]    ← 새 조인트.worldMatrix
        - bindPreMatrix[i] = 새 조인트의 지금 worldInverseMatrix(바인드 포즈이고
          위치가 원본과 같으므로, 메쉬는 움직이지 않는다)
        - lockWeights[i] ← 새 조인트.lockInfluenceWeights(페인트 잠금용)
        - 새 bindPose(dagPose)를 만들어 스킨에 연결(옛 것은 5단계에서 정리)
        스킨 노드·웨이트·설정·블렌드쉐입 등 다른 디포머는 그대로다."""
        sc, mesh = job["sc"], job["mesh"]
        for idx, old, new in job["swap"]:
            cmds.connectAttr(f"{new}.worldMatrix[0]", f"{sc}.matrix[{idx}]", force=True)
            inv = cmds.getAttr(f"{new}.worldInverseMatrix[0]")
            cmds.setAttr(f"{sc}.bindPreMatrix[{idx}]", *inv, type="matrix")
            if cmds.listConnections(f"{sc}.lockWeights[{idx}]", source=True,
                                    destination=False):
                if not cmds.attributeQuery("lockInfluenceWeights", node=new, exists=True):
                    cmds.addAttr(new, longName="lockInfluenceWeights",
                                 shortName="liw", attributeType="bool")
                cmds.connectAttr(f"{new}.lockInfluenceWeights",
                                 f"{sc}.lockWeights[{idx}]", force=True)
        job["new_sc"] = sc
        try:
            dp = cmds.dagPose([n for _i, _o, n in job["swap"]], bindPose=True, save=True)
            cmds.connectAttr(f"{dp}.message", f"{sc}.bindPose", force=True)
        except Exception as e:  # noqa: BLE001
            self.log(tr("새 bindPose를 만들지 못했습니다(Go to Bind Pose만 영향): {p0}", p0=e),
                     level="경고")
        dy = getattr(self, "ground_dy", 0.0)
        if dy:
            # 뼈대가 dy만큼 올라갔으니 스킨 입력(Orig) 정점도 같이 올린다 —
            # 바인드가 새 높이에서 깨끗하게 맞는다(geomMatrix는 쉬면 상쇄돼서 안 씀).
            orig = _orig_shape(mesh)
            _shift_points_y(orig, dy)
            try:
                self._shift_blend_targets(mesh, orig, dy, job.get("blend_before") or {})
            except Exception as e:  # noqa: BLE001
                self.log(tr("블렌드쉐입 타깃을 옮기지 못했습니다 — 표정이 어긋날 수 있습니다: {p0}", p0=e),
                         level="경고")
        idx_list, before = job.get("samples") or ([], [])
        moved = max((_v_len(_v_sub(cmds.xform(f"{mesh}.vtx[{i}]", q=True, ws=True, t=True),
                                   [b[0], b[1] + dy, b[2]]))
                     for i, b in zip(idx_list, before)), default=0.0)
        bs = job.get("deformers") or []
        _what = tr("바닥 맞추기 {p0:+.3f} 이후 어긋남", p0=dy) if dy else tr("정점 위치 변화")
        self.log(tr("스킨 연결 교체 — {p0}: 영향 {p1}개를 새 뼈대로, 블렌드쉐입 {p2}개 그대로 유지, {p3} 최대 {p4:.5f}", p0=_short(mesh), p1=len(job['swap']), p2=len(bs), p3=_what, p4=moved))
        if moved > 1e-3:
            self.log(tr("연결 교체 후 메쉬가 예상과 {p0:.4f}만큼 어긋났습니다.", p0=moved), level="경고")

    def _rebind_exact(self, job: dict) -> None:
        """원본 스킨 설정 그대로 새로 바인딩하고, 읽어 둔 원본 웨이트 표를 이름으로
        열만 바꿔 그대로 써넣는다(가장 가까운 조인트/점 추측, 최대 영향 자르기 없음).
        다 쓴 뒤 다시 읽어 원본과의 차이를 로그로 남긴다."""
        sc, mesh, ex = job["sc"], job["mesh"], job["exact"]
        cmds.skinCluster(sc, edit=True, unbind=True)
        if cmds.objExists(sc):
            cmds.delete(sc)
        if getattr(self, "ground_dy", 0.0):
            cmds.move(0, self.ground_dy, 0, f"{mesh}.vtx[*]", relative=True, worldSpace=True)
        kw = dict(_BIND_KW)
        kw["maximumInfluences"] = max(1, int(ex["max_inf"] or 5))
        kw["obeyMaxInfluences"] = False
        if ex["normalize"] in (0, 1, 2):
            kw["normalizeWeights"] = ex["normalize"]
        new_sc = cmds.skinCluster(job["new_infs"] + [mesh], **kw)[0]
        job["new_sc"] = new_sc
        if ex["method"] in (0, 1, 2):
            cmds.setAttr(f"{new_sc}.skinningMethod", ex["method"])

        om, fn, dag, comp, n_verts, names = _skin_api(new_sc)
        if n_verts != ex["n_verts"]:
            raise RuntimeError(tr("{p0} 정점 수가 원본과 달라 웨이트를 옮길 수 없습니다({p1} → {p2}).", p0=_short(mesh), p1=ex['n_verts'], p2=n_verts))
        flat, unmatched = remap_weights(ex["weights"], ex["names"], names, n_verts)
        fn.setWeights(dag, comp, om.MIntArray(list(range(len(names)))),
                      om.MDoubleArray(flat), False)
        back, _n = fn.getWeights(dag, comp)
        err = max((abs(a - b) for a, b in zip(back, flat)), default=0.0)
        self.log(tr("웨이트 정확 이전 — {p0}: 정점 {p1}개, 영향 {p2}개, 원본과 최대 차이 {p3:.6f}", p0=_short(mesh), p1=n_verts, p2=len(names), p3=err))
        if unmatched:
            self.log(tr("새 뼈대에 짝이 없는 원본 영향이 있습니다(웨이트가 빠짐): {p0}", p0=unmatched[:5]),
                     level="경고")

    # ── 5. 정리 ──────────────────────────────────────────────
    def step5_cleanup(self) -> None:
        for orphan, parent_pure in self.orphans:
            if not cmds.objExists(orphan) or parent_pure is None:
                continue                      # 널 밑이었던 건 월드에 그대로
            if cmds.objExists(parent_pure):
                cmds.parent(orphan, parent_pure)

        if self.null and cmds.objExists(self.null):
            # Armature 밑에 남은 다른 트랜스폼은 같이 지우지 않고 월드로 뺀다.
            for child in cmds.listRelatives(
                    self.null, children=True, fullPath=True, type="transform") or []:
                if child == self.trashed_root:
                    continue
                if cmds.nodeType(child) == "joint":
                    continue
                self.log(tr("플랫폼 널 밑의 {p0}를 삭제하지 않고 월드로 옮깁니다.", p0=_short(child)),
                         level="경고")
                cmds.parent(child, world=True)
            cmds.delete(self.null)
        if cmds.objExists(self.trashed_root):
            cmds.delete(self.trashed_root)

        removed = 0
        for dp in self.old_dagposes:
            if cmds.objExists(dp) and not (cmds.listConnections(dp, type="skinCluster") or []):
                cmds.delete(dp)
                removed += 1
        self.log(tr("5. 정리 — 플랫폼 널/구 뼈대 삭제, dagPose 잔재 {p0}개 삭제", p0=removed))

    # ── 6. 마무리(root 이동값, preferredAngle) ─────────────
    def step6_finish(self) -> None:
        root = _short(self.new_root)
        tx, ty, tz = cmds.getAttr(f"{root}.translate")[0]
        if not self.profile.zero_root_translate:
            self.log(tr("6. root 이동값 유지(이 프로파일은 원점 이동을 안 함)"))
        elif abs(tx) + abs(ty) + abs(tz) > 0.00001:
            cmds.setAttr(f"{root}.translate", 0, 0, 0)
            self.log(tr("6. root 이동값 ({p0:.3f}, {p1:.3f}, {p2:.3f}) → 0,0,0 (스킨 메쉬는 따라 이동, 스킨 없는 오브젝트는 제자리)", p0=tx, p1=ty, p2=tz))
        else:
            self.log(tr("6. root 이동값이 이미 0,0,0"))
        n = 0
        pa_list = (self.profile.role_preferred_angle_y(self.hints)
                   if self.profile.role_preferred_angle_y is not None
                   else self.profile.preferred_angle_y)
        for name, val in pa_list:
            if cmds.objExists(name):
                cmds.setAttr(f"{name}.preferredAngleY", val)
                n += 1
        self.log(tr("   preferredAngleY {p0}개 설정", p0=n))

    # ── 7. 이름 정리 ─────────────────────────────────────────
    def step7_rename(self) -> None:
        names = [_short(p) for p in self._new_joints()]
        plan = self.profile.rename_plan(names) if self.profile.rename_plan else []
        done = 0
        for old, new in plan:
            if not cmds.objExists(old):
                continue
            if cmds.objExists(new):
                self.log(tr("이름 정리 건너뜀: {p0} → {p1} (대상 이름이 이미 존재)", p0=old, p1=new),
                         level="경고")
                continue
            cmds.rename(old, new)
            done += 1
        self.log(tr("7. 이름 정리 — {p0}개", p0=done))

    # ── 8. 마커 + 검증 ───────────────────────────────────────
    def step8_marker_and_verify(self) -> None:
        root = _short(self.new_root)
        # rigSource + 축 고정값(스파인·팔·다리 primary/secondary) — 최상위 널이 있으면 널과 이 조인트 양쪽에
        from . import rig_markers as _rm
        _rm.write(self.new_root, self.profile.id, log=lambda m: self.log(m, level="경고"))

        sx, sy, sz = cmds.getAttr(f"{root}.scale")[0]
        if max(abs(sx - 1), abs(sy - 1), abs(sz - 1)) > 1e-4:
            self.log(tr("root scale이 1,1,1이 아닙니다: ({p0:.4f}, {p1:.4f}, {p2:.4f})", p0=sx, p1=sy, p2=sz),
                     level="경고")
        left = cmds.ls(f"*{_OLD_SUFFIX}*") or []
        if left:
            self.log(tr("{p0} 잔재가 남아 있습니다: {p1}", p0=_OLD_SUFFIX, p1=left[:5]), level="경고")
        for job in self.skin_jobs:
            infs = cmds.skinCluster(job["new_sc"], query=True, influence=True) or []
            bad = [i for i in infs if _OLD_RE.search(_short(i))]
            if bad:
                self.log(tr("스킨 {p0}에 구 뼈대 영향이 남아 있습니다: {p1}", p0=_short(job['mesh']), p1=bad[:3]),
                         level="경고")
        cmds.select(root, replace=True)
        self.log(tr("8. 완료 — 마커 {p0}='{p1}', {p2}, 경고 {p3}건", p0=RIG_SOURCE_ATTR, p1=self.profile.id, p2=self._skin_summary(_SKIN_LABEL_DONE), p3=self.warn_count))

    # ── 롤백(0~4A 실패 시) ───────────────────────────────────
    def rollback(self) -> None:
        self.log(tr("롤백을 시작합니다."), level="경고")
        # 임시 메쉬
        for job in self.skin_jobs:
            try:
                if job.get("temp") and cmds.objExists(job["temp"]):
                    cmds.delete(job["temp"])
            except Exception as e:  # noqa: BLE001
                self.log(tr("임시 메쉬 삭제 실패: {p0}", p0=e), level="경고")
        # 복제 뼈대(먼저 지워야 아래의 OLD_TRASH 스캔에 안 섞인다)
        try:
            if self.new_root and cmds.objExists(self.new_root):
                cmds.delete(self.new_root)
        except Exception as e:  # noqa: BLE001
            self.log(tr("복제 뼈대 삭제 실패: {p0}", p0=e), level="경고")
        # 개명 복구 — 사전 점검이 OLD_TRASH 잔재가 없음을 보장하므로 전부 우리 것
        trashed = cmds.ls(f"*{_OLD_SUFFIX}*", long=True) or []
        for path in sorted(trashed, key=_depth, reverse=True):
            try:
                cmds.rename(path, strip_trash_suffix(_short(path)))
            except Exception as e:  # noqa: BLE001
                self.log(tr("이름 복구 실패: {p0} ({p1})", p0=path, p1=e), level="경고")
        # 보호했던 빈 트랜스폼을 원래 부모 밑으로
        for orphan, parent_pure in self.orphans:
            try:
                if not cmds.objExists(orphan):
                    continue
                target = self.null if parent_pure is None else parent_pure
                if target and cmds.objExists(target):
                    cmds.parent(orphan, target)
            except Exception as e:  # noqa: BLE001
                self.log(tr("빈 트랜스폼 복구 실패: {p0} ({p1})", p0=orphan, p1=e), level="경고")
        self.log(tr("롤백 완료 — 씬을 실행 전 상태로 되돌렸습니다."), level="경고")


def run_normalization(root_joint: str, profile_id: str,
                      log: Optional[LogFn] = None, analyzer=None,
                      hints: Optional[Dict[str, object]] = None
                      ) -> NormalizeResult:
    """플랫폼 리그 일반화 실행. UI는 이 함수 하나만 호출한다.

    analyzer/hints는 자체 절차(runner)를 쓰는 프로파일(Mixamo)에 필요하다.
    """
    profile = get_profile(profile_id)
    if profile is None:
        return NormalizeResult(False, tr("등록되지 않은 프로파일: {p0}", p0=profile_id))
    if log is None:
        def log(msg, level="정보"):  # noqa: E306
            print(f"[{level}] {msg}")

    # 소스 드롭다운에서 리그와 맞지 않는 프로파일을 고른 경우 실행하지
    # 않는다 — 예를 들어 Mixamo 리그에 Tripo 절차를 돌리면 뼈대를 새로
    # 만들고 스킨을 다시 붙이면서도 규칙은 하나도 안 맞는다.
    longs = cmds.ls(root_joint, long=True) or []
    if len(longs) != 1:
        return NormalizeResult(False, tr("최상위 노드를 찾을 수 없거나 모호합니다: {p0}", p0=root_joint))
    if not profile.match(_build_context(longs[0], hints)):
        return NormalizeResult(
            False, tr("이 리그는 {p0} 조건과 맞지 않아 실행하지 않습니다. 소스 선택을 확인해 주십시오.", p0=profile.label))

    if profile.runner is not None:
        return profile.runner(longs[0], log, analyzer, hints or {})
    return _Normalizer(longs[0], profile, log).run()


# ══════════════════════════════════════════════════════════════
# Mixamo 정규화 함수(분석기에서 옮겨 옴)
#
# 키 정리 → 리네임 → 오리엔트 초기화 → preferredAngle. 원래
# SkeletonAnalyzer의 메서드였고, self 참조만 인자·일반 이름으로 바꿨다
# (나머지는 원본 그대로). 분석기에는 같은 이름의 껍데기 메서드가 남아 있어
# UI의 기존 호출이 그대로 동작한다.
#   log        메시지를 받는 함수 — 분석기는 "Mixamo 오리엔트 초기화: ..."
#              형식으로 UI 로그에 보낸다(_log_mixamo_orient).
#   raw_log    접두어 없이 UI 로그에 보내는 함수(분석기의 _log_fn) — 리네임
#              충돌 경고("Mixamo 리네이밍: ...")용.
#   guess_side 이름에서 좌우를 판정하는 함수(분석기의 _guess_side).
# ══════════════════════════════════════════════════════════════


def _mx_nolog(msg: str) -> None:
    """log를 안 넘겼을 때 — 아무것도 안 한다."""


def _mx_short_name(node: str) -> str:
    """경로(|)와 네임스페이스(:)를 뗀 순수 짧은 이름(분석기 _short_name과 같음).
    "mixamorig:Hips" → "Hips", "|root|Hips" → "Hips"."""
    return node.split("|")[-1].split(":")[-1]


# Mixamo 원본 이름(사이드/네임스페이스 뗀 순수 짧은 이름) → 우리
# 관례 베이스 이름. Hips는 여기 없음 — 역할 개념상 Pelvis로
# 취급하지만(기존 _PELVIS_PAT 매칭 + root_null 자동 생성 로직이
# 이미 담당) 이름표 자체는 바꾸지 않는다.
MIXAMO_BASE_RENAME_MAP = {
    "Spine": "spine_01",
    "Spine1": "spine_02",
    "Spine2": "spine_03",
    "Neck": "neck",
    "Head": "head",
    "HeadTop_End": "head_end",
    "Shoulder": "clavicle",
    "Arm": "upperArm",
    "ForeArm": "foreArm",
    "Hand": "hand",
    "UpLeg": "thigh",
    "Leg": "calf",
    "Foot": "foot",
    "ToeBase": "toe",
    "Toe_End": "toe_end",
}
# 손가락 4번째 세그먼트(끝단 참조점)는 아래 rename_mixamo_rig의
# _MIXAMO_FINGER_RE 분기에서 별도로 "{finger}_end_{side}"로
# 처리한다(toe_end_{lr}와 동일한 명명 관례) — 이 표엔 없어도 됨.

MIXAMO_FINGER_RE = re.compile(
    r"(?i)^Hand(Thumb|Index|Middle|Ring|Pinky)([1-4])$"
)

def mixamo_clear_keys(root_joint: str,
                      log: Callable[[str], None] = _mx_nolog) -> int:
    """Mixamo에서 받은 캐릭터는 보통 0/1프레임 근처에 애니메이션
    키(값 변화 없는 스텝 — T포즈 고정)가 이미 심어져 있다.
    이후 리네이밍/컴포넌트 분석이 정적인 바인드 포즈를 기준으로
    정확히 동작해야 하므로, root_joint 아래 전체 조인트에서
    실제로 키가 찍힌 프레임을 찾아 전부 지운다.

    예전엔 time=(0,0)/time=(1,1)로 딱 그 두 프레임만 하드코딩
    해서 지웠는데, 실제로는 0.8프레임처럼 정수가 아닌 프레임에도
    키가 남는 경우가 있어서 이 방식으론
    못 잡았다. 이번엔 selectKey(add=True)로 각 채널에 실제
    존재하는 키 시간을 전부 찾아 선택한 뒤, cutKey(animation=
    "keys", clear=True)로 "선택된 키만" 한 번에 지우는 방식
    (제공된 MEL 패턴 그대로)으로 바꿨다 — 특정 프레임
    번호를 하드코딩하지 않으니 0.8이든 다른 어떤 프레임이든
    자동으로 잡힌다. cmds.cutKey(clear=True)를 선택 없이 단독
    호출하는 방식은 재생 헤드를 옮겨야 하는 문제가 있어서
    (cmds.currentTime(0)) 이전에 이미 배제됐던 방식인데,
    selectKey로 먼저 선택해두면 그 문제가 없다.

    커브를 완전히 비우면 Maya가 빈 커브를 자동 정리하면서
    연결이 끊겨 어트리뷰트가 기본값(0,0,0)으로 리셋되는 문제가
    있었다(Pelvis의 translate가 (0, 62.486, -1.289)에서
    (0,0,0)으로 튀어버림 — 실제로 겪은 문제). 그래서
    조인트마다 키를 지우기 직전 translate/rotate를 저장해두고,
    지운 직후 그대로 복원한다(Pelvis뿐 아니라 값이 걸린 모든
    조인트에 동일하게 적용).

    Mixamo 분기 전용 — 컴포넌트 분석("②" 버튼) 시 is_mixamo가
    True일 때만 rename_mixamo_rig보다 먼저 호출한다. 일반 스켈레톤에는 절대 적용하지 않는다 —
    사용자가 의도적으로 잡아둔 애니메이션 키를 실수로 지우면
    안 되기 때문이다.

    Returns:
        키를 지운 조인트 개수.
    """
    import maya.cmds as cmds

    if not cmds.objExists(root_joint):
        return 0

    all_joints = cmds.listRelatives(
        root_joint, allDescendents=True, type="joint", fullPath=True
    ) or []
    all_joints.append(root_joint)

    # translate/rotate뿐 아니라 scale/visibility에도 키가 남는
    # 경우가 있어서(LeftHandMiddle3의
    # scaleX/Y/Z, visibility) 전부 포함한다.
    _channels = ("translateX", "translateY", "translateZ",
                 "rotateX", "rotateY", "rotateZ",
                 "scaleX", "scaleY", "scaleZ", "visibility")

    cleared = 0
    for jnt in all_joints:
        if not cmds.objExists(jnt):
            continue
        if not (cmds.keyframe(jnt, query=True, keyframeCount=True) or 0):
            continue

        _saved_t = cmds.getAttr(f"{jnt}.translate")[0]
        _saved_r = cmds.getAttr(f"{jnt}.rotate")[0]
        _saved_s = cmds.getAttr(f"{jnt}.scale")[0]
        _saved_v = cmds.getAttr(f"{jnt}.visibility")

        # 하드코딩된 프레임 번호 없이, 각 채널에 실제 존재하는
        # 키 시간을 전부 찾아서 selectKey로 누적 선택한다.
        # 이전 조인트 처리에서 선택이 남아있을 가능성에 대비해
        # 시작 전 명시적으로 비운다.
        cmds.selectKey(clear=True)
        _any_selected = False
        for _ch in _channels:
            _plug = f"{jnt}.{_ch}"
            if not cmds.objExists(_plug):
                continue
            _times = cmds.keyframe(_plug, query=True) or []
            for _t in _times:
                cmds.selectKey(_plug, add=True, keyframe=True,
                               time=(_t, _t))
                _any_selected = True

        if _any_selected:
            cmds.cutKey(animation="keys", clear=True)

        if cmds.objExists(jnt):
            cmds.setAttr(f"{jnt}.translate", *_saved_t)
            cmds.setAttr(f"{jnt}.rotate", *_saved_r)
            cmds.setAttr(f"{jnt}.scale", *_saved_s)
            cmds.setAttr(f"{jnt}.visibility", _saved_v)

        cleared += 1

    return cleared

def mixamo_rename_rig(root_joint: str, guess_side: Callable[[str], str],
                      log: Callable[[str], None] = _mx_nolog,
                      raw_log: Optional[Callable[[str], None]] = None) -> int:
    """Mixamo 표준 리그(mixamorig: 네임스페이스)를 우리 관례
    이름으로 실제로 리네이밍한다(별칭 매핑이 아니라 진짜
    cmds.rename() — 확정된 이름 매핑표 기반). 이후로는 평범한
    우리 관례 스켈레톤처럼 기존 동적 이름 로직이 전부 그대로
    재사용된다.

    Hips는 건드리지 않는다(역할 개념상 Pelvis로 취급하되 이름표는
    유지 — 기존 _PELVIS_PAT/root_null 로직이 이미 담당).
    HeadTop_End, 손가락 4번째 세그먼트처럼 매핑표에 없는 순수
    참조점(끝단)은 자동으로 건너뛴다.

    Returns:
        실제로 리네이밍된 조인트 개수.
    """
    import maya.cmds as cmds

    if not cmds.objExists(root_joint):
        return 0

    all_joints = cmds.listRelatives(
        root_joint, allDescendents=True, type="joint", fullPath=True
    ) or []
    all_joints.append(root_joint)

    # 깊은 노드(자식)부터 처리 — 부모를 먼저 리네이밍하면 그
    # 아래 자식들의 fullPath(위에서 미리 뽑아둔 경로 문자열)에
    # 부모의 옛 이름이 포함돼 있어서 무효해진다("mixamorig:Spine"
    # 이 "spine_01"로 바뀌면 ".../mixamorig:Spine/mixamorig:
    # Spine1" 경로가 더는 존재하지 않음). cmds.listRelatives의
    # 반환 순서(대개 부모가 자식보다 먼저)에 기대지 않고, 경로의
    # "|" 개수(깊이)로 내림차순 정렬해서 항상 자식이 부모보다
    # 먼저 리네이밍되도록 강제한다.
    all_joints.sort(key=lambda p: p.count("|"), reverse=True)

    renamed = 0
    for jnt in all_joints:
        if not cmds.objExists(jnt):
            continue
        short = _mx_short_name(jnt)

        side = guess_side(short)
        _side_suffix = f"_{side.lower()}" if side in ("L", "R") else ""

        # 사이드 접두사/접미사 뗀 순수 부위 이름으로 매핑표 조회.
        _side_prefix_re = re.compile(r"(?i)^(left|right)[_.]?")
        _side_suffix_re = re.compile(r"(?i)(?:[_.](l|r)|(left|right))$")
        _bare = _side_prefix_re.sub("", _side_suffix_re.sub("", short))

        _finger_m = MIXAMO_FINGER_RE.match(_bare)
        if _finger_m:
            _finger_name, _seg = _finger_m.group(1).lower(), int(_finger_m.group(2))
            # 이름 조합 순서는 우리 시스템의 기존 관례
            # ({finger}_{side}_{seg:02d}, 예: "thumb_l_01")를
            # 그대로 따른다 — 예전엔 {finger}_{seg:02d}{side}
            # (예: "thumb_01_l")로 사이드/세그먼트 순서가 반대라,
            # _build_arm_fingers가 기대하는 이름과 안 맞아서
            # prtCon이 하나도 안 걸리는 버그가 있었다(실제로 겪은 문제).
            if _seg == 4:
                # 끝단 참조점 — 실제로 이 정확한 이름을 참조하는
                # 코드는 없지만(End_Bone으로만 분류됨), 일관성을
                # 위해 같은 순서를 유지한다.
                _new_short = f"{_finger_name}{_side_suffix}_end"
            else:
                _new_short = f"{_finger_name}{_side_suffix}_{_seg:02d}"
        elif _bare in MIXAMO_BASE_RENAME_MAP:
            _base = MIXAMO_BASE_RENAME_MAP[_bare]
            # spine_01처럼 이미 자체 번호를 포함한 이름은 사이드가
            # 없는 중앙 뼈라 접미사를 안 붙인다.
            _new_short = (
                _base if _bare.startswith(("Spine", "Neck", "Head"))
                else f"{_base}{_side_suffix}"
            )
        else:
            continue  # 매핑표에 없음(HeadTop_End 등) — 건너뜀

        if cmds.objExists(_new_short) and _new_short != short:
            _log_fn = raw_log
            if _log_fn:
                _log_fn(
                    tr("Mixamo 리네이밍: {p0}이 이미 존재해 {p1} 건너뜀", p0=_new_short, p1=short)
                )
            continue

        cmds.rename(jnt, _new_short)
        renamed += 1

    return renamed

# Mixamo 손가락 손 기준. 손의 실제 방향과 T-pose 기준
# 방향의 차이가 이 각도 이상일 때만 손가락을 같이 돌린다 — T-pose 손은 손등이
# 몇 도 기울어 있는 게 보통이라 그런 에셋은 예전과 완전히 같게 둔다.
_MIXAMO_HAND_REL_MIN_DEG = 10.0


def _mx_hand_rotation(hand, a0, a1, fw, lr):
    """T-pose 기준 손(왼손 앞 +X·가로 +Z, 오른손 앞 −X·가로 +Z)을 실제 손으로
    옮기는 회전(행 벡터 관례 R: v_기준 · R = v_실제)과 그 각도(도)."""
    f_a = _v_norm(_v_sub(fw, hand))
    a_a = _v_sub(a1, a0)
    a_a = _v_norm([a_a[k] - _v_dot(a_a, f_a) * f_a[k] for k in range(3)])
    Ba = [f_a, a_a, _v_cross(f_a, a_a)]
    f_c = [1.0, 0.0, 0.0] if lr == "l" else [-1.0, 0.0, 0.0]
    a_c = [0.0, 0.0, 1.0]
    Bc = [f_c, a_c, _v_cross(f_c, a_c)]
    R = _m_mul(_m_t(Bc), Ba)
    tr = R[0][0] + R[1][1] + R[2][2]
    return R, math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))


def _mx_hand_relative_fingers(all_joints, log) -> None:
    """Mixamo 손가락을 손 기준으로.
    - index·middle·ring·pinky: 항상 Tripo·Custom과 같은 손 기준 규칙(X는 다음
      마디, Y는 손 가로 — 오른쪽은 반대, hand_finger_up). 예전엔 프리즈된 월드
      정렬(Y 위)을 그대로 둬서 Tripo와 축이 달랐다. 끝 마디는 부모 방향.
    - 엄지: 지금 관례(xzy/zdown)를 유지하고, 손이 T-pose에서
      _MIXAMO_HAND_REL_MIN_DEG 이상 기울었을 때만 zdown 기준을 손 회전만큼 돌림."""
    by = {_mx_short_name(j): j for j in all_joints}
    _pos = lambda n: cmds.xform(n, q=True, ws=True, t=True)

    def _chain(b):
        ds = cmds.listRelatives(b, allDescendents=True, type="joint", fullPath=True) or []
        return [b] + sorted(ds, key=lambda x: x.count("|"))

    def _orient_chain(ch, oj, up):
        for j in ch:
            kids = cmds.listRelatives(j, children=True, type="joint", fullPath=True) or []
            if kids:
                aim = _v_sub(_pos(kids[0]), _pos(j))
                if _v_len(aim) > 1e-6:
                    _set_world_rot_keep_children(j, aim_frame_vec(oj, aim, up))
                    continue
            par = (cmds.listRelatives(j, parent=True, fullPath=True) or [None])[0]
            if par:
                _set_world_rot_keep_children(
                    j, rot_from_m16(cmds.xform(par, q=True, ws=True, matrix=True)))

    for lr in ("l", "r"):
        hand = by.get(f"hand_{lr}")
        base = {f: by.get(f"{f}_{lr}_01") for f in ("index", "middle", "ring", "pinky", "thumb")}
        seq = [base[f] for f in ("pinky", "ring", "middle", "index") if base[f]]
        if not hand or len(seq) < 2:
            continue
        fw = base["middle"] or seq[len(seq) // 2]
        up = hand_finger_up("finger", lr.upper(), _pos(hand), _pos(seq[0]), _pos(seq[-1]), _pos(fw))
        if up is not None:
            for f in ("index", "middle", "ring", "pinky"):
                if base[f]:
                    _ch = _chain(base[f])
                    _orient_chain(_ch, "xyz",
                                  finger_bend_up(up, [_pos(j) for j in _ch[:3]]))
            log(tr("손가락({p0}) 손 기준 — index·middle·ring·pinky를 Tripo·Custom과 같은 규칙으로", p0=lr.upper()))
        R, ang = _mx_hand_rotation(_pos(hand), _pos(seq[0]), _pos(seq[-1]), _pos(fw), lr)
        if ang >= _MIXAMO_HAND_REL_MIN_DEG and base["thumb"]:
            _orient_chain(_chain(base["thumb"]), "xzy", _m_mul([[0.0, 0.0, -1.0]], R)[0])
            log(tr("엄지({p0}) 손 기준 — 손이 T-pose에서 {p1:.1f}도 기울어 엄지 축도 같이", p0=lr.upper(), p1=ang))


def mixamo_fix_orient(root_joint: str,
                      log: Callable[[str], None] = _mx_nolog) -> dict:
    """Mixamo 표준 리그는 조인트 오리엔트가 완벽하게 정리돼
    있지 않다(회전값이 rotate 채널에 남아있어, jointOrient만
    보고 계산하는 로직이 부정확해짐). 이미 스킨 바인딩된
    조인트에 makeIdentity(rotate freeze)를 그냥 적용하면
    바인드 포즈 참조가 안 따라와서 메시가 틀어져버리므로,
    다음 순서로 안전하게 처리한다(제공된 MEL
    스크립트를 그대로 Python으로 이식):

      1) 각 skinCluster의 가중치를 XML로 백업
      2) 지금 눈에 보이는 포즈 그대로 메시를 복제(형태 고정)
         → 원본 삭제 → 복제본을 원래 이름으로 리네임
      3) dagPose(바인드 포즈) 노드 삭제, segmentScaleCompensate
         켜기(Tripo/Custom 정규화와 같음)
      4) 모든 조인트에 makeIdentity(rotate만) 적용 — 회전을
         jointOrient로 완전히 흡수(진짜 오리엔트 초기화)
      5) 새로 구워진 메시를 새 조인트 방향 기준으로 재바인딩,
         백업해둔 XML 가중치를 그대로 복원

    메시 삭제/재바인딩까지 포함된 파괴적인 작업이라, 반드시
    사용자가 명시적으로 누르는 전용 버튼에서만 호출해야 한다
    (컴포넌트 분석처럼 재실행될 수 있는 흐름에 묶으면 위험 —
    확인 완료).

    Returns:
        {"success": bool, "reason": str(실패 시),
         "mesh_count": int(처리된 메시 개수)}
    """
    import maya.cmds as cmds
    import os

    if not cmds.objExists(root_joint):
        return {"success": False, "reason": tr("{p0}을 찾지 못함", p0=root_joint),
                "mesh_count": 0}

    all_joints = cmds.listRelatives(
        root_joint, allDescendents=True, type="joint", fullPath=True
    ) or []
    all_joints.append(root_joint)

    skin_clusters = []
    for jnt in all_joints:
        _conns = cmds.listConnections(jnt, type="skinCluster") or []
        for _c in _conns:
            if _c not in skin_clusters:
                skin_clusters.append(_c)

    if not skin_clusters:
        return {"success": False, "reason": tr("연결된 스킨 데이터 없음"),
                "mesh_count": 0}

    mesh_list = {}
    influence_lists = {}
    temp_dir = cmds.internalVar(userTmpDir=True)

    for i, sc in enumerate(skin_clusters):
        _geoms = cmds.skinCluster(sc, query=True, geometry=True) or []
        if not _geoms:
            continue
        _mesh_tform = cmds.listRelatives(
            _geoms[0], parent=True, fullPath=True)
        if not _mesh_tform:
            continue
        mesh_list[i] = _mesh_tform[0]

        influence_lists[i] = cmds.skinCluster(
            sc, query=True, influence=True) or []

        _file_name = f"skinBackup_weights_{i}.xml"
        try:
            cmds.deformerWeights(
                _file_name, export=True, deformer=sc, path=temp_dir)
        except Exception as e:
            log(tr("{p0} 가중치 백업 실패: {p1}", p0=sc, p1=e))
            continue

        # [핵심 변경] 복제 없이 원본 메시의 히스토리만 삭제한다
        # — 현재 포즈가 그대로 굳어지고, 찌꺼기(Orig 셰이프,
        # tweak 노드 등)가 Maya 엔진 자체적으로 완벽히 소멸된다.
        # 이름도 안 바뀌므로 XML 복원 시 스킨 훼손 위험이 없다
        # (제공된 최신 MEL 스크립트 반영 — 이전의
        # duplicate+rename+Intermediate 셰이프 정리 방식보다
        # 훨씬 단순하고 안전하다).
        try:
            cmds.delete(mesh_list[i], constructionHistory=True)
        except Exception:
            pass

    _dag_poses = cmds.listConnections(all_joints, type="dagPose") or []
    _dag_poses = list(set(_dag_poses))
    if _dag_poses:
        try:
            cmds.delete(_dag_poses)
        except Exception:
            pass

    for jnt in all_joints:
        if cmds.objExists(f"{jnt}.segmentScaleCompensate"):
            try:
                cmds.setAttr(f"{jnt}.segmentScaleCompensate",
                             1)
            except Exception:
                pass
        try:
            cmds.makeIdentity(jnt, apply=True, translate=False,
                              rotate=True, scale=False,
                              normal=False, preserveNormals=True)
        except Exception as e:
            log(tr("{p0} 오리엔트 초기화 실패: {p1}", p0=jnt, p1=e))

    # 전체 프리즈만으로는 Mixamo 원본 바인드 포즈의 축 관례가
    # 그대로 얼어붙어서, 우리 RP IK 솔버 파이프라인이 암묵적으로
    # 기대하는 축과 안 맞아 180도 가까이 뒤집힌 해를 고르는
    # 문제가 있었다(실제로 진단한 문제 — dot product
    # 로 확인된 축 반전). 그래서 thigh/calf 등 IK 솔버에 직접
    # 관여하는 관절과, hand/thumb/clavicle처럼 다른 관례가
    # 필요한 관절들을, joint -e -oj(오리엔트 재계산) +
    # -ch(자식 보정)로 명시적으로 순서대로 재오리엔트한다
    # (제공된 MEL 스크립트 그대로 반영 — 정확히 이
    # 순서로 처리해야 부모→자식 순서가 꼬이지 않는다).
    # spine_01을 맨 먼저(최우선) 재오리엔트한다 — _find_vector_
    # offset()이 spine_01의 월드 축을 감지해 _SPINE_AXIS_TABLE
    # (12개 표준 조합)을 조회하는데, Mixamo 원본 바인드 포즈의
    # 척추 축이 이 표준 조합 어디에도 깔끔하게 안 맞아서 매번
    # "미정의 → 폴백"으로 빠지는 문제가 있었다(실제로 겪은 문제 — Pelvis/Spine/Head가 부자연스럽게 정렬됨). 이제
    # thigh/calf 등과 똑같이 명시적으로 재오리엔트해서, spine_01
    # 의 월드 축 자체를 우리 표준 관례로 강제 정렬시킨다.
    _reorient_targets = [
        ("spine_01", "yxz", "xup"),
        ("thigh_l", "xyz", "xdown"), ("thigh_r", "xyz", "xdown"),
        ("calf_l", "xyz", "xdown"), ("calf_r", "xyz", "xdown"),
        ("toe_end_l", None, None), ("toe_end_r", None, None),
        ("clavicle_l", "xyz", "yup"),
        ("hand_l", None, None),
        ("thumb_l_01", "xzy", "zdown"),
        ("thumb_l_end", None, None),
        ("clavicle_r", "xyz", "xup"),
        ("hand_r", None, None),
        ("thumb_r_01", "xzy", "zdown"),
        ("thumb_r_end", None, None),
    ]
    for _short_name, _oj, _sao in _reorient_targets:
        _matches = [j for j in all_joints if _mx_short_name(j) == _short_name]
        for _jnt in _matches:
            if not cmds.objExists(_jnt):
                continue
            try:
                if _oj is None:
                    cmds.joint(_jnt, edit=True, orientJoint="none",
                              children=True)
                else:
                    cmds.joint(_jnt, edit=True, orientJoint=_oj,
                              secondaryAxisOrient=_sao, children=True)
            except Exception as e:
                log(tr("{p0} 재오리엔트 실패: {p1}", p0=_short_name, p1=e))
    try:
        _mx_hand_relative_fingers(all_joints, log)
    except Exception as e:  # noqa: BLE001
        log(tr("손가락 손 기준 처리 실패(예전 그대로 둠): {p0}", p0=e))

    _processed = 0
    for i, _mesh in mesh_list.items():
        if not _mesh:
            continue
        _infs = influence_lists.get(i) or []
        if not _infs:
            continue

        cmds.select(_infs, replace=True)
        cmds.select(_mesh, add=True)

        _new_sc_array = cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, normalizeWeights=1,
            weightDistribution=0, maximumInfluences=5,
            obeyMaxInfluences=True, dropoffRate=4,
            removeUnusedInfluence=False)

        if _new_sc_array:
            _new_sc = _new_sc_array[0]
            _file_name = f"skinBackup_weights_{i}.xml"
            # XML에 저장된 셰이프 이름과 현재 메시의 셰이프 이름이
            # 100% 동일하므로(복제 없이 원본 그대로 히스토리만
            # 지웠기 때문) shape을 명시해서 완벽하게 복원한다
            # (제공된 최신 MEL 스크립트 반영).
            _shapes = cmds.listRelatives(
                _mesh, shapes=True, noIntermediate=True) or []
            try:
                if _shapes:
                    cmds.deformerWeights(
                        _file_name, im=True, method="index",
                        deformer=_new_sc, shape=_shapes[0], path=temp_dir)
                else:
                    cmds.deformerWeights(
                        _file_name, im=True, method="index",
                        deformer=_new_sc, path=temp_dir)
            except Exception:
                log(
                    tr("{p0} 웨이트 복원 실패 — 자동 바인딩 상태로 남았습니다. 스킨 페인트로 손봐 주십시오.", p0=_mesh))

            _full_path = os.path.join(temp_dir, _file_name)
            try:
                cmds.sysFile(_full_path, delete=True)
            except Exception:
                pass

            _processed += 1

    # 오리엔트 초기화가 여기까지 성공적으로 끝났다는 건 이 리그가
    # Mixamo라는 뜻이니, root_joint에 마커 어트리뷰트를 남긴다 —
    # 지금까지는 is_mixamo 판정이 뼈 이름의 "mixamorig:" 네임
    # 스페이스 흔적에만 의존했는데, 오리엔트 초기화(리네이밍 포함)
    # 이후 플러그인을 껐다 켜면 그 흔적이 사라져서 더는 감지가
    # 안 되는 문제가 있었다(실제로 지적된 문제). 이
    # 마커로 재시작 이후에도 계속 감지할 수 있게 한다. Extra
    # Attributes에만 조용히 존재하고 Channel Box엔 안 보이는 게
    # 의도된 동작(사용자가 실수로 건드릴 일 없는 순수 내부
    # 플래그).
    try:
        if not cmds.attributeQuery("mixamoRig", node=root_joint, exists=True):
            cmds.addAttr(root_joint, longName="mixamoRig",
                        attributeType="bool")
        cmds.setAttr(f"{root_joint}.mixamoRig", True)
    except Exception as e:
        log(tr("mixamoRig 마커 어트리뷰트 설정 실패: {p0}", p0=e))

    cmds.select(root_joint, replace=True)
    return {"success": True, "reason": "", "mesh_count": _processed}

# Mixamo는 팔/다리 뼈가 완전 직선(프리퍼 앵글 없음)이라, IK RP
# 솔버가 어느 방향으로 굽힐지 판단 못 하는 특이점(singularity)
# 문제가 있다. 각 뼈에 미리 살짝 굽힘 방향 힌트(preferredAngle)
# 를 심어서 해결한다(제공된 값 그대로 — Arm은 L/R이
# 부호가 반대(90/-90)로 거울 대칭이지만, Leg는 L/R 둘 다 같은
# 부호(-90)라는 점에 주의 — 임의로 대칭시키지 않고 그대로 둔다).
MIXAMO_PREFERRED_ANGLES = {
    "upperArm_l": ("Y", -90), "foreArm_l": ("Y", -90), "hand_l": ("Y", -90),
    "upperArm_r": ("Y", -90), "foreArm_r": ("Y", -90), "hand_r": ("Y", -90),
    "thigh_l": ("Y", -90), "calf_l": ("Y", -90), "foot_l": ("Y", -90),
    "toe_l": ("Y", -90), "toe_end_l": ("Y", -90),
    "thigh_r": ("Y", -90), "calf_r": ("Y", -90), "foot_r": ("Y", -90),
    "toe_r": ("Y", -90), "toe_end_r": ("Y", -90),
}

def mixamo_set_preferred_angles(log: Callable[[str], None] = _mx_nolog) -> int:
    """_MIXAMO_PREFERRED_ANGLES 표에 있는 각 뼈에 preferredAngle
    값을 설정한다. 씬에 그 이름의 뼈가 없으면(예: ball 있는
    구조라 toe_end가 없는 경우) 조용히 건너뛴다.

    rename_mixamo_rig로 이미 확정된 우리 관례 이름(upperArm_l
    등)을 그대로 참조하므로, fix_mixamo_orient(오리엔트 초기화)
    이후에 호출해야 한다 — 오리엔트가 아직 안 잡힌 상태에서
    먼저 실행하면 의미가 없다.

    Returns:
        값을 설정한 뼈 개수.
    """
    import maya.cmds as cmds

    _applied = 0
    for _bone, (_axis, _value) in MIXAMO_PREFERRED_ANGLES.items():
        if not cmds.objExists(_bone):
            continue
        _attr = f"{_bone}.preferredAngle{_axis}"
        if not cmds.objExists(_attr):
            continue
        try:
            cmds.setAttr(_attr, _value)
            _applied += 1
        except Exception as e:
            log(tr("{p0} 설정 실패: {p1}", p0=_attr, p1=e))

    return _applied


# ══════════════════════════════════════════════════════════════
# Mixamo 프로파일(어댑터)
#
# Mixamo의 검증된 절차(위의 mixamo_* 함수 — 분석기에서 옮겨 옴)를 기존 UI와
# 같은 순서로 "그대로 호출"만 한다(재작성 안 함).
#   키 정리 → 리네임 → 오리엔트 초기화(스킨 재바인딩, mixamoRig 마커)
#   → preferredAngle
# 기존 흐름은 키 정리/리네임이 ②에, 오리엔트가 ③에 나뉘어 있어서 ③을
# ②보다 먼저 누르면 리네임 전 이름으로 오리엔트가 돌았다. 여기서는 한
# 번에 순서대로 처리한다. ②의 Mixamo 분기는 그대로 두며, 이미 끝난
# 리그에서 다시 돌아도 바뀌는 게 없다.
# 감지/완료 판정은 분석기가 ①에서 이미 한 결과(is_mixamo /
# mixamo_orient_done)를 hints로 받아 그대로 쓴다.
# ══════════════════════════════════════════════════════════════
def _mixamo_match(ctx: SkeletonContext) -> bool:
    return bool(ctx.hints.get("is_mixamo"))


def _mixamo_is_done(ctx: SkeletonContext) -> bool:
    return bool(ctx.hints.get("mixamo_done"))


def _mixamo_run(root_long: str, log: LogFn, analyzer,
                hints: Dict[str, object]) -> NormalizeResult:
    tag = tr("Mixamo 일반화")

    def L(msg: str, level: str = "정보") -> None:
        try:
            log(f"{tag}: {msg}", level=level)
        except TypeError:
            log(f"{tag}: {msg}")

    if analyzer is None:
        return NormalizeResult(False, tr("Mixamo 일반화에는 분석기 인스턴스가 필요합니다."))
    try:
        _mlog = getattr(analyzer, "_log_mixamo_orient", _mx_nolog)
        n = mixamo_clear_keys(root_long, log=_mlog)
        L(tr("1. 키 데이터 정리 — {p0}개 조인트", p0=n))
        n = mixamo_rename_rig(root_long, analyzer._guess_side, log=_mlog,
                              raw_log=getattr(analyzer, "_log_fn", None))
        L(tr("2. 리네임 — {p0}개 조인트", p0=n))
        res = mixamo_fix_orient(root_long, log=_mlog) or {}
        if not res.get("success"):
            reason = res.get("reason", "")
            L(tr("3. 오리엔트 초기화 실패: {p0}", p0=reason), level="오류")
            return NormalizeResult(False, tr("오리엔트 초기화 실패: {p0}", p0=reason))
        L(tr("3. 오리엔트 초기화 — 메시 {p0}개 재바인딩", p0=res.get('mesh_count', 0)))
        n = mixamo_set_preferred_angles(log=_mlog)
        L(tr("4. preferredAngle — {p0}개 뼈", p0=n))
        from . import rig_markers as _rm
        _rm.write(root_long, "mixamo", mixamo=True, log=lambda m: L(m, level="경고"))
        L(tr("5. 완료 — 마커 {p0}='mixamo'", p0=RIG_SOURCE_ATTR))
    except Exception as e:  # noqa: BLE001
        L(tr("실패 — {p0}", p0=e), level="오류")
        L(traceback.format_exc(), level="오류")
        return NormalizeResult(False, str(e))

    # ①이 Hips를 Pelvis로 직접 개명하기 때문에, 입력칸의 원래 이름
    # (mixamorig:Hips)으로는 ①을 다시 돌릴 수 없다. 개명된 이름으로
    # 다시 들어가도록 UI에 알려준다.
    return NormalizeResult(True, new_root=str(hints.get("pelvis") or ""))


MIXAMO_PROFILE = RigProfile(
    id="mixamo",
    label="Mixamo",
    match=_mixamo_match,
    is_done=_mixamo_is_done,
    runner=_mixamo_run,
    order=10,
)
register_profile(MIXAMO_PROFILE)


# ══════════════════════════════════════════════════════════════
# Custom 프로파일(Fab 등 마켓 모델 — 조인트에 회전 로컬값이 남은 리그)
#
# 감지: ② 컴포넌트 분석의 Joint Orient 진단(회전값이 0이 아닌 조인트)
# 개수가 1 이상이고 다른 플랫폼(Mixamo, Tripo)에 해당하지 않을 때. 개수는
# UI가 지금 ①이 가리키는 root 밑의 조인트만 세서 hints로 넘긴다.
# 실행: 아직 구현 전 — 감지와 UI까지만 연결된 상태라, ③을 누르면 씬을
# 건드리지 않고 안내만 한다. 다음 단계에서 엔진(보호
# 확장, 바인드 포즈 확인, 역할 기반 오리엔트, 애드본)을 넣는다.
# ══════════════════════════════════════════════════════════════
_CUSTOM_EYE_RE = re.compile(r"(?i)eye")
_CUSTOM_END_RE = re.compile(r"(?i)end")
_CUSTOM_NECK_RE = re.compile(r"(?i)neck")
_CUSTOM_HEAD_RE = re.compile(r"(?i)head")


def _custom_orient_rules(order: Sequence[str],
                         hints: Dict[str, object]) -> List[tuple]:
    """② 컴포넌트(역할) → 오리엔트 규칙. Tripo 규칙과 같은 값이지만 이름이
    아니라 역할로 붙인다. -ch 없이 조인트 하나씩, order(위에서 아래) 순서.

    몸통
      root            자식 중 pelvis(또는 COG)만 남기고 zxy/ydown
      pelvis, COG     none(떼어낸 채로 — 월드 정렬)
      spine(마지막 제외), neck   yxz/xup,  마지막 spine  none
      head            월드 정렬,  눈·end 본  none
      clavicle, 위팔, 아래팔     xyz/yup(L), xyz/ydown(R),  hand  none
      손가락·엄지(마지막 제외)  손 기준(aim_hand) — 보조축을 월드 축 대신 손에서
                          뽑는다. 손가락은 손 가로 방향(새끼 → 검지, 오른쪽은
                          반대), 엄지는 손바닥 쪽. T-pose에선 예전 zup/zdown·
                          ydown/yup과 거의 같고, 손이 기울어진 모델에서도 손에
                          대해 같은 축. 기준을 못 구하면 예전 월드 규칙.
      손가락(마지막 제외)        xyz/zup(L), xyz/zdown(R)
      엄지(마지막 제외)          xyz/ydown(L), xyz/yup(R),  마지막  none
      허벅지, 종아리, 발         xyz/xdown,  ball·toe  월드 정렬
      트위스트, 분류 안 된 조인트(ik_ 등)  none
    분기점: 다음 본을 이름으로 지정하므로 다른 자식에 영향받지 않는다.
    애드본(extra)
      체인 루트 ~ 끝 직전  X → 다음 본. 보조축은
                          · 이름에 skirt/dress/hair → 붙어 있는 몸 뼈를 중심으로 한
                            시계방향 접선(_addbone_tangent)
                          · 나머지 → 체인 방향과 가장 수직인 월드 축, 오른쪽은 _R_SAO
      끝 본, 단일 본        none(부모 방향)
    """
    comps = list(hints.get("components") or [])
    order_set = set(order)
    role: Dict[str, tuple] = {}
    root_name = None
    root_keep = None

    def _nxt(lst, i):
        return lst[i + 1] if i + 1 < len(lst) else None

    # 손 기준 손가락 오리엔트용 — 좌우별 손 뼈와 손가락 첫마디
    _hand_of: Dict[str, str] = {}
    _finger_base: Dict[str, Dict[str, str]] = {}
    for c in comps:
        _js = list(c.get("joints") or [])
        if c.get("type") == "limb" and c.get("name") == "arm" and len(_js) >= 3:
            _hand_of[c.get("side", "C")] = _js[2]
        elif c.get("type") == "finger" and _js:
            _fk = (c.get("name", "") or "").replace("finger_", "")
            _finger_base.setdefault(c.get("side", "C"), {})[_fk] = _js[0]

    def _hand_refs(side):
        """(손, 손 가로 시작, 손 가로 끝, 손 앞 대상) — 새끼 → 검지, 손 → 중지.
        없으면 있는 손가락 중 양 끝으로 대신하고, 그래도 안 되면 None."""
        hand = _hand_of.get(side)
        fb = _finger_base.get(side, {})
        seq = [fb[k] for k in ("pinky", "ring", "middle", "index") if k in fb]
        if not hand or len(seq) < 2:
            return None
        fwd = fb.get("middle") or seq[len(seq) // 2]
        return (hand, seq[0], seq[-1], fwd)

    for c in comps:
        t = c.get("type", "")
        side = c.get("side", "C")
        name = c.get("name", "")
        notes = c.get("notes", "") or ""
        js = list(c.get("joints") or [])
        if not js:
            continue
        arm_sao = "yup" if side == "L" else "ydown"
        if t == "root":
            j = js[0]
            if notes in ("pelvis", "COG"):
                role[j] = ("detach_none", j)
                if notes == "COG" or root_keep is None:
                    root_keep = j
            elif j in order_set:
                # root 타입에는 GlobalScale 대상(조인트가 아닌 널)도 들어올 수
                # 있어서, 실제 뼈대에 있는 조인트만 root로 인정한다.
                root_name = j
        elif t == "spine":
            for i, j in enumerate(js):
                role[j] = (("aim_orient", j, js[i + 1], "yxz", "xup", True)
                           if i < len(js) - 1 else ("none", j, False))
        elif t == "head":
            body = [j for j in js if not (_CUSTOM_EYE_RE.search(j)
                                          or _CUSTOM_END_RE.search(j))]
            for j in js:
                if _CUSTOM_EYE_RE.search(j) or _CUSTOM_END_RE.search(j):
                    role[j] = ("none", j, False)
                elif _CUSTOM_HEAD_RE.search(j) and not _CUSTOM_NECK_RE.search(j):
                    role[j] = ("world_align", (j,), (0.0, 0.0, 0.0))
                else:
                    role[j] = ("aim_orient", j, _nxt(body, body.index(j)),
                               "yxz", "xup", True)
        elif t == "limb" and name == "clavicle":
            for j in js:
                role[j] = ("aim_orient", j, None, "xyz", arm_sao, False)
        elif t == "limb" and name == "arm":
            for i, j in enumerate(js):
                role[j] = (("aim_orient", j, _nxt(js, i), "xyz", arm_sao, False)
                           if i < 2 else ("none", j, False))
        elif t == "limb" and name == "leg":
            for i, j in enumerate(js):
                role[j] = (("aim_orient", j, _nxt(js, i), "xyz", "xdown", False)
                           if i < 3 else ("world_align", (j,), (90.0, -90.0, 0.0)))
        elif t == "finger":
            _kind = "thumb" if "thumb" in name else "finger"
            if _kind == "thumb":
                sao = "ydown" if side == "L" else "yup"
            else:
                sao = "zup" if side == "L" else "zdown"
            _refs = _hand_refs(side)
            for i, j in enumerate(js):
                if i == len(js) - 1:
                    role[j] = ("none", j, False)
                elif _refs:
                    # 손 기준 — 월드 축 대신 손의 실제 방향에서
                    # 보조축을 뽑아, 팔·손이 기울어진 모델에서도 손가락 축이 손에
                    # 대해 항상 같다. 못 구하면 계산 단계에서 sao(월드 규칙)로.
                    role[j] = ("aim_hand", j, js[i + 1], _kind, side, _refs, sao, tuple(js[:3]))
                else:
                    role[j] = ("aim_orient", j, js[i + 1], "xyz", sao, False)
            # Cup Bone — hand와 손가락 01 사이 뼈들. 각자 다음 뼈
            # (다음 Cup Bone 또는 손가락 01)를 향하고, 보조축은 그 손가락 01~03 굽힘
            # 평면(손가락과 같은 계산) — Cup Bone을 굽히면 손가락과 같은 방향으로 말린다.
            _cups = [cj for cj in (c.get("sub_joints") or []) if cj]
            if _cups and js:
                _seq = _cups + [js[0]]
                for i, cj in enumerate(_cups):
                    if _refs:
                        role[cj] = ("aim_hand", cj, _seq[i + 1], _kind, side, _refs, sao,
                                    tuple(js[:3]))
                    else:
                        role[cj] = ("aim_orient", cj, _seq[i + 1], "xyz", sao, False)
        elif t == "twist":
            for j in js:
                role[j] = ("none", j, False)
        elif t == "extra":
            # 애드본: 단일 본·체인 끝 본은 none(부모 방향),
            # 나머지는 X가 다음 본을 향하고 보조축은 몸 둘레 시계방향 접선
            # (치마·드레스·머리) 또는 체인 방향과 가장 수직인 월드 축(그 외).
            # 계산 단계에서 실제 위치로 구한다.
            key = (name + " " + " ".join(js)).lower()
            op = ("aim_auto" if any(w in key for w in _TANGENT_ADDBONE_KEYS)
                  else "aim_perp")
            for i, j in enumerate(js):
                role[j] = ((op, j, js[i + 1], js[0], js[-1], side)
                           if i < len(js) - 1 else ("none", j, False))

    if root_name:
        role[root_name] = ("aim_orient", root_name, root_keep, "zxy", "ydown", True)

    rules: List[tuple] = []
    for j in order:
        if j in role:
            rules.append(role[j])
        else:
            rules.append(("none", j, False))
    return rules


def _custom_preferred_angles(hints: Dict[str, object]) -> List[Tuple[str, float]]:
    """② 컴포넌트(역할)로 preferredAngleY를 정한다.
    Tripo 목록(upperarm/lowerarm/hand, thigh/calf/foot/ball → Y -90)과 같은
    값을 이름 대신 역할로 붙인다 — 오리엔트 규칙이 Tripo와 같아서 같은 값이
    그대로 맞는다. 팔은 컴포넌트의 앞 3개, 다리는 전부(ball·toe 중 하나든 둘 다든)."""
    out: List[Tuple[str, float]] = []
    for c in hints.get("components") or []:
        if c.get("type") != "limb":
            continue
        js = list(c.get("joints") or [])
        if c.get("name") == "arm":
            out += [(j, -90.0) for j in js[:3]]
        elif c.get("name") == "leg":
            # 다리 컴포넌트 전부 — 발 다음에 ball과 toe가 둘 다 있으면 5개(예전엔 앞 4개만이라 toe가
            # '설정 안 됨'으로 남았다). 끝 본(toe_end 등)은 ②가 End_Bone으로 빼므로 여기 없다.
            out += [(j, -90.0) for j in js]
    return out


def _custom_match(ctx: SkeletonContext) -> bool:
    # 오리엔트가 클리어인 리그 — UI가 "③ Custom 일반화 (선택)"으로 사용자가 직접 고른 경우에만(감지에는 안 씀)
    if ctx.hints.get("custom_optional"):
        return True
    try:
        return int(ctx.hints.get("local_rot_count") or 0) > 0
    except (TypeError, ValueError):
        return False


def _custom_run(root_long: str, log: LogFn, analyzer,
                hints: Dict[str, object]) -> NormalizeResult:
    return _Normalizer(root_long, CUSTOM_PROFILE, log, hints).run()


# ══════════════════════════════════════════════════════════════
# 3ds Max Biped(러프판) — Blender판 0.14.5 규칙. ③ 1차: 이름 정리·뿌리·끝마디 삭제 →
# UI가 ①②를 다시 돌리고 ③ 2차: Custom과 같은 엔진(바닥 맞추기는 안 함).
# 이름 규칙은 core/biped.py(순수 함수, 시험: riso_dev_tools/test_biped_rename.py).
# ══════════════════════════════════════════════════════════════
def _biped_renamed(root_long: Optional[str]) -> bool:
    from . import biped as _bp
    return bool(root_long) and cmds.attributeQuery(_bp.RENAMED_ATTR, node=root_long, exists=True)


def _biped_match(ctx: SkeletonContext) -> bool:
    from . import biped as _bp
    return any(_bp.is_biped_name(n) for n in ctx.names) or _biped_renamed(ctx.root)


def _biped_run(root_long: str, log: LogFn, analyzer,
               hints: Dict[str, object]) -> NormalizeResult:
    from . import biped as _bp
    if not _biped_renamed(root_long):
        top, renamed, removed = _bp.cleanup_in_scene(root_long, log)
        if not cmds.attributeQuery(_bp.RENAMED_ATTR, node=top, exists=True):
            cmds.addAttr(top, longName=_bp.RENAMED_ATTR, attributeType="bool", defaultValue=True)
        log(tr("3ds Max Biped 1차: 이름 정리 {p0}개, 뿌리·끝마디 삭제 {p1}개 — ①② 다시 실행 후 일반화를 이어서 합니다",
               p0=renamed, p1=removed))
        return NormalizeResult(True, new_root=_short(top), new_root_long=top, rerun=True)
    return _Normalizer(root_long, BIPED_PROFILE, log, hints).run()


CUSTOM_PROFILE = RigProfile(
    id="custom",
    label="Custom",
    match=_custom_match,
    runner=_custom_run,
    order=30,
    check_bind_pose=True,
    zero_root_translate=False,
    role_orient=lambda order, hints: _custom_orient_rules(order, hints),
    role_preferred_angle_y=lambda hints: _custom_preferred_angles(hints),
    exact_weights=True,
    skin_swap=True,
    ground_align=True,
)
register_profile(CUSTOM_PROFILE)

BIPED_PROFILE = RigProfile(
    id="biped",
    label="3ds Max Biped",
    match=_biped_match,
    runner=_biped_run,
    order=25,                       # Custom(30)보다 먼저 — Biped도 회전값이 있어 Custom 조건에 맞는다
    check_bind_pose=True,
    zero_root_translate=False,
    role_orient=lambda order, hints: _custom_orient_rules(order, hints),
    role_preferred_angle_y=lambda hints: _custom_preferred_angles(hints),
    exact_weights=True,
    skin_swap=True,
    ground_align=False,             # Blender판과 같이 바닥 맞추기는 Custom만
)
register_profile(BIPED_PROFILE)


# ══════════════════════════════════════════════════════════════
# 게임 에셋(Genshin · Honkai: Star Rail · Honkai Impact 3rd · Zenless Zone Zero).
# ①이 정리(바인드 복귀 · 웨이트 없는 뼈 삭제 · RISO 이름 · 감싸는 노드 삭제)를 끝내 두므로
# ③은 Custom과 같은 엔진이다. 다른 점은 바닥 맞추기의 발 범위(ground_foot_tree)와 로그 이름(게임 이름).
# ══════════════════════════════════════════════════════════════
def _foot_tree(foot, all_joints, components):
    """발 뼈(짧은 이름) + 그 아래 모든 조인트, 프랍 뼈 제외. all_joints는 long 이름."""
    props = {j for c in components if c.get("type") == "prop" for j in (c.get("joints") or [])}
    out = {f for f in foot if f not in props}
    for j in all_joints:
        parts = j.split("|")
        if parts[-1] in props:
            continue
        if any(p in out for p in parts[:-1]) and not any(p in props for p in parts[:-1]):
            out.add(parts[-1])
    return out


def _game_key(root_long: Optional[str]) -> str:
    from .game_assets import scene as _gs
    m = _gs.markers(root_long) if root_long else None
    return str((m or {}).get("game") or "").upper()


def _game_match(ctx: SkeletonContext) -> bool:
    from .game_assets import scene as _gs
    return bool(ctx.root) and _gs.already_cleaned(ctx.root) is not None


def _game_run(root_long: str, log: LogFn, analyzer,
              hints: Dict[str, object]) -> NormalizeResult:
    from dataclasses import replace
    from . import game_assets as _ga
    label = _ga.label_of(_game_key(root_long)) or GAME_PROFILE.label
    return _Normalizer(root_long, replace(GAME_PROFILE, label=label), log, hints).run()


GAME_PROFILE = RigProfile(
    id="game",
    label="Game Asset",
    match=_game_match,
    runner=_game_run,
    order=5,                        # 맨 앞 — ①의 게임 에셋 표시가 있으면 다른 감지(Biped · Custom)보다 먼저
    check_bind_pose=True,
    zero_root_translate=False,
    role_orient=lambda order, hints: _custom_orient_rules(order, hints),
    role_preferred_angle_y=lambda hints: _custom_preferred_angles(hints),
    exact_weights=True,
    skin_swap=True,
    ground_align=True,
    ground_foot_tree=True,
)
register_profile(GAME_PROFILE)
