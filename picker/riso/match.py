# -*- coding: utf-8 -*-
"""IK/FK 맞추기 (Maya) — 피커의 Match IK to FK · Match FK to IK 버튼.

run(ns, pid, mode): ns = 탭 네임스페이스 접두어('c1:' 또는 ''), pid = arm_l·arm_r·leg_l·leg_r,
mode = "fk_to_ik"(FK 컨트롤 → 지금 IK 자세) / "ik_to_fk"(IK 컨트롤 → 지금 FK 자세).

맞추는 기준은 RISO 리그의 {뼈}_Prt_loc — FK(W0, reverse 경유)와 IK(W1, Set_CTRL.IKFK 직결)를
둘 다 받아 섞는 노드다. IKFK를 잠깐 1·0으로 바꿔 각 쪽 결과를 읽고, 컨트롤과 Prt_loc 사이는
컨스트레인트로 고정된 관계라 '새 컨트롤 = 지금 컨트롤 · inv(지금 Prt_loc) · 목표 Prt_loc'(행 벡터)
한 줄로 축·오프셋 차이가 저절로 들어간다(이름 규칙이나 축을 따로 계산하지 않는다).

· FK에는 위치값을 넣지 않는다 — 회전만(늘어난 IK면 스케일 주축도). 잠긴 채널은 그대로.
· 경첩 등 잠긴 채널: 위·가운데의 열린 회전 채널을 함께 풀어 위·가운데·끝 차이를 최소로(감쇠 최소제곱).
· ball·toe(다리 toe 역할): IK와 FK에서 결과가 다르면 FK→IK 때 같이 맞춘다.
· IK→FK: 구간 IK 컨트롤·발 롤을 0으로, IK 끝을 FK 끝에, PV는 IK 위 뼈 기준 로컬 위치를 FK 위 뼈로 옮김.
  끝 IK·PV를 차이가 작아질 때까지 번갈아(최대 IK_ITERATIONS번).
· 끝나면 IKFK를 그쪽으로. 자동 키가 켜져 있을 때만 바뀐 채널에 키. 전체가 되돌리기 한 번.
"""
from __future__ import absolute_import

import maya.cmds as cmds

from ..core import xmath as X
from . import detector

MODES = ("ik_to_fk", "fk_to_ik")
LIMBS = ("arm_l", "arm_r", "leg_l", "leg_r")
FOOT_ROLL_ATTRS = ("Toe_Heel_Roll", "Ball_Roll", "Bank_Roll", "Toe_Swivel", "Ball_Swivel", "Heel_Swivel")
LM_ITERATIONS = 40
END_WEIGHT = 20.0           # 끝(손·발) 위치
MID_WEIGHT = 10.0           # 가운데(팔꿈치·무릎) 위치
ROT_WEIGHT = 0.05           # 위·가운데 회전 — 남는 자유도(위 뼈 꼬임)를 정할 때만 약하게.
#   IK 가운데 Prt_loc은 아래팔 IK 컨트롤·트위스트 카피본을 따라가 FK 경첩 하나로 못 만드는 꼬임이 섞일 수 있다.
#   회전을 위치와 같은 무게로 두면 그 꼬임을 맞추려고 위 뼈를 비틀고 팔꿈치를 희생했다(Maya 실측 19°·4).
STRAIGHT_RATIO = 0.05       # IK→FK PV: 팔꿈치가 위-끝 선에서 위 마디 길이의 이 비율보다 가까우면 '펴짐'
IK_ITERATIONS = 8
_ROT = ("rotateX", "rotateY", "rotateZ")
_TRN = ("translateX", "translateY", "translateZ")
_SCL = ("scaleX", "scaleY", "scaleZ")


# ---------------------------------------------------------------- 장면 읽기
def _attr(n, a):
    return cmds.getAttr("%s.%s" % (n, a))


def _vec(n, a):
    v = _attr(n, a)
    return list(v[0]) if isinstance(v, list) and v and isinstance(v[0], tuple) else list(v)


def _world(n):
    return list(cmds.getAttr(n + ".worldMatrix[0]"))


def _base(n):
    """부모 공간(offsetParentMatrix · parentMatrix) 4×4."""
    pm = list(cmds.getAttr(n + ".parentMatrix[0]"))
    try:
        opm = list(cmds.getAttr(n + ".offsetParentMatrix"))
    except (RuntimeError, ValueError):
        opm = X.flat4([[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)])
    return X.mul4(opm, pm)


def _settable(n, a):
    try:
        return bool(cmds.getAttr("%s.%s" % (n, a), settable=True))
    except (RuntimeError, ValueError):
        return False


def _pivot_ws(n):
    return list(cmds.xform(n, q=True, ws=True, rp=True))


def _rot_frame(n):
    """(Ra, JO, 부모 회전) — 월드 회전 = Ra · R · JO · 부모(스케일 1 가정)."""
    ra = X.euler_to_rot(_vec(n, "rotateAxis"), 0)
    jo = X.identity3()
    if cmds.nodeType(n) == "joint":
        jo = X.euler_to_rot(_vec(n, "jointOrient"), 0)
    return ra, jo, X.rot_of(_base(n))


def _world_rot_for(n, angles):
    ra, jo, br = _rot_frame(n)
    return X.mul3(X.mul3(X.mul3(ra, X.euler_to_rot(angles, _attr(n, "rotateOrder"))), jo), br)


# ---------------------------------------------------------------- 쓰기(바뀐 채널을 모아 둔다)
class _Changes(object):
    def __init__(self):
        self.plugs = []

    def set(self, n, a, v, tol=1e-6):
        plug = "%s.%s" % (n, a)
        if not _settable(n, a):
            return False
        if abs(cmds.getAttr(plug) - v) <= tol:
            return False
        cmds.setAttr(plug, v)
        if plug not in self.plugs:
            self.plugs.append(plug)
        return True


def _set_world_rot(n, wr, ch):
    """월드 회전 wr(3×3)이 되게 열린 회전 채널만. 잠긴 채널은 지금 값 그대로."""
    ra, jo, br = _rot_frame(n)
    local = X.mul3(X.mul3(X.mul3(X.inv3(ra), wr), X.transpose3(br)), X.transpose3(jo))
    cur = _vec(n, "rotate")
    ang = X.rot_to_euler(local, _attr(n, "rotateOrder"), hint=cur)
    for i, a in enumerate(_ROT):
        ch.set(n, a, ang[i])


def _set_pivot_pos(n, p, ch):
    """회전 피벗의 월드 위치가 p가 되게 translate(열린 채널만)."""
    base = _base(n)
    local = X.vmul3(X.sub(p, X.pos_of(base)), X.inv3(X.lin_of(base)))
    t = X.sub(X.sub(local, _vec(n, "rotatePivot")), _vec(n, "rotatePivotTranslate"))
    for i, a in enumerate(_TRN):
        ch.set(n, a, t[i])


def _match_rot(ctrl, loc, target, ch):
    """컨트롤 → loc이 target(4×4) 회전이 되게: 새 컨트롤 = 컨트롤 · inv(loc) · target."""
    w = X.mul4(X.mul4(_world(ctrl), X.inv4(_world(loc))), target)
    _set_world_rot(ctrl, X.rot_of(w), ch)
    return w


def _free_rot(n):
    return [i for i, a in enumerate(_ROT) if _settable(n, a)]


def _hinge_axis_ws(n, i):
    """회전 채널 i를 늘릴 때 도는 월드 축(단위)."""
    cur = _vec(n, "rotate")
    w0 = _world_rot_for(n, cur)
    nxt = list(cur)
    nxt[i] += 1.0
    g = X.mul3(X.transpose3(w0), _world_rot_for(n, nxt))     # 월드 = w0 · g
    c = X.transpose3(g)                                      # 열 벡터 회전
    return X.unit([c[2][1] - c[1][2], c[0][2] - c[2][0], c[1][0] - c[0][1]])


def _scale_axis(n):
    """FK 스트레치 축 — 바깥으로 연결된(카피본으로 가는) 열린 스케일 채널. 없으면 None."""
    for i, a in enumerate(_SCL):
        if _settable(n, a) and cmds.listConnections("%s.%s" % (n, a), source=False, destination=True):
            return i
    return None


# ---------------------------------------------------------------- 부위 정보
def _limb_from_rig(ns, pid):
    rig = detector.find_rig((ns or "").rstrip(":"))
    part = rig.part(pid) if rig else None
    if part is None:
        return None
    r = part.roles
    return {"fk": list(r.get("fk", [])), "ik": list(r.get("ik", [])), "pv": list(r.get("pv", [])),
            "ik_root": list(r.get("ik_root", [])), "ik_mid": list(r.get("ik_mid", [])),
            "toe": list(r.get("toe", [])), "switch": part.switch}


def _prt(ns, fk_ctrl):
    """FK 컨트롤 이름 → 섞는 노드({뼈}_Prt_loc). 없으면 뼈 자체."""
    bone = fk_ctrl[:-len("_FK_CTRL")] if fk_ctrl.endswith("_FK_CTRL") else fk_ctrl
    loc = ns + bone + "_Prt_loc"
    return loc if cmds.objExists(loc) else ns + bone


def _toe_joint(ns, ctrl):
    j = ns + (ctrl[:-len("_CTRL")] if ctrl.endswith("_CTRL") else ctrl)
    return j if cmds.objExists(j) else None


def _deviation(nodes, targets):
    """[(노드, 목표 4×4)] → (최대 위치 차이, 최대 회전 차이 도)."""
    dp = dr = 0.0
    for n, t in zip(nodes, targets):
        w = _world(n)
        dp = max(dp, X.length(X.sub(X.pos_of(w), X.pos_of(t))))
        dr = max(dr, X.rot_angle(X.rot_of(w), X.rot_of(t)))
    return dp, dr


# ---------------------------------------------------------------- FK → IK
def _residual(locs, tgt, rscale):
    """[가운데 위치, 끝 위치, 위 회전, 가운데 회전] 차이를 한 벡터로(회전은 라디안 × 마디 길이 → 길이 단위)."""
    out = []
    for i, l in enumerate(locs):
        w = _world(l)
        if i:
            # 끝(손·발) 위치를 가장 무겁게 — 경첩 축이 조금 어긋난 리그에서도 손발은 제자리, 나머지가 나눠 짐
            wgt = END_WEIGHT if i == 2 else MID_WEIGHT
            out += X.scl(X.sub(X.pos_of(w), X.pos_of(tgt[i])), wgt)
        if i < 2:
            out += X.scl(X.rot_error(X.rot_of(tgt[i]), X.rot_of(w)), rscale * ROT_WEIGHT)
    return out


def _lm(var, residual, ch, step, iterations=LM_ITERATIONS):
    """채널 목록 var[(노드, 속성)]을 변수로 residual()의 제곱합을 줄인다(Levenberg-Marquardt, 유한 차분).
    바뀐 채널은 ch에 기록. → 마지막 제곱합."""
    if not var:
        return None
    plug = lambda v: "%s.%s" % v                      # noqa: E731
    orig = [cmds.getAttr(plug(v)) for v in var]
    x = list(orig)

    def put(vals):
        for v, val in zip(var, vals):
            cmds.setAttr(plug(v), val)

    r = residual()
    cost = sum(e * e for e in r)
    lam = 1e-3
    n = len(var)
    for _ in range(iterations):
        if cost < 1e-16:
            break
        cols = []
        for k in range(n):
            xk = list(x)
            xk[k] += step
            put(xk)
            cols.append([(a - b) / step for a, b in zip(residual(), r)])
        put(x)
        jtj = [[sum(cols[i][m] * cols[j][m] for m in range(len(r))) for j in range(n)] for i in range(n)]
        g = [sum(cols[i][m] * r[m] for m in range(len(r))) for i in range(n)]
        improved, dx = False, None
        for _try in range(8):
            a = [[jtj[i][j] + (lam * (jtj[i][i] + 1e-9) if i == j else 0.0) for j in range(n)] for i in range(n)]
            dx = X.solve(a, [-gi for gi in g])
            if dx is None:
                lam *= 10.0
                continue
            xn = [xi + di for xi, di in zip(x, dx)]
            put(xn)
            rn = residual()
            cn = sum(e * e for e in rn)
            if cn < cost:
                x, r, cost = xn, rn, cn
                lam = max(lam * 0.3, 1e-9)
                improved = True
                break
            put(x)
            lam *= 10.0
        if not improved or max(abs(d) for d in dx or [0.0]) < 1e-7:
            break
    put(x)
    for v, o, val in zip(var, orig, x):
        if abs(o - val) > 1e-6 and plug(v) not in ch.plugs:
            ch.plugs.append(plug(v))
    return cost


def _rscale(tgt):
    return max(0.5 * (X.length(X.sub(X.pos_of(tgt[1]), X.pos_of(tgt[0])))
                      + X.length(X.sub(X.pos_of(tgt[2]), X.pos_of(tgt[1])))), 1e-6)


def _solve_chain(fk, locs, tgt, ch):
    """위·가운데 FK의 열린 회전 채널(도)을 변수로 — 위치 우선(_residual 가중치)."""
    var = [(n, a) for n in fk[:2] for a in _ROT if _settable(n, a)]
    rs = _rscale(tgt)
    _lm(var, lambda: _residual(locs, tgt, rs), ch, step=0.05)


def _fk_to_ik(ns, limb, sw, ch):
    fk = [ns + n for n in limb["fk"][:3]]
    locs = [_prt(ns, n) for n in limb["fk"][:3]]
    leaves = [(ns + c, _toe_joint(ns, c)) for c in limb.get("toe", [])]
    leaves = [(c, j) for c, j in leaves if j and cmds.objExists(c)]

    cmds.setAttr(sw, 1)
    tgt = [_world(l) for l in locs]
    leaf_tgt = [_world(j) for _c, j in leaves]
    cmds.setAttr(sw, 0)
    leaf_fk = [_world(j) for _c, j in leaves]

    # 1) 위·가운데 회전
    _match_rot(fk[0], locs[0], tgt[0], ch)
    _match_rot(fk[1], locs[1], tgt[1], ch)
    # 2) 스트레치 — IK 마디 길이에 맞춰 FK 스케일 주축
    for i in (0, 1):
        ax = _scale_axis(fk[i])
        if ax is None:
            continue
        seg = lambda: X.length(X.sub(X.pos_of(_world(locs[i + 1])), X.pos_of(_world(locs[i]))))  # noqa: E731
        cur = seg()
        want = X.length(X.sub(X.pos_of(tgt[i + 1]), X.pos_of(tgt[i])))
        if cur > 1e-9 and abs(want / cur - 1.0) > 1e-5:
            s = _attr(fk[i], _SCL[ax])
            ch.set(fk[i], _SCL[ax], s * want / cur)
            # 스케일이 마디 길이를 실제로 바꾸는 리그에서만 유지(컨스트레인트로 이어진 FK는 스케일을 안 받음)
            if abs(seg() - want) >= abs(cur - want) - 1e-9:
                cmds.setAttr("%s.%s" % (fk[i], _SCL[ax]), s)
                plug = "%s.%s" % (fk[i], _SCL[ax])
                if plug in ch.plugs:
                    ch.plugs.remove(plug)
    # 3) 위·가운데의 열린 회전 채널을 함께 풀어 위·가운데·끝 차이를 최소로(감쇠 최소제곱).
    #    경첩처럼 채널이 잠겨 한 번에 못 맞추는 경우 — 축이 맞는 리그면 0, 조금 어긋난 리그면 가장 가까운 자세.
    #    (예전의 '경첩 조준 → 위 뼈 최소 회전' 반복은 실제 리그에서 위 뼈 꼬임을 놓쳐 수렴하지 않았다)
    _solve_chain(fk, locs, tgt, ch)
    # 4) 끝(손·발) 회전
    _match_rot(fk[2], locs[2], tgt[2], ch)
    # 5) ball·toe — IK와 FK 결과가 다른 것만(순서대로: 위 마디가 먼저)
    for (c, j), t, f in zip(leaves, leaf_tgt, leaf_fk):
        if X.rot_angle(X.rot_of(t), X.rot_of(f)) > 1e-3:
            _match_rot(c, j, t, ch)
    return locs + [j for _c, j in leaves], tgt + leaf_tgt


# ---------------------------------------------------------------- IK → FK
def _ik_to_fk(ns, limb, sw, ch):
    locs = [_prt(ns, n) for n in limb["fk"][:3]]
    ik = ns + limb["ik"][0]
    pv = ns + limb["pv"][0] if limb.get("pv") else None

    cmds.setAttr(sw, 0)
    tgt = [_world(l) for l in locs]
    cmds.setAttr(sw, 1)

    # 1) 구간 IK 컨트롤(위·가운데 마디)과 발 롤을 0으로 — 안 그러면 IK 발과 FK 발이 겹치지 않는다
    for role in ("ik_root", "ik_mid"):
        for n in limb.get(role) or []:
            n = ns + n
            if cmds.objExists(n):
                for a in _TRN + _ROT:
                    ch.set(n, a, 0.0)
    for a in FOOT_ROLL_ATTRS:
        if cmds.attributeQuery(a, node=ik, exists=True):
            ch.set(ik, a, 0.0)
    # 2) 끝 IK와 PV를 번갈아, 차이가 작아질 때까지(발처럼 IK 컨트롤과 끝이 완전히 고정 관계가 아닌 경우도)
    #    PV: 지금 PV를 IK 위 뼈의 로컬 좌표로 읽어 FK 위 뼈에 그대로 옮긴다 — IK가 PV 평면에 맞춰 위 뼈를
    #    꼬는 관계를 그대로 쓰므로 펴진 팔다리에서도 꼬임이 맞는다(예전 '투영점 + 지금 PV 쪽'은 펴진 다리에서
    #    위 뼈가 97° 꼬였다 — Maya 실측).
    # 굽어 있으면 PV는 FK 팔꿈치로 기하 계산(투영점 → 팔꿈치 쪽, 위 마디 길이만큼), 거의 펴졌으면 위 뼈 로컬 옮기기
    p0, p1, p2 = (X.pos_of(m) for m in tgt)
    chain = X.unit(X.sub(p2, p0))
    off = X.sub(X.sub(p1, p0), X.scl(chain, X.dot(X.sub(p1, p0), chain)))
    straight = X.length(off) < STRAIGHT_RATIO * max(X.length(X.sub(p1, p0)), 1e-9)
    first = True
    for _ in range(IK_ITERATIONS):
        w = X.mul4(X.mul4(_world(ik), X.inv4(_world(locs[2]))), tgt[2])
        _set_world_rot(ik, X.rot_of(w), ch)
        rp = _vec(ik, "rotatePivot")
        _set_pivot_pos(ik, X.add(X.vmul3(rp, X.lin_of(w)), X.pos_of(w)), ch)
        if pv and cmds.objExists(pv):
            if first:
                # 시작값: 위 뼈 로컬 옮기기(펴진 다리에서 정확)와 기하 PV 중 팔꿈치가 더 가까운 쪽
                root = _world(locs[0])
                local = X.vmul3(X.sub(_pivot_ws(pv), X.pos_of(root)), X.inv3(X.lin_of(root)))
                cands = [X.add(X.vmul3(local, X.lin_of(tgt[0])), X.pos_of(tgt[0]))]
                if not straight:
                    g = X.pole_position(p0, p1, p2)
                    if g is not None:
                        cands.append(g)
                best = None
                for c in cands:
                    _set_pivot_pos(pv, c, ch)
                    e = X.length(X.sub(X.pos_of(_world(locs[1])), p1))
                    if best is None or e < best[0]:
                        best = (e, c)
                _set_pivot_pos(pv, best[1], ch)
                first = False
            # PV 위치를 팔꿈치 위치 기준으로 직접 푼다 — PV 컨스트레인트 오프셋 등으로 PV 컨트롤 위치와
            # 실제 극점이 달라도 맞는다(공식만 쓰면 손대지 않은 팔도 팔꿈치가 1.6 밀렸다 — Maya 실측)
            var = [(pv, a) for a in _TRN if _settable(pv, a)]
            rs = _rscale(tgt)
            # 팔꿈치 위치만 본다 — 위 뼈 꼬임 차이(IK 쪽 트위스트 없는 카피본 몫)는 0이 될 수 없어서,
            # 회전 항을 넣으면 그 몫이 팔꿈치를 끌어당겼다(Maya 실측 0.04)
            _lm(var, lambda: X.sub(X.pos_of(_world(locs[1])), p1),
                ch, step=max(rs * 0.001, 1e-4), iterations=30)
        dp, _dr = _deviation(locs, tgt)
        if dp < 1e-5:
            break
    return locs, tgt


# ---------------------------------------------------------------- 별칭
def register_alias():
    """생성 코드(from riso_picker import match)를 일반 스크립트로 실행해도 동작하게 riso_picker 별칭을 둔다.
    장면에 진짜 riso_picker 패키지(예전 독립 피커)가 있으면 건드리지 않는다. → 등록했으면 True."""
    import sys
    import types
    try:
        import importlib.util as _iu
        if "riso_picker" in sys.modules or _iu.find_spec("riso_picker") is not None:
            return False
    except (ImportError, ValueError, AttributeError):
        if "riso_picker" in sys.modules:
            return False
    mod = types.ModuleType("riso_picker")
    mod.__doc__ = "RISO Rig 피커 별칭(riso_rig.picker) — 생성된 맞추기 버튼 코드용"
    mod.match = sys.modules[__name__]
    sys.modules["riso_picker"] = mod
    sys.modules["riso_picker.match"] = mod.match
    return True


# ---------------------------------------------------------------- 실행
def run(ns, pid, mode, limb=None, log=None):
    """→ (성공, 메시지 키, 값 dict). 메시지는 피커 i18n 키(match_done·match_fail_*)."""
    if pid not in LIMBS or mode not in MODES:
        return False, "match_fail_args", {"limb": pid, "mode": mode}
    ns = ns or ""
    info = _limb_from_rig(ns, pid) or limb
    if not info or not info.get("switch") or len(info.get("fk") or []) < 3 or not info.get("ik"):
        return False, "match_fail_limb", {"limb": pid}
    sw = ns + info["switch"]
    if not cmds.objExists(sw):
        return False, "match_fail_missing", {"name": sw}
    for n in info["fk"][:3] + info["ik"][:1]:
        if not cmds.objExists(ns + n):
            return False, "match_fail_missing", {"name": ns + n}

    ch = _Changes()
    before = cmds.getAttr(sw)
    cmds.undoInfo(openChunk=True, chunkName="RISO Picker match")
    try:
        try:
            if mode == "fk_to_ik":
                nodes, targets = _fk_to_ik(ns, info, sw, ch)
                final = 0.0
            else:
                nodes, targets = _ik_to_fk(ns, info, sw, ch)
                final = 1.0
        except Exception:
            cmds.setAttr(sw, before)
            raise
        cmds.setAttr(sw, final)
        if abs(before - final) > 1e-9:
            ch.plugs.append(sw)
        # 위치는 모든 뼈, 회전은 끝(손·발)과 ball·toe만 — 위·가운데 회전 차이는 IK 쪽 아래팔 꼬임처럼
        # FK 경첩으로 만들 수 없는 몫이 섞일 수 있어 따로(rot_chain) 알려 준다
        dp, _ = _deviation(nodes, targets)
        _, dr = _deviation(nodes[2:], targets[2:])
        _, dr_chain = _deviation(nodes[:2], targets[:2])
        keyed = False
        if cmds.autoKeyframe(q=True, state=True):
            for plug in ch.plugs:
                cmds.setKeyframe(plug)
            if sw not in ch.plugs:
                cmds.setKeyframe(sw)          # 같은 값이어도 이 프레임의 IKFK를 고정
            keyed = True
        return True, "match_done", {"limb": pid, "mode": mode, "pos": dp, "rot": dr, "rot_chain": dr_chain,
                                    "n": len(ch.plugs), "keyed": keyed}
    finally:
        cmds.undoInfo(closeChunk=True)
