# -*- coding: utf-8 -*-
"""core/rootmotion.py — 루트 모션 계산(순수 함수, Maya 없이 시험 가능).

· 궤적: 소스 골반(또는 소스 루트 본)의 위치를 배치 공간의 바닥면에 내린 값. 높이는 COG에 남긴다.
· 스무딩: 골반 궤적일 때만 앞뒤 SMOOTH_SEC초. 가장자리에서는 창을 양쪽 같게 줄인다 —
  첫·끝 프레임은 원래 값이라, 첫 프레임 기준으로 빼도 궤적이 밀리지 않는다
  (Blender판 1.8.x에서 고친 버그: 한쪽만 평균 + 스무딩한 첫 프레임 기준 → 빠른 달리기에서 0.9m 뒤처짐).
· 진행 방향 회전(Yaw): 골반 방향이 첫 프레임에서 위 축을 중심으로 돈 각도. 360° 넘김을 펼친 뒤 같은 방식으로 스무딩.
· 좌표는 행 벡터 관례(mathutil과 같음): 월드 = 로컬 · 행렬.
"""

import math

SMOOTH_SEC = 0.2

# 위 축 → (a, b): 위 축을 중심으로 +각도만큼 돌리면 a 축이 b 축 쪽으로 간다(Maya 회전 방향)
#   Y 위: rotateY +90° → Z가 X로.  Z 위: rotateZ +90° → X가 Y로.
_GROUND = {1: (2, 0), 2: (0, 1)}


def ground_axes(up):
    """위 축 번호(1 = Y, 2 = Z) → 바닥면 두 축 (a, b)."""
    return _GROUND[up]


def smooth_series(vals, half):
    """앞뒤 half 프레임 평균. 가장자리에서는 창을 양쪽 같게 줄인다(첫·끝 값은 그대로)."""
    n = len(vals)
    if half <= 0 or n < 3:
        return list(vals)
    out = []
    for i in range(n):
        w = min(half, i, n - 1 - i)
        seg = vals[i - w:i + w + 1]
        out.append(sum(seg) / float(len(seg)))
    return out


def unwrap_deg(angles):
    """프레임 사이 360° 넘김을 펼친다(-179 → 181처럼 이어지게)."""
    out = []
    prev = None
    for a in angles:
        if prev is not None:
            while a - prev > 180.0:
                a -= 360.0
            while a - prev < -180.0:
                a += 360.0
        out.append(a)
        prev = a
    return out


def half_window(fps, sec=SMOOTH_SEC):
    """스무딩 창의 한쪽 프레임 수(FPS에 맞춰 환산, 30fps면 6)."""
    return max(0, int(round((fps or 30.0) * sec)))


def _row(m, i):
    return m[i]


def _vrot(v, rows):
    return [v[0] * rows[0][j] + v[1] * rows[1][j] + v[2] * rows[2][j] for j in range(3)]


def _unit_rows(rows):
    out = []
    for r in rows:
        l = math.sqrt(sum(x * x for x in r)) or 1.0
        out.append([x / l for x in r])
    return out


def _transpose(r):
    return [[r[j][i] for j in range(3)] for i in range(3)]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def yaw_delta(rot0, rot, up):
    """rot0 → rot 사이에 위 축을 중심으로 돈 각도(도). rot은 행 = 축 방향인 3×3(스케일 무시).
    바닥면 a 축을 돌려 보고, 많이 기울어 a가 바닥면에서 거의 사라지면 b 축으로 잰다."""
    r0, r1 = _unit_rows(rot0), _unit_rows(rot)
    q = _mul(_transpose(r0), r1)                    # 월드 기준 회전: rot = rot0 · q
    a, b = ground_axes(up)
    ea = [0.0, 0.0, 0.0]
    ea[a] = 1.0
    eb = [0.0, 0.0, 0.0]
    eb[b] = 1.0
    va, vb = _vrot(ea, q), _vrot(eb, q)
    la = math.hypot(va[a], va[b])
    lb = math.hypot(vb[a], vb[b])
    if la >= lb:
        return math.degrees(math.atan2(va[b], va[a]))
    return math.degrees(math.atan2(-vb[a], vb[b]))


def root_track(positions, rotations, up, half, use_yaw):
    """프레임별 (바닥면 이동 [3], Yaw 도) — 첫 프레임 기준 상대값.
    positions·rotations는 배치 공간 로컬(행 벡터). half = 스무딩 한쪽 프레임 수(0이면 스무딩 없음).
    이동의 위 축 성분은 항상 0(높이는 COG가 맡는다)."""
    n = len(positions)
    if not n:
        return []
    a, b = ground_axes(up)
    xa = smooth_series([p[a] for p in positions], half)
    xb = smooth_series([p[b] for p in positions], half)
    if use_yaw and rotations:
        yaw = unwrap_deg([yaw_delta(rotations[0], r, up) for r in rotations])
        yaw = smooth_series(yaw, half)
        yaw = [y - yaw[0] for y in yaw]
    else:
        yaw = [0.0] * n
    out = []
    for i in range(n):
        d = [0.0, 0.0, 0.0]
        d[a] = xa[i] - xa[0]
        d[b] = xb[i] - xb[0]
        out.append((d, yaw[i]))
    return out


def yaw_rows(deg, up):
    """위 축을 중심으로 deg만큼 도는 회전(행 벡터 3×3)."""
    a, b = ground_axes(up)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    rows = [[0.0] * 3 for _ in range(3)]
    rows[up][up] = 1.0
    rows[a][a], rows[a][b] = c, s           # e_a → cos·e_a + sin·e_b
    rows[b][a], rows[b][b] = -s, c          # e_b → −sin·e_a + cos·e_b
    return rows
