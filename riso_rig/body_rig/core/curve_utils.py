# -*- coding: utf-8 -*-
"""core/curve_utils.py — Rigging Utilities의 커브 도구 두 개(Qt 없음).

· Edge To Curve: 메쉬(또는 선택한 모서리)로 커브 컨트롤을 만든다. 원본 스크립트와 달리
  - 기즈모를 메쉬와 같게: 컨트롤 하나(월드 바로 아래, offset 그룹 없음)를 메쉬의 회전 피벗 위치·
    월드 회전(회전 순서 포함)에 두고 크기는 1 — 이동·회전 값이 컨트롤에 직접 들어간다.
    사용자 지정 컨트롤 셰이프의 원본(월드 널)으로 쓰기 위한 구조. 커브 점은 컨트롤의 로컬 좌표로
    바꿔 넣어 모서리 위에 그대로 남는다.
  - 이어진 모서리는 가능한 한 긴 꺾은선으로 합친다(모서리마다 셰이프 하나 → 최소에 가까운 수, 겹침 없음).
  - 메쉬가 여러 개면 메쉬마다 컨트롤 하나.
· Curve Width: 선택한 노드(셰이프를 직접 골라도 됨)와 그 아래 모든 nurbsCurve 셰이프의 lineWidth.
  −1은 Maya 기본값(환경설정 두께). 잠기거나 연결된 셰이프는 건너뛴다.

문장(로그)은 UI가 tr()로 만든다 — 여기서는 결과만 돌려준다.
"""

import re

_EDGE_RE = re.compile(r"^(.*)\.e\[(\d+)\]$")


# ── 순수 계산 ─────────────────────────────────────────────────────────
def edge_chains(edges, points=None):
    """모서리 (정점a, 정점b) 목록을 가능한 한 긴 꺾은선들로 묶는다 → 정점 번호 목록들.
    · 모서리는 한 번씩만 쓴다(겹치는 선 없음). 같은 모서리가 두 번 들어와도 한 번.
    · 이웃이 홀수인 정점(끝·갈래)에서 먼저 시작하고, 갈래에서는 끊지 않고 계속 걷는다 →
      커브 수가 최소(홀수 정점 수 ÷ 2)에 가깝다. 고리는 첫 정점이 끝에 다시 나온다.
    · points(정점 번호 → (x, y, z))를 주면 갈래에서 가장 곧게 이어지는 모서리를 고른다(엣지 루프가 한 줄로)."""
    adj = {}
    seen = set()
    for a, b in edges:
        k = (a, b) if a < b else (b, a)
        if a == b or k in seen:
            continue
        seen.add(k)
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    used = set()

    def free(v):
        return [n for n in adj[v] if ((v, n) if v < n else (n, v)) not in used]

    def pick(prev, cur, cands):
        if points is None or prev is None or len(cands) == 1:
            return cands[0]
        p0, p1 = points[prev], points[cur]
        d0 = [p1[i] - p0[i] for i in range(3)]
        best, best_c = None, -2.0
        for n in cands:
            p2 = points[n]
            d1 = [p2[i] - p1[i] for i in range(3)]
            l0 = sum(x * x for x in d0) ** 0.5
            l1 = sum(x * x for x in d1) ** 0.5
            c = sum(d0[i] * d1[i] for i in range(3)) / (l0 * l1) if l0 > 1e-12 and l1 > 1e-12 else -1.0
            if c > best_c:
                best, best_c = n, c
        return best

    def walk(start):
        path, prev, cur = [start], None, start
        while True:
            cands = free(cur)
            if not cands:
                return path
            nxt = pick(prev, cur, cands)
            used.add((cur, nxt) if cur < nxt else (nxt, cur))
            path.append(nxt)
            prev, cur = cur, nxt

    chains = []
    starts = [v for v in sorted(adj) if len(adj[v]) % 2] + sorted(adj)
    for v in starts:
        while free(v):
            chains.append(walk(v))
    return chains


def unique_name(base, exists):
    """base가 이미 있으면 base 앞부분에 번호를 붙인다: pCube1_edge_CTRL → pCube1_edge2_CTRL."""
    if not exists(base):
        return base
    head, tail = (base[:-5], "_CTRL") if base.endswith("_CTRL") else (base, "")
    i = 2
    while exists("{}{}{}".format(head, i, tail)):
        i += 1
    return "{}{}{}".format(head, i, tail)


# ── Maya 동작 ─────────────────────────────────────────────────────────
class lambda_points(object):
    """MPointArray를 edge_chains가 쓰는 points[v] → (x, y, z)처럼 보이게."""
    def __init__(self, pts):
        self._pts = pts

    def __getitem__(self, v):
        p = self._pts[v]
        return (p.x, p.y, p.z) if hasattr(p, "x") else tuple(p)[:3]


def _short(node):
    return node.split("|")[-1].split(":")[-1]


def _mesh_transform(node):
    """메쉬 셰이프·transform 어느 쪽이 와도 transform 긴 이름으로.
    filterExpand(sm=12, fullPath=True)는 Maya에서 셰이프 경로(|pCube1|pCubeShape1)를 돌려준다."""
    import maya.cmds as cmds
    node = (cmds.ls(node, long=True) or [node])[0]
    if cmds.nodeType(node) == "mesh":
        node = (cmds.listRelatives(node, parent=True, fullPath=True) or [node])[0]
    return node


def collect_mesh_edges(selection):
    """선택(메쉬 transform·셰이프·모서리 섞여도 됨) → [(메쉬 transform 긴 이름, 모서리 번호 목록 또는 None=전체)]."""
    import maya.cmds as cmds
    by_mesh = {}
    order = []
    for e in cmds.filterExpand(selection, sm=32, fullPath=True) or []:
        m = _EDGE_RE.match(e)
        if not m:
            continue
        node = _mesh_transform(m.group(1))
        if node not in by_mesh:
            by_mesh[node] = []
            order.append(node)
        if by_mesh[node] is not None:
            by_mesh[node].append(int(m.group(2)))
    for t in cmds.filterExpand(selection, sm=12, fullPath=True) or []:
        t = _mesh_transform(t)
        if t not in by_mesh:
            order.append(t)
        by_mesh[t] = None                       # 메쉬 전체(모서리를 함께 골랐어도 전체 우선)
    return [(t, by_mesh[t]) for t in order]


def edges_to_curve_ctrl(mesh, edge_ids=None, name=None):
    """메쉬 하나 → (컨트롤, 커브 셰이프 수). 컨트롤은 월드 바로 아래, 기즈모는 메쉬와 같은 위치·방향."""
    import maya.cmds as cmds
    import maya.api.OpenMaya as om

    mesh = _mesh_transform(mesh)                # 셰이프를 받아도 transform 기준(기즈모는 transform의 것)
    shapes = cmds.listRelatives(mesh, shapes=True, type="mesh", noIntermediate=True, fullPath=True) or []
    if not shapes:
        raise RuntimeError("no mesh shape")
    sel = om.MSelectionList()
    sel.add(shapes[0])
    fn = om.MFnMesh(sel.getDagPath(0))
    pts = fn.getPoints(om.MSpace.kWorld)
    if edge_ids is None:
        edge_ids = range(fn.numEdges)
    chains = edge_chains([tuple(fn.getEdgeVertices(int(e))) for e in edge_ids],
                         points=lambda_points(pts))
    if not chains:
        raise RuntimeError("no edges")

    ctrl_name = unique_name(name or "{}_edge_CTRL".format(_short(mesh)), cmds.objExists)
    ctrl = cmds.ls(cmds.createNode("transform", name=ctrl_name), long=True)[0]

    # 기즈모 = 메쉬: 회전 순서 → 월드 회전 → 회전 피벗 위치(크기는 1). 값은 컨트롤에 직접
    cmds.setAttr(ctrl + ".rotateOrder", cmds.getAttr(mesh + ".rotateOrder"))
    cmds.matchTransform(ctrl, mesh, position=False, rotation=True, scale=False)
    cmds.xform(ctrl, worldSpace=True, translation=cmds.xform(mesh, q=True, worldSpace=True, rotatePivot=True))

    inv = om.MMatrix(cmds.getAttr(ctrl + ".worldMatrix[0]")).inverse()
    short = _short(ctrl)
    for i, ch in enumerate(chains):
        local = [om.MPoint(pts[v]) * inv for v in ch]
        tmp = cmds.curve(degree=1, point=[(p.x, p.y, p.z) for p in local])
        shp = cmds.listRelatives(tmp, shapes=True, fullPath=True)[0]
        shp = cmds.parent(shp, ctrl, relative=True, shape=True)[0]
        cmds.rename(shp, "{}Shape{}".format(short, i if i else ""))
        cmds.delete(tmp)
    return ctrl, len(chains)


def curve_shapes_under(nodes):
    """선택 노드 자신(셰이프 포함)과 그 아래의 nurbsCurve 셰이프(중간 셰이프 제외, 중복 없이)."""
    import maya.cmds as cmds
    out = []
    for n in cmds.ls(nodes, long=True) or []:
        cands = [n] if cmds.nodeType(n) == "nurbsCurve" else []
        cands += cmds.listRelatives(n, allDescendents=True, type="nurbsCurve", fullPath=True) or []
        for s in cands:
            if s not in out and not cmds.getAttr(s + ".intermediateObject"):
                out.append(s)
    return out


def set_curve_width(nodes, width):
    """→ (바꾼 셰이프 수, 건너뛴 셰이프 목록). width −1이면 Maya 기본 두께."""
    import maya.cmds as cmds
    changed, skipped = 0, []
    for s in curve_shapes_under(nodes):
        plug = s + ".lineWidth"
        if not cmds.getAttr(plug, settable=True):   # 잠김·연결
            skipped.append(s)
            continue
        cmds.setAttr(plug, float(width))
        changed += 1
    return changed, skipped
