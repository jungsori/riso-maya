# -*- coding: utf-8 -*-
"""core/mathutil.py — 벡터·행렬·회전·IK·발 고정·접지 계산(순수 함수, Maya 없이 시험 가능).
· 행렬은 Maya와 같은 행벡터 관례(점 p' = p·A + t, 월드 = 로컬·부모).
"""

import math


def polyline_point(pts, s):
    """점 목록(꺾은선)에서 길이 비율 s(0~1) 위치."""
    seg = [_len(_sub(pts[i + 1], pts[i])) for i in range(len(pts) - 1)]
    total = sum(seg)
    if total < 1e-9:
        return list(pts[0])
    d = max(0.0, min(1.0, s)) * total
    for i, L in enumerate(seg):
        if d <= L or i == len(seg) - 1:
            f = d / L if L > 1e-9 else 0.0
            return [pts[i][c] + (pts[i + 1][c] - pts[i][c]) * f for c in range(3)]
        d -= L
    return list(pts[-1])


def _sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _len(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _angle(a, b):
    la, lb = _len(a), _len(b)
    if la < 1e-6 or lb < 1e-6:
        return 0.0
    d = max(-1.0, min(1.0, (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) / (la * lb)))
    return math.degrees(math.acos(d))


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    n = _len(v)
    return [v[0] / n, v[1] / n, v[2] / n] if n > 1e-9 else [0.0, 0.0, 0.0]


def _axis_angle(axis, ang):
    """축·각(라디안) → 3x3 회전(열벡터 관례: v' = R·v)."""
    x, y, z = _unit(axis)
    c, s = math.cos(ang), math.sin(ang)
    t = 1.0 - c
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
            [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]


_IDENT = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _mat_vec(m, v):
    return [_dot(m[0], v), _dot(m[1], v), _dot(m[2], v)]


def _mat_mul(a, b):
    """a·b (b를 먼저 적용한 뒤 a)."""
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mat_angle(m):
    """회전 행렬의 총 회전각(도)."""
    c = max(-1.0, min(1.0, (m[0][0] + m[1][1] + m[2][2] - 1.0) * 0.5))
    return math.degrees(math.acos(c))


def shortest_arc(a, b):
    """방향 a를 b로 돌리는 최소 회전."""
    ua, ub = _unit(a), _unit(b)
    if _len(ua) < 0.5 or _len(ub) < 0.5:
        return _IDENT
    d = max(-1.0, min(1.0, _dot(ua, ub)))
    if d > 1.0 - 1e-9:
        return _IDENT
    if d < -1.0 + 1e-9:                                   # 정반대 — 아무 수직축으로 180°
        ax = _cross(ua, [1.0, 0.0, 0.0])
        if _len(ax) < 1e-6:
            ax = _cross(ua, [0.0, 1.0, 0.0])
        return _axis_angle(ax, math.pi)
    return _axis_angle(_cross(ua, ub), math.acos(d))


def twist_about(axis, s, t):
    """axis 둘레로 돌려 s의 수직 성분을 t의 수직 성분에 맞추는 회전."""
    u = _unit(axis)
    ps = _unit(_sub(s, [x * _dot(s, u) for x in u]))
    pt = _unit(_sub(t, [x * _dot(t, u) for x in u]))
    if _len(ps) < 0.5 or _len(pt) < 0.5 or _len(u) < 0.5:
        return _IDENT
    ang = math.atan2(_dot(_cross(ps, pt), u), max(-1.0, min(1.0, _dot(ps, pt))))
    return _axis_angle(u, ang)


IK_REACH = 0.999            # 닿지 못하면 사슬 길이의 이 비율까지만 당김(완전히 펴져 튀는 것 방지)


def m4(flat):
    f = list(flat)
    return ([f[0:3], f[4:7], f[8:11]], f[12:15])


def m4_flat(m):
    a, t = m
    return list(a[0]) + [0.0] + list(a[1]) + [0.0] + list(a[2]) + [0.0] + list(t) + [1.0]


def _vec_mat(v, a):
    return [v[0] * a[0][j] + v[1] * a[1][j] + v[2] * a[2][j] for j in range(3)]


def m4_mul(m1, m2):
    """m1·m2 — m1을 m2 공간의 로컬로 본 월드."""
    a1, t1 = m1
    a2, t2 = m2
    tt = _vec_mat(t1, a2)
    return (_mat_mul(a1, a2), [tt[0] + t2[0], tt[1] + t2[1], tt[2] + t2[2]])


def _inv3(a):
    (a0, a1, a2), (b0, b1, b2), (c0, c1, c2) = a
    det = a0 * (b1 * c2 - b2 * c1) - a1 * (b0 * c2 - b2 * c0) + a2 * (b0 * c1 - b1 * c0)
    if abs(det) < 1e-12:
        raise ValueError("singular matrix")
    i = 1.0 / det
    return [[(b1 * c2 - b2 * c1) * i, (a2 * c1 - a1 * c2) * i, (a1 * b2 - a2 * b1) * i],
            [(b2 * c0 - b0 * c2) * i, (a0 * c2 - a2 * c0) * i, (a2 * b0 - a0 * b2) * i],
            [(b0 * c1 - b1 * c0) * i, (a1 * c0 - a0 * c1) * i, (a0 * b1 - a1 * b0) * i]]


def m4_inv(m):
    a, t = m
    ai = _inv3(a)
    tt = _vec_mat(t, ai)
    return (ai, [-tt[0], -tt[1], -tt[2]])


def m4_point(p, m):
    a, t = m
    v = _vec_mat(p, a)
    return [v[0] + t[0], v[1] + t[1], v[2] + t[2]]


def bend_dir(root, mid, end, prev, min_len):
    """root–end 선에서 mid가 튀어나온 방향(단위). 거의 펴져 정할 수 없으면 prev."""
    u = _unit(_sub(end, root))
    w = _sub(mid, root)
    w = _sub(w, [x * _dot(w, u) for x in u])
    return _unit(w) if _len(w) > min_len else prev


def ik_targets(end_m, end_local, root, chain_len, frac, bend, pv_dist, clamp=True, reach_scale=IK_REACH):
    """끝 컨트롤 행렬과 폴벡터 위치. end_local = 끝 컨트롤 공간에서 본 끝 관절(발목·손목) 위치.
    reach_scale = 사슬 길이 대비 최대 도달(Stretch를 켜면 1보다 큼).
    → (끝 행렬, 폴벡터 위치, 당김 제한 여부, 초과량)"""
    a, t = end_m
    joint = m4_point(end_local, end_m)
    d = _sub(joint, root)
    reach = chain_len * reach_scale
    over = max(0.0, _len(d) - reach)
    clamped = False
    if clamp and _len(d) > reach:
        u = _unit(d)
        nj = [root[i] + u[i] * reach for i in range(3)]
        sh = _sub(nj, joint)
        t = [t[0] + sh[0], t[1] + sh[1], t[2] + sh[2]]
        joint, clamped = nj, True
    mid = [root[i] + (joint[i] - root[i]) * frac for i in range(3)]
    return (a, t), [mid[i] + bend[i] * pv_dist for i in range(3)], clamped, over


STRETCH_MAX = 0.05          # 다리 Stretch를 켰을 때 허용하는 최대 늘림(사슬 길이의 5%)


def reachable_lock(root, want, orig, reach, iters=24):
    """고정 목표(want)에 닿지 못하면, 바닥 높이를 유지한 채 원래 소스 발목(orig) 쪽으로
    필요한 만큼만 미끄러뜨린다(엉덩이 쪽으로 들어 올리지 않음). → (위치, 미끄러졌는지)"""
    if _len(_sub(want, root)) <= reach:
        return list(want), False
    if _len(_sub(orig, root)) > reach:
        return list(orig), True
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        m = (lo + hi) * 0.5
        p = [want[c] + (orig[c] - want[c]) * m for c in range(3)]
        if _len(_sub(p, root)) <= reach:
            hi = m
        else:
            lo = m
    return [want[c] + (orig[c] - want[c]) * hi for c in range(3)], True


# 발 고정(foot lock) — 다리 길이 대비 비율. 접지 판정: 높이·수평 속도가 모두 작을 때
LOCK_HEIGHT = 0.05         # 발목이 바인드 높이에서 다리 길이의 5% 이내


LOCK_SPEED = 0.015         # 수평 속도가 프레임당 다리 길이의 1.5% 이내


LOCK_MIN_FRAMES = 3        # 이보다 짧은 접지는 무시


LOCK_BLEND = 3             # 구간 앞뒤로 이 프레임 수만큼 부드럽게 들어가고 나옴


def foot_lock_plan(ankles, ground_y, leg_len, h_ratio=LOCK_HEIGHT, v_ratio=LOCK_SPEED,
                   min_frames=LOCK_MIN_FRAMES, blend=LOCK_BLEND):
    """발목 위치 목록(tier1 공간, 프레임 순) → (프레임별 가중치, 프레임별 고정점 또는 None, 구간 수).
    접지 구간마다 발목을 그 구간의 중앙값 위치에 고정하고, 앞뒤 blend 프레임은 가중치로 섞는다."""
    n = len(ankles)
    if n == 0 or leg_len <= 0:
        return [], [], 0
    speed = []
    for i in range(n):
        a, b = ankles[max(i - 1, 0)], ankles[min(i + 1, n - 1)]
        span = max(min(i + 1, n - 1) - max(i - 1, 0), 1)
        speed.append(math.hypot(b[0] - a[0], b[2] - a[2]) / span)
    contact = [(ankles[i][1] - ground_y) < h_ratio * leg_len and speed[i] < v_ratio * leg_len
               for i in range(n)]
    segs, i = [], 0
    while i < n:
        if contact[i]:
            j = i
            while j + 1 < n and contact[j + 1]:
                j += 1
            if j - i + 1 >= min_frames:
                seg = ankles[i:j + 1]
                med = [sorted(p[c] for p in seg)[len(seg) // 2] for c in range(3)]
                segs.append((i, j, med))
            i = j + 1
        else:
            i += 1
    weights, targets = [0.0] * n, [None] * n
    for a, b, med in segs:
        for f in range(max(a - blend, 0), min(b + blend, n - 1) + 1):
            if a <= f <= b:
                w = 1.0
            elif f < a:
                w = float(f - (a - blend) + 1) / (blend + 1)
            else:
                w = float((b + blend) - f + 1) / (blend + 1)
            if w > weights[f]:
                weights[f], targets[f] = w, med
    return weights, targets, len(segs)


def ground_offset(src_min_y, k, tgt_ankle_y):
    """접지 보정량(tier1 공간). 소스 발목 최저 높이 × 스케일이 타깃 발목 바인드 높이와 같아지도록 내릴 양."""
    return k * src_min_y - tgt_ankle_y


# ── [공회전 정리] 순수 계산 — 되돌리려면 이 함수와 retarget.py의 [공회전 정리] 표시 두 곳을 지운다 ──
def unwind_turns(values):
    """회전 곡선이 통째로 360°의 배수만큼 떠 있는 정도 → 정수 n(곡선에서 360·n을 빼면 정리됨).
    키 값 중앙값 기준 — 곡선 대부분이 −180~180 안에 오게 한다. 키 사이 간격은 바뀌지 않으므로
    동작은 프레임 단위로 같다. 진짜 회전(계단식 누적)은 모양을 지키고 시작 높이만 정리된다."""
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return 0
    mid = vals[len(vals) // 2] if len(vals) % 2 else 0.5 * (vals[len(vals) // 2 - 1] + vals[len(vals) // 2])
    return int(math.floor(mid / 360.0 + 0.5))

