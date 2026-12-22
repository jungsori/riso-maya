# -*- coding: utf-8 -*-
"""core/game_assets/scene.py — 게임 에셋 ① 정리(Maya 씬 작업).

Blender판은 ①(정리) · ②(이름표로 보이는 읽기 창) · ③(실제 이름 바꾸기)로 나눴지만, Maya판은 ①에서 이름까지
정리한다(소리 결정, 2026-12-22). 그래서 ②는 바뀐 이름으로 그대로 분석하고, ③은 일반화(바닥 맞추기 등)만 한다.

① 순서
  1. 스켈레톤 노드의 애니메이션 커브 삭제(Maya로 들여오면 포즈 키가 남는 파일이 있음)
  2. 바인드 포즈로 되돌리기 — 스킨 영향 조인트는 bindPreMatrix의 역행렬 위치로, 나머지는 지금 로컬 그대로 부모를 따라감.
     지금 포즈를 바인드로 굳히지는 않는다(절대 금지). 덤프로 확인: Blender 레스트와 0.015cm 이내.
  3. 지워질 노드에 붙은 메쉬를 밖으로 — 스킨 메쉬는 월드로(조인트 아래면 이중 변환), 붙어 따라가는 메쉬는
     살아남는 조상 조인트로(월드 위치 그대로)
  4. 스켈레톤 중간의 트랜스폼(Star Rail의 Main · joint_face 등)을 같은 자리의 조인트로 — Blender에서는 모두 뼈였다
  5. 게임 규칙의 정리 계획대로 삭제(자식은 살아남는 부모로) · Root 정리 · Honkai 3rd 부모 바로잡기
  6. 이름 정리(게임 규칙의 이름표) — Maya 이름은 FBXASC 코드를 되돌려 규칙에 넣는다
  7. Biped 뿌리(Bip001) · 끝마디(_end, 자식 · 웨이트 없음) 삭제 — Blender판 ③과 같은 마무리
  8. Root에 표시를 남긴다(게임 · 정리 완료 · 프랍 · 컨트롤 없는 얼굴 묶음) — ②가 분석기에 넘겨 줌
전체가 한 번의 실행 취소(Ctrl+Z)로 돌아간다.
"""
import json

from . import module_of, label_of, detect
from .names import decode, encode, short
from . import _biped_names as biped

ROOT = "root"
SRC_ROOT = "Root"                         # 원본 게임 파일의 루트 이름 — ①에서 ROOT로 바꾼다
MARK_GAME = "riso_game"                  # 어느 게임인지(키)
MARK_CLEANED = "riso_game_cleaned"       # ① 정리를 마쳤는지
MARK_PROPS = "riso_game_props"           # 메쉬가 붙은(몸 뼈가 아닌) 조인트 — 프랍(JSON 목록)
MARK_NO_CTRL = "riso_game_no_ctrl"       # 컨트롤 없이 뼈만 두는 묶음의 맨 위(얼굴 등, JSON 목록)

PROBE = None    # 진단용(크기 진단 스크립트가 넣음) — 단계마다 불린다. 평소에는 None


def _probe(label):
    if PROBE is not None:
        try:
            PROBE(label)
        except Exception:  # noqa: BLE001
            pass


_FACE_ROOTS = {"STARRAIL": lambda mod, names, par: [mod.FACE_ROOT] if mod.FACE_ROOT in names else []}


def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(skeleton_analyzer와 같은 방식). 실패해도 한국어로 동작."""
    try:
        from ...utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text


# ── 씬 읽기 ────────────────────────────────────────────────
def _cmds():
    import maya.cmds as cmds
    return cmds


def _long(n):
    r = _cmds().ls(n, long=True) or []
    return r[0] if r else None


def _uuid(n):
    r = _cmds().ls(n, uuid=True) or []
    return r[0] if r else None


def _by_uuid(u):
    r = _cmds().ls(u, long=True) or [] if u else []
    return r[0] if r else None


def _parent(n):
    p = _cmds().listRelatives(n, parent=True, fullPath=True) or []
    return p[0] if p else None


def _kids(n, **kw):
    return _cmds().listRelatives(n, children=True, fullPath=True, **kw) or []


def _shapes(n):
    return _cmds().listRelatives(n, shapes=True, fullPath=True, noIntermediate=False) or []


def _is_joint(n):
    return _cmds().nodeType(n) == "joint"


def _is_mesh_xf(n):
    cmds = _cmds()
    return cmds.nodeType(n) == "transform" and any(cmds.nodeType(s) == "mesh" for s in _shapes(n))


def _is_skinned(xf):
    cmds = _cmds()
    for s in _shapes(xf):
        if cmds.nodeType(s) == "mesh" and (cmds.ls(cmds.listHistory(s, pruneDagObjects=True) or [],
                                                   type="skinCluster") or []):
            return True
    return False


def _has_joint_below(n):
    return bool(_cmds().listRelatives(n, allDescendents=True, type="joint", fullPath=True) or [])


def assembly_top(node):
    """입력 노드 → 그 노드가 든 맨 위 DAG 노드(long)."""
    cur = _long(node)
    while cur:
        p = _parent(cur)
        if not p:
            return cur
        cur = p
    return None


def _skeleton_nodes(top):
    """맨 위 노드 아래의 스켈레톤 노드, 부모 먼저 순서 — 조인트, 아래에 조인트가 있는 셰이프 없는 트랜스폼,
    그리고 스켈레톤 노드 바로 아래의 셰이프 없는 빈 트랜스폼(Star Rail JawupeerEnd_M처럼 FBX 끝마디가 트랜스폼으로
    들어온 것 — Blender에서는 뼈였다. 놓치면 ③이 '조인트 밑에 다른 오브젝트'로 보고 바닥 맞추기를 건너뛴다).
    맨 위 노드 바로 아래에 같은 이름의 조인트가 있으면(Genshin — Maya에서는 맨 위도 조인트) 맨 위는 담는 그릇일 뿐 —
    Blender의 아마추어 오브젝트에 해당해 목록에서 뺀다. (목록, 그릇 또는 None)"""
    cmds = _cmds()
    container = None
    if any(short(k) == short(top) and _is_joint(k) for k in _kids(top)):
        container = top
    out = []
    seen = set()
    st = [top]
    while st:
        n = st.pop(0)
        if n != container:
            empty_xf = cmds.nodeType(n) == "transform" and not _shapes(n)
            under_skel = empty_xf and _parent(n) in seen      # 스켈레톤 노드(조인트 · 조인트가 될 트랜스폼) 바로 아래
            if _is_joint(n) or (empty_xf and (_has_joint_below(n) or under_skel)):
                out.append(n)
                seen.add(n)
            else:
                continue
        st[0:0] = [k for k in _kids(n) if cmds.nodeType(k) in ("joint", "transform")]
    return out, container


def _weighted_influences():
    """웨이트가 0보다 큰 영향 조인트(uuid)와 {조인트 uuid: bindPreMatrix}(스킨이 여럿이면 처음 것)."""
    cmds = _cmds()
    weighted, bpm = set(), {}
    for sc in cmds.ls(type="skinCluster") or []:
        for j in cmds.skinCluster(sc, q=True, weightedInfluence=True) or []:
            u = _uuid(j)
            if u:
                weighted.add(u)
        for idx in cmds.getAttr(sc + ".matrix", multiIndices=True) or []:
            src = cmds.listConnections("{}.matrix[{}]".format(sc, idx), source=True, destination=False) or []
            if not src:
                continue
            u = _uuid(src[0])
            if u and u not in bpm:
                bpm[u] = cmds.getAttr("{}.bindPreMatrix[{}]".format(sc, idx))
    return weighted, bpm


# ── 1 · 2 애니메이션 커브 · 바인드 복귀 ─────────────────────────
def delete_anim_curves(nodes):
    cmds = _cmds()
    curves = set()
    for n in nodes:
        curves.update(cmds.listConnections(n, type="animCurve", source=True, destination=False) or [])
    curves = [c for c in curves if cmds.objExists(c)]
    if curves:
        cmds.delete(curves)
    return len(curves)


def return_to_bind(nodes, bpm, tol=1e-4):
    """스킨 영향 조인트를 bindPreMatrix 역행렬(바인드 때 월드)로 — 부모부터. 영향이 아닌 노드는 로컬 그대로라
    부모를 따라 저절로 바인드 자리로 간다. 옮긴 조인트 수."""
    import maya.api.OpenMaya as om
    cmds = _cmds()
    moved = 0
    for n in sorted(nodes, key=lambda x: x.count("|")):
        u = _uuid(n)
        if u not in bpm or not _is_joint(n):
            continue
        want = om.MMatrix(bpm[u]).inverse()
        cur = om.MMatrix(cmds.xform(n, q=True, ws=True, matrix=True))
        if max(abs(want.getElement(r, c) - cur.getElement(r, c)) for r in range(4) for c in range(4)) <= tol:
            continue
        cmds.xform(n, ws=True, matrix=[want.getElement(r, c) for r in range(4) for c in range(4)])
        moved += 1
    return moved


# ── 조인트 옮기기(중간 트랜스폼 없이) ─────────────────────────────
# Maya의 parent(월드 유지)는 계산된 로컬에 아주 작은 기울어짐(shear)만 있어도 조인트가 담을 수 없다고 보고
# transformN을 끼운다. 게임 FBX는 바인드 행렬에 소수점 오차가 있고 위에 스케일 100이 걸려 있어 이것이 생긴다
# (2026-12-22 Genshin — Bip001을 지우고 Pelvis를 Root로 옮길 때). 그래서 새 로컬을 직접 계산해 기울어짐을 빼고
# (회전은 직교로, 크기는 축 길이로) relative로 옮긴 뒤 translate · jointOrient · scale에 써 넣는다(rotate는 0).
# Maya 조인트 로컬 = S · R(rotate) · R(jointOrient), 행 = 축(행 벡터, XYZ) — 덤프로 확인(차 8.5e-7).
import math as _math


def _mul4(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def _inv_affine(m):
    a = [[m[r * 4 + c] for c in range(3)] for r in range(3)]
    det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
           + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    inv = [[(a[(c + 1) % 3][(r + 1) % 3] * a[(c + 2) % 3][(r + 2) % 3]
             - a[(c + 1) % 3][(r + 2) % 3] * a[(c + 2) % 3][(r + 1) % 3]) / det for c in range(3)] for r in range(3)]
    t = m[12:15]
    ti = [-sum(t[k] * inv[k][c] for k in range(3)) for c in range(3)]
    return [inv[0][0], inv[0][1], inv[0][2], 0.0, inv[1][0], inv[1][1], inv[1][2], 0.0,
            inv[2][0], inv[2][1], inv[2][2], 0.0, ti[0], ti[1], ti[2], 1.0]


def _decompose(m):
    """로컬 행렬 → (translate, jointOrient(도, XYZ), scale). 기울어짐은 버린다."""
    rows = [list(m[r * 4:r * 4 + 3]) for r in range(3)]
    sc = [_math.sqrt(sum(v * v for v in r)) or 1.0 for r in rows]
    x = [v / sc[0] for v in rows[0]]
    y = [v / sc[1] for v in rows[1]]
    d = sum(a * b for a, b in zip(x, y))
    y = [b - d * a for a, b in zip(x, y)]
    ny = _math.sqrt(sum(v * v for v in y)) or 1.0
    y = [v / ny for v in y]
    z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
    if sum(a * b for a, b in zip(z, rows[2])) < 0:      # 거울(음수 스케일) — z축 크기를 음수로
        sc[2] = -sc[2]
    sb = max(-1.0, min(1.0, -x[2]))
    b = _math.asin(sb)
    if abs(sb) < 0.999999:
        a = _math.atan2(y[2], z[2])
        c = _math.atan2(x[1], x[0])
    else:                                                # 짐벌 — c를 0으로 두고 a만
        a = _math.atan2(-z[1], y[1])
        c = 0.0
    return list(m[12:15]), [_math.degrees(a), _math.degrees(b), _math.degrees(c)], sc


def _reparent_joint(child, parent):
    """조인트를 월드 위치 그대로 parent 아래로 — 중간 트랜스폼 없이. 옮긴 조인트(long)."""
    cmds = _cmds()
    w = cmds.xform(child, q=True, ws=True, matrix=True)
    pw = cmds.xform(parent, q=True, ws=True, matrix=True)
    loc = _mul4(w, _inv_affine(pw))
    if _is_joint(parent) and cmds.getAttr(child + ".segmentScaleCompensate"):
        ps = cmds.getAttr(parent + ".scale")[0]           # 부모 스케일을 되돌리는 inverseScale만큼 앞쪽에 곱해 둔다
        for r in range(3):
            for c in range(3):
                loc[r * 4 + c] *= ps[c]
    cu = _uuid(child)
    cmds.parent(child, parent, relative=True)
    child = _by_uuid(cu)
    _link_inverse_scale(child)
    _set_local(child, loc)
    return child


_XF_CHANNELS = ("translateX", "translateY", "translateZ", "rotateX", "rotateY", "rotateZ",
                "scaleX", "scaleY", "scaleZ", "shearXY", "shearXZ", "shearYZ")
_MOVE_FAILED = []     # 월드 행렬을 되돌리지 못한 노드(로그용)


def _move_xf(node, parent=None):
    """조인트가 아닌 노드(메쉬 등)를 parent 아래로(None이면 월드로) — 월드 행렬을 직접 되돌려 둔다.
    조인트(스케일 100인 그릇 아래) 밑의 메쉬를 Maya parent로 빼면 스케일이 빠져 1/100이 된다
    (2026-12-22 크기 진단: Body 월드 스케일 100 → 1, 메쉬 높이 175 → 1.75)."""
    cmds = _cmds()
    m = cmds.xform(node, q=True, ws=True, matrix=True)
    u = _uuid(node)
    # 잠긴 채널이 있으면 Maya parent가 스케일을 보정하지 못하고, xform도 경고만 내고 넘어간다
    # (2026-12-22 크기 진단 — Genshin 메쉬 7개 모두 월드 스케일 100 → 1). 잠시 풀고 다시 잠근다.
    locked = [a for a in _XF_CHANNELS if cmds.getAttr("{}.{}".format(node, a), lock=True)]
    for a in locked:
        cmds.setAttr("{}.{}".format(node, a), lock=False)
    if parent:
        cmds.parent(node, parent)
    else:
        cmds.parent(node, world=True)
    n = _by_uuid(u)
    cmds.xform(n, ws=True, matrix=m)
    for a in locked:
        cmds.setAttr("{}.{}".format(n, a), lock=True)
    got = cmds.xform(n, q=True, ws=True, matrix=True)
    if max(abs(x - y) for x, y in zip(m, got)) > 1e-4 * max(1.0, max(abs(v) for v in m)):
        _MOVE_FAILED.append(short(n))
    return n


def _move(node, parent):
    """조인트는 _reparent_joint, 그 밖(메쉬 등)은 _move_xf(월드 행렬 그대로)."""
    if _is_joint(node):
        return _reparent_joint(node, parent)
    return _move_xf(node, parent)


def _link_inverse_scale(j):
    """부모가 조인트면 부모.scale → 자식.inverseScale 연결(relative로 옮기면 Maya가 이어 주지 않는다 —
    2026-12-22 RISO 진단: Pelvis · PelvisTwist_CF_A01 inverseScale 끊김). 부모가 조인트가 아니면 끊고 값을 1로."""
    cmds = _cmds()
    p = _parent(j)
    src = cmds.listConnections(j + ".inverseScale", source=True, destination=False, plugs=True) or []
    if p and _is_joint(p):
        if not src or _uuid(src[0].split(".")[0]) != _uuid(p):
            cmds.connectAttr(p + ".scale", j + ".inverseScale", force=True)
    else:
        # 연결만 끊으면 값(예: 그릇 스케일 100)이 그대로 남는다. 지금은 segmentScaleCompensate가 꺼져 있어
        # 티가 안 나도, ③이 그것을 켜면 그 아래 뼈대 전체가 1/100이 된다(2026-12-22 Genshin ③). 1로 되돌린다.
        if src:
            cmds.disconnectAttr(src[0], j + ".inverseScale")
        if not cmds.getAttr(j + ".inverseScale", lock=True):
            cmds.setAttr(j + ".inverseScale", 1.0, 1.0, 1.0)


def _set_local(j, loc):
    """조인트 로컬 행렬을 translate · jointOrient · scale로(rotate · rotateAxis · shear는 0)."""
    cmds = _cmds()
    t, jo, sc = _decompose(loc)
    cmds.setAttr(j + ".rotate", 0.0, 0.0, 0.0)
    cmds.setAttr(j + ".rotateAxis", 0.0, 0.0, 0.0)
    cmds.setAttr(j + ".jointOrient", jo[0], jo[1], jo[2])
    cmds.setAttr(j + ".scale", sc[0], sc[1], sc[2])
    cmds.setAttr(j + ".shear", 0.0, 0.0, 0.0)
    cmds.setAttr(j + ".translate", t[0], t[1], t[2])


def _unit_rows(m):
    """월드 행렬에서 스케일을 1로(축 방향 · 위치는 그대로, 기울어짐도 뺌)."""
    t, jo, _sc = _decompose(m)
    a, b, c = [_math.radians(v) for v in jo]
    ca, sa, cb, sb, cc, sc_ = _math.cos(a), _math.sin(a), _math.cos(b), _math.sin(b), _math.cos(c), _math.sin(c)
    # R = Rx(a) · Ry(b) · Rz(c) (행 벡터)
    r0 = [cb * cc, cb * sc_, -sb]
    r1 = [sa * sb * cc - ca * sc_, sa * sb * sc_ + ca * cc, sa * cb]
    r2 = [ca * sb * cc + sa * sc_, ca * sb * sc_ - sa * cc, ca * cb]
    if _sc[2] < 0:                                       # 거울이면 z축 방향을 그대로 둔다
        r2 = [-v for v in r2]
    return r0 + [0.0] + r1 + [0.0] + r2 + [0.0] + list(t) + [1.0]


def _free_name(name, log):
    """뼈가 쓸 이름을 비운다 — 같은 이름의 메쉬(무기 메쉬 'Weapon' 등)가 있으면 메쉬를 '{이름}_Mesh'로 바꾼다.
    Maya는 메쉬와 뼈가 이름을 함께 쓰므로 뼈 이름을 우선한다(스킨 연결은 이름과 무관). 비었으면 True,
    메쉬가 아닌 노드가 쓰고 있으면 아무것도 바꾸지 않고 False."""
    cmds = _cmds()
    found = cmds.ls(name, long=True) or []
    if not found:
        return True
    if not all(_is_mesh_xf(n) for n in found):
        return False
    for u in [_uuid(n) for n in found]:
        new, k = name + "_Mesh", 2
        while cmds.ls(new):
            new, k = "{}_Mesh{}".format(name, k), k + 1
        cmds.rename(_by_uuid(u), new)
        log(tr("게임 에셋 이름 정리: 뼈와 이름이 겹쳐 메쉬 '{p0}'의 이름을 '{p1}'로 바꿨습니다", p0=name, p1=new))
    return not cmds.ls(name)


def _mesh_samples(meshes, step_max=60):
    """스킨 메쉬마다 정점 몇 개의 월드 위치 — 바꾸기 전후 비교용."""
    cmds = _cmds()
    out = {}
    for m in meshes:
        try:
            n = cmds.polyEvaluate(m, vertex=True) or 0
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(n, int) or n <= 0:
            continue
        idx = sorted(set(int(i * (n - 1) / max(1, step_max - 1)) for i in range(min(n, step_max))))
        out[_uuid(m)] = [(i, cmds.xform("{}.vtx[{}]".format(m, i), q=True, ws=True, t=True)) for i in idx]
    return out


def _max_moved(samples):
    cmds = _cmds()
    worst = 0.0
    for u, pts in samples.items():
        m = _by_uuid(u)
        if not m:
            continue
        for i, a in pts:
            b = cmds.xform("{}.vtx[{}]".format(m, i), q=True, ws=True, t=True)
            worst = max(worst, _math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b))))
    return worst


def remove_container(root, top, log):
    """그릇(맨 위 노드 — Blender의 아마추어 오브젝트 자리)을 지우고 Root를 맨 위로. 그릇에 스케일(FBX 단위의 100 등)이
    있으면 조인트 위치는 그대로 두고 월드 스케일을 1로(스케일이 위치값으로 들어가 cm 단위가 됨) 바꾼다.
    스킨은 바인드 포즈(①에서 원래 바인드로 되돌린 뒤)에서 bindPreMatrix만 새 조인트 기준으로 맞춘다 — 위치가
    같아서 메쉬는 움직이지 않는다(지금 포즈를 바인드로 굳히는 것이 아님 — Tripo ③의 스킨 연결 교체와 같은 방식).
    붙어 따라가는(스킨 아닌) 메쉬는 월드 행렬을 되돌려 둔다. 정점 위치를 전후로 비교해 로그에 남긴다. 새 Root(long)."""
    cmds = _cmds()
    ru = _uuid(root)
    joints = [root] + (cmds.listRelatives(root, allDescendents=True, type="joint", fullPath=True) or [])
    joints.sort(key=lambda x: x.count("|"))
    order = [_uuid(j) for j in joints]                   # 경로는 Root를 옮기면 바뀐다 — uuid로 따라간다
    world = {_uuid(j): cmds.xform(j, q=True, ws=True, matrix=True) for j in joints}
    target = {u: _unit_rows(m) for u, m in world.items()}
    parent_of = {}
    for j in joints:
        p = _parent(j)
        parent_of[_uuid(j)] = _uuid(p) if (p and _is_joint(p) and _uuid(p) in world) else None
    rigid = []
    for n in cmds.listRelatives(root, allDescendents=True, type="transform", fullPath=True) or []:
        if not _is_joint(n):
            rigid.append((_uuid(n), cmds.xform(n, q=True, ws=True, matrix=True)))
    skinned = sorted({(cmds.listRelatives(g, parent=True, fullPath=True) or [g])[0]
                      for sc in (cmds.ls(type="skinCluster") or [])
                      for g in (cmds.skinCluster(sc, q=True, geometry=True) or [])})
    samples = _mesh_samples(skinned)
    sx = _math.sqrt(sum(v * v for v in world[ru][0:3]))

    # Root를 맨 위로(relative — 값만 두고 옮김, 바로 아래에서 다시 씀), 위에서부터 로컬을 새로 씀
    cmds.parent(root, world=True, relative=True)
    _link_inverse_scale(_by_uuid(ru))
    for u in order:
        n = _by_uuid(u)
        pu = parent_of.get(u)
        loc = _mul4(target[u], _inv_affine(target[pu])) if pu else target[u]
        _set_local(n, loc)
    for u in order:                                     # 모든 조인트 inverseScale을 부모에 맞춤(맨 위 Root는 1)
        _link_inverse_scale(_by_uuid(u))
    # 스킨 — bindPreMatrix를 새 월드의 역행렬로(바인드 포즈 그대로라 메쉬는 안 움직임)
    nb = 0
    for sc in cmds.ls(type="skinCluster") or []:
        infl = []
        for idx in cmds.getAttr(sc + ".matrix", multiIndices=True) or []:
            src = cmds.listConnections("{}.matrix[{}]".format(sc, idx), source=True, destination=False) or []
            if not src or _uuid(src[0]) not in world:
                continue
            plug = "{}.bindPreMatrix[{}]".format(sc, idx)
            if cmds.listConnections(plug, source=True, destination=False):
                continue
            cmds.setAttr(plug, *cmds.getAttr(src[0] + ".worldInverseMatrix[0]"), type="matrix")
            infl.append(src[0])
            nb += 1
        if infl:
            try:                                       # Go to Bind Pose용 새 bindPose(옛 것은 지운 뼈를 가리킴)
                old = cmds.listConnections(sc + ".bindPose", source=True, destination=False) or []
                dp = cmds.dagPose(infl, bindPose=True, save=True)
                cmds.connectAttr(dp + ".message", sc + ".bindPose", force=True)
                for o in old:
                    if cmds.objExists(o) and not cmds.listConnections(o + ".message", destination=True, source=False):
                        cmds.delete(o)
            except Exception as e:  # noqa: BLE001
                log(tr("새 bindPose를 만들지 못했습니다(Go to Bind Pose만 영향): {p0}", p0=e))
    for u, m in rigid:                                 # 붙어 따라가는 메쉬 — 월드 행렬 그대로
        n = _by_uuid(u)
        if n:
            cmds.xform(n, ws=True, matrix=m)
    # 그릇 지우기 — 남은 자식(조인트 아닌 것)은 월드로
    if top and cmds.objExists(top):
        for k in _kids(top):
            if _is_joint(k):
                cmds.parent(k, world=True, relative=True)
            else:
                _move_xf(k, None)
        for sc in set(cmds.listConnections(top, type="skinCluster") or []):
            cmds.skinCluster(sc, e=True, removeInfluence=top)
        cmds.delete(top)
    moved = _max_moved(samples)
    log(tr("게임 에셋 정리: 맨 위 '{p0}'(스케일 {p1:g})을 지우고 root를 맨 위로 — 조인트 스케일 1(cm), 스킨 영향 {p2}개 "
           "bindPreMatrix 갱신, 메쉬 정점 어긋남 최대 {p3:.5f}", p0=short(top), p1=sx, p2=nb, p3=moved))
    if moved > 1e-3:
        log(tr("메쉬가 {p0:.4f}만큼 어긋났습니다 — 이 캐릭터는 알려 주십시오.", p0=moved))
    return _by_uuid(ru)


# ── 4 트랜스폼 → 조인트 ──────────────────────────────────────
def _to_joint(xf, name):
    """트랜스폼을 같은 자리의 조인트로 바꾼다 — 같은 부모 아래에 로컬 행렬 그대로 만들고(회전은 jointOrient로),
    자식을 옮긴다. 월드 행렬이 같아 Maya가 중간 트랜스폼을 끼우지 않는다(월드에 만든 뒤 스케일 100인 부모 아래로
    옮기면 transformN이 생긴다 — 2026-12-22 Genshin). 형제 순서도 지킨다. 새 조인트(long)."""
    cmds = _cmds()
    par = _parent(xf)
    sibs = _kids(par) if par else (cmds.ls(assemblies=True, long=True) or [])
    idx = sibs.index(xf) if xf in sibs else None
    m = cmds.xform(xf, q=True, objectSpace=True, matrix=True)
    kids = _kids(xf)
    tmp, i = "riso_game_tmp_joint", 0
    while cmds.objExists(tmp):                     # 씬에 없는 이름으로(짧은 이름이 겹치면 경로를 못 찾음)
        i += 1
        tmp = "riso_game_tmp_joint%d" % i
    j = cmds.createNode("joint", name=tmp, parent=par) if par else cmds.createNode("joint", name=tmp)
    j = _long(j)
    cmds.xform(j, objectSpace=True, matrix=m)
    cmds.makeIdentity(j, apply=True, rotate=True)
    ju = _uuid(j)
    for k in kids:
        _move(k, _by_uuid(ju))
    cmds.delete(xf)
    j = _by_uuid(ju)
    j = _long(cmds.rename(j, name))
    if idx is not None and par:
        cmds.reorder(j, front=True)
        cmds.reorder(j, relative=idx)
    return j


# ── 본체 ───────────────────────────────────────────────────
def _marked(node, attr):
    """표시(attr)가 있는 노드 — 자기 · 조상(위로) · 바로 아래 자식 순으로 찾는다. ① 계층 검사가 Root 위에
    글로벌 스케일 널을 만들 수 있어서 맨 위 노드만 보면 놓친다."""
    cmds = _cmds()
    cur = _long(node) if node else None
    first = cur
    while cur:
        if cmds.attributeQuery(attr, node=cur, exists=True):
            return cur
        cur = _parent(cur)
    for k in (_kids(first) if first else []):
        if cmds.attributeQuery(attr, node=k, exists=True):
            return k
    return None


def already_cleaned(node):
    """① 정리를 마친 게임 에셋이면 그 Root(long), 아니면 None."""
    return _marked(node, MARK_CLEANED)


def markers(root):
    """②가 분석기에 넘길 값 — {game, twist_tree, no_ctrl_roots, prop_names}. 게임 에셋이 아니면 None."""
    cmds = _cmds()
    top = _marked(root, MARK_GAME)
    if not top:
        return None

    def _list(attr):
        if not cmds.attributeQuery(attr, node=top, exists=True):
            return []
        try:
            return list(json.loads(cmds.getAttr("{}.{}".format(top, attr)) or "[]"))
        except ValueError:
            return []
    return {"game": cmds.getAttr("{}.{}".format(top, MARK_GAME)) or "",
            "twist_tree": True, "no_ctrl_roots": tuple(_list(MARK_NO_CTRL)), "prop_names": set(_list(MARK_PROPS))}


def _set_str(node, attr, value):
    cmds = _cmds()
    if not cmds.attributeQuery(attr, node=node, exists=True):
        cmds.addAttr(node, longName=attr, dataType="string")
    cmds.setAttr("{}.{}".format(node, attr), value, type="string")


def prepare(node, log=lambda m: None, game=None):
    """① 게임 에셋 정리. 게임 에셋이 아니면 None(아무것도 안 바꿈). 이미 정리했으면 그 Root.
    정리하면 새 Root(long). game(키)을 주면 이름 감지 대신 그 게임 규칙으로(UI의 Game 선택)."""
    cmds = _cmds()
    done = already_cleaned(node)
    if done:
        return done
    top = assembly_top(node)
    if not top:
        return None
    nodes, _container = _skeleton_nodes(top)
    if not nodes:
        return None
    dec = {n: decode(short(n)) for n in nodes}
    game = (game or "").upper() or detect(list(dec.values()))
    if not game or module_of(game) is None:
        return None
    cmds.undoInfo(openChunk=True, chunkName="RISO game asset cleanup")
    try:
        return _prepare(game, top, nodes, log)
    finally:
        cmds.undoInfo(closeChunk=True)


def _prepare(game, top, nodes, log):
    """맨 위 노드(top)는 지우지 않고 그릇으로 남긴다 — Blender의 아마추어 오브젝트에 해당한다. FBX 단위 때문에
    스케일 100이 걸린 파일이 있어(Genshin), 조인트를 그 밖(월드)으로 빼면 Maya가 위치를 지키려고 transformN을
    끼운다(2026-12-22 소리 Maya 2022 테스트). 그래서 조인트는 절대 월드로 빼지 않고 그릇 안에서만 옮기며, Root도
    그릇 바로 아래에 만든다. 그릇은 ① 계층 검사에서 GlobalScale 대상(Root의 부모)이 된다."""
    cmds = _cmds()
    mod = module_of(game)
    top_u = _uuid(top)
    del _MOVE_FAILED[:]
    log(tr("게임 에셋 감지: {p0} — ① 정리를 시작합니다", p0=label_of(game)))

    # 이름(되돌린 이름) ↔ uuid — 이름이 바뀌고 노드가 옮겨져도 uuid로 따라간다
    uid = {}
    for n in nodes:
        uid.setdefault(decode(short(n)), _uuid(n))
    # 원본의 Root → root(RISO 관례). 여기서는 규칙에 넣을 이름만 바꾸고, 노드 이름은 6 이름 정리에서 바꾼다
    # (지금 바꾸면 이미 받아 둔 경로가 어긋난다)
    if SRC_ROOT in uid and ROOT not in uid and uid[SRC_ROOT] != top_u:
        uid = {(ROOT if k == SRC_ROOT else k): u for k, u in uid.items()}
    by_uid = {u: k for k, u in uid.items()}

    def cur(name):
        return _by_uuid(uid.get(name))

    def parents_now():
        out = {}
        for name, u in uid.items():
            n = _by_uuid(u)
            if not n:
                continue
            p = _parent(n)
            out[name] = by_uid.get(_uuid(p)) if p else None
        return out

    # 1 · 2 — 키 삭제, 바인드 복귀
    nk = delete_anim_curves(nodes)
    if nk:
        log(tr("게임 에셋 정리: 애니메이션 커브 {p0}개 삭제", p0=nk))
    weighted_u, bpm = _weighted_influences()
    nb = return_to_bind(nodes, bpm)
    if nb:
        log(tr("게임 에셋 정리: 조인트 {p0}개를 바인드 포즈로 되돌렸습니다(지금 포즈를 바인드로 굳히지 않음)", p0=nb))

    # ① 전체에서 메쉬가 움직이면 안 된다 — 바인드 복귀 뒤부터 끝까지 정점 위치를 비교한다
    skinned_all = sorted({(cmds.listRelatives(g, parent=True, fullPath=True) or [g])[0]
                          for sc in (cmds.ls(type="skinCluster") or [])
                          for g in (cmds.skinCluster(sc, q=True, geometry=True) or [])})
    samples_all = _mesh_samples(skinned_all)

    names = list(uid)
    par = parents_now()
    weighted = {by_uid[u] for u in weighted_u if u in by_uid}
    # 붙어 따라가는(스킨 아닌) 메쉬가 직접 달린 조인트 중 몸 뼈가 아닌 것 — 프랍 후보(Blender판 mesh_bones와 같음)
    mesh_bones = set()
    for name in names:  # noqa: B007
        n = cur(name)
        if n and _is_joint(n) and any(_is_mesh_xf(k) and not _is_skinned(k) for k in _kids(n)):
            if not mod.is_core(name):
                mesh_bones.add(name)
    try:
        dels, wraps = mod.plan_cleanup(names, par, weighted, sorted(mesh_bones))
    except TypeError:
        dels, wraps = mod.plan_cleanup(names, par, weighted)
    top_name = decode(short(top))
    if uid.get(top_name) == top_u:                 # 맨 위가 스켈레톤 목록에 들었으면(감싸는 노드로 계획돼도) 남긴다
        dels = [n for n in dels if n != top_name]
        wraps = [n for n in wraps if n != top_name]
    gone = set(dels) | set(wraps)

    def alive_parent(name):
        p = par.get(name)
        while p is not None and p in gone:
            p = par.get(p)
        return p

    _probe("2 바인드 복귀 뒤")
    # 3 — 지워질 노드(그릇 포함)에 달린 스켈레톤 아닌 자식: 스킨 메쉬는 월드로, 나머지는 살아남는 조상으로(나중에)
    rehome = []
    nm = 0
    holders = [cur(g) for g in gone] + [top]
    for h in holders:
        if not h:
            continue
        for k in _kids(h):
            if _uuid(k) in by_uid:
                continue
            ku = _uuid(k)
            nm += 1
            if _is_skinned(k):
                _move_xf(k, None)
            else:
                hn = by_uid.get(_uuid(h))
                want = alive_parent(hn) if hn else None
                _move_xf(k, None)
                rehome.append((ku, want))

    if _MOVE_FAILED:
        log(tr("메쉬 {p0}개의 월드 위치 · 크기를 되돌리지 못했습니다: {p1}", p0=len(_MOVE_FAILED),
               p1=", ".join(_MOVE_FAILED[:6])))
    _probe("3 메쉬 밖으로")
    # 4 — 살아남는 스켈레톤 트랜스폼 → 조인트(Main은 Root가 없을 때 Root로)
    made = []
    for name in names:
        n = cur(name)
        if name in gone or not n or _is_joint(n) or uid.get(name) == top_u:
            continue
        new_name = name
        if game == "STARRAIL" and name == mod.MAIN and ROOT not in uid:
            new_name = ROOT
        j = _to_joint(n, encode(new_name))
        uid[name] = _uuid(j)
        made.append(new_name)
    by_uid = {u: k for k, u in uid.items()}
    if made:
        log(tr("게임 에셋 정리: 트랜스폼 {p0}개를 같은 자리의 조인트로 바꿨습니다({p1})",
               p0=len(made), p1=", ".join(made[:6]) + (" …" if len(made) > 6 else "")))

    _probe("4 트랜스폼→조인트")
    # 5 — 삭제(자식은 살아남는 부모로, 감싸는 노드 아래는 Root로)
    for g in list(dels) + list(wraps):
        n = cur(g)
        if not n:
            continue
        newp = alive_parent(g)
        for k in _kids(n, type="joint"):
            kn = by_uid.get(_uuid(k))
            if kn is None or kn in gone:
                continue
            target = (cur(newp) if newp else None) or _by_uuid(top_u)
            _move(k, target)
    _probe("5a 자식 옮김")
    for sc in cmds.ls(type="skinCluster") or []:          # 웨이트 0인 영향 — 스킨에서 먼저 빼고 지운다
        infl = set(_uuid(i) for i in (cmds.skinCluster(sc, q=True, influence=True) or []))
        for g in gone:
            if uid.get(g) in infl:
                cmds.skinCluster(sc, e=True, removeInfluence=cur(g))
    _probe("5b 영향 빼기")
    for g in gone:
        n = cur(g)
        if n and cmds.objExists(n):
            cmds.delete(n)
    if gone:
        log(tr("게임 에셋 정리: 웨이트 없는 노드 {p0}개 · 감싸는 노드 {p1}개 삭제(얼굴 · 몸 · 프랍은 유지)",
               p0=len(dels), p1=len(wraps)))

    _probe("5c 삭제")
    if game == "STARRAIL" and mod.MAIN in uid and ROOT not in uid and mod.MAIN not in gone:
        uid[ROOT] = uid.pop(mod.MAIN)               # 4에서 이미 Root라는 조인트가 됨 — Blender판처럼 Main → Root
    root_name = ROOT if ROOT in uid and ROOT not in gone and cur(ROOT) else None
    # Root — 원점의 웨이트 없는 Root 아래로 맨 위 조인트를 모은다(Star Rail은 Main이 Root)
    top = _by_uuid(top_u)
    if root_name is None:                          # 그릇 바로 아래, 로컬 0 — 그릇이 원점이면 Root도 원점
        r = cmds.createNode("joint", name=ROOT, parent=top)
        uid[ROOT] = _uuid(r)
        root_name = ROOT
        log(tr("게임 에셋 정리: 원점에 웨이트 없는 'root' 조인트를 만들었습니다"))
    by_uid = {u: k for k, u in uid.items()}
    r = cur(root_name)
    if _parent(r) != top:
        _move(r, top)
    r_u = uid[root_name]
    for name in list(uid):
        n = cur(name)
        if n and name != root_name and uid[name] != top_u and _parent(n) == top:
            _move(n, _by_uuid(r_u))
    if game == "HONKAI3":                         # Biped 'Triangle Pelvis' 꺼짐 형식 — 부모만 바로잡는다
        for s in "LR":
            for child, want in (("Bip001 %s Thigh" % s, "Bip001 Pelvis"),
                                ("Bip001 %sUpArmTwist" % s, "Bip001 %s UpperArm" % s)):
                c, w = cur(child), cur(want)
                if c and w and _parent(c) != w:
                    _move(c, w)

    _probe("5d Root 정리")
    # 3(마무리) — 붙어 따라가는 메쉬를 살아남는 조상(없으면 Root)으로
    for ku, want in rehome:
        k = _by_uuid(ku)
        t = cur(want) if want else None
        if k:
            _move(k, t or _by_uuid(r_u))
    if nm:
        log(tr("게임 에셋 정리: 지운 노드에 달려 있던 메쉬를 밖으로 옮겼습니다(스킨 메쉬는 월드, 붙은 메쉬는 남는 조상)"))

    _probe("3' 붙은 메쉬 옮김")
    # 6 — 이름 정리
    names = [k for k in uid if cur(k)]
    par = parents_now()
    mp = mod.rename_map(names, par)
    nr = 0
    r = _by_uuid(r_u)
    if short(r) != ROOT:                            # 원본 Root → root
        _free_name(ROOT, log)
        cmds.rename(r, ROOT)
        nr += 1
    for old, new in mp.items():
        n = cur(old)
        if not n or short(n) == encode(new) or uid.get(old) == top_u:
            continue
        if not _free_name(encode(new), log):       # 메쉬가 아닌 다른 노드와 이름이 겹치면 — 짧은 이름이 모호해져 그대로 둔다
            log(tr("게임 에셋 이름 정리: '{p0}'이 이미 있어 '{p1}'은 그대로 둡니다", p0=new, p1=short(n)))
            continue
        cmds.rename(n, encode(new))
        nr += 1
    final = {decode(short(_by_uuid(u))): u for u in uid.values() if _by_uuid(u) and u != top_u}
    log(tr("게임 에셋 이름 정리: {p0}개 → RISO 이름(몸 · 손가락 · 트위스트 · 보조 뼈)", p0=nr))

    _probe("6 이름 정리")
    # 7 — Biped 뿌리 · 끝마디 삭제
    removed = []
    for name in [k for k in final if biped.is_biped_root(k)]:
        n = _by_uuid(final[name])
        p = _parent(n)
        for k in _kids(n):
            _move(k, p or _by_uuid(top_u))
        n = _by_uuid(final[name])
        for sc in set(cmds.listConnections(n, type="skinCluster") or []):
            cmds.skinCluster(sc, e=True, removeInfluence=n)
        cmds.delete(n)
        removed.append(name)
        final.pop(name)
    weighted_now = set()
    for sc in cmds.ls(type="skinCluster") or []:
        weighted_now.update(_uuid(j) for j in (cmds.skinCluster(sc, q=True, weightedInfluence=True) or []))
    for name in [k for k in final if k.lower().endswith("_end")]:
        n = _by_uuid(final[name])
        if n and not _kids(n) and final[name] not in weighted_now:
            for sc in set(cmds.listConnections(n, type="skinCluster") or []):
                cmds.skinCluster(sc, e=True, removeInfluence=n)
            cmds.delete(n)
            removed.append(name)
            final.pop(name)
    if removed:
        log(tr("게임 에셋 정리: Biped 뿌리 · 끝마디 {p0}개 삭제(_end · 자식 · 웨이트 없음)", p0=len(removed)))

    _probe("7 Bip001 · 끝마디 삭제")
    # 8 — 그릇(맨 위 노드) 지우기 · 스케일 1로 — Root가 맨 위
    root = remove_container(_by_uuid(r_u), _by_uuid(top_u), log)

    moved_all = _max_moved(samples_all)
    log(tr("게임 에셋 정리: ① 전체(바인드 복귀 뒤 ~ 끝) 메쉬 정점 어긋남 최대 {p0:.5f}", p0=moved_all))
    if moved_all > 1e-3:
        log(tr("메쉬가 {p0:.4f}만큼 어긋났습니다 — 이 캐릭터는 알려 주십시오.", p0=moved_all))

    _probe("8 그릇 삭제")
    # 9 — 표시
    fnames = list(final)
    fpar = {}
    for k, u in final.items():
        p = _parent(_by_uuid(u))
        fpar[k] = decode(short(p)) if p else None
    if hasattr(mod, "face_roots"):
        no_ctrl = list(mod.face_roots(fnames, fpar))
    elif game in _FACE_ROOTS:
        no_ctrl = _FACE_ROOTS[game](mod, fnames, fpar)
    else:
        no_ctrl = []
    props = sorted(short(_by_uuid(uid[n])) for n in mesh_bones if uid.get(n) and _by_uuid(uid[n]))
    cmds.addAttr(root, longName=MARK_CLEANED, attributeType="bool", defaultValue=True)
    _set_str(root, MARK_GAME, game)
    _set_str(root, MARK_PROPS, json.dumps(props))   # Maya 짧은 이름(분석기가 짧은 이름으로 비교)
    _set_str(root, MARK_NO_CTRL, json.dumps([encode(n) for n in no_ctrl]))
    log(tr("게임 에셋 ① 정리 완료 — {p0}개 조인트, Root: {p1}", p0=len(final), p1=short(root)))
    return root
