# -*- coding: utf-8 -*-
"""core/retarget.py — 리타겟 본체: FBX 가져오기 → 매핑 → 자세 맞춤 → 굽기(FK·COG) → IK → 정리.
· 원리: 소스를 휴식 자세로, 타깃 컨트롤을 바인드 자세로 두고 소스 뼈를 타깃 방향에 맞춘 뒤
  오프셋 유지 컨스트레인트로 연결 → bakeResults. IK는 프레임마다 계산(발 고정·당김 제한 포함).
· Qt를 쓰지 않는다(UI만 PySide2·6 대응하면 됨).

확장 대비(예정: Kimodo · ActionForge 같은 다른 애니메이션 소스) — 지금은 Mixamo만 구현.
  1) 소스 뼈 이름표: core/naming.py의 _MX_BASE·mixamo_key 옆에 소스별 표와 키 함수를 둔다.
  2) 가져오기·FPS: FBX라면 _import_source의 "파일 FPS로 장면 맞추기"를 그대로 쓴다.
     FBX가 아닌 형식이면 소스별 가져오기 함수를 따로 만들고, 장면 FPS를 그 파일에 맞추는 일도 거기서 한다.
  3) 휴식 자세: _set_rest의 auto(바인드 포즈 → 회전 0)가 소스마다 맞는지 확인한다.
  4) UI: Retarget-○○ 탭을 늘리고, run()에 소스 종류를 넘기는 인자를 더한다.
"""

import math
import re
import time
import traceback

import maya.cmds as cmds
import maya.mel as mel

from ..utils.i18n import tr
from .fbxinfo import fbx_frame_rate
from . import restore as _restore
from .rootmotion import ground_axes, half_window, root_track, yaw_rows
from .naming import (
    ctrl_candidates,
    mixamo_key,
    resolve_bone,
    spine_specs,
    target_bone_for,
    target_hips,
    HIPS_NAMES,
    attr_names,
    limb_prefix,
    resolve_bone_ci,
    slot_for,
    tier1_sub,
    tier_ctrls,
)
from .mathutil import (
    IK_REACH,
    LOCK_BLEND,
    LOCK_MIN_FRAMES,
    LOCK_SPEED,
    STRETCH_MAX,
    _angle,
    _len,
    _mat_angle,
    _mat_mul,
    _mat_vec,
    _sub,
    _unit,
    _vec_mat,
    bend_dir,
    foot_lock_plan,
    ground_offset,
    ik_targets,
    m4,
    m4_flat,
    m4_inv,
    m4_mul,
    m4_point,
    polyline_point,
    reachable_lock,
    shortest_arc,
    twist_about,
    unwind_turns,
)


# ── 상수 ─────────────────────────────────────────────────────────────
SRC_NS = "RISO_SRC"


GRP_NAME = "RISO_RT_SRC_GRP"


CON_PREFIX = "RISO_RT_"


_ROT = ("rotateX", "rotateY", "rotateZ")


_TRN = ("translateX", "translateY", "translateZ")


# 기준 자세 비교에 쓰는 뼈 쌍(부모 → 자식) — (Mixamo 이름, 타깃 이름)
_REST_PAIRS = (
    (("LeftArm", "LeftForeArm"), ("upperArm_l", "foreArm_l")),
    (("RightArm", "RightForeArm"), ("upperArm_r", "foreArm_r")),
    (("LeftForeArm", "LeftHand"), ("foreArm_l", "hand_l")),
    (("RightForeArm", "RightHand"), ("foreArm_r", "hand_r")),
    (("LeftUpLeg", "LeftLeg"), ("thigh_l", "calf_l")),
    (("RightUpLeg", "RightLeg"), ("thigh_r", "calf_r")),
)


REST_WARN_DEG = 10.0


class RetargetAbort(Exception):
    """사용자에게 알릴 이유로 멈춤(오류 로그 한 줄, Traceback 없음)."""


# ── Maya 도우미 ─────────────────────────────────────────────────────
def _short(n):
    return n.split("|")[-1]


def _pos(n):
    return cmds.xform(n, q=True, ws=True, t=True)


def _rotate_world(node, rot):
    """노드를 자기 피벗 기준으로 월드 회전 rot만큼 돌린다(자식은 따라감)."""
    m = cmds.xform(node, q=True, ws=True, m=True)
    rows = [_mat_vec(rot, m[0:3]), _mat_vec(rot, m[4:7]), _mat_vec(rot, m[8:11])]
    cmds.xform(node, ws=True, m=rows[0] + [m[3]] + rows[1] + [m[7]] + rows[2] + [m[11]] + list(m[12:16]))


def _world_scale(n):
    m = cmds.xform(n, q=True, ws=True, m=True)
    return _len(m[0:3])


def _free(plug):
    """잠기지 않고, 키 가능하고, 애니메이션 커브 말고 다른 입력이 없는 채널."""
    try:
        if cmds.getAttr(plug, lock=True) or not cmds.getAttr(plug, keyable=True):
            return False
    except Exception:  # noqa: BLE001
        return False
    ins = cmds.listConnections(plug, s=True, d=False) or []
    return all(cmds.nodeType(i).startswith("animCurve") for i in ins)


def _has_keys(plug):
    return bool(cmds.keyframe(plug, q=True, keyframeCount=True))


def _default(plug):
    node, attr = plug.split(".", 1)
    try:
        return cmds.attributeQuery(attr, node=node, listDefault=True)[0]
    except Exception:  # noqa: BLE001
        return 0.0


# ── 본체 ────────────────────────────────────────────────────────────
class _Job(object):
    def __init__(self, log):
        self.log = log
        self.new_nodes = []
        self.src_ns = None
        self.cons = []
        self.grp = None
        self.disconnected = []      # (src_plug, dst_plug) — 소스 애니메이션 연결
        self.reconnected = False
        self.snapshot = {}          # 타깃 채널 원래 값 — 매핑 확인·실패 시 되돌림
        self.cut = False            # 기존 키를 지웠는지(실패 시 안내용)
        self.unlocked = []          # (plug, lock, keyable, channelBox) — 매핑 확인·실패 시 되돌림
        self.temp = []              # IK 굽기용 임시 노드


TARGET_FPS = 30.0          # Mixamo 애니메이션 기본 fps


_FPS_UNITS = {"game": 15.0, "film": 24.0, "pal": 25.0, "ntsc": 30.0, "show": 48.0, "palf": 50.0, "ntscf": 60.0}


def _scene_fps():
    try:
        return float(mel.eval("currentTimeUnitToFPS"))
    except Exception:  # noqa: BLE001
        u = cmds.currentUnit(q=True, time=True)
        return _FPS_UNITS.get(u) or (float(u[:-3]) if u.endswith("fps") else None)


def _ensure_fps(log):
    """장면이 30fps가 아니면 30fps(ntsc)로 바꾼다 — FBX 키가 정수 프레임에 놓이게(가져오기 전에)."""
    fps = _scene_fps()
    if fps is not None and abs(fps - TARGET_FPS) < 1e-3:
        log(tr("리타겟: 장면 FPS 30 확인"))
        return
    cmds.currentUnit(time="ntsc")
    # 정상 동작이라 경고가 아닌 정보로 남긴다(로그를 안 보는 사용자가 문제로 오해하지 않게)
    log(tr("리타겟: 장면이 {p0}fps여서 30fps로 바꿨습니다(Mixamo 기준). 이 설정은 매핑 확인 뒤에도 유지됩니다.",
           p0="{:g}".format(fps) if fps is not None else "?"))


def _discover_target(ns, log):
    """타깃 리그: tier1·tier2와 (Mixamo 키, 뼈, 컨트롤) 목록."""
    t1, t2 = tier_ctrls(cmds.objExists, ns, _ctrl_index(ns))
    # rig_GRP의 피커용 빌드 내역(riso_global_tier1·tier1_sub)이 있으면 그 이름이 우선(RISO 이름 규칙을 다시 짐작하지 않음)
    t1 = _rig_attr_name(ns, "riso_global_tier1") or t1
    t2 = _rig_attr_name(ns, "riso_global_cog") or _rig_attr_name(ns, "riso_global_pelvis") or t2
    if not t2:
        raise RetargetAbort(tr("리타겟: COG 컨트롤을 찾지 못했습니다(COG_CTRL / Pelvis_CTRL / Master 아래 root_CTRL). RISO Rig로 빌드한 리그인지, 네임스페이스가 맞는지 확인해 주십시오."))
    hips = target_hips(cmds.objExists, ns, _joint_index(ns))   # PELVIS · HIPS · Hip … 대소문자 무시
    if not hips:
        raise RetargetAbort(tr("리타겟: Pelvis(Hips) 뼈가 없습니다. RISO Rig ①~③으로 정리한 리그인지 확인해 주십시오."))
    log(tr("리타겟 대상: tier1 {p0}, COG {p1}, 엉덩이 뼈 {p2}", p0=_short(t1) if t1 else "-", p1=_short(t2), p2=_short(hips)))
    return t1, t2, hips


def _rig_info(ns):
    """{ns}rig_GRP의 riso_ 속성 전체({이름: 값}). RISO 리그가 아니거나 예전 빌드면 {}."""
    grp = ns + "rig_GRP"
    if not (cmds.objExists(grp) and cmds.attributeQuery("riso_rig", node=grp, exists=True)):
        return {}
    out = {}
    for a in cmds.listAttr(grp, userDefined=True) or []:
        if a.startswith("riso_"):
            try:
                out[a] = cmds.getAttr(grp + "." + a)
            except Exception:  # noqa: BLE001
                pass
    return out


def _info_ctrl(info, ns, key, i=0):
    """빌드 내역의 riso_{key} 목록에서 i번째 컨트롤(네임스페이스 붙여서, 장면에 있을 때만). 없으면 None."""
    names = attr_names(info or {}, key)
    if 0 <= i < len(names) and cmds.objExists(ns + names[i]):
        return ns + names[i]
    return None


def _rig_attr_name(ns, attr):
    """{ns}rig_GRP.{attr}의 컨트롤 이름(네임스페이스 붙여서, 장면에 있을 때만). 없으면 None."""
    grp = ns + "rig_GRP"
    if not (cmds.objExists(grp) and cmds.attributeQuery(attr, node=grp, exists=True)):
        return None
    v = (cmds.getAttr(grp + "." + attr) or "").split()
    return ns + v[0] if v and cmds.objExists(ns + v[0]) else None


def _placement(ns, t1):
    """배치 컨트롤들과 배치 공간. 리타겟은 이 공간을 기준으로 소스를 놓는다 —
    tier1(Master_CTRL / root_CTRL)과 그 Sub를 옮기거나 돌리거나 키워도 결과가 따라간다.
    → (공간 노드, [배치 컨트롤들]). 공간 = Sub가 있으면 Sub(가장 안쪽), 없으면 tier1."""
    if not t1:
        return None, []
    sub = _rig_attr_name(ns, "riso_global_tier1_sub") or tier1_sub(cmds.objExists, t1)
    return (sub or t1), [c for c in (t1, sub) if c]


def _fbx_fps_option(value):
    """FBX 가져오기 옵션 "파일의 프레임 속도로 Maya 장면 맞추기"(FBXImportSetMayaFrameRate)를 바꾸고
    이전 값을 돌려준다. 이 옵션은 사용자 FBX 설정에 남으므로 가져온 뒤 되돌린다. 지원하지 않으면 None."""
    try:
        prev = mel.eval("FBXImportSetMayaFrameRate -q")
        mel.eval("FBXImportSetMayaFrameRate -v {}".format("true" if value else "false"))
        return bool(prev)
    except Exception:  # noqa: BLE001
        return None


_STD_FPS = (15.0, 23.976, 24.0, 25.0, 29.97, 30.0, 48.0, 50.0, 59.94, 60.0, 100.0, 120.0)
_FPS_UNIT = {15.0: "game", 24.0: "film", 25.0: "pal", 30.0: "ntsc", 48.0: "show", 50.0: "palf", 60.0: "ntscf"}


def fps_from_key_spacing(scene_fps, times):
    """가져온 키 시각(장면 프레임 단위)의 간격으로 원본 FBX의 fps를 알아낸다(순수 함수).
    30fps FBX가 24fps 장면에 들어오면 키 간격이 0.8 → 24 / 0.8 = 30. 가장 흔한 간격을 쓰고,
    표준 fps에 2% 안으로 가까우면 그 값으로 붙인다. 알 수 없으면 None."""
    if not scene_fps:
        return None
    ts = sorted(set(round(t, 4) for t in times))
    diffs = [round(b - a, 3) for a, b in zip(ts, ts[1:]) if b - a > 1e-4]
    if not diffs:
        return None
    counts = {}
    for d in diffs:
        counts[d] = counts.get(d, 0) + 1
    step = max(counts, key=lambda d: (counts[d], -d))
    src = scene_fps / step
    best = min(_STD_FPS, key=lambda c: abs(c - src))
    return best if abs(best - src) / src < 0.02 else round(src, 3)


def _match_scene_fps(joints, log):
    """장면 FPS를 가져온 FBX의 fps로 바꾼다. 키는 같은 초에 남고 정수 프레임으로 옮겨진다.
    → (바꾸기 전 fps, 바꾼 뒤 fps). 알아낼 수 없으면 그대로 둔다."""
    before = _scene_fps()
    src = fps_from_key_spacing(before, cmds.keyframe(joints, q=True, timeChange=True) or [])
    if not src or not before or abs(src - before) < 1e-3:
        return before, before
    unit = _FPS_UNIT.get(src) or "{:g}fps".format(src)
    try:
        cmds.currentUnit(time=unit)                 # updateAnimation(기본 켬) — 키를 같은 초에 유지
    except Exception:  # noqa: BLE001
        log(tr("리타겟: 장면 FPS를 {p0}로 바꾸지 못했습니다. 키가 소수 프레임에 놓일 수 있습니다.", p0=unit), "경고")
        return before, before
    return before, _scene_fps()


def _clear_in_view_messages():
    """FBX 플러그인이 띄운 화면 안 안내(in-view message)를 지운다. 우리가 곧바로 FPS를 맞추므로 불필요."""
    for pos in ("topLeft", "topCenter", "topRight", "midLeft", "midCenter", "midCenterTop",
                "midCenterBot", "midRight", "botLeft", "botCenter", "botRight"):
        try:
            cmds.inViewMessage(clear=pos)
        except Exception:  # noqa: BLE001
            pass


def _import_source(job, fbx, log=None):
    """FBX 가져오기. 장면 FPS는 FBX 파일에 맞춘다(Mixamo는 받을 때 24·30·60 등을 고를 수 있음).
    옵션을 쓸 수 없으면 예전처럼 30fps로 맞춘다."""
    if not cmds.pluginInfo("fbxmaya", q=True, loaded=True):
        cmds.loadPlugin("fbxmaya", quiet=True)
    try:
        mel.eval("FBXImportMode -v add")
        mel.eval("FBXImportFillTimeline -v false")
    except Exception:  # noqa: BLE001
        pass
    # ① 가져오기 전에 FBX 파일의 FPS를 읽어 장면을 먼저 맞춘다 — 순서가 바뀌면 FBX 플러그인이
    #    "Frame rate mismatch" 경고를 띄우고 키가 소수 프레임에 놓인다.
    fps_file = fbx_frame_rate(fbx)
    if fps_file:
        cur = _scene_fps()
        if not cur or abs(cur - fps_file) > 1e-3:
            try:
                cmds.currentUnit(time=_FPS_UNIT.get(fps_file) or "{:g}fps".format(fps_file))
            except Exception:  # noqa: BLE001
                fps_file = None
    prev = _fbx_fps_option(True)
    job.fps_from_file = prev is not None
    if not fps_file and not job.fps_from_file and log:
        _ensure_fps(log)                            # 대체: 30fps 고정(Mixamo 기본값)
    try:
        nodes = cmds.file(fbx, i=True, type="FBX", ignoreVersion=True, namespace=SRC_NS,
                          mergeNamespacesOnClash=False, returnNewNodes=True, options="fbx") or []
    finally:
        if prev is not None:
            _fbx_fps_option(prev)
    if not fps_file:
        _clear_in_view_messages()                   # 파일에서 FPS를 못 읽은 경우 — 경고는 지우고 ②에서 맞춘다
    job.new_nodes = [n for n in nodes if cmds.objExists(n)]
    joints = [n for n in job.new_nodes if cmds.nodeType(n) == "joint"]
    if not joints:
        raise RetargetAbort(tr("리타겟: FBX에 조인트가 없습니다."))
    src = {}
    for j in joints:
        k = mixamo_key(j)
        if k not in src:
            src[k] = j
    if "Hips" not in src:
        raise RetargetAbort(tr("리타겟: FBX에서 Mixamo Hips를 찾지 못했습니다. Mixamo에서 받은 FBX인지 확인해 주십시오."))
    job.src_ns = src["Hips"].split("|")[-1].rsplit(":", 1)[0] if ":" in _short(src["Hips"]) else None
    return src, joints


def _unlock_rot(ctrl, job, log):
    """잠기거나 키 불가인 회전 축을 연다(다른 노드가 구동 중인 축은 그대로). 원래 상태는 job에 기록."""
    opened = []
    for a in _ROT:
        p = ctrl + "." + a
        if not cmds.objExists(p) or _free(p):
            continue
        ins = cmds.listConnections(p, s=True, d=False) or []
        if any(not cmds.nodeType(i).startswith("animCurve") for i in ins):
            continue
        job.unlocked.append((p, cmds.getAttr(p, lock=True), cmds.getAttr(p, keyable=True),
                             cmds.getAttr(p, channelBox=True)))
        cmds.setAttr(p, lock=False)
        cmds.setAttr(p, keyable=True)
        opened.append(a[-1])
    if opened:
        log(tr("리타겟 {p0}: 회전 {p1} 잠금 해제", p0=_short(ctrl), p1="".join(opened)), "진단")


def _relock(job):
    for p, lk, kb, cb in reversed(job.unlocked):
        try:
            cmds.setAttr(p, keyable=kb)
            if not kb:
                cmds.setAttr(p, channelBox=cb)
            cmds.setAttr(p, lock=lk)
        except Exception:  # noqa: BLE001
            pass
    job.unlocked = []


def _ctrl_channels(ctrl, with_trn, log, job=None, unlock=False):
    if unlock and job is not None:
        _unlock_rot(ctrl, job, log)
    rot = [a for a in _ROT if _free(ctrl + "." + a)]
    trn = [a for a in _TRN if _free(ctrl + "." + a)] if with_trn else []
    locked = [a[-1] for a in _ROT if a not in rot]
    if locked:
        log(tr("리타겟 {p0}: 회전 {p1} 잠김 — 그 축은 옮기지 않습니다", p0=_short(ctrl), p1="".join(locked)), "진단")
    return rot, trn


def _build_pairs(src, ns, t2, neck_chain, log, job=None, unlock=False, info=None):
    """[(표시 이름, 소스 스펙, 컨트롤, 회전 채널, 이동 채널)].
    소스 스펙은 Mixamo 키, 또는 ('부모 키', '키', 비율) — 개수가 다른 사슬을 나눠 담는 보간 도우미.
    info(rig_GRP 빌드 내역)가 있으면 컨트롤은 거기서(뼈는 이름 규칙으로 찾음). 칸이 비면 그 항목만 이름 규칙."""
    pairs, skipped = [], []
    spines = _target_spine_chain(ns)
    specs = spine_specs(len(spines)) if spines else []
    need = set(x for sp in specs for x in ((sp,) if isinstance(sp, str) else sp[:2]))
    use_chain = bool(spines) and need.issubset(src)
    if use_chain:
        n = len(spines)
        sp_info = len(attr_names(info or {}, "spine_fk")) == n          # 개수가 같을 때만 순서대로 짝지음
        for i, (sb, spec) in enumerate(zip(spines, specs), 1):
            b = _short(sb).split(":")[-1]
            ctrl = (_info_ctrl(info, ns, "spine_fk", i - 1) if sp_info else None) or \
                next((c for c in ctrl_candidates(b, ns) if cmds.objExists(c)), None)
            if ctrl is None:
                skipped.append(tr("Spine: 컨트롤 없음({p0}_FK_CTRL)", p0=b))
                continue
            rot, trn = _ctrl_channels(ctrl, False, log, job, unlock)
            if rot:
                lab = spec if (n == 3 and isinstance(spec, str)) else "Spine({}/{})".format(i, n)
                pairs.append((lab, spec, ctrl, rot, trn))
    elif not spines:
        skipped.append(tr("Spine: 대상 스파인 뼈 없음(spine_01 …)"))
    for k in sorted(src):
        bone = target_bone_for(k)
        if bone is None:
            continue
        if k in ("Spine", "Spine1", "Spine2") and (use_chain or not spines):
            continue
        if k == "Neck":
            n = len(neck_chain)
            if not n:
                skipped.append(tr("{p0}: 대상 목 뼈 없음(head 위의 neck / neck_01 …)", p0=k))
                continue
            nk_info = len(attr_names(info or {}, "head_neck")) == n
            for i, nb in enumerate(neck_chain, 1):
                b = _short(nb).split(":")[-1]
                ctrl = (_info_ctrl(info, ns, "head_neck", i - 1) if nk_info else None) or \
                    next((c for c in ctrl_candidates(b, ns) if cmds.objExists(c)), None)
                if ctrl is None:
                    skipped.append(tr("{p0}: 컨트롤 없음({p1}_CTRL)", p0=k, p1=b))
                    continue
                spec = k if (i == n or "Spine2" not in src) else ("Spine2", k, float(i) / n)
                rot, trn = _ctrl_channels(ctrl, False, log, job, unlock)
                if rot:
                    pairs.append((k if n == 1 else "{}({}/{})".format(k, i, n), spec, ctrl, rot, trn))
            continue
        if bone == "Hips":
            ctrl = t2
        else:
            found = _tnode(ns, bone)
            if not found:
                skipped.append(tr("{p0}: 대상 뼈 {p1} 없음", p0=k, p1=bone))
                continue
            bone = _short(found).split(":")[-1]
            sl = slot_for(k)
            ctrl = (_info_ctrl(info, ns, sl[0], sl[1]) if sl else None) or \
                next((c for c in ctrl_candidates(bone, ns) if cmds.objExists(c)), None)
            if ctrl is None:
                skipped.append(tr("{p0}: 컨트롤 없음({p1}_FK_CTRL / {p1}_CTRL)", p0=k, p1=bone))
                continue
        rot, trn = _ctrl_channels(ctrl, bone == "Hips", log, job, unlock)
        if not rot and not trn:
            skipped.append(tr("{p0}: {p1} 채널이 모두 잠김", p0=k, p1=_short(ctrl)))
            continue
        pairs.append((k, k, ctrl, rot, trn))
    for s in skipped:
        log(tr("리타겟 건너뜀 — {p0}", p0=s), "경고")
    return pairs


_NECK_RE = re.compile(r"(?i)^neck(_\d+)?$")


_FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")


def _target_neck_chain(ns):
    """head에서 위로 올라가며 neck / neck_01 / neck_02 … 를 모은다(위 → 아래 순서)."""
    head = _tnode(ns, "head")                            # head · Head · HEAD
    if not head:
        return []
    chain = []
    p = cmds.listRelatives(head, parent=True, fullPath=True)
    while p and _NECK_RE.match(_short(p[0]).split(":")[-1]):
        chain.insert(0, p[0])
        p = cmds.listRelatives(p[0], parent=True, fullPath=True)
    return chain


def _ctrl_index(ns):
    """{소문자 이름(네임스페이스 없이): 장면 이름} — 네임스페이스 안의 *_CTRL 트랜스폼. 대소문자 무시 찾기용."""
    out = {}
    for n in cmds.ls(ns + "*_CTRL", ns + "*_ctrl", type="transform") or []:
        short = n.split("|")[-1]
        if ns:
            if not short.startswith(ns):
                continue
            key = short[len(ns):]
        else:
            if ":" in short:
                continue
            key = short
        out.setdefault(key.lower(), short)
    return out


def _joint_index(ns):
    """{소문자 이름(네임스페이스 없이): 장면 이름} — 네임스페이스 안의 조인트. 대소문자 무시 찾기용."""
    out = {}
    for n in cmds.ls(ns + "*", type="joint") or []:          # 그 네임스페이스만(ns가 ""이면 루트 네임스페이스)
        short = n.split("|")[-1]
        if ns:
            if not short.startswith(ns):
                continue
            key = short[len(ns):]
        else:
            if ":" in short:                              # 다른 네임스페이스(Mixamo 소스 등)는 빼고
                continue
            key = short
        out.setdefault(key.lower(), short)
    return out


def _tnode(ns, name):
    """타깃 뼈: 정확한 이름 → 대체 표 → (못 찾으면) 대소문자 무시. 설명서의 3 네이밍 × 4 표기를 모두 찾는다."""
    return resolve_bone(cmds.objExists, ns, name) or resolve_bone_ci(_joint_index(ns), name)


def _target_spine_chain(ns):
    """spine_01, spine_02 … (번호 순)."""
    out = []
    for key, n in _joint_index(ns).items():             # spine_01 · Spine_01 · SPINE_01
        m = re.match(r"^spine_(\d+)$", key)
        if m:
            out.append((int(m.group(1)), n))
    return [n for _i, n in sorted(out)]


def _tchild(ns, bone, preferred):
    """타깃 자식 뼈 — preferred가 있으면 그것, 없으면 하나뿐인 조인트 자식."""
    if not bone:
        return None
    pref = _tnode(ns, preferred)
    if pref:
        return pref
    kids = cmds.listRelatives(bone, children=True, type="joint", fullPath=True) or []
    return kids[0] if len(kids) == 1 else None


def _match_plan(src, ns, t_hips, neck_chain, log):
    """[(소스 키, 소스 자식 키, 타깃 뼈, 타깃 자식, 보조(소스A,소스B,타깃A,타깃B) 또는 None)] — 몸통 → 끝 순서."""
    plan = []

    def add(sk, sck, tb, tc, sec=None):
        if sk in src and sck in src and tb and tc:
            if sec and not (sec[0] in src and sec[1] in src and sec[2] and sec[3]):
                sec = None
            plan.append((sk, sck, tb, tc, sec))

    T = lambda n: _tnode(ns, n)  # noqa: E731
    spines = _target_spine_chain(ns)
    neck0 = neck_chain[0] if neck_chain else None
    legs = ("LeftUpLeg", "RightUpLeg", T("thigh_l"), T("thigh_r"))
    # 엉덩이: 주 방향 = 엉덩이 → 목 시작(몸통 전체 위쪽). pelvis와 spine_01이 형제여도 안정적
    if "Neck" in src and neck0:
        add("Hips", "Neck", t_hips, neck0, legs)
    elif spines:
        add("Hips", "Spine", t_hips, spines[0], legs)
    if len(spines) == 3:
        add("Spine", "Spine1", spines[0], spines[1])
        add("Spine1", "Spine2", spines[1], spines[2])
        add("Spine2", "Neck", spines[2], neck0)
    elif spines and neck0 and all(k in src for k in ("Spine", "Spine1", "Spine2", "Neck")):
        # 개수가 다르면 길이 비율로 대응점을 잡아, 소스 각 마디를 타깃 사슬의 같은 구간 방향에 맞춘다
        sk = ("Spine", "Spine1", "Spine2", "Neck")
        sp = [_pos(src[k]) for k in sk]
        sl = [_len(_sub(sp[i + 1], sp[i])) for i in range(3)]
        tot = sum(sl) or 1.0
        fr = [0.0, sl[0] / tot, (sl[0] + sl[1]) / tot, 1.0]
        tp = [_pos(x) for x in spines + [neck0]]
        for j in range(3):
            add(sk[j], sk[j + 1], ("spine({}/3)".format(j + 1), polyline_point(tp, fr[j])),
                ("", polyline_point(tp, fr[j + 1])))
    else:
        log(tr("리타겟 자세 맞춤: 스파인을 찾지 못해 건너뜁니다"), "경고")
    add("Neck", "Head", neck0, T("head"))
    add("Head", "HeadTop_End", T("head"), T("head_end"))
    for S, s in (("Left", "_l"), ("Right", "_r")):
        add(S + "Shoulder", S + "Arm", T("clavicle" + s), T("upperArm" + s))
        add(S + "Arm", S + "ForeArm", T("upperArm" + s), T("foreArm" + s))
        add(S + "ForeArm", S + "Hand", T("foreArm" + s), T("hand" + s))
        add(S + "Hand", S + "HandMiddle1", T("hand" + s), T("middle" + s + "_01"),
            (S + "HandIndex1", S + "HandPinky1", T("index" + s + "_01"), T("pinky" + s + "_01")))
        for f in _FINGERS:
            fl = f.lower()
            for i in (1, 2, 3):
                tb = T("{}{}_{:02d}".format(fl, s, i))
                tc = T("{}{}_{:02d}".format(fl, s, i + 1)) if i < 3 else _tchild(ns, tb, fl + s + "_end")
                add(S + "Hand" + f + str(i), S + "Hand" + f + str(i + 1), tb, tc)
        add(S + "UpLeg", S + "Leg", T("thigh" + s), T("calf" + s))
        add(S + "Leg", S + "Foot", T("calf" + s), T("foot" + s))
        add(S + "Foot", S + "ToeBase", T("foot" + s), T("toe" + s))
        add(S + "ToeBase", S + "Toe_End", T("toe" + s), _tchild(ns, T("toe" + s), "toe" + s + "_end"))
    return plan


def _match_pose(src, plan, log):
    """소스 뼈를 몸통부터 돌려 타깃 바인드 방향에 맞춘다(A포즈·T포즈 차이 흡수)."""
    worst, wname, moved = 0.0, "-", 0
    P = lambda x: x[1] if isinstance(x, tuple) else _pos(x)          # noqa: E731 (가상 점 또는 노드)
    N = lambda x: x[0] if isinstance(x, tuple) else _short(x)        # noqa: E731
    for sk, sck, tb, tc, sec in plan:
        j = src[sk]
        tdir = _sub(P(tc), P(tb))
        rot = shortest_arc(_sub(_pos(src[sck]), _pos(j)), tdir)
        if sec:
            sv = _mat_vec(rot, _sub(_pos(src[sec[0]]), _pos(src[sec[1]])))
            tv = _sub(_pos(sec[2]), _pos(sec[3]))
            rot = _mat_mul(twist_about(tdir, sv, tv), rot)
        ang = _mat_angle(rot)
        if ang > 0.01:
            _rotate_world(j, rot)
            moved += 1
        if ang > 5.0:
            log(tr("리타겟 자세 맞춤 {p0}: {p1:.1f}° 보정", p0=N(tb), p1=ang), "진단")
        if ang > worst:
            worst, wname = ang, N(tb)
    log(tr("리타겟 자세 맞춤: 뼈 {p0}개 중 {p1}개 보정, 최대 {p2:.1f}°({p3})",
           p0=len(plan), p1=moved, p2=worst, p3=wname))


def _align_hips(src, ns, log):
    """자세 맞춤 뒤, 소스 양 허벅지(UpLeg) 중점을 타깃 양 허벅지(thigh) 중점에 겹치도록 소스 Hips를 옮긴다.
    COG 오프셋이 '허벅지 높이' 기준이 되어 다리 도달 거리가 맞는다(골반 높이·폭 차이 흡수)."""
    sk = [k for k in ("LeftUpLeg", "RightUpLeg") if k in src]
    tk = [t for t in (_tnode(ns, "thigh_l"), _tnode(ns, "thigh_r")) if t]
    if len(sk) != 2 or len(tk) != 2:
        log(tr("리타겟 골반 맞춤: 허벅지 뼈를 찾지 못해 Pelvis 기준으로 둡니다"), "경고")
        return None
    sm = [(a + b) * 0.5 for a, b in zip(_pos(src[sk[0]]), _pos(src[sk[1]]))]
    tm = [(a + b) * 0.5 for a, b in zip(_pos(tk[0]), _pos(tk[1]))]
    d = _sub(tm, sm)
    h = _pos(src["Hips"])
    cmds.xform(src["Hips"], ws=True, t=[h[0] + d[0], h[1] + d[1], h[2] + d[2]])
    log(tr("리타겟 골반 맞춤: 허벅지 중점 차이 {p0:.2f} (높이 {p1:+.2f}) — 장면 단위", p0=_len(d), p1=d[1]))
    return d


_LABEL_SUB_RE = re.compile(r"^(.*?)\((\d+)/\d+\)$")
_SPINE_IDX = {"Spine": 0, "Spine1": 1, "Spine2": 2}


def cog_bone_rule(spine_parent, thigh_parent, pelvis):
    """RISO Rig와 같은 COG 판정(skeleton_analyzer: has_cog = thigh 부모 != spine 부모)(순수 함수).
    · 다르면 COG 있음 — spine의 부모가 COG 뼈(COG_CTRL이 움직이는 뼈).
    · 같으면 COG 없음(root–pelvis 계층) — COG_CTRL은 뼈 없이 Pelvis 위치에 "빌려온" 컨트롤이라
      실제로 움직이는 뼈는 Pelvis. → (COG_CTRL이 움직이는 뼈, COG 뼈가 있는지)"""
    if spine_parent and thigh_parent and spine_parent != thigh_parent:
        return spine_parent, True
    return pelvis, False


def _target_cog_bone(ns, t_hips, spines):
    """장면에서 spine 사슬 시작·허벅지의 부모를 읽어 cog_bone_rule로 판정."""
    par = lambda n: (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0] if n else None  # noqa: E731
    thigh = _tnode(ns, "thigh_l") or _tnode(ns, "thigh_r")
    return cog_bone_rule(par(spines[0]) if spines else None, par(thigh), t_hips)


def _bone_for_label(label, ns, t_hips, neck_chain, spines):
    """매핑 라벨 → 실제 타깃 뼈(짧은 이름). 나눠 담은 줄(Spine(2/5)·Neck(1/2))은 사슬의 해당 뼈."""
    m = _LABEL_SUB_RE.match(label)
    base, i = (m.group(1), int(m.group(2)) - 1) if m else (label, None)
    node = None
    if base == "Hips":
        node = t_hips
    elif base == "Neck" and neck_chain:
        node = neck_chain[i if i is not None else 0]
    elif base == "Spine" and i is not None and i < len(spines):
        node = spines[i]
    elif base in _SPINE_IDX and len(spines) == 3:
        node = spines[_SPINE_IDX[base]]
    else:
        node = _tnode(ns, target_bone_for(base))
    return _short(node).split(":")[-1] if node else ""


def _rot3(node):
    """월드 회전(축 행, 크기 1로 정규화) — 소스 그룹 스케일이 섞이지 않게."""
    m = cmds.xform(node, q=True, ws=True, m=True)
    return [_unit(m[0:3]), _unit(m[4:7]), _unit(m[8:11])]


def _transpose(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def tracking_error(rs0, rs, rt0, rt):
    """휴식 자세 대비 회전 변화가 소스·타깃에서 얼마나 다른지(도). 행 관례: 월드 변화 D = A0⁻¹·A."""
    ds = _mat_mul(_transpose(rs0), rs)
    dt = _mat_mul(_transpose(rt0), rt)
    return _mat_angle(_mat_mul(_transpose(ds), dt))


def _measure_tracking(track, start, end, samples=60):
    """FK를 굽은 직후(IKFK=0) 타깃 뼈가 소스를 얼마나 따라갔는지 — 라벨별 최대 오차(도)."""
    if not track:
        return {}
    step = max(1, int(math.ceil((end - start + 1) / float(samples))))
    frames = list(range(start, end + 1, step))
    if frames[-1] != end:
        frames.append(end)
    worst = dict((lab, 0.0) for lab, _s, _b, _rs0, _rt0 in track)
    cmds.refresh(suspend=True)
    try:
        for f in frames:
            cmds.currentTime(f, edit=True, update=True)
            for lab, s, b, rs0, rt0 in track:
                e = tracking_error(rs0, _rot3(s), rt0, _rot3(b))
                if e > worst[lab]:
                    worst[lab] = e
    finally:
        cmds.refresh(suspend=False)
    return worst


# ── [공회전 정리] Maya 동작 — 되돌리려면 이 함수, run()의 [공회전 정리] 블록, mathutil.unwind_turns를 지운다 ──
UNWIND_WARN = 200.0      # 정리한 뒤에도 이 각도를 넘는 곡선은 진짜 회전(누적)으로 보고 진단에 표시


def _unwind_rotations(plugs, log):
    """구운 회전 곡선마다 통째로 떠 있는 360°의 배수를 내린다(공회전 정리). → [(plug, 내린 각도)].
    실행 취소 한 번(리타겟 실행 묶음)으로 함께 되돌아가고, 옮긴 양은 진단 로그에 남는다."""
    moved = []
    for p in plugs:
        vals = cmds.keyframe(p, q=True, valueChange=True) or []
        n = unwind_turns(vals)
        if n:
            cmds.keyframe(p, edit=True, relative=True, valueChange=-360.0 * n)
            moved.append((p, -360.0 * n))
            log(tr("리타겟 공회전 정리 {p0}: {p1:+.0f}°", p0=_short(p), p1=-360.0 * n), "진단")
        if vals:
            peak = max(abs(v - 360.0 * n) for v in vals)
            if peak > UNWIND_WARN:
                log(tr("리타겟 {p0}: 누적 회전 유지(최대 {p1:.0f}°) — 실제로 한 바퀴 이상 도는 동작으로 봅니다",
                       p0=_short(p), p1=peak), "진단")
    log(tr("리타겟 공회전 정리: 곡선 {p0}개", p0=len(moved)))
    return moved


def _make_blend(job, src, spec):
    """('Spine2', 'Neck', f) → 두 소스 방향을 f 비율로 보간한 도우미(목·스파인 개수 차이 분배)."""
    pk, k, f = spec
    h = cmds.createNode("transform", name=CON_PREFIX + "blend_" + k + "#", parent=job.grp)   # 목 3개 이상이면 여러 개
    c = cmds.orientConstraint(src[pk], h, weight=1.0 - f, name=CON_PREFIX + "blend_" + k + "_ori#")[0]
    cmds.orientConstraint(src[k], h, weight=f)
    cmds.setAttr(c + ".interpType", 2)          # Shortest
    job.cons.append(c)
    return h


# ── IK — 행렬은 Maya와 같은 행벡터 관례(점 p' = p·A + t, 월드 = 로컬·부모) ──
_LIMB_ATTRS = ("Foot_Roll", "Toe_Heel_Roll", "Ball_Roll", "Bank_Roll", "Foot_Swivel", "Toe_Swivel",
               "Ball_Swivel", "Heel_Swivel", "Stretch", "IK_Softness", "Lock_knee", "Lock_elbow",
               "Length_offset_upper", "Length_offset_lower", "Volume_offset_upper",
               "Volume_offset_lower", "Auto_Rotate")


def _enable_leg_stretch(limbs, job, log):
    """RISO 다리 IK 컨트롤의 Stretch를 1로(키·잠금이 있으면 그대로). 매핑 확인 뒤에도 유지."""
    for L in limbs:
        L["stretch"] = False
        if L["kind"] != "leg":
            continue
        p = L["ik"] + ".Stretch"
        if not cmds.objExists(p):
            continue
        if _has_keys(p) or not _free(p):
            L["stretch"] = cmds.getAttr(p) >= 0.5
            log(tr("리타겟 IK {p0}: Stretch에 키가 있거나 잠겨 있어 그대로 둡니다({p1:g})",
                   p0=L["label"], p1=cmds.getAttr(p)), "경고")
            continue
        old = cmds.getAttr(p)
        if old < 1.0:
            cmds.setAttr(p, 1)
            log(tr("리타겟 IK {p0}: {p1}.Stretch {p2:g} → 1", p0=L["label"], p1=_short(L["ik"]), p2=old))
        job.snapshot.pop(p, None)          # 매핑 확인·실패 때도 되돌리지 않음
        L["stretch"] = True


def _discover_ik(ns, log, info=None):
    """팔다리 IK 컨트롤(끝·PV·Set). 이름은 플러그인 관례: {끝 뼈}_l_IK_CTRL, {끝 뼈}_PV_l_IK_CTRL, {끝 뼈}_l_Set_CTRL
    — 끝 뼈는 실제로 찾은 이름(foot_l, ankle_l, hand_l …)에서 사이드를 뗀 것(Body Rig와 같은 규칙)."""
    limbs = []
    for s, S in (("l", "Left"), ("r", "Right")):
        for kind, bones, end, skeys in (
                ("leg", ("thigh", "calf", "foot"), "foot", ("UpLeg", "Leg", "Foot")),
                ("arm", ("upperArm", "foreArm", "hand"), "hand", ("Arm", "ForeArm", "Hand"))):
            label = "{}_{}".format(kind, s)
            chain = [_tnode(ns, b + "_" + s) for b in bones]
            if chain[-1]:                                   # foot_l이 없고 ankle_l이면 ankle
                end = limb_prefix(chain[-1], ns) or end
            # 빌드 내역(riso_leg_l_ik·_pv·_set)이 있으면 그 이름, 없으면 플러그인 이름 규칙
            ik = _info_ctrl(info, ns, "%s_%s_ik" % (kind, s)) or ns + end + "_" + s + "_IK_CTRL"
            pv = _info_ctrl(info, ns, "%s_%s_pv" % (kind, s)) or ns + end + "_PV_" + s + "_IK_CTRL"
            setc = _info_ctrl(info, ns, "%s_%s_set" % (kind, s)) or ns + end + "_" + s + "_Set_CTRL"
            if not all(chain) or not all(cmds.objExists(x) for x in (ik, pv)):
                log(tr("리타겟 IK {p0}: 컨트롤을 찾지 못해 건너뜁니다({p1} / {p2})",
                       p0=label, p1=_short(ik), p2=_short(pv)), "경고")
                continue
            L = {"label": label, "kind": kind, "chain": chain, "ik": ik, "pv": pv,
                 "set": setc if cmds.objExists(setc) else None, "src": [S + k for k in skeys],
                 "rot": [a for a in _ROT if _free(ik + "." + a)],
                 "trn": [a for a in _TRN if _free(ik + "." + a)],
                 "pvt": [a for a in _TRN if _free(pv + "." + a)]}
            if not (L["rot"] or L["trn"]):
                log(tr("리타겟 IK {p0}: {p1} 채널이 모두 잠겨 건너뜁니다", p0=label, p1=_short(ik)), "경고")
                continue
            limbs.append(L)
            log(tr("리타겟 IK {p0}: {p1} · {p2}", p0=label, p1=_short(ik), p2=_short(pv)), "진단")
    return limbs


def _ik_plugs(limbs):
    return ([L["ik"] + "." + a for L in limbs for a in L["trn"] + L["rot"]]
            + [L["pv"] + "." + a for L in limbs for a in L["pvt"]])


def _capture_ik(limbs, src, log):
    """바인드(타깃)·맞춘 휴식 자세(소스)에서 IK 계산에 쓸 값을 잡아 둔다.
    다리 = 소스 발 기준(접지), 팔 = 타깃 FK 결과 기준(FK와 같은 결과, 팔 길이 차이로 튀지 않음)."""
    for L in limbs:
        r, m, e = (_pos(x) for x in L["chain"])
        l1, l2 = _len(_sub(m, r)), _len(_sub(e, m))
        L["len"] = l1 + l2
        L["frac"] = l1 / (l1 + l2) if l1 + l2 > 1e-9 else 0.5
        L["mode"] = "source" if (L["kind"] == "leg" and all(k in src for k in L["src"])) else "fk"
        c = m4(cmds.xform(L["ik"], q=True, ws=True, m=True))
        ref = src[L["src"][2]] if L["mode"] == "source" else L["chain"][2]
        L["end_local"] = m4_point(e, m4_inv(c))
        L["ankle_bind"] = e
        L["off"] = m4_mul(c, m4_inv(m4(cmds.xform(ref, q=True, ws=True, m=True))))
        mid = [r[i] + (e[i] - r[i]) * L["frac"] for i in range(3)]
        pvp = _pos(L["pv"])
        L["pv_dist"] = max(_len(_sub(pvp, mid)), L["len"] * 0.5)
        L["bend"] = bend_dir(r, m, e, _unit(_sub(pvp, mid)), L["len"] * 1e-3)
        log(tr("리타겟 IK {p0}: {p1} 기준", p0=L["label"],
               p1=tr("소스 발 위치") if L["mode"] == "source" else tr("FK 결과")), "진단")


def _bake_ik(job, limbs, src, start, end, log, t1=None, foot_lock=True):
    """IK 목표를 프레임마다 계산 → (다리) 발 고정 → 임시 노드에 키 → IK 컨트롤에 걸고 굽기."""
    # t1: 배치 공간 노드, 또는 고정 행렬(루트 모션 — 공간이 tier1을 따라 움직이므로 시작 시점 값)
    if isinstance(t1, (list, tuple)):
        w1 = m4(t1)
    else:
        w1 = m4(cmds.xform(t1, q=True, ws=True, m=True)) if t1 else None
    inv1 = m4_inv(w1) if w1 else None
    to_l = (lambda p: m4_point(p, inv1)) if inv1 else (lambda p: list(p))
    to_w = (lambda p: m4_point(p, w1)) if w1 else (lambda p: list(p))
    frames = list(range(start, end + 1))
    for L in limbs:
        L["loc_e"] = cmds.createNode("transform", name=CON_PREFIX + "ik_" + L["label"] + "#")
        L["loc_p"] = cmds.createNode("transform", name=CON_PREFIX + "pv_" + L["label"] + "#")
        job.temp += [L["loc_e"], L["loc_p"]]
        L["n_clamp"], L["n_flat"], L["frames"] = 0, 0, []
        L["n_clamp_lock"], L["n_slide"], L["n_stretch"], L["max_over"] = 0, 0, 0, 0.0
    cmds.refresh(suspend=True)
    try:
        # 1단계: 장면을 돌려 가며 원래 목표(끝 행렬·뿌리·굽힘 방향)를 모은다
        for f in frames:
            cmds.currentTime(f, edit=True, update=True)
            for L in limbs:
                root = _pos(L["chain"][0])
                if L["mode"] == "source":
                    ref = m4(cmds.xform(src[L["src"][2]], q=True, ws=True, m=True))
                    bp = [_pos(src[k]) for k in L["src"]]
                else:
                    ref = m4(cmds.xform(L["chain"][2], q=True, ws=True, m=True))
                    bp = [root, _pos(L["chain"][1]), _pos(L["chain"][2])]
                nb = bend_dir(bp[0], bp[1], bp[2], None, _len(_sub(bp[2], bp[0])) * 0.02 + 1e-6)
                if nb is None:
                    nb = L["bend"]
                    L["n_flat"] += 1
                L["bend"] = nb
                em = m4_mul(L["off"], ref)
                if L["mode"] == "source":
                    # 위치는 소스 발목 그대로(회전에 묶인 오프셋 없음) — 접지 보정·발 고정의 전제와 일치
                    ank = bp[2]
                    p = _vec_mat(L["end_local"], em[0])
                    em = (em[0], [ank[0] - p[0], ank[1] - p[1], ank[2] - p[2]])
                L["frames"].append((root, em, nb))

        # 2단계: 다리 발 고정 — 접지 구간의 발목을 한 점에 묶는다
        for L in limbs:
            L["lock"] = None
            if not (foot_lock and L["kind"] == "leg" and L["mode"] == "source"):
                continue
            ank = [to_l(m4_point(L["end_local"], em)) for _r, em, _b in L["frames"]]
            leg_l = L["len"] / (_len(w1[0][0]) if w1 else 1.0)
            # 판정 기준은 30fps 기준값 — 장면 FPS가 다르면 프레임당 속도·프레임 수를 맞춰 준다(30fps면 그대로)
            k = TARGET_FPS / (_scene_fps() or TARGET_FPS)
            wts, tgs, nseg = foot_lock_plan(ank, to_l(L["ankle_bind"])[1], leg_l,
                                            v_ratio=LOCK_SPEED * k,
                                            min_frames=max(2, int(round(LOCK_MIN_FRAMES / k))),
                                            blend=max(1, int(round(LOCK_BLEND / k))))
            L["lock"] = (wts, [to_w(t) if t else None for t in tgs])
            log(tr("리타겟 발 고정 {p0}: 접지 구간 {p1}개, {p2}프레임 고정",
                   p0=L["label"], p1=nseg, p2=sum(1 for w in wts if w >= 1.0)), "정보")

        # 3단계: 고정·당김 제한·폴벡터를 반영해 임시 노드에 키
        for i, f in enumerate(frames):
            cmds.currentTime(f, edit=True, update=False)
            for L in limbs:
                root, em, nb = L["frames"][i]
                rs = (1.0 + STRETCH_MAX) if L.get("stretch") else IK_REACH
                locked = bool(L["lock"] and L["lock"][0][i] > 0.0)
                if locked:
                    w, goal = L["lock"][0][i], L["lock"][1][i]
                    ank0 = m4_point(L["end_local"], em)
                    want = [ank0[c] + (goal[c] - ank0[c]) * w for c in range(3)]
                    want, slid = reachable_lock(root, want, ank0, L["len"] * rs)
                    L["n_slide"] += int(slid)
                    em = (em[0], [em[1][c] + want[c] - ank0[c] for c in range(3)])
                em, pv, cl, over = ik_targets(em, L["end_local"], root, L["len"], L["frac"], nb,
                                              L["pv_dist"], clamp=L["mode"] == "source", reach_scale=rs)
                L["n_clamp"] += int(cl)
                L["n_clamp_lock"] += int(cl and locked)
                L["max_over"] = max(L["max_over"], over)
                if L.get("stretch") and _len(_sub(m4_point(L["end_local"], em), root)) > L["len"] * IK_REACH:
                    L["n_stretch"] += 1
                cmds.xform(L["loc_e"], ws=True, m=m4_flat(em))
                cmds.xform(L["loc_p"], ws=True, t=pv)
                cmds.setKeyframe(L["loc_e"], attribute=list(_TRN + _ROT), time=f)
                cmds.setKeyframe(L["loc_p"], attribute=list(_TRN), time=f)
    finally:
        cmds.refresh(suspend=False)
    cons = []
    for L in limbs:
        sk_t = [a[-1].lower() for a in _TRN if a not in L["trn"]]
        sk_r = [a[-1].lower() for a in _ROT if a not in L["rot"]]
        cons.append(cmds.parentConstraint(L["loc_e"], L["ik"], maintainOffset=False,
                                          skipTranslate=sk_t or "none", skipRotate=sk_r or "none",
                                          name=CON_PREFIX + _short(L["ik"]) + "_par")[0])
        if L["pvt"]:
            sk_p = [a[-1].lower() for a in _TRN if a not in L["pvt"]]
            cons.append(cmds.pointConstraint(L["loc_p"], L["pv"], maintainOffset=False, skip=sk_p or "none",
                                             name=CON_PREFIX + _short(L["pv"]) + "_pnt")[0])
    job.cons += cons
    plugs = _ik_plugs(limbs)
    cmds.refresh(suspend=True)
    try:
        cmds.bakeResults(plugs, time=(start, end), sampleBy=1, simulation=True,
                         preserveOutsideKeys=True, sparseAnimCurveBake=False,
                         minimizeRotation=True, disableImplicitControl=True,
                         controlPoints=False, shape=False)
    finally:
        cmds.refresh(suspend=False)
    cmds.delete([c for c in cons if cmds.objExists(c)])
    job.cons = [c for c in job.cons if c not in cons]
    for L in limbs:
        lvl = "경고" if L["n_clamp"] else "정보"
        log(tr("리타겟 IK {p0}: 굽기 완료 — 당김 제한 {p1}프레임(발 고정 중 {p2}), 최대 초과 {p3:.2f}(장면 단위), "
               "고정 미끄러짐 {p4}프레임, 늘림 사용 {p5}프레임, 폴벡터 유지 {p6}프레임",
               p0=L["label"], p1=L["n_clamp"], p2=L["n_clamp_lock"], p3=L["max_over"],
               p4=L["n_slide"], p5=L["n_stretch"], p6=L["n_flat"]), lvl)
    return plugs


# ── 루트 모션 ──────────────────────────────────────────────────────
def _scene_up():
    """장면 위 축 번호(1 = Y, 2 = Z)."""
    try:
        return 2 if (cmds.upAxis(q=True, axis=True) or "y").lower() == "z" else 1
    except Exception:  # noqa: BLE001
        return 1


def _root_source(src):
    """루트 궤적을 줄 소스 뼈 → (노드, 스무딩 여부).
    Hips 위에 애니메이션 키가 있는 조인트(소스 루트 본)가 있으면 그 궤적을 스무딩 없이, 없으면 Hips를 스무딩해서 쓴다."""
    hips = src["Hips"]
    par = cmds.listRelatives(hips, parent=True, fullPath=True) or []
    if par and cmds.nodeType(par[0]) == "joint" and \
            cmds.keyframe(par[0], q=True, keyframeCount=True, attribute=list(_TRN + _ROT)):
        return par[0], False
    return hips, True


def _root_plugs(t1, yaw):
    """루트 모션을 받을 tier1 채널(잠기지 않은 것만) → (이동, 회전)."""
    trn = [a for a in _TRN if _free(t1 + "." + a)]
    rot = [a for a in _ROT if _free(t1 + "." + a)] if yaw else []
    return trn, rot


def _place_origin(t1, space, up):
    """루트 기준 자리 = 원점: 배치 공간(Sub가 있으면 Sub)의 바닥면 위치가 월드 원점에 오도록 tier1을 옮긴다(높이·회전은 그대로)."""
    a, b = ground_axes(up)
    sp, w = _pos(space), _pos(t1)
    w[a] -= sp[a]
    w[b] -= sp[b]
    cmds.xform(t1, ws=True, t=w)


def _bake_root(job, t1, space_m, node, smooth, start, end, up, trn, rot):
    """소스 궤적 → tier1 키. 배치 공간(시작 시점 행렬 space_m)을 궤적대로 옮기고 돌린 자리에
    tier1을 둔다 — tier1과 Sub의 관계는 그대로라 Sub·root 조인트가 궤적을 따라간다.
    COG·FK·IK는 이 뒤에 월드 기준으로 굽으므로 루트가 가져간 만큼은 저절로 빠진다.
    → (구운 채널, 궤적, 스무딩 한쪽 프레임 수)"""
    s0 = m4(space_m)
    s0i = m4_inv(s0)
    frames = list(range(start, end + 1))
    pos, rots = [], []
    for f in frames:
        m = m4_mul(m4(cmds.getAttr(node + ".worldMatrix[0]", time=f)), s0i)
        pos.append(m[1])
        rots.append(m[0])
    half = half_window(_scene_fps()) if smooth else 0
    track = root_track(pos, rots, up, half, bool(rot))
    m0 = m4(cmds.xform(t1, q=True, ws=True, m=True))
    l0 = m4_mul(m0, s0i)                    # tier1을 배치 공간 로컬로 본 값(Sub 오프셋 포함) — 유지
    loc = cmds.createNode("transform", name=CON_PREFIX + "root#")
    job.temp.append(loc)
    cmds.xform(loc, ws=True, m=m4_flat(m0))
    sk_t = [a[-1].lower() for a in _TRN if a not in trn]
    sk_r = [a[-1].lower() for a in _ROT if a not in rot]
    con = cmds.parentConstraint(loc, t1, maintainOffset=True, skipTranslate=sk_t or "none",
                                skipRotate=sk_r or "none", name=CON_PREFIX + _short(t1) + "_root")[0]
    job.cons.append(con)
    plugs = [t1 + "." + a for a in trn + rot]
    cmds.refresh(suspend=True)
    try:
        for f, (d, y) in zip(frames, track):
            cmds.currentTime(f, edit=True, update=False)
            sp = m4_mul((yaw_rows(y, up), d), s0)
            cmds.xform(loc, ws=True, m=m4_flat(m4_mul(l0, sp)))
            cmds.setKeyframe(loc, attribute=list(_TRN + _ROT), time=f)
        cmds.bakeResults(plugs, time=(start, end), sampleBy=1, simulation=True,
                         preserveOutsideKeys=True, sparseAnimCurveBake=False,
                         minimizeRotation=True, disableImplicitControl=True,
                         controlPoints=False, shape=False)
    finally:
        cmds.refresh(suspend=False)
    cmds.delete(con)
    job.cons.remove(con)
    return plugs, track, half


def _set_ikfk_defaults(limbs, leg_ik, log):
    done = []
    for L in limbs:
        p = (L["set"] + ".IKFK") if L["set"] else None
        if p and cmds.objExists(p) and _free(p) and not _has_keys(p):
            v = 1 if (L["kind"] == "leg" and leg_ik) else 0
            cmds.setAttr(p, v)
            done.append("{}={}".format(L["label"], "IK" if v else "FK"))
    if done:
        log(tr("리타겟 IKFK 기본값: {p0}", p0=", ".join(done)))


GROUND_WARN = 0.3          # 접지 보정이 다리 길이의 이 비율을 넘으면 경고


def _source_ankle_min(src, start, end):
    """소스 발목의 애니메이션 전체 최저 높이(소스 원래 월드 Y). 시간을 옮기지 않고 프레임별 값만 읽는다."""
    vals = []
    for key in ("LeftFoot", "RightFoot"):
        if key in src:
            for f in range(start, end + 1):
                vals.append(cmds.getAttr(src[key] + ".worldMatrix[0]", time=f)[13])
    return min(vals) if vals else None


def _local_y(p, t1):
    """월드 점 → tier1(root/Master) 공간의 높이. tier1이 없으면 월드 Y."""
    if not t1:
        return p[1]
    return m4_point(p, m4_inv(m4(cmds.xform(t1, q=True, ws=True, m=True))))[1]


def _leg_length(a, b, c):
    pa, pb, pc = _pos(a), _pos(b), _pos(c)
    return _len(_sub(pb, pa)) + _len(_sub(pc, pb))


def _disconnect_source(job, joints):
    for j in joints:
        conns = cmds.listConnections(j, s=True, d=False, c=True, plugs=True) or []
        for i in range(0, len(conns), 2):
            dst, srcp = conns[i], conns[i + 1]
            attr = dst.split(".", 1)[1]
            if attr.startswith(("translate", "rotate")) and not attr.startswith("rotateOrder") \
                    and not attr.startswith("rotateAxis"):
                cmds.disconnectAttr(srcp, dst)
                job.disconnected.append((srcp, dst))


def _reconnect_source(job):
    if job.reconnected:
        return
    for srcp, dst in job.disconnected:
        try:
            cmds.connectAttr(srcp, dst, force=True)
        except Exception:  # noqa: BLE001
            pass
    job.reconnected = True


def _set_rest(job, joints, mode, frame, log):
    """소스를 기준 자세로 — 연결을 끊은 뒤 값을 넣는다(키가 다시 덮지 못하게)."""
    if mode == "auto":
        bp = [n for n in job.new_nodes if cmds.nodeType(n) == "dagPose"
              and cmds.getAttr(n + ".bindPose")]
        mode = "bindpose" if bp else "zero"
        log(tr("리타겟 기준 자세: 자동 → {p0}", p0={"bindpose": tr("바인드 포즈"), "zero": tr("회전 0")}[mode]))
    saved = {}
    if mode == "frame":
        cmds.currentTime(frame, edit=True)
        saved = {j: (cmds.getAttr(j + ".translate")[0], cmds.getAttr(j + ".rotate")[0]) for j in joints}
    _disconnect_source(job, joints)
    if mode == "frame":
        for j, (t, r) in saved.items():
            cmds.setAttr(j + ".translate", *t)
            cmds.setAttr(j + ".rotate", *r)
    elif mode == "bindpose":
        bp = [n for n in job.new_nodes if cmds.nodeType(n) == "dagPose" and cmds.getAttr(n + ".bindPose")]
        try:
            cmds.dagPose(bp[0], restore=True)
        except Exception:  # noqa: BLE001
            log(tr("리타겟 기준 자세: 바인드 포즈 복원 실패 — 회전 0으로 대신합니다"), "경고")
            for j in joints:
                cmds.setAttr(j + ".rotate", 0, 0, 0)
    else:
        for j in joints:
            cmds.setAttr(j + ".rotate", 0, 0, 0)


def _reset_target(ns, pairs, log, ik_plugs=(), keep=(), placement=()):
    """매핑된 채널·IK 채널·팔다리 속성(Stretch·Roll 등)을 기본값으로, IKFK는 FK(0)로.
    기본값이 아닌 다른 컨트롤은 경고만."""
    mapped = set()
    for p in [c + "." + a for _k, _s, c, rot, trn in pairs for a in rot + trn] + list(ik_plugs):
        if _has_keys(p):
            continue
        cmds.setAttr(p, _default(p))
        mapped.add(p)
    n_attr = 0
    for c in cmds.ls(ns + "*_CTRL", type="transform") or []:
        for a in _LIMB_ATTRS:
            p = c + "." + a
            if p in keep:
                continue
            if cmds.objExists(p) and _free(p) and not _has_keys(p):
                if abs(cmds.getAttr(p) - _default(p)) > 1e-6:
                    cmds.setAttr(p, _default(p))
                    n_attr += 1
    if n_attr:
        log(tr("리타겟: 팔다리 속성 {p0}개를 기본값으로 두었습니다(Stretch·Roll·Auto_Rotate 등)", p0=n_attr))
    ikfk = 0
    for c in cmds.ls(ns + "*_CTRL", type="transform") or []:
        for a in cmds.listAttr(c, userDefined=True) or []:
            if a.endswith("IKFK"):
                p = c + "." + a
                if _free(p) and not _has_keys(p):
                    cmds.setAttr(p, 0)
                    ikfk += 1
    dirty = []
    # 배치 컨트롤(tier1·Sub)은 옮겨도 되는 컨트롤 — 소스가 그 공간을 따라가므로 검사하지 않는다
    skip = set(_short(c) for c in placement)
    for c in cmds.ls(ns + "*_CTRL", type="transform") or []:
        if _short(c) in skip:
            continue
        for a in _ROT + _TRN:
            p = c + "." + a
            if p in mapped or not _free(p):
                continue
            if abs(cmds.getAttr(p) - _default(p)) > 1e-4:
                dirty.append(_short(c))
                break
    if dirty:
        log(tr("리타겟: 기본값이 아닌 컨트롤 {p0}개 — 바인드 자세가 아니면 결과가 어긋날 수 있습니다: {p1}",
               p0=len(dirty), p1=", ".join(sorted(dirty)[:8]) + (" …" if len(dirty) > 8 else "")), "경고")
    return ikfk


def _check_rest(src, ns, log, neck_chain=()):
    worst, name = 0.0, ""
    pairs = [((sa, sb), (_tnode(ns, ta), _tnode(ns, tb))) for (sa, sb), (ta, tb) in _REST_PAIRS]
    spines = _target_spine_chain(ns)
    if spines and neck_chain:
        pairs.append((("Spine", "Neck"), (spines[0], neck_chain[0])))       # 스파인 전체(개수 무관)
    for (sa, sb), (ta, tb) in pairs:
        if sa in src and sb in src and ta and tb:
            d = _angle(_sub(_pos(src[sb]), _pos(src[sa])), _sub(_pos(tb), _pos(ta)))
            if d > worst:
                worst, name = d, _short(ta)
    lvl = "경고" if worst > REST_WARN_DEG else "정보"
    log(tr("리타겟 자세 맞춤 후 남은 차이: 최대 {p0:.1f}°({p1})", p0=worst, p1=name or "-"), lvl)
    if worst > REST_WARN_DEG:
        log(tr("리타겟: 자세를 맞춘 뒤에도 차이가 큽니다. 뼈 이름이나 계층이 예상과 다를 수 있습니다. 로그를 붙여 주십시오."), "경고")
    return worst


def _source_range(joints):
    times = cmds.keyframe(joints, q=True, timeChange=True) or []
    if not times:
        raise RetargetAbort(tr("리타겟: FBX에 애니메이션 키가 없습니다."))
    return int(math.floor(min(times))), int(math.ceil(max(times)))


def _cleanup(job, keep_source, ok):
    try:
        if job.cons:
            cmds.delete([c for c in job.cons if cmds.objExists(c)])
    except Exception:  # noqa: BLE001
        pass
    _reconnect_source(job)
    if keep_source and ok:
        return
    rest = [n for n in job.new_nodes if cmds.objExists(n)]
    if rest:
        try:
            cmds.delete(rest)
        except Exception:  # noqa: BLE001
            pass
    tmp = [n for n in job.temp if cmds.objExists(n)]
    if tmp:
        cmds.delete(tmp)
    if job.grp and cmds.objExists(job.grp):
        cmds.delete(job.grp)
    if job.src_ns:
        root_ns = job.src_ns.split(":")[0]
        try:
            if cmds.namespace(exists=root_ns):
                cmds.namespace(removeNamespace=root_ns, deleteNamespaceContent=True)
        except Exception:  # noqa: BLE001
            pass


def run(fbx, ns="", rest="auto", rest_frame=0, keep_source=False, clear_keys=True,
        set_timeline=True, dry_run=False, log=None, do_ik=True, leg_ik=True, unlock=True,
        ground=True, foot_lock=True, report=None, unwind=True,
        root_motion="body", root_base="current", root_yaw=False):
    """Mixamo FBX → RISO Rig FK·COG.  dry_run=True면 매핑·기준 자세 확인만 하고 원래대로 둔다.
    root_motion: "body"(몸통에 받기 — COG가 이동을 모두 가짐) / "root"(루트에 받기 — tier1이 바닥면 이동을 받음).
    root_base: "current"(현 위치에서 출발) / "origin"(배치 공간을 월드 원점에 두고 출발). root_yaw: 진행 방향 회전도 루트로.
    첫 리타겟(매핑 확인 포함) 직전 상태는 장면에 저장해 둔다 — restore.restore(ns)로 되돌린다.
    report(dict)를 넘기면 UI용 결과를 채운다: target, source, pairs, unlocked, ik, root."""
    rep = report if report is not None else {}
    logs = {"경고": 0, "오류": 0}

    def _log(msg, level="정보"):
        if level in logs:
            logs[level] += 1
        (log or (lambda m, l: print("[{}] {}".format(l, m))))(msg, level)

    job = _Job(_log)
    lap_t = [time.perf_counter()]

    def _lap(name):
        """단계별 걸린 시간(진단) — 속도 원인 파악용."""
        now = time.perf_counter()
        _log(tr("리타겟 시간: {p0} {p1:.2f}초", p0=name, p1=now - lap_t[0]), "진단")
        lap_t[0] = now
    ok = False
    autokey = cmds.autoKeyframe(q=True, state=True)
    cur = cmds.currentTime(q=True)
    cmds.autoKeyframe(state=False)
    cmds.undoInfo(openChunk=True, chunkName="RISO_Retarget")
    try:
        if not fbx or not fbx.lower().endswith(".fbx"):
            raise RetargetAbort(tr("리타겟: FBX 파일을 선택해 주십시오."))
        fps0 = _scene_fps()
        t1, t2, t_hips = _discover_target(ns, _log)
        info = _rig_info(ns)
        _log(tr("리타겟: 컨트롤은 RISO 빌드 내역(rig_GRP)에서 찾습니다 — 속성 {p0}개", p0=len(info)) if info
             else tr("리타겟: RISO 빌드 내역(rig_GRP)이 없어 이름 규칙으로 컨트롤을 찾습니다(예전 빌드)"), "진단")
        space, placement = _placement(ns, t1)
        # 리타겟 초기화용 저장 — 첫 리타겟 직전(FBX 가져오기로 FPS가 바뀌기 전)에 한 번만
        try:
            if _restore.capture(ns, t1):
                _log(tr("리타겟: 초기화용으로 지금 리그 상태를 저장했습니다('리타겟 초기화'로 되돌릴 수 있습니다)"))
        except Exception as e:  # noqa: BLE001
            _log(tr("리타겟: 초기화용 저장에 실패했습니다 — 리타겟은 계속합니다({p0})", p0=e), "경고")
        root_on = root_motion == "root"
        if root_on and not t1:
            _log(tr("리타겟 루트 모션: 루트(마스터) 컨트롤이 없어 몸통에 받습니다"), "경고")
            root_on = False
        root_trn, root_rot = _root_plugs(t1, root_yaw) if root_on else ([], [])
        if root_on and not root_trn:
            _log(tr("리타겟 루트 모션: {p0}의 이동 채널이 모두 잠겨 몸통에 받습니다", p0=_short(t1)), "경고")
            root_on = False
        if root_on and root_yaw and not root_rot:
            _log(tr("리타겟 루트 모션: {p0}의 회전 채널이 잠겨 진행 방향 회전은 몸통에 남깁니다", p0=_short(t1)), "경고")
        if not root_on:
            root_trn, root_rot = [], []
        root_plugs = [t1 + "." + a for a in root_trn + root_rot] if root_on else []
        up = _scene_up()
        rep["target"] = {"tier1": _short(t1) if t1 else "", "cog": _short(t2), "hips": _short(t_hips),
                         "space": _short(space) if space else ""}
        if space and space != t1:
            _log(tr("리타겟 배치 공간: {p0} — tier1·Sub를 옮겨도 결과가 따라갑니다", p0=_short(space)), "진단")

        src, joints = _import_source(job, fbx, _log)
        # ② 가져온 뒤 키 간격으로 다시 확인 — 파일에서 FPS를 못 읽었거나 값이 어긋난 경우의 안전장치
        _b, fps1 = _match_scene_fps(joints, _log)
        f0 = "{:g}".format(fps0) if fps0 else "?"
        f1 = "{:g}".format(fps1) if fps1 else "?"
        if fps0 and fps1 and abs(fps0 - fps1) < 1e-3:
            _log(tr("리타겟: 장면 FPS {p0} — FBX와 같습니다", p0=f1))
        else:
            _log(tr("리타겟: 장면 FPS를 FBX에 맞췄습니다: {p0} → {p1}fps. 이 설정은 매핑 확인 뒤에도 유지됩니다.",
                    p0=f0, p1=f1))
        _lap(tr("FBX 가져오기"))
        start, end = _source_range(joints)
        _log(tr("리타겟 소스: 조인트 {p0}개, 프레임 {p1}~{p2}", p0=len(joints), p1=start, p2=end))
        rep["source"] = {"joints": len(joints), "start": start, "end": end}
        src_ankle_min = _source_ankle_min(src, start, end) if ground else None   # 애니메이션 연결을 끊기 전에

        neck_chain = _target_neck_chain(ns)
        pairs = _build_pairs(src, ns, t2, neck_chain, _log, job, unlock, info)
        spines_t = _target_spine_chain(ns)
        # Hips → COG_CTRL 줄의 타깃 뼈: COG 뼈가 있으면 COG, 없으면(빌려온 COG) Pelvis — RISO와 같은 규칙
        t_cog, has_cog = _target_cog_bone(ns, t_hips, spines_t)
        _log(tr("리타겟 COG: {p0}", p0=tr("COG 뼈 {p0}", p0=_short(t_cog).split(":")[-1]) if has_cog
                else tr("COG 뼈 없음 — {p0} 위치의 COG 컨트롤이 {p0}를 움직입니다", p0=_short(t_hips))), "진단")
        bone_of = dict((lab, _bone_for_label(lab, ns, t_cog, neck_chain, spines_t)) for lab, _s, _c, _r, _t in pairs)
        rep["pairs"] = [(lab, _short(c), "".join(a[-1] for a in rot) + (" + T" if trn else ""), bone_of[lab])
                        for lab, _s, c, rot, trn in pairs]
        rep["unlocked"] = sorted(set(_short(u[0].split(".")[0]) for u in job.unlocked))
        if not pairs:
            raise RetargetAbort(tr("리타겟: 짝지은 컨트롤이 없습니다."))
        _log(tr("리타겟 매핑: {p0}쌍", p0=len(pairs)))
        for k, _s, ctrl, rot, trn in pairs:
            _log("  {} → {} ({})".format(k, _short(ctrl), ",".join(a[-1] for a in rot)
                                          + (" + T" if trn else "")), "진단")

        limbs = _discover_ik(ns, _log, info) if do_ik else []
        rep["ik"] = [(L["label"], _short(L["ik"]), _short(L["pv"]), _short(L["chain"][2]).split(":")[-1])
                     for L in limbs]
        ik_plugs = _ik_plugs(limbs)
        plugs = [c + "." + a for _k, _s, c, rot, trn in pairs for a in rot + trn]
        keyed = [p for p in plugs + ik_plugs + root_plugs if _has_keys(p)]
        if not root_on and any(_has_keys(c + "." + a) for c in placement for a in _ROT + _TRN):
            _log(tr("리타겟: 배치 컨트롤(tier1·Sub)에 키가 있어 소스가 그 움직임을 따라갑니다. 예전 루트 모션을 지우려면 '리타겟 초기화'를 쓰거나 키를 지워 주십시오."), "경고")
        if keyed and not clear_keys and not dry_run:
            raise RetargetAbort(tr("리타겟: 대상 채널 {p0}개에 이미 키가 있습니다. '컨트롤에 있는 기존 키 지우기'를 켜거나 키를 정리해 주십시오.", p0=len(keyed)))

        # ① 기준 자세: 소스 = 휴식 자세, 타깃 = 기본값
        _set_rest(job, joints, rest, rest_frame, _log)
        if keyed and not dry_run:
            cmds.cutKey(keyed, clear=True)
            job.cut = True
            _log(tr("리타겟: 기존 키를 지웠습니다(채널 {p0}개)", p0=len(keyed)))
        for c in set(c for _k, _s, c, _r, _t in pairs) | set(cmds.ls(ns + "*_CTRL", type="transform") or []):
            for a in list(_ROT + _TRN) + list(_LIMB_ATTRS) + [x for x in (cmds.listAttr(c, userDefined=True) or []) if x.endswith("IKFK")]:
                p = c + "." + a
                if cmds.objExists(p) and _free(p) and not _has_keys(p):
                    job.snapshot[p] = cmds.getAttr(p)
        if root_on and root_base == "origin" and not dry_run:
            _place_origin(t1, space, up)
            _log(tr("리타겟 루트 모션: 기준 자리 = 원점 — {p0}를 월드 원점으로 옮겼습니다", p0=_short(t1)))
        n_ikfk = _reset_target(ns, pairs, _log, ik_plugs,
                               keep=[L["ik"] + ".Stretch" for L in limbs if L["kind"] == "leg"],
                               placement=placement)
        _enable_leg_stretch(limbs, job, _log)
        if n_ikfk:
            _log(tr("리타겟: IKFK {p0}개를 FK(0)로 두었습니다", p0=n_ikfk))

        # ② 다리 길이 비율 → 소스 그룹 스케일(tier1을 따름)
        legs_t = [(_tnode(ns, "thigh" + s), _tnode(ns, "calf" + s), _tnode(ns, "foot" + s)) for s in ("_l", "_r")]
        legs_s = [("LeftUpLeg", "LeftLeg", "LeftFoot"), ("RightUpLeg", "RightLeg", "RightFoot")]
        lt = [_leg_length(*l) for l in legs_t if all(l)]
        ls = [_leg_length(*(src[x] for x in l)) for l in legs_s if all(x in src for x in l)]
        ratio = (sum(lt) / len(lt)) / (sum(ls) / len(ls)) if lt and ls and sum(ls) > 1e-6 else 1.0
        s1 = _world_scale(space) if space else 1.0
        _log(tr("리타겟 다리 길이 비율: {p0:.3f}", p0=ratio))
        rep["ratio"] = ratio

        uid = {key: cmds.ls(j, uuid=True)[0] for key, j in src.items()}
        top = src["Hips"]
        while cmds.listRelatives(top, parent=True, fullPath=True):
            top = cmds.listRelatives(top, parent=True, fullPath=True)[0]
        job.grp = cmds.group(empty=True, name=GRP_NAME, world=True)
        space_m = cmds.xform(space, q=True, ws=True, m=True) if space else None
        if space and root_on and not dry_run:
            # 루트 모션: 공간이 tier1을 따라 움직이므로 연결하지 않고 시작 시점 값으로 고정(순환 방지)
            cmds.setAttr(job.grp + ".offsetParentMatrix", space_m, type="matrix")
        elif space:   # 소스 그룹이 배치 공간(tier1 또는 그 Sub)을 따라감
            cmds.connectAttr(space + ".worldMatrix[0]", job.grp + ".offsetParentMatrix", force=True)
        k = ratio / s1 if s1 > 1e-6 else ratio
        cmds.setAttr(job.grp + ".scale", k, k, k)

        # 접지 높이 보정 — 소스 그룹을 위아래로만 옮긴다(COG와 IK 발이 함께 움직여 다리 굽힘은 그대로)
        t_ankles = [a for a in (_tnode(ns, "foot" + s) for s in ("_l", "_r")) if a]   # foot_l 또는 ankle_l
        if ground and src_ankle_min is not None and t_ankles:
            t_ankle_y = sum(_local_y(_pos(a), space) for a in t_ankles) / len(t_ankles)
            d = ground_offset(src_ankle_min, k, t_ankle_y)
            cmds.setAttr(job.grp + ".translateY", -d)
            rep["ground"] = -d * s1
            _log(tr("리타겟 접지 보정: {p0:+.2f} (소스 발목 최저 {p1:.2f} → 타깃 발목 {p2:.2f}, 장면 단위)",
                    p0=-d * s1, p1=k * src_ankle_min * s1, p2=t_ankle_y * s1))
            leg_local = (sum(lt) / len(lt)) / s1 if lt and s1 > 1e-6 else 0.0
            if leg_local and abs(d) > GROUND_WARN * leg_local:
                _log(tr("리타겟: 접지 보정량이 다리 길이의 {p0:.0f}%입니다. 발이 땅에 닿지 않는 애니메이션이면 '발 접지 높이 보정'을 꺼 주십시오.",
                        p0=abs(d) / leg_local * 100.0), "경고")
        elif ground:
            _log(tr("리타겟 접지 보정: 소스·타깃 발목을 찾지 못해 건너뜁니다"), "경고")
        cmds.parent(top, job.grp, relative=True)
        src = {key: cmds.ls(u, long=True)[0] for key, u in uid.items()}

        # 소스 Hips를 타깃 Hips 자리에 → COG 이동 오프셋 = COG − Hips(바인드)
        cmds.xform(src["Hips"], ws=True, t=_pos(t_hips))
        # 자세 맞춤: 소스 뼈를 타깃 바인드 방향으로(A포즈 등) — 소스만 돌리고 타깃은 건드리지 않는다
        _match_pose(src, _match_plan(src, ns, t_hips, neck_chain, _log), _log)
        rep["hips"] = _align_hips(src, ns, _log)
        rep["residual"] = _check_rest(src, ns, _log, neck_chain)
        _capture_ik(limbs, src, _log)
        _lap(tr("매핑·자세 맞춤"))

        if dry_run:
            _log(tr("리타겟: 매핑 확인만 했습니다(굽지 않음). 장면은 원래대로 둡니다(FPS·다리 Stretch 설정 제외)."))
            ok = True
            return True

        # ③ 오프셋 유지 컨스트레인트(나눠 담는 사슬은 보간 도우미를 먼저 만든다)
        track = []
        for kk, spec, ctrl, rot, trn in pairs:
            s = src[spec] if not isinstance(spec, tuple) else _make_blend(job, src, spec)
            b = (ns + bone_of[kk]) if bone_of.get(kk) else None
            if b and cmds.objExists(b):
                track.append((kk, s, b, _rot3(s), _rot3(b)))     # 휴식 자세(소스)·바인드(타깃) 기준
            skip_r = [a[-1].lower() for a in _ROT if a not in rot]
            if rot:
                job.cons.append(cmds.orientConstraint(s, ctrl, maintainOffset=True, skip=skip_r or "none",
                                                      name=CON_PREFIX + _short(ctrl) + "_ori")[0])
            if trn:
                skip_t = [a[-1].lower() for a in _TRN if a not in trn]
                job.cons.append(cmds.pointConstraint(s, ctrl, maintainOffset=True, skip=skip_t or "none",
                                                     name=CON_PREFIX + _short(ctrl) + "_pnt")[0])

        # ④ 소스 애니메이션을 다시 잇고 굽기 — 루트 모션이면 tier1을 먼저(COG·FK·IK가 그 위에서 월드 기준으로 굽힘)
        _reconnect_source(job)
        root_done = []
        if root_on:
            rnode, rsmooth = _root_source(src)
            root_done, rtrack, rhalf = _bake_root(job, t1, space_m, rnode, rsmooth, start, end, up,
                                                  root_trn, root_rot)
            d_end, y_end = rtrack[-1] if rtrack else ([0.0, 0.0, 0.0], 0.0)
            dist = _len(_vec_mat(d_end, m4(space_m)[0]))
            rep["root"] = {"ctrl": _short(t1), "base": root_base, "yaw": bool(root_rot),
                           "source": _short(rnode).split(":")[-1], "smooth": rhalf,
                           "distance": dist, "turn": y_end}
            _log(tr("리타겟 루트 모션: {p0}에 받음 — 끝 프레임 이동 {p1:.2f}(장면 단위), 회전 {p2:.1f}°",
                    p0=_short(t1), p1=dist, p2=y_end))
            _log(tr("리타겟 루트 궤적: {p0}", p0=tr("골반 {p0}, 스무딩 앞뒤 {p1}프레임", p0=_short(rnode).split(":")[-1], p1=rhalf)
                    if rsmooth else tr("소스 루트 본 {p0}, 스무딩 없음", p0=_short(rnode).split(":")[-1])), "진단")
            _lap(tr("루트 모션 굽기"))
        cmds.refresh(suspend=True)
        try:
            cmds.bakeResults(plugs, time=(start, end), sampleBy=1, simulation=True,
                             preserveOutsideKeys=True, sparseAnimCurveBake=False,
                             minimizeRotation=True, disableImplicitControl=True,
                             controlPoints=False, shape=False)
        finally:
            cmds.refresh(suspend=False)
        # 따라감 오차 — 보간 도우미가 아직 살아 있을 때(연결을 지우기 전에) 잰다
        rep["tracking"] = _measure_tracking(track, start, end)
        if rep["tracking"]:
            wl = max(rep["tracking"], key=rep["tracking"].get)
            _log(tr("리타겟 오차: 최대 {p0:.1f}°({p1}), 10° 초과 {p2}개", p0=rep["tracking"][wl], p1=wl,
                    p2=sum(1 for v in rep["tracking"].values() if v > 10.0)))
        cmds.delete([c for c in job.cons if cmds.objExists(c)])
        job.cons = []
        plugs += root_done                  # Euler 필터·공회전 정리·채널 수에 포함
        _lap(tr("FK·COG 굽기"))

        # ⑤ IK — FK가 구워진 상태에서 프레임마다 계산
        if limbs:
            ik_space = space_m if root_done else space     # 루트 모션이면 시작 시점 공간(발 고정 판정 기준)
            plugs += _bake_ik(job, limbs, src, start, end, _log, ik_space, foot_lock)
            rep["ik_stats"] = [(L["label"], L["n_clamp"], L["n_stretch"]) for L in limbs]
            _lap(tr("IK 굽기"))
            _set_ikfk_defaults(limbs, leg_ik, _log)

        curves = cmds.listConnections([p for p in plugs if p.split(".")[1] in _ROT],
                                      s=True, d=False, type="animCurve") or []
        if curves:
            cmds.filterCurve(list(set(curves)), filter="euler")
        # [공회전 정리] Euler 필터로 튐을 없앤 뒤, 곡선 전체가 떠 있는 360°의 배수만 내린다(unwind=False면 건너뜀)
        if unwind:
            rep["unwound"] = _unwind_rotations([p for p in plugs if p.split(".")[1] in _ROT], _log)
        if set_timeline:
            cmds.playbackOptions(minTime=start, maxTime=end, animationStartTime=start, animationEndTime=end)
        _log(tr("리타겟 완료: FK·COG 컨트롤 {p0}개, IK 팔다리 {p1}개, 채널 {p2}개, 프레임 {p3}~{p4}",
                p0=len(pairs), p1=len(limbs), p2=len(plugs), p3=start, p4=end))
        ok = True
        return True
    except RetargetAbort as e:
        _log(str(e), "오류")
        return False
    except Exception:  # noqa: BLE001
        _log(tr("리타겟: 예기치 못한 오류 — 아래 내용을 붙여 주십시오"), "오류")
        _log(traceback.format_exc(), "오류")
        if job.cut:
            _log(tr("리타겟: 기존 키를 지운 뒤 실패했습니다. Ctrl+Z로 되돌릴 수 있습니다."), "경고")
        return False
    finally:
        _cleanup(job, keep_source and not dry_run, ok)
        _lap(tr("정리"))
        if dry_run or not ok:
            # 매핑 확인이거나 실패 — 타깃 채널 값을 시작 전으로
            for p, v in job.snapshot.items():
                try:
                    cmds.setAttr(p, v)
                except Exception:  # noqa: BLE001
                    pass
            _relock(job)
        cmds.undoInfo(closeChunk=True)
        cmds.currentTime(cur, edit=True)
        cmds.autoKeyframe(state=autokey)
        _log(tr("리타겟 요약: 경고 {p0} · 오류 {p1}", p0=logs["경고"], p1=logs["오류"]))
        rep.update(ok=ok, dry=dry_run, warnings=logs["경고"], errors=logs["오류"])
