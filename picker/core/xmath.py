# -*- coding: utf-8 -*-
"""행렬·오일러 도우미 (순수 Python — IK/FK 맞추기용, Maya 없이 시험 가능).

· Maya와 같은 행 벡터 관례: 월드 = 로컬 · 부모. 4×4는 16개 평평한 목록(getAttr 행렬과 같은 순서).
· 회전 순서 번호는 Maya rotateOrder와 같음: 0 xyz, 1 yzx, 2 zxy, 3 xzy, 4 yxz, 5 zyx.
  xyz는 X를 먼저 적용 → 행 벡터에서 R = Rx · Ry · Rz.
"""
from __future__ import absolute_import

import math

ORDERS = ("xyz", "yzx", "zxy", "xzy", "yxz", "zyx")
_AX = {"x": 0, "y": 1, "z": 2}


# ---------------------------------------------------------------- 3×3
def identity3():
    return [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]


def mul3(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def transpose3(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def vmul3(v, m):
    """행 벡터 v · 3×3."""
    return [v[0] * m[0][j] + v[1] * m[1][j] + v[2] * m[2][j] for j in range(3)]


def inv3(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        raise ValueError("singular matrix")
    r = [[(e * i - f * h), -(b * i - c * h), (b * f - c * e)],
         [-(d * i - f * g), (a * i - c * g), -(a * f - c * d)],
         [(d * h - e * g), -(a * h - b * g), (a * e - b * d)]]
    return [[x / det for x in row] for row in r]


def axis_rot(axis, deg):
    """한 축 회전(행 벡터). axis 0/1/2, 각도(도)."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = identity3()
    j, k = [(1, 2), (2, 0), (0, 1)][axis]
    m[j][j], m[j][k], m[k][j], m[k][k] = c, s, -s, c
    return m


def rot_about(w, deg):
    """월드 축 w(단위) 둘레로 deg만큼(행 벡터 v' = v · R). 오른손 방향."""
    x, y, z = w
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    t = 1.0 - c
    col = [[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
           [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
           [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]
    return transpose3(col)


def euler_to_rot(angles, order=0):
    """(rx, ry, rz) 도 → 3×3(행 벡터). 회전 순서 번호대로 앞 글자부터 적용."""
    m = identity3()
    for ch in ORDERS[order]:
        i = _AX[ch]
        m = mul3(m, axis_rot(i, angles[i]))
    return m


def rot_to_euler(m, order=0, hint=None):
    """3×3(행 벡터, 직교) → (rx, ry, rz) 도. hint가 있으면 그것과 가까운 해(±360 감기 포함).
    열 벡터 관례로 바꾸면 R_col = R_k · R_j · R_i (i가 먼저) — 고정 축 i,j,k 분해."""
    i, j, k = (_AX[c] for c in ORDERS[order])
    rc = transpose3(m)
    parity = (j - i) % 3 == 1                 # xyz·yzx·zxy = 짝(True)
    sgn = 1.0 if parity else -1.0
    # R_col = Rk(c) Rj(b) Ri(a) 의 원소에서
    sy = -sgn * rc[k][i]
    cy = math.hypot(rc[i][i], rc[j][i])
    b = math.atan2(sy, cy)                    # asin보다 ±90° 가까이에서 정확
    if cy > 1e-7:
        a = math.atan2(sgn * rc[k][j], rc[k][k])
        c = math.atan2(sgn * rc[j][i], rc[i][i])
    else:                                     # 짐벌 — c = 0으로 두고 a에 몰아줌
        c = 0.0
        a = math.atan2(-sgn * rc[j][k], rc[j][j])
    out = [0.0, 0.0, 0.0]
    out[i], out[j], out[k] = math.degrees(a), math.degrees(b), math.degrees(c)
    if hint is not None:
        out = _near(out, hint, order)
    return out


def _wrap_near(v, ref):
    while v - ref > 180.0:
        v -= 360.0
    while v - ref < -180.0:
        v += 360.0
    return v


def _near(angles, hint, order):
    """같은 회전의 두 해(b ↔ 180−b) 중 hint와 가까운 것, 각 값은 hint 쪽으로 ±360 감기."""
    i, j, k = (_AX[c] for c in ORDERS[order])
    alt = list(angles)
    alt[i] += 180.0
    alt[j] = 180.0 - alt[j]
    alt[k] += 180.0
    best, best_d = None, None
    for cand in (angles, alt):
        cand = [_wrap_near(cand[n], hint[n]) for n in range(3)]
        d = sum(abs(cand[n] - hint[n]) for n in range(3))
        if best is None or d < best_d:
            best, best_d = cand, d
    return best


def rot_angle(a, b):
    """두 회전(3×3) 사이 각도(도)."""
    r = mul3(transpose3(a), b)
    tr = r[0][0] + r[1][1] + r[2][2]
    return math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1.0) / 2.0))))


# ---------------------------------------------------------------- 4×4 (16개 평평한 목록)
def m4(flat):
    return [list(flat[r * 4:r * 4 + 4]) for r in range(4)]


def flat4(m):
    return [m[r][c] for r in range(4) for c in range(4)]


def mul4(a, b):
    a, b = m4(a), m4(b)
    return flat4([[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)])


def inv4(flat):
    """강체+스케일(아핀) 4×4 역행렬."""
    m = m4(flat)
    r3 = inv3([row[:3] for row in m[:3]])
    t = m[3][:3]
    nt = [-x for x in vmul3(t, r3)]
    out = [r3[0] + [0.0], r3[1] + [0.0], r3[2] + [0.0], nt + [1.0]]
    return flat4(out)


def rot_of(flat):
    """4×4 → 스케일을 뺀 3×3 회전(행 = 축)."""
    m = m4(flat)
    out = []
    for r in range(3):
        row = m[r][:3]
        n = math.sqrt(sum(x * x for x in row)) or 1.0
        out.append([x / n for x in row])
    return out


def lin_of(flat):
    """4×4 → 3×3(스케일 포함)."""
    m = m4(flat)
    return [m[r][:3] for r in range(3)]


def pos_of(flat):
    return list(flat[12:15])


def scale_of(flat):
    m = m4(flat)
    return [math.sqrt(sum(x * x for x in m[r][:3])) for r in range(3)]


def compose(rot, pos=(0.0, 0.0, 0.0)):
    return flat4([rot[0] + [0.0], rot[1] + [0.0], rot[2] + [0.0], list(pos) + [1.0]])


# ---------------------------------------------------------------- 벡터
def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def scl(a, s):
    return [a[0] * s, a[1] * s, a[2] * s]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def length(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = length(a)
    return [a[0] / n, a[1] / n, a[2] / n] if n > 1e-12 else [0.0, 0.0, 0.0]


def signed_angle(v, t, w):
    """w(단위) 둘레로 v를 t 쪽으로 돌리는 각도(도). 둘 다 w에 수직인 평면에 내려서 잰다."""
    vp = sub(v, scl(w, dot(v, w)))
    tp = sub(t, scl(w, dot(t, w)))
    if length(vp) < 1e-9 or length(tp) < 1e-9:
        return 0.0
    return math.degrees(math.atan2(dot(cross(vp, tp), w), dot(vp, tp)))


def min_rotation(v, t):
    """v 방향을 t 방향으로 돌리는 최소 회전(행 벡터 3×3)."""
    a, b = unit(v), unit(t)
    ax = cross(a, b)
    s = length(ax)
    c = max(-1.0, min(1.0, dot(a, b)))
    if s < 1e-9:
        if c > 0:
            return identity3()
        perp = cross(a, [1.0, 0.0, 0.0])           # 반대 방향 — 아무 수직 축으로 180°
        if length(perp) < 1e-6:
            perp = cross(a, [0.0, 1.0, 0.0])
        return rot_about(unit(perp), 180.0)
    return rot_about(scl(ax, 1.0 / s), math.degrees(math.atan2(s, c)))


def pole_position(p0, p1, p2, fallback=None, min_ratio=1e-3):
    """PV 자리: 위·가운데·끝 점 → 위-끝 선에 가운데를 내린 점에서 가운데 쪽으로, 가운데에서 위 마디 길이만큼.
    팔이 거의 펴졌으면(굽힘이 위 마디 길이의 min_ratio 미만) fallback 점 쪽 방향을 쓴다. 둘 다 없으면 None."""
    seg = length(sub(p1, p0))
    chain = sub(p2, p0)
    cl = length(chain)
    u = scl(chain, 1.0 / cl) if cl > 1e-9 else [0.0, 0.0, 0.0]
    proj = add(p0, scl(u, dot(sub(p1, p0), u)))
    d = sub(p1, proj)
    if length(d) < max(seg, 1e-6) * min_ratio:
        if fallback is None:
            return None
        d = sub(fallback, proj)
        d = sub(d, scl(u, dot(d, u)))               # 선에 수직인 성분만
        if length(d) < 1e-9:
            return None
    return add(p1, scl(unit(d), seg))


def solve(a, b):
    """n×n 선형 방정식 a·x = b (부분 피벗 가우스 소거). 특이하면 None."""
    n = len(b)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-14:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                if f:
                    m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def rot_error(cur, tgt):
    """cur → tgt 회전 차이를 축·각 벡터(라디안, 월드)로. 작은 각에서 정확, 큰 각에서도 방향은 맞음."""
    c = transpose3(mul3(transpose3(cur), tgt))       # tgt = cur · G (G = 월드 회전) → 열 벡터로
    v = [(c[2][1] - c[1][2]) / 2.0, (c[0][2] - c[2][0]) / 2.0, (c[1][0] - c[0][1]) / 2.0]
    s = length(v)
    ang = math.atan2(s, max(-1.0, min(1.0, (c[0][0] + c[1][1] + c[2][2] - 1.0) / 2.0)))
    if s < 1e-12:
        return [0.0, 0.0, 0.0]
    return scl(v, ang / s)
