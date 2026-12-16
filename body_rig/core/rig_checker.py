# -*- coding: utf-8 -*-
"""
리그 점검 — 빌드한 리그를 한 번에 진단한다.

기본 점검(읽기 전용)
  1. 바인드 구동     웨이트 있는 뼈가 리그에 구동되는지(부모만 따라가는 뼈는 '주의')
  2. 바인드 자세     컨트롤이 기본값일 때 뼈가 스킨 바인드 자세와 같은지
  3. 손가락          FK·IK 오차, 조준 방향, 스케일 블렌드
  4. 팔·다리·Prt     Prt_loc을 쓰는 뼈의 위치·조준 방향
  5. 컨트롤 기본값   키 가능한 채널에 남은 값(이동·회전 0, 스케일 1)
  6. 스킨 영향       스킨 영향이 바인드 뼈뿐인지(컨트롤·카피본·로케이터가 섞였는지)
  7. 사이클          평가 사이클 유무
동작 점검(항상 — 끝나면 반드시 원래 값으로 되돌린다)
 10. 동작 범위      뼈 기준으로 찾은 컨트롤을 부위 묶음별로(루트 → COG → 몸통 → 팔 → 손 →
                    다리 → 애드본) 회전(루트·COG 360도, 나머지 90도), IK·폴벡터 이동(키 × 0.11),
                    리버스 풋·범위 있는 속성까지 뷰포트에서 보여준다(실제 경과 시간 기준
                    seconds초 — 나중에 Plugin Setting에서). 측정은 하지 않는다(측정이 정상으로 나오도록 리그를 만들어 왔으므로). Esc로 취소
  8. 글로벌 스케일   Global_Scale을 2로 → 뼈가 정확히 비례하는지 → 원복
  9. IKFK 전환       IKFK를 0 ↔ 1로 → 바인드 자세에서 튀지 않는지 → 원복

결과: [(번호, 제목, 상태, 요약, [상세 줄...]), ...]  상태는 "통과"·"주의"·"실패"·"건너뜀".
Maya 2026 이하 파이썬 호환(math.dist 등 3.8+ 함수 쓰지 않음).
"""
import math
import time
import maya.cmds as cmds


def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(지연). core가 불러오는 순간 utils를 건드리지 않아
    순환 가져오기가 생기지 않고, 실패해도 한국어로 동작한다."""
    try:
        from ..utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text


PASS, WARN, FAIL, SKIP = "통과", "주의", "실패", "건너뜀"
POS_TOL = 1e-3          # 위치 오차(씬 단위)
ANG_TOL = 0.05          # 방향 오차(도)
SCL_TOL = 1e-3          # 스케일 오차
VISUAL_SECONDS = 10.0   # 동작 점검을 눈으로 보이게 하는 전체 시간(초) — 0이면 바로 측정만
GLOBAL_SCALE_SECONDS = 1.0   # 글로벌 스케일 1 → 2 → 0.1 → 1 시연 시간(초)


# ── 공용 도우미 ────────────────────────────────────────────────────────
def _short(n):
    return n.split("|")[-1]


def _pos(n):
    return cmds.xform(n, q=True, ws=True, t=True)


def _dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _mat(n):
    return cmds.xform(n, q=True, ws=True, matrix=True)


def _axes(m):
    out = []
    for i in range(3):
        v = m[i * 4:i * 4 + 3]
        ln = math.sqrt(sum(c * c for c in v)) or 1.0
        out.append([c / ln for c in v])
    return out


def _scale_of(m):
    return [math.sqrt(sum(c * c for c in m[i * 4:i * 4 + 3])) for i in range(3)]


def _rot_err_deg(m1, m2):
    a1, a2 = _axes(m1), _axes(m2)
    worst = 0.0
    for k in range(3):
        c = max(-1.0, min(1.0, sum(a1[k][q] * a2[k][q] for q in range(3))))
        worst = max(worst, math.degrees(math.acos(c)))
    return worst


def _inv44(m):
    """4×4 행렬(행 우선 16개) 역행렬 — 가우스 소거."""
    a = [list(m[i * 4:i * 4 + 4]) + [1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    for c in range(4):
        p = max(range(c, 4), key=lambda r: abs(a[r][c]))
        if abs(a[p][c]) < 1e-12:
            return None
        a[c], a[p] = a[p], a[c]
        pv = a[c][c]
        a[c] = [x / pv for x in a[c]]
        for r in range(4):
            if r != c:
                f = a[r][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return [a[i][4 + j] for i in range(4) for j in range(4)]


def _deforms_mesh(sc):
    """skinCluster가 메쉬를 변형하는지. 리그 안 보조 스킨(PV 가이드 점선 커브 등)은 아님."""
    try:
        geo = cmds.skinCluster(sc, q=True, geometry=True) or []
    except RuntimeError:
        return True
    return not geo or any(cmds.nodeType(g) == "mesh" for g in geo)


def _skin_influences():
    """{뼈 긴 이름: (skinCluster, 영향 번호)} — 웨이트 있는 영향만. 메쉬 스킨만 봄(PV 가이드 커브의
    보조 조인트처럼 리그가 만든 커브 스킨은 바인드 뼈가 아니라서 점검 대상이 아님)."""
    out = {}
    for sc in cmds.ls(type="skinCluster") or []:
        if not _deforms_mesh(sc):
            continue
        weighted = set(cmds.skinCluster(sc, q=True, weightedInfluence=True) or [])
        _wshort = {_short(w) for w in weighted}
        idx_conns = cmds.listConnections(f"{sc}.matrix", source=True, destination=False,
                                         connections=True, plugs=False) or []
        # idx_conns: [sc.matrix[i], node, sc.matrix[j], node, ...]
        for k in range(0, len(idx_conns) - 1, 2):
            dst, node = idx_conns[k], idx_conns[k + 1]
            try:
                idx = int(dst.split("[")[-1].rstrip("]"))
            except ValueError:
                continue
            if _short(node) in _wshort:
                longn = (cmds.ls(node, long=True) or [node])[0]
                out.setdefault(longn, (sc, idx))
    return out


def _is_driven(j):
    """이동·회전·스케일·offsetParentMatrix에 들어오는 연결(제약 포함)이 있으면 구동."""
    for a in ("translate", "rotate", "scale", "translateX", "translateY", "translateZ",
              "rotateX", "rotateY", "rotateZ", "scaleX", "scaleY", "scaleZ",
              "offsetParentMatrix", "jointOrient"):
        try:
            if cmds.listConnections(f"{j}.{a}", source=True, destination=False):
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def _ctrls():
    return [c for c in (cmds.ls("*_CTRL", type="transform", long=True) or [])]


# ── 기본 점검 ──────────────────────────────────────────────────────────
def check_drive(infl):
    undriven = [j for j in infl if not _is_driven(j)]
    detail = [tr("{p0} — 부모만 따라감(직접 구동 없음)", p0=_short(j)) for j in sorted(undriven)]
    if not infl:
        return (1, tr("바인드 구동"), SKIP, tr("스킨이 없습니다"), [])
    st = PASS if not undriven else WARN
    return (1, tr("바인드 구동"), st,
            tr("웨이트 있는 뼈 {p0}개 중 직접 구동 {p1}개", p0=len(infl), p1=len(infl) - len(undriven))
            + (tr(", 부모만 따라감 {p0}개", p0=len(undriven)) if undriven else ""), detail)


def check_bind_pose(infl, ctrl_dirty):
    worst_p, worst_r, worst_s, bad = 0.0, 0.0, 0.0, []
    for j, (sc, idx) in infl.items():
        try:
            bpm = cmds.getAttr(f"{sc}.bindPreMatrix[{idx}]")
        except Exception:  # noqa: BLE001
            continue
        bw = _inv44(bpm)
        if not bw:
            continue
        cw = _mat(j)
        dp = _dist(bw[12:15], cw[12:15])
        dr = _rot_err_deg(bw, cw)
        ds = max(abs(a - b) for a, b in zip(_scale_of(bw), _scale_of(cw)))
        worst_p, worst_r, worst_s = max(worst_p, dp), max(worst_r, dr), max(worst_s, ds)
        if dp > POS_TOL or dr > ANG_TOL or ds > SCL_TOL:
            bad.append(tr("{p0} — 위치 {p1:.4f} / 회전 {p2:.3f}도 / 스케일 {p3:.4f}", p0=_short(j), p1=dp, p2=dr, p3=ds))
    st = PASS if not bad else (WARN if ctrl_dirty else FAIL)
    note = tr(" (컨트롤에 남은 값이 있어 참고용)") if (bad and ctrl_dirty) else ""
    return (2, tr("바인드 자세"), st,
            tr("최대 위치 {p0:.4f} / 회전 {p1:.3f}도 / 스케일 {p2:.4f}{p3}", p0=worst_p, p1=worst_r, p2=worst_s, p3=note), bad)


def _finger_bones():
    out = []
    for lr in ("l", "r"):
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            segs = []
            for s in (1, 2, 3):
                for n in (f"{f}_{lr}_{s:02d}", f"{f}_{s:02d}_{lr}"):
                    if cmds.objExists(n):
                        segs.append(n)
                        break
            if segs:
                out.append((f, lr, segs))
    return out


def check_fingers():
    rows = _finger_bones()
    if not rows:
        return (3, tr("손가락"), SKIP, tr("손가락 뼈가 없습니다"), [])
    bad, worst_p, worst_a, worst_s = [], 0.0, 0.0, 0.0
    for f, lr, segs in rows:
        ikfk = 0.0
        for p in cmds.ls(f"*_{lr}_Set_CTRL.{f}_IKFK") or []:
            ikfk = cmds.getAttr(p)
            break
        hs = 1.0
        for p in cmds.ls(f"*_{lr}_Set_CTRL.Hand_Scale") or []:
            hs = cmds.getAttr(p)
            break
        for i, b in enumerate(segs):
            src = f"{b}_CopyBone_IK" if ikfk >= 0.5 else f"{b}_CTRL"
            if cmds.objExists(src):
                d = _dist(_pos(b), _pos(src))
                worst_p = max(worst_p, d)
                if d > POS_TOL:
                    bad.append(tr("{p0} — {p1} 위치 오차 {p2:.4f}", p0=b, p1='IK' if ikfk >= 0.5 else 'FK', p2=d))
            if i + 1 < len(segs):
                v = [x - y for x, y in zip(_pos(segs[i + 1]), _pos(b))]
                dl = math.sqrt(sum(x * x for x in v)) or 1.0
                ax = _axes(_mat(b))
                c = max(abs(sum(ax[k][q] * v[q] for q in range(3))) for k in range(3)) / dl
                ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
                worst_a = max(worst_a, ang)
                if ang > ANG_TOL:
                    bad.append(tr("{p0} — 조준 방향 오차 {p1:.3f}도", p0=b, p1=ang))
            cbf, cbi = f"{b}_CopyBone_FK", f"{b}_CopyBone_IK"
            sf_src = cbf if cmds.objExists(cbf) else f"{b}_CTRL"
            if cmds.objExists(sf_src):
                w = ikfk if cmds.objExists(cbi) else 0.0
                sf = cmds.getAttr(f"{sf_src}.scale")[0]
                si = cmds.getAttr(f"{cbi}.scale")[0] if cmds.objExists(cbi) else sf
                exp = [(sf[k] * (1 - w) + si[k] * w) * hs for k in range(3)]
                got = cmds.getAttr(f"{b}.scale")[0]
                ds = max(abs(exp[k] - got[k]) for k in range(3))
                worst_s = max(worst_s, ds)
                if ds > SCL_TOL:
                    bad.append(tr("{p0} — 스케일 오차 {p1:.4f}", p0=b, p1=ds))
    st = PASS if not bad else FAIL
    return (3, tr("손가락"), st,
            tr("{p0}개 손가락 — 위치 {p1:.4f} / 조준 {p2:.3f}도 / 스케일 {p3:.4f}", p0=len(rows), p1=worst_p, p2=worst_a, p3=worst_s),
            bad)


def check_prt():
    prts = cmds.ls("*_Prt_loc", type="transform") or []
    if not prts:
        return (4, tr("팔·다리·Prt"), SKIP, tr("Prt_loc이 없습니다"), [])
    bad, worst_p, worst_a, n = [], 0.0, 0.0, 0
    for p in prts:
        b = p[:-len("_Prt_loc")]
        if not cmds.objExists(b) or cmds.nodeType(b) != "joint":
            continue
        n += 1
        d = _dist(_pos(b), _pos(p))
        worst_p = max(worst_p, d)
        if d > POS_TOL:
            bad.append(tr("{p0} — Prt_loc과 위치 오차 {p1:.4f}", p0=b, p1=d))
        # 조준 널(…_Aim)이 있는 뼈만 — 그 조준 제약의 실제 대상 쪽 뼈와 비교한다
        # (손처럼 자식에 Prt_loc이 있어도 조준하지 않는 뼈는 제외)
        aims = [a for a in (cmds.listRelatives(p, children=True, type="transform") or [])
                if a.endswith("_Aim")]
        tgt_bone, aim_vec = None, None
        for a in aims:
            for ac in cmds.listRelatives(a, type="aimConstraint") or []:
                for t in cmds.aimConstraint(ac, q=True, targetList=True) or []:
                    tb = _short(t)
                    tb = tb[:-len("_Prt_loc")] if tb.endswith("_Prt_loc") else tb
                    if cmds.objExists(tb) and cmds.nodeType(tb) == "joint":
                        tgt_bone = tb
                        try:                       # 조준 널의 실제 조준 축(뼈 로컬, 바인드 기준)
                            aim_vec = list(cmds.getAttr(f"{ac}.aimVector")[0])
                        except Exception:  # noqa: BLE001
                            aim_vec = None
                        break
        if tgt_bone:
            v = [x - y for x, y in zip(_pos(tgt_bone), _pos(b))]
            dl = math.sqrt(sum(x * x for x in v))
            if dl > 1e-6:
                ax = _axes(_mat(b))
                local = [sum(ax[k][q] * v[q] for q in range(3)) / dl for k in range(3)]
                al = math.sqrt(sum(x * x for x in aim_vec)) if aim_vec else 0.0
                if al > 1e-6:
                    # 조준 축이 뼈 축과 다를 수 있다(예: spine 끝 → 앞쪽에 있는 neck) — 그 축과 비교
                    c = sum(x * y / al for x, y in zip(local, aim_vec))
                else:
                    c = max(abs(x) for x in local)      # 조준 축을 못 읽으면 예전처럼 가장 가까운 뼈 축
                ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
                worst_a = max(worst_a, ang)
                if ang > ANG_TOL:
                    bad.append(tr("{p0} — 다음 마디 조준 오차 {p1:.3f}도", p0=b, p1=ang))
    st = PASS if not bad else FAIL
    return (4, tr("팔·다리·Prt"), st, tr("Prt 뼈 {p0}개 — 위치 {p1:.4f} / 조준 {p2:.3f}도", p0=n, p1=worst_p, p2=worst_a), bad)


def check_ctrl_defaults():
    dirty = []
    for c in _ctrls():
        for a, dv in (("translateX", 0), ("translateY", 0), ("translateZ", 0),
                      ("rotateX", 0), ("rotateY", 0), ("rotateZ", 0),
                      ("scaleX", 1), ("scaleY", 1), ("scaleZ", 1)):
            plug = f"{c}.{a}"
            try:
                if (not cmds.getAttr(plug, keyable=True) or cmds.getAttr(plug, lock=True)
                        or cmds.listConnections(plug, source=True, destination=False)):
                    continue
                v = cmds.getAttr(plug)
            except Exception:  # noqa: BLE001
                continue
            if abs(v - dv) > 1e-4:
                dirty.append(f"{_short(c)}.{a} = {v:.4f}")
    st = PASS if not dirty else WARN
    return (5, tr("컨트롤 기본값"), st,
            tr("남은 값 없음") if not dirty else tr("기본값이 아닌 채널 {p0}개", p0=len(dirty)), dirty), bool(dirty)


def check_skin_influences():
    bad = []
    for sc in cmds.ls(type="skinCluster") or []:
        for inf in cmds.skinCluster(sc, q=True, influence=True) or []:
            s = _short(inf)
            if (cmds.nodeType(inf) != "joint" or s.endswith("_CTRL") or "CopyBone" in s
                    or "Prt_loc" in s or s.endswith("_loc")):
                bad.append(f"{sc}: {s}({cmds.nodeType(inf)})")
    n_sc = len(cmds.ls(type="skinCluster") or [])
    if not n_sc:
        return (6, tr("스킨 영향"), SKIP, tr("스킨이 없습니다"), [])
    st = PASS if not bad else FAIL
    return (6, tr("스킨 영향"), st,
            tr("스킨 {p0}개 — 바인드 뼈가 아닌 영향 {p1}개", p0=n_sc, p1=len(bad)), bad)


def check_cycles():
    try:
        plugs = cmds.cycleCheck(all=True) or []
    except Exception as e:  # noqa: BLE001
        return (7, tr("사이클"), SKIP, tr("검사할 수 없습니다({p0})", p0=e), [])
    plugs = [p for p in plugs if p]
    st = PASS if not plugs else FAIL
    return (7, tr("사이클"), st, tr("없음") if not plugs else tr("사이클에 걸린 속성 {p0}개", p0=len(plugs)),
            plugs[:200])


# ── 동작 점검(원복 보장) ───────────────────────────────────────────────
def _animate(plugs, start, end, seconds, steps=24):
    """plugs를 start → end로 조금씩 바꾸며 뷰포트를 다시 그린다(보여주기용).
    start·end는 {plug: 값}. seconds가 0이면 바로 end로."""
    if seconds <= 0:
        for p, v in end.items():
            cmds.setAttr(p, v)
        return
    dt = seconds / steps
    for i in range(1, steps + 1):
        t = i / float(steps)
        for p in plugs:
            cmds.setAttr(p, start[p] + (end[p] - start[p]) * t)
        cmds.refresh(force=True)
        time.sleep(dt)

def check_global_scale(infl, seconds=None):
    """Global_Scale 1 → 2 → 0.1 → 1(전체 GLOBAL_SCALE_SECONDS초).
    2·0.1 두 지점에서 뼈 위치가 tier1 피벗 기준으로 정확히 비례하고 스케일도 그 배율인지."""
    plugs = [p for p in (cmds.ls("*.Global_Scale") or [])
             if not cmds.getAttr(p, lock=True)]
    if not plugs:
        if cmds.ls("*.Global_Scale"):          # 속성은 있는데 잠김 — Plugin Setting에서 끔
            return (8, tr("글로벌 스케일"), SKIP, tr("글로벌 스케일 꺼짐(Global_Scale 잠김)"), [])
        return (8, tr("글로벌 스케일"), SKIP, tr("Global_Scale 속성이 없습니다"), [])
    plug = plugs[0]
    node = plug.split(".")[0]
    orig = cmds.getAttr(plug)
    piv = cmds.xform(node, q=True, ws=True, rp=True)
    before = {j: _mat(j) for j in infl}
    bad, worst_p, worst_s = [], 0.0, 0.0
    _seg = GLOBAL_SCALE_SECONDS / 3.0

    def _measure(f):
        nonlocal worst_p, worst_s
        for j, m0 in before.items():
            m1 = _mat(j)
            exp = [piv[k] + (m0[12 + k] - piv[k]) * f for k in range(3)]
            dp = _dist(exp, m1[12:15])
            s0, s1 = _scale_of(m0), _scale_of(m1)
            ds = max(abs(s1[k] - s0[k] * f) for k in range(3))
            worst_p, worst_s = max(worst_p, dp), max(worst_s, ds)
            if dp > POS_TOL * max(f, 1.0) * 2 or ds > SCL_TOL * max(f, 1.0) * 2:
                bad.append(tr("×{p0:g} {p1} — 위치 {p2:.4f} / 스케일 {p3:.4f}", p0=f, p1=_short(j), p2=dp, p3=ds))
    try:
        _animate([plug], {plug: orig}, {plug: orig * 2.0}, _seg, steps=8)
        cmds.setAttr(plug, orig * 2.0)
        _measure(2.0)
        _animate([plug], {plug: orig * 2.0}, {plug: orig * 0.1}, _seg, steps=8)
        cmds.setAttr(plug, orig * 0.1)
        _measure(0.1)
        _animate([plug], {plug: orig * 0.1}, {plug: orig}, _seg, steps=8)
    finally:
        cmds.setAttr(plug, orig)
        cmds.refresh(force=True)
    st = PASS if not bad else FAIL
    return (8, tr("글로벌 스케일"), st,
            tr("{p0} 1 → 2 → 0.1 → 1 — 최대 위치 {p1:.4f} / 스케일 {p2:.4f} (원복 완료)", p0=plug, p1=worst_p, p2=worst_s),
            bad)


def check_ikfk(infl, seconds=None):
    plugs = []
    for c in _ctrls():
        for a in cmds.listAttr(c, userDefined=True) or []:
            if not a.endswith("IKFK"):
                continue
            p = f"{c}.{a}"
            try:
                if not cmds.getAttr(p, lock=True) and not cmds.listConnections(
                        p, source=True, destination=False):
                    plugs.append(p)
            except Exception:  # noqa: BLE001
                pass
    if not plugs:
        return (9, tr("IKFK 전환"), SKIP, tr("IKFK 속성이 없습니다"), [])
    orig = {p: cmds.getAttr(p) for p in plugs}
    bad, worst_p, worst_r = [], 0.0, 0.0
    _seg = (VISUAL_SECONDS if seconds is None else seconds) * 0.6 / 3.0
    zero = {p: 0.0 for p in plugs}
    one = {p: 1.0 for p in plugs}
    try:
        _animate(plugs, orig, zero, _seg)
        for p in plugs:
            cmds.setAttr(p, 0.0)
        m0 = {j: _mat(j) for j in infl}
        _animate(plugs, zero, one, _seg)
        for p in plugs:
            cmds.setAttr(p, 1.0)
        m1 = {j: _mat(j) for j in infl}
        _animate(plugs, one, orig, _seg)
        for j in infl:
            dp = _dist(m0[j][12:15], m1[j][12:15])
            dr = _rot_err_deg(m0[j], m1[j])
            worst_p, worst_r = max(worst_p, dp), max(worst_r, dr)
            if dp > POS_TOL or dr > ANG_TOL:
                bad.append(tr("{p0} — FK↔IK 위치 {p1:.4f} / 회전 {p2:.3f}도", p0=_short(j), p1=dp, p2=dr))
    finally:
        for p, v in orig.items():
            cmds.setAttr(p, v)
        cmds.refresh(force=True)
    st = PASS if not bad else WARN
    return (9, tr("IKFK 전환"), st,
            tr("IKFK {p0}개 — 최대 위치 {p1:.4f} / 회전 {p2:.3f}도 (원복 완료)", p0=len(plugs), p1=worst_p, p2=worst_r), bad)


# ── 동작 범위 테스트(ROM) ─────────────────────────────────────────────
# 설계: 뼈를 바탕으로 만들어진 컨트롤을 계층 순서대로 탐색해 회전 중심으로
# 움직여 본다. 측정 패스(뷰포트 갱신 없이 컨트롤마다)와 시연 패스(부위 묶음 동시,
# 뷰포트에 보이게)를 나눠, 문제는 컨트롤 단위로 정확히 짚고 보여주기는 짧게.
import re as _re

_SKIP_ATTR_RE = _re.compile(r"(?i)(ikfk|vis|follow|weight|scale|global|offset|stretch|soft)")
# 범위가 없어도 시험하는 리버스 풋 계열 속성(±30)
_FOOT_ATTR_RE = _re.compile(r"(?i)(toe|ball|heel|bank|roll|tilt|tap|twist)")
_GROUP_RULES = (                       # 시연 묶음(뼈 이름 기준)
    ("루트", _re.compile(r"(?i)^(root|master)($|[_.\d])")),
    ("COG", _re.compile(r"(?i)^cog($|[_.\d])")),
    ("몸통", _re.compile(r"(?i)(pelvis|hip|spine|chest|neck|head)")),
    ("손", _re.compile(r"(?i)(thumb|index|middle|ring|pinky|metacarpal|cup|palm)")),
    ("팔", _re.compile(r"(?i)(clav|shoulder|arm|elbow|hand|wrist)")),
    ("다리", _re.compile(r"(?i)(thigh|calf|knee|leg|foot|ankle|ball|toe|heel)")),
)
_IK_RE = _re.compile(r"(?i)(_IK_CTRL$|_PV_|PV_.*_CTRL$)")


def _skeleton_order(infl):
    """스킨 영향 뼈를 루트부터 계층 순서로(깊이 우선, 같은 단계는 이름순)."""
    infl_set = set(infl)
    roots = set()
    for j in infl:
        cur, top = j, j
        while True:
            par = cmds.listRelatives(cur, parent=True, fullPath=True)
            if not par or cmds.nodeType(par[0]) != "joint":
                break
            cur = par[0]
            top = cur
        roots.add(top)
    order = []

    def walk(n):
        if n in infl_set or True:
            order.append(n)
        for c in sorted(cmds.listRelatives(n, children=True, type="joint", fullPath=True) or [],
                        key=_short):
            walk(c)
    for r in sorted(roots, key=_short):
        walk(r)
    return order


def _discover(infl):
    """[(뼈 또는 None, 컨트롤)] 계층 순서 — 뼈 이름이 들어간 컨트롤을 그 뼈에(가장 긴 일치)."""
    bones = _skeleton_order(infl)
    names = sorted({_short(b) for b in bones}, key=len, reverse=True)
    by_bone, orphan = {}, []
    for c in _ctrls():
        cs = _short(c).lower()
        cs2 = _re.sub(r"(?i)_(pv|ik|fk)(?=_)", "", cs)      # hand_PV_l_IK_CTRL → hand_l_CTRL
        hit = next((n for n in names if n.lower() in cs or n.lower() in cs2), None)
        (by_bone.setdefault(hit, []) if hit else orphan).append(c)
    out = [(None, c) for c in sorted(orphan, key=_short)]
    seen = set()
    for b in bones:
        n = _short(b)
        if n in by_bone and n not in seen:
            seen.add(n)
            out += [(n, c) for c in sorted(by_bone[n], key=_short)]

    def _prio(item):
        cs = _short(item[1])
        if _re.search(r"(?i)^(root|master)", cs):
            return 0
        if _re.search(r"(?i)^cog", cs):
            return 1
        return 2
    return sorted(out, key=_prio)                        # 안정 정렬 — 나머지는 계층 순서 유지


def _free(plug):
    try:
        return (cmds.getAttr(plug, keyable=True) and not cmds.getAttr(plug, lock=True)
                and not cmds.listConnections(plug, source=True, destination=False))
    except Exception:  # noqa: BLE001
        return False


def _channel_tests(ctrl, move_d):
    """컨트롤의 시험 목록: [(plug, 정점들, 종류)] — 종류 'rot'|'trans'|'attr'."""
    tests = []
    cs = _short(ctrl)
    if cs.endswith("_Set_CTRL"):
        return tests            # Set_CTRL(속성 전용)은 제외 — 애드본·몸 컨트롤 중심
    full = 360.0 if _re.search(r"(?i)(root|master|cog)", cs) and not _re.search(
        r"(?i)(spine|pelvis)", cs) else 90.0
    for ax in "XYZ":
        p = f"{ctrl}.rotate{ax}"
        if _free(p):
            tests.append((p, [full], "rot"))
    if _IK_RE.search(cs):
        for ax in "XYZ":
            p = f"{ctrl}.translate{ax}"
            if _free(p):
                tests.append((p, [-move_d, move_d], "trans"))
    _uattrs = cmds.listAttr(ctrl, userDefined=True, keyable=True) or []
    for at in _uattrs:
        if _SKIP_ATTR_RE.search(at):
            continue
        # 배율 속성(Spread_index처럼 같은 컨트롤의 본 속성 Spread의 몫) — 본 속성이
        # 0이면 바꿔도 변화가 없어서 제외
        if (any(at != b_ and at.startswith(b_ + "_") for b_ in _uattrs)
                and not any(o_.startswith(at + "_") for o_ in _uattrs)):
            continue       # (Spread_V처럼 자기 몫 속성이 따로 있으면 본 속성이라 남긴다)
        p = f"{ctrl}.{at}"
        try:
            if cmds.getAttr(p, type=True) not in ("double", "float", "doubleLinear", "doubleAngle"):
                continue
            if not _free(p):
                continue
            lo = cmds.attributeQuery(at, node=ctrl, minimum=True) if cmds.attributeQuery(
                at, node=ctrl, minExists=True) else None
            hi = cmds.attributeQuery(at, node=ctrl, maximum=True) if cmds.attributeQuery(
                at, node=ctrl, maxExists=True) else None
        except Exception:  # noqa: BLE001
            continue
        if lo is None or hi is None:
            if not _FOOT_ATTR_RE.search(at):
                continue
            _cur = cmds.getAttr(p)
            lo, hi = [_cur - 30.0], [_cur + 30.0]
        lo, hi = max(lo[0], -90.0), min(hi[0], 90.0)
        if hi - lo < 1e-6:
            continue
        tests.append((p, [lo, hi], "attr"))          # 속성은 절댓값(시작값에 더하지 않음)
    return tests


def _height(infl):
    ys = [_pos(j)[1] for j in infl]
    return (max(ys) - min(ys)) if ys else 180.0


def _ikfk_plugs():
    out = []
    for c in _ctrls():
        for a in cmds.listAttr(c, userDefined=True) or []:
            if a.endswith("IKFK") and _free(f"{c}.{a}"):
                out.append(f"{c}.{a}")
    return out


def _snapshot_ctrls():
    snap = {}
    for c in _ctrls():
        for a in (cmds.listAttr(c, keyable=True) or []):
            p = f"{c}.{a}"
            try:
                if not cmds.getAttr(p, lock=True) and not cmds.listConnections(
                        p, source=True, destination=False):
                    v = cmds.getAttr(p)
                    if isinstance(v, (int, float, bool)):
                        snap[p] = v
            except Exception:  # noqa: BLE001
                pass
    return snap


def _restore(snap):
    for p, v in snap.items():
        try:
            cmds.setAttr(p, v)
        except Exception:  # noqa: BLE001
            pass


def _group_of(bone, ctrl=""):
    if "ADDBONE" in ctrl.upper():
        return "애드본"                     # ADDBONE 그룹 아래 컨트롤(이름에 head가 있어도)
    name = bone or _short(ctrl)
    for g, rx in _GROUP_RULES:
        if rx.search(name):
            return g
    return "애드본" if bone else "루트"


def rom_demo(items, move_d, ikfk_plugs, seconds, cancelled):
    """시연 패스 — 부위 묶음을 동시에 움직이며 뷰포트에 보여준다(전체 seconds초)."""
    if seconds <= 0:
        return
    order = ["루트", "COG", "몸통", "팔", "손", "다리", "애드본"]
    groups = {g: [] for g in order}
    for bone, ctrl in items:
        groups[_group_of(bone, ctrl)].append(ctrl)
    phases = []                              # (제목, {plug: (start, peak)}, ikfk값)
    for g in order:
        cs = groups[g]
        if not cs:
            continue
        for ax in "XYZ":
            pv = {}
            for c in cs:
                for plug, peaks, kind in _channel_tests(c, move_d):
                    if kind == "rot" and plug.endswith(f"rotate{ax}"):
                        pv[plug] = (cmds.getAttr(plug), peaks[-1])
            if pv:
                phases.append((f"{tr(g)} R{ax.lower()}", pv, 0.0))
        tv = {}
        for c in cs:
            for plug, peaks, kind in _channel_tests(c, move_d):
                if kind == "trans":
                    tv[plug] = (cmds.getAttr(plug), peaks[-1])
                elif kind == "attr":
                    _st = cmds.getAttr(plug)
                    tv[plug] = (_st, peaks[-1] - _st)       # 시작 → 최대(절댓값)까지
        if tv:
            phases.append((tr("{p0} IK·속성", p0=tr(g)), tv, 1.0))
    if not phases:
        return
    per = seconds / len(phases)
    for title, pv, ikv in phases:
        if cancelled():
            break
        for p in ikfk_plugs:
            cmds.setAttr(p, ikv)
        try:
            cmds.progressWindow(edit=True, status=tr("리그 점검 — {p0}", p0=title))
        except Exception:  # noqa: BLE001
            pass
        # 실제 경과 시간 기준 — 다시 그리기가 느리면 그만큼 단계가
        # 줄어들 뿐, 묶음마다 정확히 per초(0 → 정점 → 0)
        t0 = time.time()
        while True:
            el = time.time() - t0
            if el >= per or cancelled():
                break
            u = el / per
            t = u * 2.0 if u < 0.5 else (1.0 - u) * 2.0
            for plug, (st0, pk) in pv.items():
                cmds.setAttr(plug, st0 + pk * t)
            cmds.refresh(force=True)
        for plug, (st0, _pk) in pv.items():
            cmds.setAttr(plug, st0)
    for p in ikfk_plugs:
        cmds.setAttr(p, 0.0)
    cmds.refresh(force=True)


# ── 실행 ──────────────────────────────────────────────────────────────
def run(active: bool = True, log=None, seconds: float = None):
    """점검 실행. 정적 점검(1~7) + 글로벌 스케일·IKFK(8·9) + 동작 범위(10).
    seconds: 시연 패스 전체 시간(초) — 나중에 Plugin Setting에서 바꿀 수 있게 열어둔 값.
    모든 컨트롤 값은 시작 전 기록해 끝·취소·오류에 전부 되돌린다. Esc로 취소."""
    L = log or (lambda m, level="정보": None)
    secs = VISUAL_SECONDS if seconds is None else float(seconds)
    results = []
    infl = _skin_influences()
    r5, ctrl_dirty = check_ctrl_defaults()
    snap = _snapshot_ctrls()
    _cancel = [False]

    def cancelled():
        if _cancel[0]:
            return True
        try:
            if cmds.progressWindow(q=True, isCancelled=True):
                _cancel[0] = True
        except Exception:  # noqa: BLE001
            pass
        return _cancel[0]
    cmds.undoInfo(openChunk=True, chunkName="rig_check")
    try:
        cmds.progressWindow(title=tr("리그 점검"), status=tr("정적 점검"), isInterruptable=True,
                            progress=0, maxValue=100)
    except Exception:  # noqa: BLE001
        pass
    try:
        for fn in (lambda: check_drive(infl), lambda: check_bind_pose(infl, ctrl_dirty),
                   check_fingers, check_prt, lambda: r5, check_skin_influences, check_cycles):
            try:
                results.append(fn())
            except Exception as e:  # noqa: BLE001
                results.append((0, tr("점검"), FAIL, tr("점검 중 오류: {p0}", p0=e), []))
        if active and infl:
            _gs_secs = 1.0                            # IKFK 전환 시연(글로벌 스케일은 따로 1초)
            for fn in (lambda: check_global_scale(infl),
                       lambda: check_ikfk(infl, _gs_secs)):
                if cancelled():
                    break
                try:
                    results.append(fn())
                except Exception as e:  # noqa: BLE001
                    results.append((0, tr("동작 점검"), FAIL, tr("점검 중 오류: {p0}", p0=e), []))
            items = _discover(infl)
            move_d = _height(infl) * 0.11
            ikp = _ikfk_plugs()
            try:
                cmds.progressWindow(edit=True, status=tr("동작 범위 — 시연"), progress=70)
            except Exception:  # noqa: BLE001
                pass
            if secs <= 0:
                results.append((10, tr("동작 범위 — 시연"), SKIP, tr("시연 꺼짐(Plugin Setting에서 0초)"), []))
            elif not cancelled():
                _t0 = time.time()
                try:
                    rom_demo(items, move_d, ikp, secs, cancelled)
                    if not _cancel[0]:
                        results.append((10, tr("동작 범위 — 시연"), PASS,
                                        tr("컨트롤 {p0}개를 부위별로 움직여 보여줬습니다({p1:.1f}초, 원복 완료)", p0=len(items), p1=time.time() - _t0), []))
                except Exception as e:  # noqa: BLE001
                    results.append((10, tr("동작 범위 — 시연"), WARN, tr("시연 중 오류: {p0}", p0=e), []))
            if _cancel[0]:
                results.append((10, tr("동작 범위"), SKIP, tr("Esc로 취소 — 모든 값을 되돌렸습니다"), []))
    finally:
        _restore(snap)
        cmds.refresh(force=True)
        try:
            cmds.progressWindow(endProgress=True)
        except Exception:  # noqa: BLE001
            pass
        cmds.undoInfo(closeChunk=True)
    results.sort(key=lambda r: r[0])
    for no, title, st, summary, detail in results:
        L(tr("리그 점검 {p0}. {p1}: {p2} — {p3}", p0=no, p1=title, p2=tr(st), p3=summary),
          level="경고" if st in (FAIL, WARN) else "정보")
        for d in detail[:40]:
            L(f"    {d}")
        if len(detail) > 40:
            L(tr("    … 외 {p0}개", p0=len(detail) - 40))
    return results


def format_report(results) -> str:
    lines = [tr("########## 리그 점검 ##########"), ""]
    for no, title, st, summary, detail in results:
        lines.append(f"[{tr(st)}] {no}. {title} — {summary}")
        lines += [f"    {d}" for d in detail]
    cnt = {s: sum(1 for r in results if r[2] == s) for s in (PASS, WARN, FAIL, SKIP)}
    lines += ["", tr("요약: 통과 {p0} / 주의 {p1} / 실패 {p2} / 건너뜀 {p3}", p0=cnt[PASS], p1=cnt[WARN], p2=cnt[FAIL], p3=cnt[SKIP]),
              tr("########## 끝 ##########")]
    return "\n".join(lines)
